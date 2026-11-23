#!/usr/bin/env python3
"""kuro_review.py — révision espacée (Ebbinghaus/Leitner) du portfolio.

Source de vérité des projets : Epingle_Projets.md.
État : ~/.kuro/review_state.json (surchargeable par --state-dir / KURO_STATE_DIR).
Cartes : ~/.kuro/review_cards/<slug>.md.

Commandes:
    sync   [--apply] [--no-git]     aligne l'état sur l'Épinglé (+ git)
    due    [--limit N | --all]      file de révision du jour
    grade  PROJET 0..3              enregistre un rappel et replanifie
    card   PROJET                   affiche (ou crée) la carte de rappel actif
    stats  [--window 30]            KPI : rétention, drift, couverture, backlog
    digest [--post]                 résumé Markdown (Discord optionnel)

R126 — une revue est du RAPPEL ACTIF : répondre de mémoire aux 4 questions
de la carte AVANT de vérifier (git log, SESSION_SUMMARY, tests). Le KPI
principal est le drift : ce que tu croyais vs ce qui est réellement.

Aucune dépendance externe. Écriture d'état atomique. Sortie UTF-8.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
EPINGLE = ROOT / "Epingle_Projets.md"

# Boîtes de Leitner ~ ×2,1 (adaptation d'Ebbinghaus au matériel signifiant).
BOX_DAYS = (1, 3, 7, 16, 35, 75, 160, 320)
MAX_BOX = {"active": 6, "paused": 6, "archive": 7}
PAUSED_CAP_DAYS = 180
ARCHIVE_DAYS = 320

# R90 — cadence contractuelle, prioritaire sur le SRS.
R90_PROJECTS = {
    "openquant",
    "devdemeterdao",
    "constant_yield",
    "xp_farming_system",
    "hermes",
    "sagittarius",
}
R90_PERIOD_DAYS = 30

STATUS_BUCKET = {
    "actif": "active",
    "active": "active",
    "archive": "archive",
    "archivé": "archive",
    "archived": "archive",
}


class ReviewError(RuntimeError):
    """Erreur utilisateur explicite (pas de traceback)."""


# --------------------------------------------------------------------------
# Parsing de l'Épinglé
# --------------------------------------------------------------------------

_SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")
_PCT_RE = re.compile(r"^\s*(\d{1,3})\s*%?\s*$")
_DASH_PCT_RE = re.compile(r"^\s*[—-]\s*$")
_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")

_PROJECT_STATUSES = {
    "actif",
    "active",
    "en pause",
    "pause",
    "prototypage",
    "nouveau",
    "validation",
    "recherche",
    "pivot",
    "outil",
    "externe",
    "archive",
    "archivé",
    "archived",
}


def _clean_cell(value: str) -> str:
    value = _LINK_RE.sub(r"\1", value)
    return value.replace("**", "").replace("`", "").strip()


def bucket_for(status: str) -> str:
    """Actif -> active ; Archive -> archive ; tout le reste -> paused."""
    return STATUS_BUCKET.get(_clean_cell(status).lower(), "paused")


def parse_epingle(path: Path) -> list[dict[str, Any]]:
    """Retourne les projets (nom, section, progression, statut) de l'Épinglé.

    Les lignes sans pourcentage exploitable (table R90, en-têtes, séparateurs)
    sont ignorées : c'est ce qui distingue un projet d'un livrable.
    """
    if not path.exists():
        raise ReviewError(f"Épinglé introuvable : {path}")
    projects: list[dict[str, Any]] = []
    seen: set[str] = set()
    section = "—"
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.rstrip()
        m = _SECTION_RE.match(line)
        if m:
            section = m.group(1).strip()
            continue
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        name = _clean_cell(cells[0])
        if not name or name.lower() in ("projet", "project", "section"):
            continue
        if not re.search(r"\w", name):
            continue
        status = _clean_cell(cells[2]) or "N/A"
        pct = _PCT_RE.match(cells[1])
        if pct:
            progress = int(pct.group(1))
        elif _DASH_PCT_RE.match(cells[1]) and status.lower() in _PROJECT_STATUSES:
            progress = 0
        else:
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        projects.append(
            {
                "name": name,
                "section": section,
                "progress": f"{progress}%",
                "status": status,
            }
        )
    return projects


# --------------------------------------------------------------------------
# État
# --------------------------------------------------------------------------


def resolve_state_dir(value: str | None) -> Path:
    raw = value or os.environ.get("KURO_STATE_DIR") or (Path.home() / ".kuro")
    path = Path(raw).expanduser().resolve()
    allowed = [Path.home().resolve(), Path(tempfile.gettempdir()).resolve()]
    if not any(path == base or base in path.parents for base in allowed):
        raise ReviewError(f"state dir hors du home/temp refusé : {path}")
    return path


def _empty_state(today: date) -> dict[str, Any]:
    return {
        "version": 1,
        "created": today.isoformat(),
        "updated": today.isoformat(),
        "projects": {},
        "events": [],
    }


def load_state(path: Path, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    if not path.exists():
        return _empty_state(today)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReviewError(f"état illisible ({path}) : {exc}") from exc
    if not isinstance(data, dict):
        raise ReviewError(f"état invalide ({path}) : objet JSON attendu")
    try:
        version = int(data.get("version", 1))
    except (TypeError, ValueError) as exc:
        raise ReviewError(f"état invalide ({path}) : version illisible") from exc
    if version > 1:
        raise ReviewError(f"état version {version} non supportée (script v1)")
    data["version"] = 1
    data.setdefault("created", today.isoformat())
    data.setdefault("updated", today.isoformat())
    data.setdefault("projects", {})
    data.setdefault("events", [])
    if not isinstance(data["projects"], dict) or not isinstance(data["events"], list):
        raise ReviewError(f"état invalide ({path}) : projects/events mal typés")
    return data


def save_state(path: Path, state: dict[str, Any], today: date | None = None) -> None:
    """Écriture atomique : jamais de JSON tronqué si le process meurt."""
    today = today or date.today()
    state["updated"] = today.isoformat()
    state["events"] = state.get("events", [])[-5000:]
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".review-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(payload)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


# --------------------------------------------------------------------------
# Planification (Leitner)
# --------------------------------------------------------------------------


def interval_for(bucket: str, box: int) -> int:
    box = max(0, min(int(box), len(BOX_DAYS) - 1))
    base = BOX_DAYS[box]
    if bucket == "archive":
        return ARCHIVE_DAYS
    if bucket == "paused":
        return min(base * 2, PAUSED_CAP_DAYS)
    return base


def next_box(bucket: str, box: int, score: int) -> int:
    """0 -> boîte 0 (lapse), 1 -> sur place, 2 -> +1, 3 -> +2."""
    if score == 0:
        return 0
    if score == 1:
        return max(0, min(int(box), MAX_BOX[bucket]))
    step = 2 if score >= 3 else 1
    return max(0, min(int(box) + step, MAX_BOX[bucket]))


def _init_schedule(project: dict[str, Any], today: date) -> None:
    bucket = project["bucket"]
    project["box"] = {"active": 0, "paused": 2, "archive": 7}[bucket]
    project["reviews"] = 0
    project["lapses"] = 0
    project["streak"] = 0
    project["drift_count"] = 0
    project["last_review"] = None
    project["last_grade"] = None
    project["last_commit"] = None
    project["changed_since_review"] = False
    project["orphan"] = False
    if bucket == "active":
        project["next_due"] = today.isoformat()  # bootstrap : dû tout de suite
    else:
        project["next_due"] = (
            today + timedelta(days=interval_for(bucket, project["box"]))
        ).isoformat()


def _set_bucket(project: dict[str, Any], bucket: str, today: date) -> None:
    project["bucket"] = bucket
    if bucket == "active":
        project["box"] = min(int(project.get("box", 0)), 1)
        project["next_due"] = today.isoformat()  # réactivation = revue immédiate
    elif bucket == "paused":
        project["box"] = max(int(project.get("box", 0)), 2)
        project["next_due"] = (
            today + timedelta(days=interval_for("paused", project["box"]))
        ).isoformat()
    else:
        project["box"] = 7
        project["next_due"] = (today + timedelta(days=ARCHIVE_DAYS)).isoformat()


def _apply_fixed(project: dict[str, Any], today: date) -> None:
    if project["bucket"] == "archive":
        project["fixed"] = None
        return
    if project["name"].lower() in R90_PROJECTS:
        project["fixed"] = "monthly"
        if project.get("last_review"):
            cap = date.fromisoformat(project["last_review"]) + timedelta(
                days=R90_PERIOD_DAYS
            )
            if date.fromisoformat(project["next_due"]) > cap:
                project["next_due"] = cap.isoformat()
        else:
            project["next_due"] = min(
                project["next_due"], today.isoformat()
            )
    else:
        project["fixed"] = None


def _last_commit(repo: Path) -> str | None:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), "log", "-1", "--format=%cs"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        value = (res.stdout or "").strip()
        return value if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else None
    except Exception:
        return None


def _repo_index(docs_dir: Path | None = None) -> dict[str, Path]:
    docs = docs_dir or Path(
        os.environ.get("DOCS_DIR", str(Path.home() / "Documents"))
    )
    index: dict[str, Path] = {}
    if not docs.exists():
        return index
    try:
        for candidate in docs.iterdir():
            if candidate.is_dir() and (candidate / ".git").exists():
                index[candidate.name.lower()] = candidate
    except OSError:
        return index
    return index


def sync_state(
    state: dict[str, Any],
    projects: list[dict[str, Any]],
    today: date,
    git: bool = False,
    docs_dir: Path | None = None,
) -> dict[str, Any]:
    """Aligne l'état sur l'Épinglé. Idempotent. Retourne un résumé des changements."""
    repo_index = _repo_index(docs_dir) if git else {}
    by_key = {p["name"].lower(): p for p in projects}
    added: list[str] = []
    updated: list[str] = []
    orphans: list[str] = []
    active_added = 0

    for key, src in by_key.items():
        project = state["projects"].get(key)
        if project is None:
            project = {
                "name": src["name"],
                "section": src["section"],
                "status": src["status"],
                "progress": src["progress"],
                "bucket": bucket_for(src["status"]),
            }
            _init_schedule(project, today)
            # Bootstrap : étale les nouveaux actifs sur 5 jours (pas 15 dus le jour 1).
            if project["bucket"] == "active":
                project["next_due"] = (
                    today + timedelta(days=active_added % 5)
                ).isoformat()
                active_added += 1
            state["projects"][key] = project
            added.append(src["name"])
        else:
            changed = False
            for field in ("name", "section", "status", "progress"):
                if project.get(field) != src[field]:
                    project[field] = src[field]
                    changed = True
            new_bucket = bucket_for(src["status"])
            if project.get("bucket") != new_bucket:
                _set_bucket(project, new_bucket, today)
                changed = True
            if project.get("orphan"):
                project["orphan"] = False
                changed = True
            if changed:
                updated.append(src["name"])

        _apply_fixed(project, today)

        if git and project["bucket"] != "archive":
            repo = repo_index.get(key)
            commit = _last_commit(repo) if repo else None
            if commit:
                project["last_commit"] = commit
                last_review = project.get("last_review")
                if not last_review or commit > last_review:
                    project["changed_since_review"] = True
                    if project["bucket"] == "active" and project["box"] > 2:
                        project["box"] = 2
                    horizon = (today + timedelta(days=3)).isoformat()
                    if project["next_due"] > horizon:
                        project["next_due"] = horizon
                else:
                    project["changed_since_review"] = False

    for key, project in state["projects"].items():
        if key not in by_key and not project.get("orphan"):
            project["orphan"] = True
            orphans.append(project["name"])

    return {
        "added": added,
        "updated": updated,
        "orphans": orphans,
        "total": len(state["projects"]),
        "eligible": sum(
            1
            for p in state["projects"].values()
            if not p.get("orphan") and p["bucket"] in ("active", "paused")
        ),
    }


def due_projects(
    state: dict[str, Any],
    today: date,
    include_archives: bool = False,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    due: list[dict[str, Any]] = []
    for project in state["projects"].values():
        if project.get("orphan"):
            continue
        if project["bucket"] == "archive" and not include_archives:
            continue
        next_due = date.fromisoformat(project["next_due"])
        effective = next_due
        reason = "SRS"
        if project.get("fixed") == "monthly":
            last = (
                date.fromisoformat(project["last_review"])
                if project.get("last_review")
                else next_due
            )
            fixed_due = last + timedelta(days=R90_PERIOD_DAYS)
            if fixed_due < effective:
                effective = fixed_due
            reason = "livrable mensuel"
        if effective <= today:
            row = dict(project)
            row["_effective_due"] = effective.isoformat()
            row["_overdue"] = (today - effective).days
            row["_reason"] = reason
            due.append(row)

    due.sort(
        key=lambda p: (
            0 if p.get("fixed") else 1,
            0 if p["bucket"] == "active" else 1,
            -p["_overdue"],
            p["box"],
            p["name"].lower(),
        )
    )
    return due[:limit] if limit else due


def grade_project(
    state: dict[str, Any],
    name: str,
    score: int,
    today: date,
    drift_note: str = "",
    note: str = "",
) -> dict[str, Any]:
    key = name.strip().lower()
    project = state["projects"].get(key)
    if project is None:
        raise ReviewError(
            f"projet inconnu : {name!r} — lance d'abord "
            "`python scripts/kuro_review.py sync --apply`"
        )
    if score not in (0, 1, 2, 3):
        raise ReviewError("score attendu : 0 (blanc), 1 (vague), 2 (correct), 3 (instantané)")

    bucket = project["bucket"]
    if bucket == "archive":
        raise ReviewError(f"{project['name']} est archivé — hors cycle de révision")
    box_before = int(project.get("box", 0))
    box_after = next_box(bucket, box_before, score)
    due_before = project["next_due"]

    project["box"] = box_after
    project["last_review"] = today.isoformat()
    project["last_grade"] = score
    project["reviews"] = int(project.get("reviews", 0)) + 1
    project["streak"] = int(project.get("streak", 0)) + 1 if score >= 2 else 0
    if score == 0:
        project["lapses"] = int(project.get("lapses", 0)) + 1
    project["changed_since_review"] = False

    interval = interval_for(bucket, box_after)
    next_due = today + timedelta(days=interval)
    if project.get("fixed") == "monthly":
        next_due = min(next_due, today + timedelta(days=R90_PERIOD_DAYS))
    project["next_due"] = next_due.isoformat()
    project["interval_days"] = interval

    drift = bool(drift_note.strip())
    if drift:
        project["drift_count"] = int(project.get("drift_count", 0)) + 1

    event = {
        "date": today.isoformat(),
        "project": project["name"],
        "grade": score,
        "box_before": box_before,
        "box_after": box_after,
        "due_date": due_before,
        "drift": drift,
        "note": (drift_note or note).strip(),
    }
    state.setdefault("events", []).append(event)
    return event


# --------------------------------------------------------------------------
# KPI
# --------------------------------------------------------------------------


def _median(values: list[int]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    n = len(ordered)
    if n % 2:
        return float(ordered[n // 2])
    return (ordered[n // 2 - 1] + ordered[n // 2]) / 2.0


def _ratio(num: int, den: int) -> float:
    return round(num / den, 3) if den else 0.0


def compute_stats(
    state: dict[str, Any], today: date, window: int = 30
) -> dict[str, Any]:
    projects = [p for p in state["projects"].values() if not p.get("orphan")]
    eligible = [p for p in projects if p["bucket"] in ("active", "paused")]
    due = due_projects(state, today)
    events = state.get("events", [])
    cutoff = today - timedelta(days=window)
    window_events = [e for e in events if date.fromisoformat(e["date"]) >= cutoff]
    week_cutoff = today - timedelta(days=7)

    graded = len(window_events)
    retention = _ratio(
        sum(1 for e in window_events if int(e["grade"]) >= 2), graded
    )
    lapse_rate = _ratio(
        sum(1 for e in window_events if int(e["grade"]) == 0), graded
    )
    drift_rate = _ratio(sum(1 for e in window_events if e.get("drift")), graded)
    punctual = 0
    for event in window_events:
        due_day = date.fromisoformat(event.get("due_date") or event["date"])
        if date.fromisoformat(event["date"]) <= due_day + timedelta(days=2):
            punctual += 1
    names = {p["name"].lower() for p in eligible}
    active_names = {p["name"].lower() for p in projects if p["bucket"] == "active"}
    covered = {e["project"].lower() for e in window_events} & names
    covered_active = covered & active_names
    overdue = [p for p in due if p["_overdue"] > 0]
    active_intervals = [
        int(p.get("interval_days") or interval_for("active", p.get("box", 0)))
        for p in projects
        if p["bucket"] == "active"
    ]
    paused_intervals = [
        int(p.get("interval_days") or interval_for("paused", p.get("box", 0)))
        for p in projects
        if p["bucket"] == "paused"
    ]
    top_lapses = sorted(
        (p for p in projects if int(p.get("lapses", 0)) > 0),
        key=lambda p: (-int(p.get("lapses", 0)), p["name"].lower()),
    )[:5]
    recent_drift = [e for e in reversed(events) if e.get("drift")][:5]

    return {
        "date": today.isoformat(),
        "window_days": window,
        "projects_total": len(projects),
        "eligible": len(eligible),
        "active": sum(1 for p in projects if p["bucket"] == "active"),
        "paused": sum(1 for p in projects if p["bucket"] == "paused"),
        "archive": sum(1 for p in projects if p["bucket"] == "archive"),
        "orphan": sum(1 for p in state["projects"].values() if p.get("orphan")),
        "due": len(due),
        "overdue": len(overdue),
        "overdue_max_days": max((p["_overdue"] for p in overdue), default=0),
        "never_reviewed": sum(1 for p in eligible if not p.get("last_review")),
        "changed_pending": sum(
            1 for p in eligible if p.get("changed_since_review")
        ),
        "reviews_window": graded,
        "reviews_7d": sum(
            1 for e in events if date.fromisoformat(e["date"]) >= week_cutoff
        ),
        "reviews_total": len(events),
        "retention": retention,
        "lapse_rate": lapse_rate,
        "drift_rate": drift_rate,
        "punctuality": _ratio(punctual, graded),
        "coverage": _ratio(len(covered), len(eligible)),
        "coverage_active": _ratio(len(covered_active), len(active_names)),
        "backlog_ratio": _ratio(len(due), len(eligible)),
        "median_interval_active": _median(active_intervals),
        "median_interval_paused": _median(paused_intervals),
        "top_lapses": [
            {"name": p["name"], "lapses": int(p.get("lapses", 0))} for p in top_lapses
        ],
        "recent_drift": [
            {
                "date": e["date"],
                "project": e["project"],
                "note": e.get("note", ""),
            }
            for e in recent_drift
        ],
    }


# --------------------------------------------------------------------------
# Rendu
# --------------------------------------------------------------------------


def _pct(value: float) -> str:
    return f"{round(value * 100)}%"


def render_due(due: list[dict[str, Any]], today: date) -> str:
    if not due:
        return f"Aucune revue due ({today.isoformat()}). Rien à faire."
    lines = [f"{len(due)} revue(s) due(s) — {today.isoformat()}", ""]
    for i, p in enumerate(due, 1):
        flags = []
        if p.get("fixed"):
            flags.append("livrable mensuel")
        if p["_overdue"] > 0:
            flags.append(f"retard {p['_overdue']} j")
        if p.get("changed_since_review"):
            flags.append("commit depuis la dernière revue")
        suffix = f" · {' · '.join(flags)}" if flags else ""
        last = p.get("last_review") or "jamais"
        lines.append(
            f"{i}. {p['name']} — boîte {p['box']} · dernier rappel {last}{suffix}"
        )
    lines += [
        "",
        "Réponds aux 4 questions de la carte de mémoire, PUIS vérifie :",
        '  python scripts/kuro_review.py card "<projet>"',
        '  python scripts/kuro_review.py grade "<projet>" <0-3> [--drift "fait observé"]',
    ]
    return "\n".join(lines)


def render_stats(stats: dict[str, Any]) -> str:
    w = stats["window_days"]
    lines = [
        f"KPI revue espacée — {stats['date']} (fenêtre {w} j)",
        "",
        f"Couverture      {_pct(stats['coverage'])} globale · "
        f"{_pct(stats['coverage_active'])} actifs "
        f"({stats['eligible']} éligibles, {stats['never_reviewed']} jamais revus)",
        f"Rétention       {_pct(stats['retention'])}   (rappels >= 2 / {stats['reviews_window']} revues)",
        f"Lapses          {_pct(stats['lapse_rate'])}   (rappels = 0)",
        f"Drift           {_pct(stats['drift_rate'])}   (faits périmés détectés)",
        f"Ponctualité     {_pct(stats['punctuality'])}   (revue à J+2 max)",
        f"Backlog         {stats['due']} dus / {stats['eligible']} éligibles "
        f"({_pct(stats['backlog_ratio'])})",
        f"Retard max      {stats['overdue_max_days']} j",
        f"Revues          {stats['reviews_7d']} (7 j) · {stats['reviews_window']} ({w} j) · "
        f"{stats['reviews_total']} (total)",
        f"Intervalle méd. {stats['median_interval_active']:.0f} j actifs · "
        f"{stats['median_interval_paused']:.0f} j en pause",
        f"À vérifier      {stats['changed_pending']} projets avec commit depuis la revue",
    ]
    if stats["top_lapses"]:
        lines += ["", "Lapses récurrents :"]
        lines += [f"  - {p['name']} : {p['lapses']}" for p in stats["top_lapses"]]
    if stats["recent_drift"]:
        lines += ["", "Derniers drifts :"]
        for item in stats["recent_drift"]:
            lines.append(f"  - {item['date']} {item['project']} : {item['note']}")
    return "\n".join(lines)


def digest_markdown(
    state: dict[str, Any], today: date, window: int = 30
) -> str:
    due = due_projects(state, today)
    stats = compute_stats(state, today, window)
    lines = [
        f"## Revue espacée — {today.isoformat()}",
        f"**{stats['due']} dus / {stats['eligible']} éligibles** · "
        f"rétention {_pct(stats['retention'])} · drift {_pct(stats['drift_rate'])} · "
        f"couverture actifs {_pct(stats['coverage_active'])}",
    ]
    if due:
        lines += ["", "### File du jour"]
        for i, p in enumerate(due, 1):
            flags = []
            if p.get("fixed"):
                flags.append("mensuel")
            if p["_overdue"] > 0:
                flags.append(f"+{p['_overdue']} j")
            suffix = f" ({', '.join(flags)})" if flags else ""
            lines.append(f"{i}. **{p['name']}** — boîte {p['box']}{suffix}")
    else:
        lines += ["", "Aucune revue due. Le système est à jour."]
    lines += [
        "",
        "### KPI",
        f"- Couverture : {_pct(stats['coverage'])} globale · "
        f"{_pct(stats['coverage_active'])} actifs",
        f"- Rétention : {_pct(stats['retention'])}",
        f"- Drift : {_pct(stats['drift_rate'])}",
        f"- Ponctualité : {_pct(stats['punctuality'])}",
        f"- Backlog : {stats['due']}/{stats['eligible']}",
        f"- Jamais revus : {stats['never_reviewed']}",
        f"- Commits non revus : {stats['changed_pending']}",
    ]
    if stats["recent_drift"]:
        lines += ["", "### Drifts récents"]
        for item in stats["recent_drift"]:
            lines.append(f"- {item['date']} **{item['project']}** : {item['note']}")
    lines += ["", "`python scripts/kuro_review.py due` puis `grade`."]
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Cartes de rappel actif
# --------------------------------------------------------------------------


def _slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "projet"


def card_path(state_dir: Path, name: str) -> Path:
    return state_dir / "review_cards" / f"{_slug(name)}.md"


def ensure_card(state_dir: Path, project: dict[str, Any]) -> tuple[Path, bool]:
    """Crée la carte si absente. Ne l'écrase JAMAIS (mémoire humaine)."""
    path = card_path(state_dir, project["name"])
    if path.exists():
        return path, False
    path.parent.mkdir(parents=True, exist_ok=True)
    last = project.get("last_review") or "jamais"
    commit = project.get("last_commit") or "inconnu"
    body = f"""# Revue — {project['name']}

- Section : {project.get('section', '—')}
- Statut : {project.get('status', '—')}
- Progression : {project.get('progress', '—')}
- Dernier rappel : {last} (boîte {project.get('box', 0)})
- Échéance : {project.get('next_due', '—')}
- Dernier commit : {commit}

Réponds **de mémoire**, sans ouvrir le repo. Puis vérifie et note.

## 1. Où en est le projet, factuellement ?
<!-- réponse -->

## 2. Quelle est la prochaine action concrète ?
<!-- réponse -->

## 3. Quelle décision ou zone de l'architecture est fragile ?
<!-- réponse -->

## 4. Qu'est-ce qui a changé depuis la dernière revue ?
<!-- réponse -->

## Vérification (après le rappel)
- [ ] `git log -1`
- [ ] dernier `SESSION_SUMMARY`
- [ ] tests / CI

## Verdict
- Rappel : 0 (blanc) / 1 (vague) / 2 (correct) / 3 (instantané)
- Drift : oui / non — fait observé :
"""
    try:
        with path.open("x", encoding="utf-8", newline="\n") as fh:
            fh.write(body)
        created = True
    except FileExistsError:
        created = False
    return path, created


# --------------------------------------------------------------------------
# Discord
# --------------------------------------------------------------------------


def post_discord(text: str, webhook: str | None = None, timeout: int = 10) -> bool:
    hook = (
        webhook
        or os.environ.get("KURO_DISCORD_WEBHOOK")
        or os.environ.get("DISCORD_WEBHOOK_URL")
    )
    if not hook:
        return False
    payload = json.dumps({"content": text[:1950]}, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        hook, data=payload, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read()
        return True
    except Exception as exc:  # réseau : ne casse jamais le cron
        print(f"Discord indisponible : {exc}", file=sys.stderr)
        return False


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("entier attendu") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("doit être >= 1")
    return number


def _score(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("score 0..3 attendu") from exc
    if number not in (0, 1, 2, 3):
        raise argparse.ArgumentTypeError("score 0..3 attendu")
    return number


def _iso_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("date AAAA-MM-JJ attendue") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kuro_review.py",
        description="Révision espacée Ebbinghaus/Leitner du portfolio (R126).",
    )
    parser.add_argument(
        "--state-dir",
        default=None,
        help="répertoire d'état (défaut : $KURO_STATE_DIR ou ~/.kuro)",
    )
    parser.add_argument(
        "--epingle", default=str(EPINGLE), help="chemin de Epingle_Projets.md"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sync = sub.add_parser("sync", help="aligne l'état sur l'Épinglé (+ git)")
    sync.add_argument("--apply", action="store_true", help="écrire l'état")
    sync.add_argument(
        "--no-git", action="store_true", help="ignorer les commits locaux"
    )
    sync.add_argument("--json", action="store_true")

    due = sub.add_parser("due", help="file de révision du jour")
    due.add_argument("--limit", type=_positive_int, default=None)
    due.add_argument("--all", action="store_true")
    due.add_argument("--include-archives", action="store_true")
    due.add_argument("--json", action="store_true")

    grade = sub.add_parser("grade", help="enregistre un rappel actif")
    grade.add_argument("project")
    grade.add_argument("score", type=_score)
    grade.add_argument("--drift", default="", help="fait constaté qui contredit la mémoire")
    grade.add_argument("--note", default="")
    grade.add_argument("--date", type=_iso_date, default=None)

    card = sub.add_parser("card", help="carte de rappel actif")
    card.add_argument("project")

    stats = sub.add_parser("stats", help="KPI de rétention / drift / couverture")
    stats.add_argument("--window", type=_positive_int, default=30)
    stats.add_argument("--json", action="store_true")

    digest = sub.add_parser("digest", help="résumé Markdown (Discord optionnel)")
    digest.add_argument("--post", action="store_true")
    digest.add_argument("--force", action="store_true", help="poster même sans revue due")
    digest.add_argument("--window", type=_positive_int, default=30)
    return parser


def _resolve_epingle(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    allowed = [ROOT.resolve(), Path(tempfile.gettempdir()).resolve()]
    if not any(path == base or base in path.parents for base in allowed):
        raise ReviewError(f"Épinglé hors du dépôt/temp refusé : {path}")
    return path


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    today = date.today()
    try:
        state_dir = resolve_state_dir(args.state_dir)
        state_path = state_dir / "review_state.json"
        state = load_state(state_path, today)

        if args.command == "sync":
            epingle = _resolve_epingle(args.epingle)
            projects = parse_epingle(epingle)
            summary = sync_state(state, projects, today, git=not args.no_git)
            if args.apply:
                save_state(state_path, state, today)
                summary["written"] = str(state_path)
            else:
                summary["written"] = None
            if args.json:
                print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
            else:
                mode = "écrit" if args.apply else "dry-run (ajoute --apply)"
                print(
                    f"Sync {mode} : {summary['total']} projets · "
                    f"+{len(summary['added'])} ajoutés · "
                    f"{len(summary['updated'])} mis à jour · "
                    f"{len(summary['orphans'])} orphelins · "
                    f"{summary['eligible']} éligibles"
                )
                for name in summary["added"][:10]:
                    print(f"  + {name}")
                for name in summary["orphans"][:10]:
                    print(f"  ! orphelin : {name}")
            return 0

        if args.command == "due":
            limit = None if args.all else (args.limit or 3)
            due = due_projects(
                state, today, include_archives=args.include_archives, limit=limit
            )
            if args.json:
                print(
                    json.dumps(
                        [
                            {
                                **{k: v for k, v in p.items() if not k.startswith("_")},
                                "due": p["_effective_due"],
                                "overdue_days": p["_overdue"],
                                "reason": p["_reason"],
                            }
                            for p in due
                        ],
                        ensure_ascii=False,
                        indent=2,
                        sort_keys=True,
                    )
                )
            else:
                print(render_due(due, today))
            return 0

        if args.command == "grade":
            moment = args.date or today
            event = grade_project(
                state,
                args.project,
                args.score,
                moment,
                drift_note=args.drift,
                note=args.note,
            )
            save_state(state_path, state, today)
            project = state["projects"][args.project.strip().lower()]
            print(
                f"{event['project']} : boîte {event['box_before']} → "
                f"{event['box_after']} · prochaine revue {project['next_due']}"
                + (" · drift enregistré" if event["drift"] else "")
            )
            return 0

        if args.command == "card":
            project = state["projects"].get(args.project.strip().lower())
            if project is None:
                raise ReviewError(
                    f"projet inconnu : {args.project!r} — lance d'abord `sync --apply`"
                )
            path, created = ensure_card(state_dir, project)
            print(f"{'Créée' if created else 'Carte'} : {path}")
            print()
            print(path.read_text(encoding="utf-8"))
            return 0

        if args.command == "stats":
            stats = compute_stats(state, today, args.window)
            if args.json:
                print(json.dumps(stats, ensure_ascii=False, indent=2, sort_keys=True))
            else:
                print(render_stats(stats))
            return 0

        if args.command == "digest":
            text = digest_markdown(state, today, args.window)
            due = due_projects(state, today)
            should_post = (
                args.post
                and (due or args.force or today.weekday() == 0)
            )
            if should_post:
                if post_discord(text):
                    print("Digest posté sur Discord.")
                else:
                    print(text)
                    print(
                        "\n(webhook absent : KURO_DISCORD_WEBHOOK / DISCORD_WEBHOOK_URL)",
                        file=sys.stderr,
                    )
            else:
                print(text)
            return 0

        raise ReviewError(f"commande inconnue : {args.command}")
    except ReviewError as exc:
        print(f"kuro_review: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
