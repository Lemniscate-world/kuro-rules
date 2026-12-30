#!/usr/bin/env python3
"""kuro_group.py — ingestion locale des messages du groupe startup (WhatsApp/OpenClaw).

Source 100 % locale, lecture seule côté OpenClaw :
  1. file durable des messages WhatsApp non traités (plugin-state/state.sqlite,
     namespace `inbound.v1.pending.*`) — OpenClaw y garde les messages de groupe
     qui n'ont pas déclenché de réponse (requireMention=true) ;
  2. transcript JSONL de la session du groupe (messages où le bot a été pingé).

Les messages sont ajoutés une seule fois dans group_messages.local.jsonl ; les
signaux (blocage, problème, marché, action) sont extraits dans
group_signals.local.json pour alimenter le digest/KPI (kuro_strategy.py).

Usage:
    python scripts/kuro_group.py --sync [--dry-run] [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = ROOT / "group_kpi.local.json"
MESSAGES_FILE = ROOT / "group_messages.local.jsonl"
SIGNALS_FILE = ROOT / "group_signals.local.json"
OPENCLAW_HOME = Path.home() / ".openclaw"
MAX_TEXT = 2000
SIGNAL_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("blocage", re.compile(r"\b(blocage|bloqu[eé]|blocker|bloquant|coinc[eé]|stuck)\b", re.I)),
    ("probleme", re.compile(r"\b(bug|erreur|error|crash|probl[eè]me|panic|[eé]chec|r[eé]gr[eé]ssion)\b", re.I)),
    ("marche", re.compile(r"\b(client|prospect|paiement|payer|prix|mrr|revenu|vente|feedback|entretien|signup|essai)\b", re.I)),
    ("action", re.compile(r"\b(d[eé]cision|choix|objectif|deadline|demain|todo|action|prochaine [eé]tape|next step|plan)\b", re.I)),
]


def _load_json(path: Path, default: Any) -> Any:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data
    except Exception:
        return default


def load_target() -> dict[str, str]:
    """Lit le groupe cible dans group_kpi.local.json (vide si absent)."""
    data = _load_json(CONFIG_FILE, {})
    if not isinstance(data, dict):
        return {}
    target = str(data.get("target") or "").strip()
    if not target:
        return {}
    return {"target": target, "channel": str(data.get("channel") or "whatsapp")}


# ---------- extraction des messages ----------

def extract_message_text(message: Any) -> str:
    """Texte d'un message Baileys (conversation, extendedText, légende média…)."""
    if not isinstance(message, dict):
        return ""
    for key in ("conversation", "text"):
        val = message.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()[:MAX_TEXT]
    for key in ("extendedTextMessage", "imageMessage", "videoMessage",
                "documentMessage", "audioMessage", "buttonsResponseMessage",
                "listResponseMessage", "templateButtonReplyMessage"):
        sub = message.get(key)
        if isinstance(sub, dict):
            for field in ("text", "caption", "selectedDisplayText", "title"):
                val = sub.get(field)
                if isinstance(val, str) and val.strip():
                    return val.strip()[:MAX_TEXT]
    return ""


def _parse_ts(value: Any) -> str:
    """Timestamp WhatsApp (secondes) ou ISO -> ISO UTC ; jamais d'exception."""
    if value is None:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")
    if isinstance(value, dict):
        value = value.get("low") or value.get("high")
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
        try:
            return datetime.fromtimestamp(int(value), tz=timezone.utc).isoformat(timespec="seconds")
        except (OverflowError, OSError, ValueError):
            pass
    text = str(value).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
    except ValueError:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize_wa_message(wa_msg: Any, target_jid: str) -> dict[str, Any] | None:
    """Message Baileys brut -> {id, ts, sender, text, chat, source} (None si hors cible)."""
    if not isinstance(wa_msg, dict):
        return None
    key = wa_msg.get("key") or {}
    if not isinstance(key, dict) or key.get("fromMe"):
        return None
    chat = str(key.get("remoteJid") or "")
    if target_jid and chat != target_jid:
        return None
    text = extract_message_text(wa_msg.get("message"))
    if not text:
        return None
    mid = str(key.get("id") or "").strip()
    if not mid:
        mid = hashlib.sha1(f"{chat}\n{text}".encode("utf-8", errors="replace")).hexdigest()
    sender = str(wa_msg.get("pushName") or key.get("participant") or chat or "").strip()
    return {
        "id": mid,
        "ts": _parse_ts(wa_msg.get("messageTimestamp")),
        "sender": sender,
        "chat": chat,
        "text": text,
        "source": "whatsapp",
    }


def message_hash(item: dict[str, Any]) -> str:
    raw = "\n".join([str(item.get("id") or ""), str(item.get("ts") or ""),
                     str(item.get("sender") or ""), str(item.get("text") or "")])
    return hashlib.sha1(raw.encode("utf-8", errors="replace")).hexdigest()[:24]


def extract_pending_from_db(db_path: Path, target_jid: str) -> list[dict[str, Any]]:
    """Lit les messages WhatsApp en attente dans plugin-state/state.sqlite (lecture seule)."""
    out: list[dict[str, Any]] = []
    p = Path(db_path)
    if not p.exists() or not target_jid:
        return out
    try:
        uri = f"file:{p.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=5)
        rows = conn.execute(
            "SELECT value_json FROM plugin_state_entries "
            "WHERE plugin_id='whatsapp' AND namespace LIKE 'inbound.v1.pending.%'"
        ).fetchall()
        conn.close()
    except Exception:
        return out
    for (raw,) in rows:
        try:
            record = json.loads(raw)
        except Exception:
            continue
        if not isinstance(record, dict):
            continue
        payload = record.get("payload") if isinstance(record.get("payload"), dict) else record
        msg = payload.get("message") if isinstance(payload.get("message"), dict) else payload
        item = normalize_wa_message(msg, target_jid)
        if item:
            out.append(item)
    return out


def _text_from_content(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()[:MAX_TEXT]
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict):
                val = block.get("text") or block.get("content")
                if isinstance(val, str):
                    parts.append(val)
            elif isinstance(block, str):
                parts.append(block)
        return " ".join(p.strip() for p in parts if p.strip())[:MAX_TEXT]
    return ""


def extract_session_messages(openclaw_home: Path, target_jid: str) -> list[dict[str, Any]]:
    """Messages utilisateur du transcript de session du groupe (si présent)."""
    out: list[dict[str, Any]] = []
    if not target_jid:
        return out
    agents_dir = Path(openclaw_home) / "agents"
    if not agents_dir.is_dir():
        return out
    for sessions_json in agents_dir.glob("*/sessions/sessions.json"):
        data = _load_json(sessions_json, {})
        if not isinstance(data, dict):
            continue
        for key, entry in data.items():
            if not isinstance(entry, dict):
                continue
            if str(entry.get("groupId") or "") != target_jid and target_jid not in str(key):
                continue
            session_file = entry.get("sessionFile") or entry.get("session_file")
            path = Path(str(session_file)) if session_file else sessions_json.parent / f"{entry.get('sessionId', '')}.jsonl"
            if not path.exists():
                continue
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                msg = row.get("message") if isinstance(row, dict) else None
                if not isinstance(msg, dict) or msg.get("role") != "user":
                    continue
                text = _text_from_content(msg.get("content"))
                if not text:
                    continue
                ts = _parse_ts(row.get("timestamp"))
                mid = "tx-" + hashlib.sha1(f"{ts}\n{text}".encode("utf-8", errors="replace")).hexdigest()[:16]
                out.append({"id": mid, "ts": ts, "sender": "groupe", "chat": target_jid,
                            "text": text, "source": "transcript"})
    return out


def collect_messages(openclaw_home: Path | None = None,
                     state_db: Path | None = None,
                     target_jid: str | None = None) -> list[dict[str, Any]]:
    home = Path(openclaw_home or OPENCLAW_HOME)
    db = Path(state_db or (home / "plugin-state" / "state.sqlite"))
    target = target_jid or load_target().get("target", "")
    if not target:
        return []
    items = extract_pending_from_db(db, target) + extract_session_messages(home, target)
    unique: dict[str, dict[str, Any]] = {}
    for item in items:
        unique.setdefault(message_hash(item), item)
    return sorted(unique.values(), key=lambda m: str(m.get("ts", "")))


# ---------- signaux + persistance ----------

def classify_signal(text: str) -> str:
    """Classe un message en signal exploitable ('blocage','probleme','marche','action') ou ''."""
    for kind, pattern in SIGNAL_RULES:
        if pattern.search(text or ""):
            return kind
    return ""


def load_messages(path: Path | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        for line in Path(path or MESSAGES_FILE).read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    except Exception:
        pass
    return rows


def _recent_count(rows: list[dict[str, Any]], days: int = 7) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    n = 0
    for row in rows:
        try:
            ts = datetime.fromisoformat(str(row.get("ts", "")).replace("Z", "+00:00"))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            if ts >= cutoff:
                n += 1
        except ValueError:
            pass
    return n


def build_signals(rows: list[dict[str, Any]], today: str | None = None) -> dict[str, Any]:
    signals = []
    for row in rows:
        kind = classify_signal(str(row.get("text", "")))
        if kind:
            signals.append({"ts": row.get("ts", ""), "sender": row.get("sender", ""),
                            "kind": kind, "text": str(row.get("text", ""))[:300]})
    recent = _recent_count(rows, 7)
    return {
        "updated_at": today or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "total_messages": len(rows),
        "messages_7d": recent,
        "signals": signals[-50:],
        "last": signals[-1] if signals else None,
    }


def sync_messages(openclaw_home: Path | None = None, state_db: Path | None = None,
                  target_jid: str | None = None, messages_file: Path | None = None,
                  signals_file: Path | None = None, dry_run: bool = False,
                  today: str | None = None) -> dict[str, Any]:
    """Ingère les nouveaux messages du groupe + met à jour les signaux (idempotent)."""
    mpath = Path(messages_file or MESSAGES_FILE)
    spath = Path(signals_file or SIGNALS_FILE)
    existing = load_messages(mpath)
    seen = {message_hash(m) for m in existing}
    incoming = collect_messages(openclaw_home, state_db, target_jid)
    fresh = [m for m in incoming if message_hash(m) not in seen]
    merged = sorted(existing + fresh, key=lambda m: str(m.get("ts", "")))
    if not dry_run:
        try:
            mpath.parent.mkdir(parents=True, exist_ok=True)
            with mpath.open("a", encoding="utf-8") as fh:
                for item in fresh:
                    fh.write(json.dumps(item, ensure_ascii=False) + "\n")
        except Exception as exc:
            print(f"[group] ecriture messages impossible : {exc}", file=sys.stderr)
        try:
            spath.write_text(json.dumps(build_signals(merged, today), indent=2, ensure_ascii=False) + "\n",
                             encoding="utf-8")
        except Exception as exc:
            print(f"[group] ecriture signaux impossible : {exc}", file=sys.stderr)
    return {"new": len(fresh), "total": len(merged), "messages_7d": _recent_count(merged, 7),
            "signals": sum(1 for m in merged if classify_signal(str(m.get("text", ""))))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingestion messages groupe startup")
    parser.add_argument("--sync", action="store_true", help="ingère les nouveaux messages + signaux")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.sync:
        parser.print_help()
        return 0
    target = load_target()
    if not target:
        print("[group] group_kpi.local.json absent ou sans target — ingestion sautee")
        return 0
    res = sync_messages(target_jid=target["target"], dry_run=args.dry_run)
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(f"[group] +{res['new']} message(s) (total {res['total']}, 7j {res['messages_7d']}, "
              f"{res['signals']} signal(aux))" + (" [dry-run]" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
