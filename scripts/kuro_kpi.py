#!/usr/bin/env python3
"""kuro_kpi.py — bulletin KPI périodique vers le groupe startup (WhatsApp/OpenClaw).

Lit la config locale group_kpi.local.json :
    {"enabled": true, "channel": "whatsapp",
     "target": "120363...@g.us", "label": "Groupe startup",
     "days": [1, 4], "min_hour": 8}

Envoi via le gateway OpenClaw (openclaw message send). Planification :
kuro_automate.py --daily appelle `--send` : le message part si on est un jour
configuré (défaut lundi + jeudi), après min_hour, et pas déjà envoyé le jour J.
Les erreurs sont enregistrées dans group_kpi_state.local.json et retentées au
prochain passage — jamais fatales. Aucun secret n'est journalisé.

Usage:
    python scripts/kuro_kpi.py                 # affiche le KPI (dry-run)
    python scripts/kuro_kpi.py --send          # envoie si dû aujourd'hui
    python scripts/kuro_kpi.py --send --force  # envoie maintenant
    python scripts/kuro_kpi.py --json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
CONFIG_FILE = ROOT / "group_kpi.local.json"
STATE_FILE = ROOT / "group_kpi_state.local.json"
DEFAULT_DAYS = (1, 4)  # lundi, jeudi (ISO weekday)
MAX_TEXT = 3500


def _load_json(path: Path, default: Any) -> Any:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, type(default)) else default
    except Exception:
        return default


def _fmt_num(value: Any) -> str:
    try:
        f = float(value)
        if f.is_integer():
            return str(int(f))
        return f"{f:g}"
    except (TypeError, ValueError):
        return "?"


def render_kpi(payload: dict[str, Any], now: datetime | None = None) -> str:
    """Rend le bulletin KPI (texte court, lisible WhatsApp, jamais d'exception)."""
    try:
        today = (now.date().isoformat() if now else
                 str(payload.get("generated_at") or "")[:10] or datetime.now().date().isoformat())
        fin = payload.get("finance") or {}
        ex = payload.get("execution") or {}
        ci = ex.get("ci") or {}
        pipe = payload.get("pipeline") or {}
        okrs = payload.get("okr") or []
        bl = payload.get("blockers") or {}
        grp = payload.get("group") or {}
        active = bl.get("active") if isinstance(bl, dict) else None
        lines = [f"KPI lambda-Section — {today}"]
        runway = fin.get("runway_months")
        runway_txt = "?" if runway is None else f"{_fmt_num(runway)} mois"
        lines.append(
            f"• Finance : caisse {_fmt_num(fin.get('cash'))}$ · MRR {_fmt_num(fin.get('mrr'))}$ · "
            f"burn {_fmt_num(fin.get('burn'))}$/mois · runway {runway_txt}"
        )
        total_ci = int(ci.get("total") or 0)
        fail_ci = int(ci.get("failures") or 0)
        lines.append(
            f"• Exécution : vélocité {_fmt_num((payload.get('execution') or {}).get('velocity'))} c/sem · "
            f"CI {max(0, total_ci - fail_ci)}/{total_ci} vert"
            + (f" · {fail_ci} échec(s)" if fail_ci else "")
        )
        if isinstance(active, dict) and active.get("blocker"):
            lines.append(
                f"• Tâche stratégique active : [{active.get('id')}] {active.get('project')} — "
                f"{active.get('blocker')} (J{active.get('age_days', 0)})"
            )
            if active.get("done_when"):
                lines.append(f"  Preuve attendue : {active.get('done_when')}")
        elif isinstance(bl, dict) and bl.get("total") is not None:
            lines.append("• Tâche stratégique active : aucune (définir le prochain blocage)")
        queue = bl.get("queue") or [] if isinstance(bl, dict) else []
        if queue:
            q = " | ".join(f"[{t.get('id')}] {t.get('project')} — {t.get('blocker')}" for t in queue[:3])
            more = f" (+{len(queue) - 3})" if len(queue) > 3 else ""
            lines.append(f"• File : {q}{more}")
        by_proj = bl.get("by_project") or {} if isinstance(bl, dict) else {}
        if isinstance(bl, dict) and bl.get("total"):
            lines.append(
                f"• Blocages par projet : {len(by_proj)} projet(s) · "
                f"{bl.get('done_count', 0)}/{bl.get('total', 0)} terminé(s)"
            )
            for proj, task in list(by_proj.items())[:20]:
                if not isinstance(task, dict):
                    continue
                mark = {"active": "ACTIF", "carried": "REPORTÉ"}.get(
                    str(task.get("status")), "file")
                blocker = str(task.get("blocker") or "").replace("\n", " ")[:90]
                lines.append(f"  - {proj} [{task.get('id')}/{mark}] : {blocker}")
        for okr in okrs[:5]:
            if not isinstance(okr, dict):
                continue
            cur = "—" if okr.get("current") is None else _fmt_num(okr.get("current"))
            mark = "OK" if okr.get("hit") else "en cours"
            lines.append(f"  - {okr.get('label')} : {cur}/{_fmt_num(okr.get('target'))} ({mark})")
        signals = pipe.get("signals_7d", pipe.get("interviews_7d", 0))
        lines.append(
            f"• Pipeline : {pipe.get('total', 0)} entrée(s) · {signals} signal(aux) client 7j"
        )
        if isinstance(grp, dict) and grp.get("total"):
            sig = grp.get("last_signal") or {}
            g = f"• Groupe startup : {grp.get('messages_7d', 0)} message(s) 7j · {grp.get('signals_total', 0)} signal(aux)"
            if sig.get("text"):
                g += f" · dernier : {str(sig.get('text'))[:140]}"
            lines.append(g)
        text = "\n".join(lines).strip()
        return text[:MAX_TEXT] + ("…" if len(text) > MAX_TEXT else "")
    except Exception:
        return "KPI lambda-Section — indisponible (erreur de rendu)"


def build_kpi_text(now: datetime | None = None) -> str:
    sys.path.insert(0, str(SCRIPTS))
    import kuro_strategy as ks
    payload = ks.build_payload()
    return render_kpi(payload, now=now)


def should_send(now: datetime, config: dict[str, Any], state: dict[str, Any]) -> bool:
    """Vrai si le KPI doit partir maintenant (jour autorisé, heure, pas déjà envoyé)."""
    if not config.get("enabled", True):
        return False
    if str(state.get("last_sent_date") or "") == now.date().isoformat():
        return False
    days = config.get("days", list(DEFAULT_DAYS))
    try:
        allowed = {int(d) for d in days}
    except (TypeError, ValueError):
        allowed = set(DEFAULT_DAYS)
    if allowed and now.isoweekday() not in allowed:
        return False
    try:
        min_hour = int(config.get("min_hour", 8))
    except (TypeError, ValueError):
        min_hour = 8
    return now.hour >= min_hour


def _find_openclaw_command() -> tuple[list[str] | None, str]:
    """Trouve [node, openclaw.mjs] (ou binaire openclaw) sans passer par un shell."""
    override = os.environ.get("OPENCLAW_MJS", "").strip()
    candidates = []
    if override:
        candidates.append(Path(override))
    node_cmd = shutil.which("node")
    openclaw_cmd = shutil.which("openclaw") or shutil.which("openclaw.cmd")
    if openclaw_cmd:
        base = Path(openclaw_cmd).resolve().parent
        candidates.extend([
            base / "node_modules" / "openclaw" / "openclaw.mjs",
            base.parent / "npm" / "node_modules" / "openclaw" / "openclaw.mjs",
        ])
    candidates.append(Path.home() / "AppData" / "Roaming" / "npm" / "node_modules" / "openclaw" / "openclaw.mjs")
    mjs = next((p for p in candidates if p.exists()), None)
    if node_cmd and mjs:
        return [node_cmd, str(mjs)], ""
    if openclaw_cmd:
        return [openclaw_cmd], ""
    return None, "openclaw/node introuvable"


def send_via_openclaw(text: str, target: str, channel: str = "whatsapp",
                      dry_run: bool = False,
                      runner: Callable[..., Any] | None = None) -> tuple[bool, str]:
    """Envoie via `openclaw message send`. Retourne (ok, detail) — jamais d'exception."""
    if dry_run:
        return True, "dry-run (aucun envoi)"
    cmd, err = _find_openclaw_command()
    if not cmd:
        return False, err
    args = [*cmd, "message", "send", "--channel", channel, "--target", target,
            "--message", text]
    run = runner or subprocess.run
    kwargs: dict[str, Any] = {"capture_output": True, "text": True, "timeout": 60,
                              "encoding": "utf-8", "errors": "replace"}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = run(args, **kwargs)
    except subprocess.TimeoutExpired:
        return False, "timeout openclaw (60s)"
    except Exception as exc:
        return False, f"lancement openclaw impossible : {type(exc).__name__}"
    out = ((getattr(proc, "stdout", "") or "") + " " + (getattr(proc, "stderr", "") or "")).strip()
    ok = int(getattr(proc, "returncode", 1)) == 0 and "error" not in out.lower()[:200]
    return ok, out[-300:]


def run_send(now: datetime | None = None, force: bool = False, dry_run: bool = False,
             config_path: Path | None = None, state_path: Path | None = None,
             runner: Callable[..., Any] | None = None,
             text_builder: Callable[[datetime | None], str] | None = None) -> dict[str, Any]:
    """Exécute la décision d'envoi + persiste l'état (retourne un résumé)."""
    now = now or datetime.now()
    cfg_path = Path(config_path or CONFIG_FILE)
    state_file = Path(state_path or STATE_FILE)
    config = _load_json(cfg_path, {})
    if not config:
        return {"sent": False, "reason": "config absente", "text": ""}
    if not config.get("enabled", True):
        return {"sent": False, "reason": "desactive dans config", "text": ""}
    target = str(config.get("target") or "").strip()
    if not target:
        return {"sent": False, "reason": "target absent", "text": ""}
    state = _load_json(state_file, {})
    if not force and not should_send(now, config, state):
        return {"sent": False, "reason": "pas du aujourd'hui", "text": ""}
    text = (text_builder or build_kpi_text)(now)
    channel = str(config.get("channel") or "whatsapp")
    ok, detail = send_via_openclaw(text, target, channel, dry_run=dry_run, runner=runner)
    state["last_attempt_at"] = now.isoformat(timespec="seconds")
    state["last_ok"] = ok
    state["last_detail"] = detail[:200]
    state["last_target"] = target
    if ok and not dry_run:
        state["last_sent_date"] = now.date().isoformat()
        state["last_sent_at"] = now.isoformat(timespec="seconds")
    try:
        if not dry_run:
            state_file.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n",
                                  encoding="utf-8")
    except Exception:
        pass
    return {"sent": bool(ok and not dry_run), "ok": ok, "detail": detail,
            "reason": "envoye" if ok else "echec", "text": text}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="KPI périodique groupe startup")
    parser.add_argument("--send", action="store_true", help="envoie si dû (ou avec --force)")
    parser.add_argument("--force", action="store_true", help="ignore le planning")
    parser.add_argument("--dry-run", action="store_true", help="n'envoie rien, affiche le texte")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if not args.send:
        text = build_kpi_text()
        if args.json:
            print(json.dumps({"text": text}, ensure_ascii=False, indent=2))
        else:
            print(text)
        return 0

    res = run_send(force=args.force, dry_run=args.dry_run)
    if args.json:
        print(json.dumps({k: v for k, v in res.items() if k != "text"}, ensure_ascii=False, indent=2))
    else:
        if args.dry_run:
            print(res.get("text") or "")
            print("[kpi] dry-run : aucun message envoye")
        elif res.get("sent"):
            print(f"[kpi] envoye : {res.get('detail', '')[:120]}")
        else:
            print(f"[kpi] non envoye ({res.get('reason')}) : {res.get('detail', '')[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
