#!/usr/bin/env python3
"""kuro_strategy.py — digest stratégique hebdo Kuro : faits frais, décisions humaines.

Fusionne en un rapport unique (10-20 lignes) :
  - Finance   : kuro_finance (burn, runway, MRR) — R111, local
  - Exécution : kuro_metrics (vélocité, lead time, CI)
  - OKR       : strategy.local.json (objectifs chiffrés vs réalité mesurée)
  - Pipeline  : pipeline.local.json (signaux clients, insights, leads)
  - CI        : ci-status.json (santé des repos)

Les "décisions à prendre" sont des règles déterministes (pas d'IA, pas de
spéculation) : chaque suggestion est déclenchée par un fait mesuré.

Données 100% locales (strategy.local.json / pipeline.local.json gitignorés).

Usage:
    python scripts/kuro_strategy.py [--json] [--discord] [--out chemin.md]
    python scripts/kuro_strategy.py --blockers
    python scripts/kuro_strategy.py --done S-001 --proof "preuve verifiable"
    python scripts/kuro_strategy.py --add-blocker Projet "Blocage" "Preuve attendue"
    python scripts/kuro_strategy.py --snapshot | --monthly
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT_DIR = Path(__file__).resolve().parent.parent
STRATEGY_FILE = ROOT_DIR / "strategy.local.json"
PIPELINE_FILE = ROOT_DIR / "pipeline.local.json"
CI_FILE = ROOT_DIR / "ci-status.json"
DOCS_DIR = ROOT_DIR.parent

# Un "signal client" = tout contact réel avec le monde, pas seulement une interview
# Credibility Acceleration : DM, réponse, feedback, usage propre, support. Même intention (R2),
# canal plus large — sinon la métrique reste à 0 et ne mesure plus rien.
SIGNAL_TYPES = {
    "interview", "signal", "feedback", "insight",
    "dm", "reply", "usage", "call", "email", "support",
}


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


# ---------- collecte ----------

def collect_finance() -> dict:
    try:
        import kuro_finance

        return kuro_finance.compute_from_default(keep_history=False)
    except Exception:
        return {}


def collect_metrics() -> dict:
    try:
        import kuro_metrics

        return kuro_metrics.build_payload()
    except Exception:
        return {}


def collect_ci() -> dict:
    try:
        data = json.loads(CI_FILE.read_text(encoding="utf-8"))
        repos = data.get("repos", []) or []
        total = sum(len(r.get("workflows", []) or []) for r in repos)
        fails = sum(
            1
            for r in repos
            for w in r.get("workflows", []) or []
            if w.get("conclusion") == "failure"
        )
        return {"overall": data.get("overall"), "total": total, "failures": fails}
    except Exception:
        return {}


def collect_pipeline() -> dict:
    data = _load(PIPELINE_FILE)
    entries = [e for e in data.get("entries", []) if isinstance(e, dict)]
    now = datetime.now()
    week_ago = now - timedelta(days=7)
    interviews_7d = 0
    signals_7d = 0
    for e in entries:
        try:
            fresh = datetime.fromisoformat(str(e.get("date", ""))) >= week_ago
        except ValueError:
            continue
        if not fresh:
            continue
        if e.get("type") == "interview":
            interviews_7d += 1
        if e.get("type") in SIGNAL_TYPES:
            signals_7d += 1
    last = max(entries, key=lambda e: str(e.get("date", ""))) if entries else None
    next_steps = [e for e in entries if e.get("next_step")][-3:]
    return {
        "total": len(entries),
        "interviews_7d": interviews_7d,
        "signals_7d": signals_7d,
        "last": last,
        "next_steps": next_steps,
    }


# ---------- résolution des métriques OKR ----------

def resolve_metric(key: str, obj: dict, finance: dict, metrics: dict, pipeline: dict) -> float | None:
    if key == "manual":
        try:
            return float(obj.get("current", 0))
        except (TypeError, ValueError):
            return 0.0
    if key == "finance.mrr":
        return float(finance.get("mrr_monthly") or 0)
    if key == "finance.runway":
        v = finance.get("runway_months")
        return None if v is None else float(v)
    if key in ("finance.treasury", "finance.cash"):
        # kuro_finance expose starting_cash ; build_payload l'alias en "cash".
        v = finance.get("cash", finance.get("starting_cash"))
        return None if v is None else float(v)
    if key == "metrics.velocity":
        return float((metrics.get("averages") or {}).get("velocity_per_week") or 0)
    if key == "metrics.lead_time":
        return (metrics.get("averages") or {}).get("lead_time_days")
    if key == "pipeline.interviews_7d":
        return float(pipeline.get("interviews_7d") or 0)
    if key == "pipeline.signals_7d":
        return float(pipeline.get("signals_7d", pipeline.get("interviews_7d")) or 0)
    return None


def okr_progress(objectives: list[dict], finance: dict, metrics: dict, pipeline: dict) -> list[dict]:
    out: list[dict] = []
    for obj in objectives:
        target = float(obj.get("target", 0) or 0)
        current = resolve_metric(str(obj.get("metric", "")), obj, finance, metrics, pipeline)
        pct = None
        if current is not None and target > 0:
            pct = round(min(100.0, current / target * 100.0))
        out.append(
            {
                "key": obj.get("key"),
                "label": obj.get("label"),
                "target": target,
                "current": current,
                "pct": pct,
                "hit": current is not None and current >= target,
            }
        )
    return out


# ---------- conformite des plans (R12/R13b : le plan d'abord, sinon aveugle) ----------

def plan_compliance(docs_dir: Path | None = None) -> dict[str, Any]:
    """Scanne les repos git : PLAN.md present ? sous-plan *_2ANS.md present ?

    Retourne {total, sans_plan: [...], actifs_sans_cap: [...]}.
    actifs_sans_cap = repos avec PLAN.md mais sans *_2ANS.md ET velocite > 0
    (on ne demande un cap 2 ans qu'a ce qui bouge vraiment).
    """
    root = docs_dir or DOCS_DIR
    sans_plan: list[str] = []
    avec_plan: list[str] = []
    sans_sousplan: list[str] = []
    try:
        children = sorted([c for c in root.iterdir() if c.is_dir()], key=lambda c: c.name.lower())
    except OSError:
        return {"total": 0, "sans_plan": [], "actifs_sans_cap": []}
    for child in children:
        if not (child / ".git").exists():
            continue
        if child.resolve() == ROOT_DIR.resolve():
            continue  # kuro-rules n'est pas un projet livrable
        has_plan = (child / "PLAN.md").exists() or (child / "docs" / "PLAN.md").exists()
        if not has_plan:
            sans_plan.append(child.name)
            continue
        avec_plan.append(child.name)
        has_cap = (len(list(child.glob("PLAN_*_2ANS.md")) + list((child / "docs").glob("PLAN_*_2ANS.md"))
                       if (child / "docs").exists() else list(child.glob("PLAN_*_2ANS.md"))) > 0)
        if not has_cap:
            sans_sousplan.append(child.name)
    # Activite reelle = velocite > 0. La date du dernier commit est polluee par
    # les syncs de masse (32 repos "recents" a exactement 52 jours) : inutilisable.
    vel: dict[str, float] = {}
    tracked: dict[str, bool] = {}
    if sans_plan or sans_sousplan:
        try:
            import kuro_metrics
            payload = kuro_metrics.build_payload()
            for p in payload.get("projects", []):
                name = str(p.get("name", "")).lower()
                vel[name] = float(p.get("velocity_per_week") or 0)
                tracked[name] = bool(p.get("tracked", True))
        except Exception:
            pass

    def _actif(name: str) -> bool:
        key = name.lower()
        return vel.get(key, 0) > 0 and tracked.get(key, True)

    sans_plan_actifs = sorted([n for n in sans_plan if _actif(n)], key=str.lower)
    actifs_sans_cap = sorted([n for n in sans_sousplan if _actif(n)], key=str.lower)
    return {"total": len(sans_plan) + len(avec_plan),
            "sans_plan": sorted(sans_plan, key=str.lower),
            "sans_plan_actifs": sans_plan_actifs,
            "dormants_sans_plan": len(sans_plan) - len(sans_plan_actifs),
            "actifs_sans_cap": actifs_sans_cap}


def campaign(metrics: dict, okrs: list[dict], pipeline: dict, plans: dict | None = None,
             blockers: dict | None = None) -> dict[str, str]:
    """Section Campagne (grande strategie) : guerre / bataille / arene + gate necessite.

    Deterministe : chaque ligne derive d'un fait mesure. La bataille qui ne
    prepare rien et dont la necessite n'est pas demontree ne part pas.
    Si un blocage stratégique est actif (blockers.local.json), il prime sur
    la vélocité : c'est lui la bataille courante, jusqu'à preuve de clôture.
    """
    plans = plans or {}
    # Guerre = l'OKR le plus en retard, sinon le premier non atteint.
    guerre = "aucun OKR defini — definir la guerre avant les batailles"
    worst = [o for o in okrs if not o.get("hit") and o.get("current") is not None]
    if worst:
        worst.sort(key=lambda o: (o.get("pct") if o.get("pct") is not None else 101))
        w = worst[0]
        guerre = f"{w['label']} ({w['current']}/{w['target']})"
    # Bataille = repo le plus rapide, avec gate de necessite.
    bataille = "aucune donnee de velocite"
    gate_n = "necessite non demontree — ne pas lancer"
    gate_c = "consequences : +maintenance, +surface CI, -focus ailleurs"
    projects = (metrics.get("projects") or []) if isinstance(metrics, dict) else []
    if projects:
        top = max(projects, key=lambda p: float(p.get("velocity_per_week") or 0))
        bataille = (f"{top.get('name')} ({top.get('velocity_per_week')} c/sem) "
                     f"prepare : livrer vert puis attaquer l'OKR « {guerre} »")
        if int(top.get("ci_failures") or 0) > 0:
            gate_n = f"necessaire : {top.get('ci_failures')} check(s) CI en echec — reparer d'abord"
        elif worst:
            gate_n = f"necessaire : OKR « {w['label']} » sous les 50% — la bataille sert la guerre"
        elif float((metrics.get("averages") or {}).get("velocity_per_week") or 0) < 1:
            gate_n = "necessaire : velocite moyenne < 1 c/sem — debloquer un front unique"
        gate_c = ("consequences : 2h bornees, 0 breaking change cross-repo (R105), "
                  "SESSION_SUMMARY prepend (R42) — sinon la bataille coute plus qu'elle ne rapporte")
    active = (blockers or {}).get("active") if isinstance(blockers, dict) else None
    if isinstance(active, dict) and active.get("blocker"):
        bataille = (f"[{active.get('id', '?')}] {active.get('project', '?')} — "
                    f"{active.get('blocker')} (J{active.get('age_days', 0)})")
        gate_n = f"necessaire : preuve attendue = {active.get('done_when') or 'a definir'}"
        gate_c = ("consequences : une seule tache active, le reste = parking ; "
                  "tache suivante promue apres preuve (kuro_strategy.py --done)")
    # Arene ignoree = ce que le code ne voit pas : signaux dehors ou pivots endormis.
    pivots = metrics.get("pivot_candidates") or [] if isinstance(metrics, dict) else []
    last_insight = (pipeline.get("last") or {}).get("insight") if isinstance(pipeline, dict) else None
    if last_insight:
        arene = f"insight pipeline : {last_insight}"
    elif pivots:
        arene = f"{len(pivots)} candidat(s) pivot endormis — 1 signal Radar a reconvertir avant d'ouvrir un front"
    else:
        arene = "aucun signal dehors — lancer 1 ecoute Radar (R69) avant d'ouvrir un front"
    sans_plan = plans.get("sans_plan_actifs", plans.get("sans_plan") or []) or []
    if sans_plan:
        arene += f" · {len(sans_plan)} repo(s) actif(s) sans PLAN.md : pas de bataille sans carte"
    return {"guerre": guerre, "bataille": bataille, "arene": arene,
            "gate_necessite": gate_n, "gate_consequences": gate_c}


# ---------- règles de décision (déterministes) ----------

def keyed_decisions(finance: dict, metrics: dict, ci: dict, okrs: list[dict], pipeline: dict,
                    plans: dict | None = None) -> list[tuple[str, str]]:
    """Mêmes règles que decisions(), avec une clé stable par règle (suivi NEW/OPEN/RESOLVED)."""
    out: list[tuple[str, str]] = []
    runway = finance.get("runway_months")
    if runway is not None and runway < 3:
        out.append((
            "runway",
            "Runway critique (< 3 mois) : priorité absolue revenus — parler à de vrais "
            "prospects (DM, réponses, feedback) avant toute nouvelle feature",
        ))
    signals_7d = pipeline.get("signals_7d", pipeline.get("interviews_7d", 0))
    if signals_7d == 0:
        out.append(("pipeline_empty",
                    "Pipeline vide cette semaine : aucun signal client (DM, réponse, feedback) — "
                    "1 contact réel minimum, même court (R2)"))
    for o in okrs:
        if o["current"] is not None and not o["hit"] and (o["pct"] or 0) < 50:
            out.append((f"okr:{o['key']}",
                        f"OKR '{o['label']}' sous 50% ({o['current']}/{o['target']}) : plan d'action cette semaine"))
    avg = (metrics.get("averages") or {}).get("velocity_per_week") or 0
    if avg < 1:
        out.append(("velocity", "Vélocité moyenne < 1 commit/semaine : choisir UN projet focus et livrer"))
    if ci and ci.get("failures"):
        out.append(("ci", f"CI : {ci['failures']} check(s) en échec — le guardian diagnostique, corrige la cause racine"))
    plans = plans or {}
    # On ne reclame un PLAN.md qu'aux repos qui bougent vraiment : exiger 41 plans
    # de repos dormants fabrique une dette qui ne se paie jamais (decision R12).
    if "sans_plan_actifs" in plans:
        sans_plan = plans.get("sans_plan_actifs") or []
        dormants = int(plans.get("dormants_sans_plan") or 0)
    else:
        sans_plan = plans.get("sans_plan") or []
        dormants = 0
    if sans_plan:
        top = ", ".join(sans_plan[:5]) + ("…" if len(sans_plan) > 5 else "")
        suffix = f" · {dormants} dormant(s) hors périmètre" if dormants else ""
        out.append(("plans", f"Plans : {len(sans_plan)} repo(s) actif(s) sans PLAN.md ({top}){suffix} — ecrire la carte avant le pick, sinon le worker tourne aveugle (R12)"))
    sans_cap = plans.get("actifs_sans_cap") or []
    if sans_cap:
        top = ", ".join(sans_cap[:5]) + ("…" if len(sans_cap) > 5 else "")
        out.append(("caps", f"Caps 2 ans : {len(sans_cap)} repos actifs sans sous-plan ({top}) — 1 sous-plan docs/PLAN_<X>_2ANS.md par front actif (R13b)"))
    return out


def decisions(finance: dict, metrics: dict, ci: dict, okrs: list[dict], pipeline: dict,
              plans: dict | None = None) -> list[str]:
    return [text for _, text in keyed_decisions(finance, metrics, ci, okrs, pipeline, plans)]


DECISIONS_FILE = ROOT_DIR / "strategy_decisions.local.json"  # local, gitigné (R111/R113)
RESOLVED_KEEP_DAYS = 30
RESOLVED_SHOW_DAYS = 7
HISTORY_FILE = ROOT_DIR / "strategy_history.local.json"  # local, gitigne (R113)
BLOCKERS_FILE = ROOT_DIR / "blockers.local.json"  # file de blocages stratégiques (1 par projet)
GROUP_MSG_FILE = ROOT_DIR / "group_messages.local.jsonl"  # messages startup ingérés (local)
GROUP_SIGNALS_FILE = ROOT_DIR / "group_signals.local.json"  # signaux extraits (local)
_env_hist = (os.environ.get("KURO_RULES_DIR") or "").strip()
if _env_hist:  # snapshot là où Xenon lit (sinon box « pas d historique »)
    HISTORY_FILE = Path(_env_hist).expanduser() / "strategy_history.local.json"
    BLOCKERS_FILE = Path(_env_hist).expanduser() / "blockers.local.json"
    GROUP_MSG_FILE = Path(_env_hist).expanduser() / "group_messages.local.jsonl"
    GROUP_SIGNALS_FILE = Path(_env_hist).expanduser() / "group_signals.local.json"
HISTORY_KEEP_DAYS = 400


# ---------- file des blocages stratégiques (1 par projet, séquentielle) ----------

def _today_iso() -> str:
    from datetime import date as _date
    return _date.today().isoformat()


def _empty_board() -> dict[str, Any]:
    return {"version": 1, "updated_at": "", "active_id": "", "tasks": [], "history": []}


def load_blockers(path: Path | None = None) -> dict[str, Any]:
    """Charge la file des blocages. Absente/illisible = file vide (jamais d'exception)."""
    try:
        data = json.loads(Path(path or BLOCKERS_FILE).read_text(encoding="utf-8"))
    except Exception:
        return _empty_board()
    if not isinstance(data, dict):
        return _empty_board()
    board = _empty_board()
    board.update(data)
    if not isinstance(board.get("tasks"), list):
        board["tasks"] = []
    if not isinstance(board.get("history"), list):
        board["history"] = []
    board["tasks"] = [t for t in board["tasks"] if isinstance(t, dict)]
    return board


def save_blockers(board: dict[str, Any], path: Path | None = None) -> None:
    target = Path(path or BLOCKERS_FILE)
    target.write_text(json.dumps(board, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def active_blocker(board: dict[str, Any]) -> dict[str, Any] | None:
    """La tâche active (une seule à la fois). Repli sur la première 'active'."""
    aid = str(board.get("active_id") or "")
    if aid:
        for task in board.get("tasks", []):
            if task.get("id") == aid and task.get("status") == "active":
                return task
    for task in board.get("tasks", []):
        if task.get("status") == "active":
            return task
    return None


def promote_next(board: dict[str, Any], today: str | None = None) -> dict[str, Any] | None:
    """Promeut la prochaine tâche 'pending' (ou 'carried', reportée) en 'active'."""
    today = today or _today_iso()
    cur = active_blocker(board)
    if cur:
        board["active_id"] = cur.get("id", "")
        return cur
    for task in board.get("tasks", []):
        if task.get("status") in ("pending", "carried"):
            task["status"] = "active"
            task["started_at"] = task.get("started_at") or today
            board["active_id"] = task.get("id", "")
            return task
    board["active_id"] = ""
    return None


def add_blocker(project: str, blocker: str, done_when: str,
                today: str | None = None, path: Path | None = None) -> dict[str, Any]:
    """Ajoute un blocage en fin de file (id S-NNN auto)."""
    today = today or _today_iso()
    board = load_blockers(path)
    tasks = board.setdefault("tasks", [])
    nums = [int(m.group(1)) for t in tasks
            if (m := re.match(r"^S-(\d+)$", str(t.get("id", ""))))]
    task = {
        "id": f"S-{(max(nums or [0]) + 1):03d}",
        "project": " ".join(str(project or "").split())[:80],
        "blocker": " ".join(str(blocker or "").split())[:300],
        "done_when": " ".join(str(done_when or "").split())[:300],
        "status": "pending", "created_at": today, "started_at": "", "done_at": "", "proof": "",
    }
    tasks.append(task)
    board["updated_at"] = today
    promote_next(board, today)
    save_blockers(board, path)
    return task


def complete_blocker(task_id: str, proof: str, today: str | None = None,
                     path: Path | None = None) -> dict[str, Any]:
    """Clôt la tâche active uniquement, avec preuve, puis promeut la suivante.

    Retourne {"ok": bool, "done": ..., "next": ..., "error": ...}.
    """
    today = today or _today_iso()
    task_id = str(task_id or "").strip()[:40]
    proof = " ".join(str(proof or "").split()).strip()[:500]
    if not task_id:
        return {"ok": False, "error": "task_id requis"}
    if len(proof) < 3:
        return {"ok": False, "error": "preuve requise (min 3 caracteres) — pas de cloture sans preuve"}
    board = load_blockers(path)
    cur = active_blocker(board)
    if not cur:
        return {"ok": False, "error": "aucune tache active"}
    if cur.get("id") != task_id:
        return {"ok": False,
                "error": f"seule la tache active peut etre cloturee (active={cur.get('id')})"}
    cur["status"] = "done"
    cur["done_at"] = today
    cur["proof"] = proof
    board.setdefault("history", []).append({
        k: cur.get(k, "") for k in
        ("id", "project", "blocker", "done_when", "started_at", "done_at", "proof")
    })
    board["updated_at"] = today
    nxt = promote_next(board, today)
    save_blockers(board, path)
    return {"ok": True, "done": dict(cur), "next": dict(nxt) if nxt else None, "board": board}


def blocker_summary(board: dict[str, Any] | None = None,
                    today: str | None = None) -> dict[str, Any]:
    """Vue digeste : tâche active, file pending, 1 blocage courant par projet."""
    today = today or _today_iso()
    board = board if board is not None else load_blockers()

    def age(task: dict[str, Any]) -> int:
        from datetime import date as _date
        try:
            start = str(task.get("started_at") or task.get("created_at") or today)[:10]
            return max(0, (_date.fromisoformat(today) - _date.fromisoformat(start)).days)
        except ValueError:
            return 0

    def row(task: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": task.get("id", ""), "project": task.get("project", ""),
            "blocker": task.get("blocker", ""), "done_when": task.get("done_when", ""),
            "status": task.get("status", ""), "age_days": age(task),
            "proof": task.get("proof", ""),
        }

    tasks = [t for t in board.get("tasks", []) if isinstance(t, dict)]
    cur = active_blocker(board)
    pending = [row(t) for t in tasks if t.get("status") in ("pending", "carried")]
    by_project: dict[str, dict[str, Any]] = {}
    for task in tasks:
        if task.get("status") not in ("active", "pending", "carried"):
            continue
        proj = str(task.get("project") or "?")
        if proj not in by_project:
            by_project[proj] = {
                "id": task.get("id", ""), "blocker": task.get("blocker", ""),
                "done_when": task.get("done_when", ""), "status": task.get("status", ""),
            }
    done_count = sum(1 for t in tasks if t.get("status") == "done")
    return {
        "active": row(cur) if cur else None,
        "queue": pending[:10], "queue_total": len(pending),
        "carried": [r for r in pending if r.get("status") == "carried"],
        "by_project": by_project, "done_count": done_count, "total": len(tasks),
    }


def collect_group(days: int = 7) -> dict[str, Any]:
    """Résumé des messages startup ingérés (kuro_group.py) pour le digest/KPI."""
    now = datetime.now().astimezone()
    cutoff = now - timedelta(days=days)
    total = 0
    recent = 0
    last: dict[str, Any] | None = None
    try:
        for line in GROUP_MSG_FILE.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except Exception:
                continue
            if not isinstance(msg, dict):
                continue
            total += 1
            last = msg
            try:
                ts = datetime.fromisoformat(str(msg.get("ts", "")).replace("Z", "+00:00"))
                if ts.tzinfo is None:
                    ts = ts.astimezone()
                if ts >= cutoff:
                    recent += 1
            except ValueError:
                pass
    except Exception:
        pass
    signals: list[dict[str, Any]] = []
    last_signal = None
    try:
        data = json.loads(GROUP_SIGNALS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            signals = [s for s in (data.get("signals") or []) if isinstance(s, dict)]
            last_signal = data.get("last") if isinstance(data.get("last"), dict) else None
    except Exception:
        pass
    if last_signal is None and signals:
        last_signal = signals[-1]
    if last_signal is None and last is not None:
        last_signal = {"text": str(last.get("text", ""))[:200], "sender": last.get("sender", "")}
    return {"messages_7d": recent, "total": total, "signals_total": len(signals),
            "last_signal": last_signal}


def _load_store() -> dict:
    try:
        store = json.loads(DECISIONS_FILE.read_text(encoding="utf-8"))
        return store if isinstance(store, dict) else {}
    except Exception:
        return {}


def _save_store(store: dict) -> None:
    try:
        DECISIONS_FILE.write_text(json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def _days_between(a: str, b: str) -> int:
    from datetime import date as _date
    try:
        return (_date.fromisoformat(a) - _date.fromisoformat(b)).days
    except ValueError:
        return 0


def _mark_opened(store: dict, keyed: list[tuple[str, str]], today: str) -> list[dict]:
    opened: list[dict] = []
    for key, text in keyed:
        prev = store.get(key, {})
        if prev.get("status") == "RESOLVED":
            prev = {}  # reouverte : repart en NEW
        first = prev.get("first_seen", today)
        store[key] = {"first_seen": first, "last_seen": today, "text": text,
                      "status": "OPEN", "resolved_at": None}
        opened.append({"key": key, "text": text,
                       "status": "NEW" if first == today else "OPEN",
                       "age_days": _days_between(today, first), "first_seen": first})
    return opened


def _mark_resolved(store: dict, current: set[str], today: str) -> list[dict]:
    resolved: list[dict] = []
    for key in list(store):
        entry = store[key]
        if key in current or not isinstance(entry, dict):
            continue
        if entry.get("status") != "RESOLVED":
            entry["status"] = "RESOLVED"
            entry["resolved_at"] = today
        gone = _days_between(today, entry.get("resolved_at") or today)
        if gone > RESOLVED_KEEP_DAYS:
            del store[key]
            continue
        if gone <= RESOLVED_SHOW_DAYS:
            resolved.append({"key": key, "text": entry.get("text", key), "status": "RESOLVED",
                             "age_days": _days_between(entry.get("resolved_at") or today,
                                                       entry.get("first_seen", today)),
                             "resolved_at": entry.get("resolved_at")})
    return resolved


def track_decisions(keyed: list[tuple[str, str]]) -> tuple[list[dict], list[dict]]:
    """Persiste l'état des décisions. Retourne (ouvertes, résolues_récentes).

    Statuts : NEW (first_seen == aujourd'hui), OPEN (toujours vraie, age en jours),
    RESOLVED (a disparu -> action appliquée ou condition retombée).
    """
    from datetime import date as _date
    today = _date.today().isoformat()
    store = _load_store()
    opened = _mark_opened(store, keyed, today)
    resolved = _mark_resolved(store, dict(keyed).keys(), today)
    _save_store(store)
    return opened, resolved


# ---------- historique mensuel (suivi d audit strategique) ----------

def _pick(mapping: Any, *keys: str) -> Any:
    """Première valeur non-None parmi `keys` (compat ascendante des payloads)."""
    if not isinstance(mapping, dict):
        return None
    for key in keys:
        if mapping.get(key) is not None:
            return mapping.get(key)
    return None


def snapshot_entry(payload: dict[str, Any], today: str) -> dict[str, Any]:
    """Un point d historique comparable (pur, testable)."""
    fin = payload.get("finance") or {}
    ex = payload.get("execution") or {}
    okrs = payload.get("okr") or []
    pipe = payload.get("pipeline") or []
    ci = (ex.get("ci") or {}) if isinstance(ex, dict) else {}
    pcts = [o.get("pct") for o in okrs
            if isinstance(o, dict) and o.get("pct") is not None]
    bl = payload.get("blockers") or {}
    active = bl.get("active") if isinstance(bl, dict) else None
    return {
        "date": today,
        "runway_months": fin.get("runway_months") if isinstance(fin, dict) else None,
        "burn": fin.get("burn_rate_monthly") if isinstance(fin, dict) else None,
        "mrr": fin.get("mrr_monthly") if isinstance(fin, dict) else None,
        "velocity": _pick(ex, "velocity", "velocity_per_week"),
        "lead_time": _pick(ex, "lead_time", "lead_time_days"),
        "ci_failures": ci.get("failures", 0),
        "okr_avg_pct": round(sum(pcts) / len(pcts), 1) if pcts else None,
        "okr_hit": sum(1 for o in okrs if isinstance(o, dict) and o.get("hit")),
        "okr_total": len(okrs),
        "interviews_7d": pipe.get("interviews_7d", 0) if isinstance(pipe, dict) else 0,
        "pipeline_total": pipe.get("total", 0) if isinstance(pipe, dict) else 0,
        "decisions_open": sorted({
            (d.get("key") or "") for d in (payload.get("decisions") or [])
            if isinstance(d, dict) and d.get("key")}),
        "blocker_active": (active or {}).get("id", "") if isinstance(active, dict) else "",
        "blocker_done": bl.get("done_count", 0) if isinstance(bl, dict) else 0,
    }


def load_history(path: Path | None = None) -> list[dict]:
    """Historique trie par date (entrees valides seulement)."""
    try:
        data = json.loads((path or HISTORY_FILE).read_text(encoding="utf-8"))
        rows = [r for r in (data if isinstance(data, list) else []) if isinstance(r, dict)]
        return sorted(rows, key=lambda r: str(r.get("date", "")))
    except Exception:
        return []


def append_snapshot(payload: dict[str, Any], today: str | None = None,
                    path: Path | None = None) -> dict[str, Any]:
    """Ajoute (ou remplace si meme jour) un snapshot + prune >400 j."""
    from datetime import date as _date
    today = today or _date.today().isoformat()
    target = path or HISTORY_FILE
    rows = [r for r in load_history(target) if str(r.get("date", "")) != today]
    entry = snapshot_entry(payload, today)
    rows.append(entry)
    try:
        cutoff = (_date.fromisoformat(today) - timedelta(days=HISTORY_KEEP_DAYS)).isoformat()
        rows = [r for r in rows if str(r.get("date", "")) >= cutoff]
    except ValueError:
        pass
    try:
        target.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        print(f"[ strategy ] snapshot non écrit ({target}) : {exc}", file=sys.stderr)
    return entry


def _confined_out(path: Path, default_name: str) -> Path:
    """Confine --out sous ROOT_DIR (S8707 : args CLI fournis par le cron/LLM)."""
    try:
        resolved = Path(path).expanduser().resolve()
        if resolved == ROOT_DIR.resolve() or ROOT_DIR.resolve() in resolved.parents:
            return resolved
    except Exception:
        pass
    return ROOT_DIR / default_name


def _delta(new: float | None, old: float | None) -> float | None:
    try:
        if new is None or old is None:
            return None
        return round(float(new) - float(old), 2)
    except (TypeError, ValueError):
        return None


def monthly_digest(history: list[dict] | None = None,
                   today: str | None = None) -> dict[str, Any]:
    """Mois courant vs mois precedent (derniers snapshots de chaque mois).

    Honnete quand l historique est jeune : il faut 2 mois distincts,
    sinon statut needs-history avec le compte de snapshots.
    """
    from datetime import date as _date
    today = today or _date.today().isoformat()
    rows = history if history is not None else load_history()
    by_month: dict[str, dict] = {}
    for r in rows:
        month = str(r.get("date", ""))[:7]
        if len(month) == 7:
            by_month[month] = r
    months = sorted(by_month)
    cur_month = today[:7]
    prev_months = [m for m in months if m < cur_month]
    if not prev_months or cur_month not in by_month:
        return {"status": "needs-history", "snapshots": len(rows),
                "months": months}
    old, new = by_month[prev_months[-1]], by_month[cur_month]
    old_okrs = {o for o in (old.get("decisions_open") or [])}
    new_okrs = {o for o in (new.get("decisions_open") or [])}
    return {
        "status": "ok",
        "from": prev_months[-1],
        "to": cur_month,
        "runway_delta": _delta(new.get("runway_months"), old.get("runway_months")),
        "runway_now": new.get("runway_months"),
        "velocity_delta": _delta(new.get("velocity"), old.get("velocity")),
        "velocity_now": new.get("velocity"),
        "okr_avg_delta": _delta(new.get("okr_avg_pct"), old.get("okr_avg_pct")),
        "okr_avg_now": new.get("okr_avg_pct"),
        "okr_hit_now": f"{new.get('okr_hit', 0)}/{new.get('okr_total', 0)}",
        "interviews_delta": _delta(new.get("interviews_7d"), old.get("interviews_7d")),
        "ci_failures_delta": _delta(new.get("ci_failures"), old.get("ci_failures")),
        "decisions_opened": sorted(new_okrs - old_okrs),
        "decisions_resolved": sorted(old_okrs - new_okrs),
        "decisions_open_now": len(new_okrs),
    }


def render_monthly(digest: dict[str, Any]) -> str:
    """Digest mensuel lisible (jamais d exception)."""
    try:
        if digest.get("status") != "ok":
            return (f"EVOLUTION MENSUELLE : historique insuffisant "
                    f"({digest.get('snapshots', 0)} snapshot(s), 2 mois requis) — "
                    f"lancer `python scripts/kuro_strategy.py --snapshot` regulierement.")
        def _fmt(value: float | None, suffix: str = "", inverse: bool = False) -> str:
            if value is None:
                return "?"
            arrow = ""
            if value > 0:
                arrow = " ▲" if not inverse else " ▼"
            elif value < 0:
                arrow = " ▼" if not inverse else " ▲"
            return f"{value:+}{suffix}{arrow}"
        lines = [f"EVOLUTION {digest['from']} -> {digest['to']} :",
                 f"  Runway : {digest.get('runway_now')} mois "
                 f"({_fmt(digest.get('runway_delta'), ' mois')})",
                 f"  Velocite : {digest.get('velocity_now')} c/sem "
                 f"({_fmt(digest.get('velocity_delta'), ' c/sem')})",
                 f"  OKR : {digest.get('okr_avg_now')}% moy. "
                 f"({_fmt(digest.get('okr_avg_delta'), ' pts')}), "
                 f"{digest.get('okr_hit_now')} atteints",
                 f"  Interviews : {_fmt(digest.get('interviews_delta'))} sur 7j glissants",
                 f"  CI : {_fmt(digest.get('ci_failures_delta'), ' echecs', inverse=True)}",
                 f"  Decisions ouvertes : {digest.get('decisions_open_now')} "
                 f"(+{len(digest.get('decisions_opened') or [])} "
                 f"/ -{len(digest.get('decisions_resolved') or [])})"]
        for key in digest.get("decisions_resolved") or []:
            lines.append(f"    ✓ resolue : {key}")
        for key in digest.get("decisions_opened") or []:
            lines.append(f"    → nouvelle : {key}")
        return "\n".join(lines)
    except Exception:
        return "EVOLUTION MENSUELLE : indisponible"


# ---------- rendu ----------

def build_payload(track: bool = True) -> dict[str, Any]:
    strategy = _load(STRATEGY_FILE)
    finance = collect_finance()
    metrics = collect_metrics()
    ci = collect_ci()
    pipeline = collect_pipeline()
    okrs = okr_progress(strategy.get("objectives", []) or [], finance, metrics, pipeline)
    plans = plan_compliance()
    keyed = keyed_decisions(finance, metrics, ci, okrs, pipeline, plans)
    opened, resolved = track_decisions(keyed) if track else ([{"key": k, "text": t, "status": "OPEN", "age_days": 0} for k, t in keyed], [])
    blockers = blocker_summary()
    camp = campaign(metrics, okrs, pipeline, plans, blockers)
    group = collect_group()
    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "finance": {
            "cash": finance.get("starting_cash"),
            "burn": finance.get("burn_rate_monthly"),
            "mrr": finance.get("mrr_monthly"),
            "runway_label": finance.get("runway_label"),
            "status": finance.get("status"),
            "runway_months": finance.get("runway_months"),
            "burn_rate_monthly": finance.get("burn_rate_monthly"),
            "mrr_monthly": finance.get("mrr_monthly"),
            "committed_monthly": finance.get("subscriptions_monthly"),
        },
        "execution": {
            "velocity": (metrics.get("averages") or {}).get("velocity_per_week"),
            "lead_time": (metrics.get("averages") or {}).get("lead_time_days"),
            "ci": ci,
        },
        "okr": okrs,
        "pipeline": {
            "total": pipeline.get("total", 0),
            "interviews_7d": pipeline.get("interviews_7d", 0),
            "signals_7d": pipeline.get("signals_7d", pipeline.get("interviews_7d", 0)),
            "last_insight": (pipeline.get("last") or {}).get("insight"),
            "next_steps": [e.get("next_step") for e in pipeline.get("next_steps", []) if e.get("next_step")],
        },
        "decisions": opened,
        "resolved": resolved,
        "plans": plans,
        "campaign": camp,
        "blockers": blockers,
        "group": group,
    }


def render(payload: dict[str, Any]) -> str:
    f, ex = payload["finance"], payload["execution"]
    cur = "USD"
    finance_line = f"  Finance  : caisse {f['cash']} {cur} · burn {f['burn']} · MRR {f['mrr']} · runway {f['runway_label']}"
    if f.get("committed_monthly") is not None:
        finance_line += f" · engagé {f['committed_monthly']} {cur}/mois"
    lines = [
        f"DIGEST STRATÉGIQUE — {payload['generated_at'][:10]}",
        finance_line,
        f"  Exécution: vélocité {ex['velocity']} c/sem · lead time {ex['lead_time']} j"
        f" · CI {ex['ci'].get('total', 0) - ex['ci'].get('failures', 0)}/{ex['ci'].get('total', 0)} vert",
        "  OKR:",
    ]
    for o in payload["okr"]:
        lines.append(_fmt_okr(o))
    p = payload["pipeline"]
    signals = p.get("signals_7d", p.get("interviews_7d", 0))
    lines.append(f"  Pipeline : {p['total']} entrée(s) · {signals} signal(aux) client 7j")
    if p["last_insight"]:
        lines.append(f"    Dernière insight : {p['last_insight']}")
    for ns in p["next_steps"]:
        lines.append(f"    Prochain pas : {ns}")
    camp = payload.get("campaign") or {}
    if camp:
        lines.append("  Campagne (grande strategie) :")
        lines.append(f"    Guerre   : {camp.get('guerre')}")
        lines.append(f"    Bataille : {camp.get('bataille')}")
        lines.append(f"    Arene ignoree : {camp.get('arene')}")
        lines.append(f"    Gate : {camp.get('gate_necessite')}")
        lines.append(f"           {camp.get('gate_consequences')}")
    bl = payload.get("blockers") or {}
    if isinstance(bl, dict) and (bl.get("active") or bl.get("total")):
        lines.append("  Tâche stratégique active :")
        active = bl.get("active")
        if isinstance(active, dict):
            lines.append(f"    → [{active.get('id')}] {active.get('project')} — "
                         f"{active.get('blocker')} (J{active.get('age_days', 0)})")
            lines.append(f"      Preuve attendue : {active.get('done_when') or 'a definir'}")
        else:
            lines.append("    → aucune tache active — definir le prochain blocage")
        queue = bl.get("queue") or []
        if queue:
            q = " | ".join(f"[{t.get('id')}]{' reporté' if t.get('status') == 'carried' else ''} "
                           f"{t.get('project')} — {t.get('blocker')}"
                           for t in queue[:5])
            more = f" (+{max(0, int(bl.get('queue_total', len(queue))) - 5)})" if bl.get("queue_total", len(queue)) > 5 else ""
            lines.append(f"    File ({bl.get('queue_total', len(queue))}) : {q}{more}")
        by_proj = bl.get("by_project") or {}
        if by_proj:
            lines.append(f"    Blocages par projet ({len(by_proj)}) : "
                         f"{bl.get('done_count', 0)}/{bl.get('total', 0)} termines")
    grp = payload.get("group") or {}
    if isinstance(grp, dict) and grp.get("total"):
        sig = grp.get("last_signal") or {}
        txt = f"  Groupe startup : {grp.get('messages_7d', 0)} message(s) 7j · {grp.get('signals_total', 0)} signal(aux)"
        if sig.get("text"):
            txt += f" · dernier : {str(sig.get('text'))[:120]}"
        lines.append(txt)
    pl = payload.get("plans") or {}
    actifs_sans_plan = pl.get("sans_plan_actifs", pl.get("sans_plan") or [])
    if pl and (actifs_sans_plan or pl.get("actifs_sans_cap")):
        dormant = int(pl.get("dormants_sans_plan") or 0)
        suffix = f" · {dormant} dormants hors périmètre" if dormant else ""
        lines.append(f"  Plans : {len(actifs_sans_plan)} actif(s) sans PLAN.md"
                     f" · {len(pl.get('actifs_sans_cap') or [])} actifs sans cap 2 ans{suffix}")
    lines.extend(_fmt_decisions(payload.get("decisions") or []))
    lines.extend(_fmt_resolved(payload.get("resolved") or []))
    return "\n".join(lines)


def _fmt_okr(o: dict) -> str:
    cur_s = "—" if o["current"] is None else o["current"]
    mark = "✓" if o["hit"] else "✗"
    pct_s = f" ({o['pct']}%)" if o["pct"] is not None else ""
    return f"    {mark} {o['label']}: {cur_s}/{o['target']}{pct_s}"


def _fmt_decisions(decisions: list) -> list[str]:
    if not decisions:
        return ["  Aucune décision urgente — tout est dans les clous."]
    lines = ["  Décisions à prendre :"]
    for d in decisions:
        if isinstance(d, dict):
            mark = "[NEW]" if d.get("status") == "NEW" else f"[J{d.get('age_days', 0)}]"
            lines.append(f"    → {mark} {d.get('text')}")
        else:
            lines.append(f"    → {d}")
    return lines


def _fmt_resolved(resolved: list) -> list[str]:
    lines = []
    for r in resolved:
        if isinstance(r, dict):
            when = f" (le {r.get('resolved_at')})" if r.get("resolved_at") else ""
            lines.append(f"    ✓ résolue{when} : {r.get('text')}")
        else:
            lines.append(f"    ✓ résolue : {r}")
    return lines


def post_discord(text: str) -> bool:
    url = os.environ.get("DISCORD_WEBHOOK_URL", "")
    if not url:
        return False
    try:
        import urllib.request

        data = json.dumps({"content": f"```\n{text}\n```"}).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=30)
        return True
    except Exception:
        return False


def render_blockers(summary: dict[str, Any]) -> str:
    """Rendu texte du tableau des blocages stratégiques (jamais d'exception)."""
    lines = ["BLOCAGES STRATÉGIQUES — 1 tâche active, 1 blocage par projet"]
    active = summary.get("active")
    if isinstance(active, dict):
        lines.append(f"  ACTIVE : [{active.get('id')}] {active.get('project')} — "
                     f"{active.get('blocker')} (J{active.get('age_days', 0)})")
        lines.append(f"    Preuve attendue : {active.get('done_when') or 'a definir'}")
    else:
        lines.append("  ACTIVE : aucune — ajouter un blocage (--add-blocker PROJET BLOCAGE PREUVE)")
    queue = summary.get("queue") or []
    lines.append(f"  FILE ({summary.get('queue_total', len(queue))} en attente) :")
    for task in queue:
        mark = " [reporté]" if task.get("status") == "carried" else ""
        lines.append(f"    - [{task.get('id')}]{mark} {task.get('project')} — {task.get('blocker')}")
    by_proj = summary.get("by_project") or {}
    if by_proj:
        lines.append(f"  PAR PROJET ({len(by_proj)}) :")
        marks = {"active": "ACTIVE", "carried": "reporté"}
        for proj, task in by_proj.items():
            mark = marks.get(str(task.get("status")), "en file")
            lines.append(f"    - {proj} [{task.get('id')}/{mark}] : {task.get('blocker')}")
    lines.append(f"  Terminés : {summary.get('done_count', 0)}/{summary.get('total', 0)}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Digest stratégique Kuro")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--discord", action="store_true", help="poster le digest sur Discord si webhook présent")
    parser.add_argument("--out", type=Path, help="écrire le digest dans un fichier")
    parser.add_argument("--snapshot", action="store_true",
                        help="enregistre un point d historique mensuel (idempotent par jour)")
    parser.add_argument("--monthly", action="store_true",
                        help="affiche l evolution mois courant vs precedent")
    parser.add_argument("--blockers", action="store_true",
                        help="affiche la file des blocages stratégiques (1 par projet)")
    parser.add_argument("--done", default="", metavar="ID",
                        help="clôt la tâche active ID (exige --proof) et promeut la suivante")
    parser.add_argument("--proof", default="", help="preuve de réussite pour --done")
    parser.add_argument("--add-blocker", nargs=3, metavar=("PROJET", "BLOCAGE", "PREUVE_ATTENDUE"),
                        help="ajoute un blocage en fin de file")
    args = parser.parse_args()

    if args.blockers:
        summary = blocker_summary()
        print(json.dumps(summary, indent=2, ensure_ascii=False) if args.json
              else render_blockers(summary))
        return 0
    if args.add_blocker:
        project, blocker, done_when = args.add_blocker
        task = add_blocker(project, blocker, done_when)
        print(json.dumps(task, indent=2, ensure_ascii=False) if args.json
              else f"[{task['id']}] ajouté : {task['project']} — {task['blocker']}")
        return 0
    if args.done:
        res = complete_blocker(args.done, args.proof)
        if not res.get("ok"):
            print(f"ERREUR : {res.get('error')}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps({"done": res["done"], "next": res["next"]},
                             indent=2, ensure_ascii=False))
        else:
            done = res["done"]
            print(f"Tâche {done.get('id')} terminée — preuve : {done.get('proof')}")
            nxt = res.get("next")
            if nxt:
                print(f"Tâche suivante : [{nxt.get('id')}] {nxt.get('project')} — "
                      f"{nxt.get('blocker')} (preuve attendue : {nxt.get('done_when')})")
            else:
                print("File vide — ajouter la prochaine tâche stratégique.")
        return 0

    if args.discord and not STRATEGY_FILE.exists() and not DECISIONS_FILE.exists():
        print("[strategy] donnees privees absentes (CI) — digest Discord saute")
        return 0

    if args.snapshot:
        payload = build_payload()
        entry = append_snapshot(payload)
        print(f"[+] snapshot {entry['date']} "
              f"(runway {entry.get('runway_months')}, "
              f"velocite {entry.get('velocity')}, "
              f"OKR {entry.get('okr_avg_pct')}%)")
        return 0
    if args.monthly:
        digest = monthly_digest()
        text = render_monthly(digest)
        if args.out:
            _confined_out(args.out, "strategy_monthly.md").write_text(text + "\n", encoding="utf-8")
        print(json.dumps(digest, indent=2, ensure_ascii=False) if args.json else text)
        return 0
    payload = build_payload()
    text = render(payload)
    if args.out:
        _confined_out(args.out, "strategy_digest.md").write_text(text + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False) if args.json else text)
    if args.discord:
        ok = post_discord(text)
        print(f"[{'+' if ok else '!'}] Discord: {'posté' if ok else 'webhook absent ou échec'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
