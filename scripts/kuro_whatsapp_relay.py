#!/usr/bin/env python3
"""kuro_whatsapp_relay.py — webhook compatible Discord -> WhatsApp (OpenClaw).

Ecoute sur le LAN (defaut 0.0.0.0:8791) et accepte des POST JSON au format
webhook Discord ({content, embeds, username...}) sur /hook/<token>.
Chaque message est reformate et envoye sur WhatsApp via la CLI OpenClaw
(`openclaw message send --channel whatsapp --account kuro --target ...`).
Repond 204 comme Discord pour que les scripts existants continuent sans
modification : il suffit de pointer DISCORD_WEBHOOK_URL vers ce relais.

Usage:
  python3 kuro_whatsapp_relay.py [--host 0.0.0.0] [--port 8791]
                                 [--token-file ~/.kuro/whatsapp-relay.token]
"""

from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DEFAULTS = {
    "host": "0.0.0.0",
    "port": "8791",
    "token_file": "/home/gad/.kuro/whatsapp-relay.token",
    "openclaw": "/home/gad/.npm-global/bin/openclaw",
    "account": "kuro",
    "channel": "whatsapp",
    "target": "+22870782358",
    "log": "/home/gad/.kuro/whatsapp-relay.log",
    "max_chars": "3500",
}

SEND_LOCK = threading.Lock()


def chunk_text(text: str, max_chars: int = 3500) -> list[str]:
    """Decoupe un texte en morceaux <= max_chars (sur les retours ligne)."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]
    chunks: list[str] = []
    current = ""
    for line in text.splitlines(keepends=True):
        if len(current) + len(line) > max_chars:
            if current.strip():
                chunks.append(current.strip())
            current = ""
            while len(line) > max_chars:
                chunks.append(line[:max_chars].strip())
                line = line[max_chars:]
        current += line
    if current.strip():
        chunks.append(current.strip())
    return chunks


def format_discord_payload(payload: object, max_chars: int = 3500) -> list[str]:
    """Convertit un payload webhook Discord en liste de messages WhatsApp."""
    if isinstance(payload, str):
        return chunk_text(payload, max_chars)
    if not isinstance(payload, dict):
        return []
    blocks: list[str] = []
    username = str(payload.get("username") or "").strip()
    if username and username.lower() != "kuro":
        blocks.append(f"[{username}]")
    content = str(payload.get("content") or "").strip()
    if content:
        blocks.append(content)
    embeds = payload.get("embeds")
    if isinstance(embeds, list):
        for embed in embeds:
            if not isinstance(embed, dict):
                continue
            lines: list[str] = []
            title = str(embed.get("title") or "").strip()
            description = str(embed.get("description") or "").strip()
            url = str(embed.get("url") or "").strip()
            if title:
                lines.append(f"*{title}*")
            if description:
                lines.append(description)
            fields = embed.get("fields")
            if isinstance(fields, list):
                for field in fields:
                    if not isinstance(field, dict):
                        continue
                    name = str(field.get("name") or "").strip()
                    value = str(field.get("value") or "").strip()
                    if name and value:
                        lines.append(f"• {name}: {value}")
                    elif value:
                        lines.append(f"• {value}")
            if url and url not in description:
                lines.append(url)
            footer = embed.get("footer")
            if isinstance(footer, dict) and footer.get("text"):
                lines.append(str(footer["text"]).strip())
            text = "\n".join(lines).strip()
            if text:
                blocks.append(text)
    joined = "\n\n".join(blocks).strip()
    return chunk_text(joined, max_chars)


def send_whatsapp(text: str, cfg: dict[str, str], logger: logging.Logger) -> bool:
    """Envoie un message via OpenClaw WhatsApp (retry une fois)."""
    with SEND_LOCK:
        cmd = [
            cfg["openclaw"],
            "message",
            "send",
            "--channel",
            cfg["channel"],
            "--account",
            cfg["account"],
            "--target",
            cfg["target"],
            "--message",
            text,
        ]
        env = dict(os.environ)
        env.setdefault("HOME", "/home/gad")
        for attempt in (1, 2):
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90, env=env)
            except Exception as exc:  # noqa: BLE001
                logger.warning("openclaw exception attempt=%d: %s", attempt, exc)
                time.sleep(1.5)
                continue
            if proc.returncode == 0:
                return True
            logger.warning(
                "openclaw rc=%d attempt=%d stderr=%s",
                proc.returncode,
                attempt,
                (proc.stderr or proc.stdout or "")[:200].strip(),
            )
            time.sleep(1.5)
        return False


class RelayServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(
        self, addr: tuple[str, int], cfg: dict[str, str], token: str, logger: logging.Logger
    ):
        super().__init__(addr, RelayHandler)
        self.cfg = cfg
        self.token = token
        self.logger = logger


class RelayHandler(BaseHTTPRequestHandler):
    server: RelayServer  # type: ignore[assignment]
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: object) -> None:  # noqa: A003
        self.server.logger.info("http %s", fmt % args)

    def _reply(self, code: int, body: bytes = b"", content_type: str = "text/plain") -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.split("?", 1)[0] == "/health":
            body = json.dumps({"ok": True, "service": "kuro-whatsapp-relay"}).encode()
            self._reply(200, body, "application/json")
        else:
            self._reply(404, b"not found")

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        token = self.server.token
        if token:
            valid_prefix = f"/hook/{token}"
            if not (path == valid_prefix or path.startswith(valid_prefix + "/")):
                self._reply(404, b"not found")
                return
        elif not path.startswith("/hook"):
            self._reply(404, b"not found")
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > 2_000_000:
            self._reply(413, b"too large")
            return
        body = self.rfile.read(length) if length > 0 else b""
        try:
            payload = json.loads(body.decode("utf-8", errors="replace"))
        except ValueError:
            payload = body.decode("utf-8", errors="replace")
        texts = format_discord_payload(payload, int(self.server.cfg["max_chars"]))
        if not texts:
            self._reply(204)
            return
        source = path.rsplit("/", 1)[-1] if path.endswith("/") is False else ""
        ok = True
        for chunk in texts:
            if not send_whatsapp(chunk, self.server.cfg, self.server.logger):
                ok = False
                break
        if ok:
            self.server.logger.info(
                "relayed src=%s chunks=%d chars=%d", source, len(texts), len(body)
            )
            self._reply(204)
        else:
            self._reply(502, b"whatsapp send failed")


def setup_logger(log_path: str) -> logging.Logger:
    logger = logging.getLogger("kuro-whatsapp-relay")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    try:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            log_path, maxBytes=1_000_000, backupCount=2, encoding="utf-8"
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    except OSError:
        pass
    stream = logging.StreamHandler()
    stream.setFormatter(fmt)
    logger.addHandler(stream)
    return logger


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Relais webhook Discord -> WhatsApp Kuro")
    for key, value in DEFAULTS.items():
        parser.add_argument(f"--{key.replace('_', '-')}", default=value)
    args = parser.parse_args(argv)
    cfg = {key: str(getattr(args, key)) for key in DEFAULTS}
    token = ""
    token_path = Path(cfg["token_file"])
    if token_path.exists():
        token = token_path.read_text(encoding="utf-8").strip()
    logger = setup_logger(cfg["log"])
    server = RelayServer((cfg["host"], int(cfg["port"])), cfg, token, logger)
    logger.info(
        "relay start host=%s port=%s auth=%s target=%s account=%s",
        cfg["host"],
        cfg["port"],
        bool(token),
        cfg["target"],
        cfg["account"],
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
