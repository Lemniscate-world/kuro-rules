#!/usr/bin/env python3
"""kuro_brief.py — contexte automatique pour les agents Kuro (100 % local, lecture seule).

Detecte le depot courant + les projets recemment actifs (git index, SESSION_SUMMARY,
kuro.db) et sort un brief court, injecte dans le prompt systeme par le plugin
OpenCode kuro-autopilot. Aucun appel reseau, aucune ecriture.

Usage :
    python scripts/kuro_brief.py [--cwd DIR] [--max-active 5] [--json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DOCUMENTS = Path.home() / "Documents"
KURO_DB = Path.home() / ".kuro" / "kuro.db"
EPINGLE = ROOT / "Epingle_Projets.md"
RECENT_DAYS = 14
MAX_BRIEF_CHARS = 2600


def find_repo(cwd: str | Path) -> Path | None:
    """Remonte depuis cwd jusqu'au premier dossier contenant .git."""
    try:
        p = Path(cwd).resolve()
    except OSError:
        return None
    if p.is_file():
        p = p.parent
    for cand in [p, *p.parents]:
        if (cand / ".git").exists():
            return cand
    return None


def parse_epingle(text: str) -> dict[str, dict]:
    """Extrait {nom_minuscule: {name, progress, status, desc}} des tableaux Epingle."""
    out: dict[str, dict] = {}
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 4:
            continue
        name = cells[0].replace("*", "").strip()
        progress = cells[1].strip()
        if not name or not re.fullmatch(r"\d{1,3}\s*%", progress):
            continue
        out[name.lower()] = {
            "name": name,
            "progress": progress.replace(" ", ""),
            "status": cells[2].strip(),
            "desc": cells[3].strip(),
        }
    return out


def _clean(text: str) -> str:
    text = re.sub(r"\*\*|__|`", "", text or "")
    return re.sub(r"\s+", " ", text).strip()


def summarize_text(raw: str, max_chars: int = 240) -> str:
    """Tire le resume compact d'un SESSION_SUMMARY ; repli sur le 1er paragraphe utile."""
    if not raw:
        return ""
    lines = [ln.strip() for ln in raw.replace("\r\n", "\n").splitlines()]
    for i, ln in enumerate(lines):
        low = ln.lower()
        if ("resume compact" in low or "resume in 30" in low
                or low.startswith("## francais") or low.startswith("## fran")):
            for nxt in lines[i + 1:]:
                if nxt and not nxt.startswith("#") and not nxt.startswith("---"):
                    return _clip(_clean(nxt), max_chars)
    for ln in lines:
        if (ln and not ln.startswith("#") and not ln.startswith("**Editor")
                and not ln.startswith("---") and not ln.startswith(">")):
            return _clip(_clean(ln), max_chars)
    return ""


def _clip(text: str, max_chars: int) -> str:
    return text if len(text) <= max_chars else text[: max_chars - 1].rstrip() + "…"


def fmt_age(hours: float | None) -> str:
    if hours is None:
        return "activite inconnue"
    if hours < 1:
        return f"il y a {max(1, int(round(hours * 60)))} min"
    if hours < 48:
        return f"il y a {int(round(hours))} h"
    return f"il y a {int(round(hours / 24))} j"


def _age_hours(mtime: float, now: float) -> float:
    return max(0.0, (now - mtime) / 3600.0)


def detect_active(repos: dict[str, Path], now: float,
                  recent_days: int = RECENT_DAYS) -> list[dict]:
    """Classe les depots par activite recente (index git ou SESSION_SUMMARY modifies).

    `repos` : {nom: chemin}. Retourne [{name, path, age_hours, source}] tries du plus recent.
    """
    found: list[dict] = []
    limit = recent_days * 24
    for name, path in repos.items():
        ages: list[tuple[float, str]] = []
        for rel, label in ((".git/index", "git"), ("SESSION_SUMMARY.md", "resume")):
            try:
                ages.append((_age_hours((path / rel).stat().st_mtime, now), label))
            except OSError:
                continue
        if not ages:
            continue
        age, source = min(ages)
        if age <= limit:
            found.append({"name": name, "path": str(path), "age_hours": round(age, 1),
                          "source": source})
    found.sort(key=lambda r: (r["age_hours"], r["name"].lower()))
    return found


def _git(repo: Path, *args: str, timeout: float = 1.5) -> str:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout,
        )
        return res.stdout.strip() if res.returncode == 0 else ""
    except Exception:
        return ""


def repo_facts(repo: Path, now: float) -> dict:
    """Infos git du depot courant : branche, fichiers modifies, dernier commit."""
    branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    status = _git(repo, "status", "--porcelain")
    dirty_lines = [ln for ln in status.splitlines() if ln.strip()]
    changed = [_clean(ln[3:]) for ln in dirty_lines[:6]]
    last = _git(repo, "log", "-1", "--format=%ct%x09%s")
    commit_age, subject = None, ""
    if "\t" in last:
        ts, subject = last.split("\t", 1)
        try:
            commit_age = _age_hours(float(ts), now)
        except ValueError:
            commit_age = None
    return {
        "branch": branch,
        "dirty": len(dirty_lines),
        "changed": changed,
        "last_commit": _clean(subject),
        "last_commit_age": commit_age,
    }


def load_db() -> dict:
    """Lit kuro.db en lecture seule : projets, alertes ouvertes, resumes recents."""
    out: dict = {"projects": {}, "by_path": {}, "alerts": [], "missing_summary": 0,
                 "recent_sessions": []}
    if not KURO_DB.exists():
        return out
    try:
        conn = sqlite3.connect(f"file:{KURO_DB}?mode=ro", uri=True, timeout=3)
        conn.row_factory = sqlite3.Row
    except sqlite3.Error:
        return out
    try:
        for r in conn.execute("SELECT name, path, status, progress_pct, last_activity, "
                              "last_summary FROM projects"):
            key = str(r["name"] or "").lower()
            entry = {
                "name": r["name"], "path": r["path"], "status": r["status"],
                "progress": r["progress_pct"], "last_activity": r["last_activity"],
                "last_summary": r["last_summary"] or "",
            }
            out["projects"][key] = entry
            if r["path"]:
                out["by_path"][Path(r["path"]).resolve().as_posix().lower()] = entry
        try:
            for r in conn.execute(
                "SELECT a.alert_type, a.severity, a.message, p.name AS project "
                "FROM alerts a LEFT JOIN projects p ON p.id = a.project_id "
                "WHERE a.acknowledged = 0 ORDER BY a.created_at DESC LIMIT 100"
            ):
                if r["alert_type"] == "missing_summary":
                    out["missing_summary"] += 1
                    continue
                item = {"type": r["alert_type"], "severity": r["severity"],
                        "message": r["message"], "project": r["project"]}
                if not any(x["message"] == item["message"] for x in out["alerts"]):
                    out["alerts"].append(item)
        except sqlite3.Error:
            pass
        try:
            for r in conn.execute(
                "SELECT p.name AS name, s.session_date AS d, s.progress_after AS prog, "
                "s.raw_summary AS raw FROM sessions s LEFT JOIN projects p ON p.id = s.project_id "
                "ORDER BY s.created_at DESC LIMIT 6"
            ):
                out["recent_sessions"].append({
                    "name": r["name"], "date": str(r["d"] or "")[:10],
                    "progress": r["prog"], "summary": summarize_text(r["raw"] or "", 200),
                })
        except sqlite3.Error:
            pass
    finally:
        conn.close()
    return out


def collect_repos(db: dict, documents: Path = DOCUMENTS) -> dict[str, Path]:
    """Depots candidats : dossiers de ~/Documents + chemins connus de kuro.db."""
    repos: dict[str, Path] = {}
    try:
        for d in documents.iterdir():
            if d.is_dir() and (d / ".git").exists():
                repos[d.name] = d
    except OSError:
        pass
    for entry in db.get("projects", {}).values():
        p = entry.get("path")
        if p and (Path(p) / ".git").exists():
            repos.setdefault(Path(p).name, Path(p))
    return repos


def build_brief(cwd: str | Path, max_active: int = 5) -> dict:
    now_dt = datetime.now()
    now = now_dt.timestamp()
    current = find_repo(cwd)
    epingle: dict[str, dict] = {}
    try:
        epingle = parse_epingle(EPINGLE.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        pass
    db = load_db()
    repos = collect_repos(db)
    active = detect_active(repos, now)
    current_key = current.name.lower() if current else ""
    others = [a for a in active if a["name"].lower() != current_key][:max_active]
    facts = repo_facts(current, now) if current else None
    return {
        "generated_at": now_dt.strftime("%Y-%m-%d %H:%M"),
        "current": {
            "name": current.name, "path": str(current), "facts": facts,
            "epingle": epingle.get(current_key), "db": db["projects"].get(current_key),
        } if current else None,
        "cwd": str(Path(cwd).resolve()),
        "active": others, "epingle": epingle, "db": db,
    }


def base_name(name: str) -> str:
    """'NeuralDBG-Engine' -> 'neuraldbg' pour rapprocher Epingle et dossiers."""
    return re.split(r"[-_ ]", name.strip().lower())[0]


def render_brief(data: dict) -> str:
    eplinge = data["epingle"]
    db = data["db"]
    lines = [f"# Contexte Kuro (auto, {data['generated_at']})"]
    cur = data["current"]
    if cur:
        facts = cur["facts"] or {}
        lines.append(f"## Projet courant : {cur['name']} ({cur['path']})")
        git_bits = []
        if facts.get("branch"):
            git_bits.append(f"branche {facts['branch']}")
        if facts.get("dirty"):
            git_bits.append(f"{facts['dirty']} fichier(s) non commite(s)")
        if facts.get("last_commit"):
            age = fmt_age(facts.get("last_commit_age"))
            git_bits.append(f"dernier commit {age} : {facts['last_commit']}")
        if git_bits:
            lines.append("- Git : " + " | ".join(git_bits))
        if facts.get("changed"):
            lines.append("- En cours : " + ", ".join(facts["changed"]))
        ep = cur.get("epingle")
        if not ep:
            key = base_name(cur["name"])
            ep = next((v for k, v in eplinge.items() if base_name(k) == key), None)
        dbp = cur.get("db") or {}
        status_bits = []
        if ep:
            status_bits.append(f"{ep['progress']} {ep['status']}")
            if ep.get("desc"):
                status_bits.append(_clip(ep["desc"], 150))
        elif dbp.get("progress") is not None or dbp.get("status"):
            status_bits.append(f"{dbp.get('progress') or '?'}% {dbp.get('status') or ''}".strip())
        if status_bits:
            lines.append("- Portfolio : " + " — ".join(status_bits))
        summary = ""
        try:
            raw = (Path(cur["path"]) / "SESSION_SUMMARY.md").read_text(
                encoding="utf-8", errors="replace")[:6000]
            summary = summarize_text(raw)
        except OSError:
            pass
        if not summary and dbp.get("last_summary"):
            summary = summarize_text(dbp["last_summary"], 240)
        if summary:
            lines.append("- Dernier resume : " + summary)
        cur_alerts = [a for a in db["alerts"] if (a.get("project") or "").lower() == cur["name"].lower()]
        for a in cur_alerts[:3]:
            lines.append(f"- Alerte {a['type']} ({a['severity']}) : {_clip(a['message'] or '', 140)}")
    else:
        lines.append(f"## Espace courant : {data['cwd']} (hors depot git)")

    if data["active"]:
        lines.append("## Projets recemment actifs (detection locale)")
        for a in data["active"]:
            ep = eplinge.get(a["name"].lower())
            extra = ""
            if ep:
                extra = f" — {ep['progress']} {ep['status']}"
            else:
                dbp = db["projects"].get(a["name"].lower())
                if dbp and (dbp.get("progress") is not None or dbp.get("status")):
                    body = f"{dbp.get('progress') or '?'}% {(dbp.get('status') or '').strip()}".strip()
                    extra = f" — {body}"
            lines.append(f"- {a['name']}{extra} (activite {fmt_age(a['age_hours'])}, {a['source']})")

    alerts = db["alerts"][:3]
    if alerts:
        lines.append("## Alertes ouvertes")
        for a in alerts:
            lines.append(f"- {a.get('project') or '?'} [{a['type']}] {_clip(a.get('message') or '', 130)}")
    if db["missing_summary"]:
        lines.append(f"- {db['missing_summary']} alerte(s) missing_summary (bruit, ignorees)")

    text = "\n".join(lines).strip()
    if len(text) > MAX_BRIEF_CHARS:
        text = text[: MAX_BRIEF_CHARS - 1].rstrip() + "…"
    return text


def main() -> int:
    ap = argparse.ArgumentParser(description="Brief de contexte Kuro (local, lecture seule)")
    ap.add_argument("--cwd", default=os.getcwd(), help="dossier de travail courant")
    ap.add_argument("--max-active", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="ecrit la sortie dans ce fichier UTF-8 (au lieu de stdout)")
    args = ap.parse_args()
    data = build_brief(args.cwd, max_active=max(1, args.max_active))
    text = (json.dumps(data, ensure_ascii=False, default=str, indent=2)
            if args.json else render_brief(data))
    if args.out:
        out = Path(args.out)
        out.write_text(text + "\n", encoding="utf-8", newline="\n")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
