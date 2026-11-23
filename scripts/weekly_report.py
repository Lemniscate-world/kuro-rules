#!/usr/bin/env python3
"""weekly_report.py — rapport hebdo consolidé Kuro (zéro dépendance).

Agrège : santé CI (ci-status.json), progression réelle (Epingle), repos
stagnants (>14 jours sans commit parmi les repos clonés). Poste le tout sur
Discord ($DISCORD_WEBHOOK_URL) ; no-op silencieux si le webhook est absent.

Usage:
    python scripts/weekly_report.py --ci-status ci-status.json \
        --epingle Epingle_Projets.md --repos-dir ~/Documents
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

STALE_DAYS = 14


def stale_repos(repos_dir: Path) -> list[tuple[str, int]]:
    """Repos locaux dont le dernier commit date de plus de STALE_DAYS jours."""
    out = []
    if not repos_dir.exists():
        return out
    now = datetime.now(timezone.utc).timestamp()
    for candidate in sorted(repos_dir.iterdir()):
        if not candidate.is_dir() or not (candidate / ".git").exists():
            continue
        try:
            res = subprocess.run(
                'git log -1 --format="%ct"',
                cwd=str(candidate),
                capture_output=True,
                text=True,
                shell=True,
                timeout=8,
            )
            ts = float(res.stdout.strip().strip('"'))
            days = int((now - ts) / 86400)
            if days > STALE_DAYS:
                out.append((candidate.name, days))
        except Exception:
            continue
    return out


def progression(epingle: Path) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from generate_portfolio import parse_epingle

    sections = parse_epingle(epingle)
    projs = [p for s in sections for p in s["projects"]]
    active = sum(1 for p in projs if "actif" in p["status"].lower())
    avg = sum(p["pct"] for p in projs) // len(projs) if projs else 0
    return {"total": len(projs), "active": active, "avg": avg, "sections": len(sections)}


def ci_summary(ci_status: dict | None) -> tuple[int, int, list[str]]:
    if not ci_status:
        return 0, 0, []
    repos = [r for r in ci_status.get("repos", []) if r.get("health") != "no_ci"]
    total = sum(len(r["workflows"]) for r in repos)
    ok = sum(1 for r in repos for w in r["workflows"] if w["conclusion"] == "success")
    reds = [
        f"{r['name']} ({', '.join(w['name'] for w in r['workflows'] if w['conclusion'] == 'failure')})"
        for r in repos
        if r["health"] == "red"
    ]
    return ok, total, reds


def db_epingle_divergence(epingle: Path) -> list[str]:
    """Compare les % de kuro.db (daemon) vs Epingle_Projets.md (vérité portfolio)."""
    db_path = Path.home() / ".kuro" / "kuro.db"
    if not db_path.exists():
        return []
    try:
        import sqlite3

        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5)
        db_rows = {
            r[0].lower(): r[1]
            for r in conn.execute("SELECT lower(name), progress_pct FROM projects")
            if r[1] is not None
        }
        conn.close()
    except Exception as exc:
        return [f"(lecture kuro.db impossible: {exc})"]

    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from generate_portfolio import parse_epingle

        sections = parse_epingle(epingle)
    except Exception as exc:
        return [f"(parse Epingle impossible: {exc})"]

    out = []
    seen = set()
    for sec in sections:
        for p in sec["projects"]:
            key = p["name"].lower()
            if key in seen or key not in db_rows:
                continue
            seen.add(key)
            diff = abs(int(db_rows[key]) - p["pct"])
            if diff >= 15:
                out.append(f"- {p['name']}: daemon {db_rows[key]}% vs Epingle {p['pct']}% (écart {diff}pts)")
    return out


def review_summary() -> list[str]:
    """KPI R126 depuis ~/.kuro/review_state.json (silencieux si absent)."""
    base = Path(os.environ.get("KURO_STATE_DIR", str(Path.home() / ".kuro")))
    path = base / "review_state.json"
    if not path.exists():
        return []
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import kuro_review

        state = kuro_review.load_state(path)
        stats = kuro_review.compute_stats(state, date.today(), 30)
    except Exception as exc:
        return [f"(lecture revue impossible: {exc})"]
    return [
        "**Revue espacée (R126)**",
        f"- Couverture {stats['coverage']:.0%} globale · "
        f"{stats['coverage_active']:.0%} actifs · rétention {stats['retention']:.0%} · "
        f"drift {stats['drift_rate']:.0%} · ponctualité {stats['punctuality']:.0%}",
        f"- Backlog {stats['due']}/{stats['eligible']} · jamais revus {stats['never_reviewed']} · "
        f"commits non revus {stats['changed_pending']}",
    ]


def actions_week(log_path: Path, days: int = 7) -> list[str]:
    """Lignes du journal des actions Kuro des N derniers jours."""
    if not log_path.exists():
        return []
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    out = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("- "):
            continue
        try:
            ts = datetime.strptime(line[2:18], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if ts >= cutoff:
            out.append(line[2:])
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Rapport hebdo Kuro")
    parser.add_argument("--ci-status", default=None)
    parser.add_argument("--epingle", required=True)
    parser.add_argument("--repos-dir", default=None)
    parser.add_argument("--actions-log", default=None, help="KURO_ACTIONS_LOG.md")
    args = parser.parse_args()

    ci_data = None
    if args.ci_status and Path(args.ci_status).exists():
        ci_data = json.loads(Path(args.ci_status).read_text(encoding="utf-8"))

    ok, total, reds = ci_summary(ci_data)
    prog = progression(Path(args.epingle))
    stale = stale_repos(Path(args.repos_dir)) if args.repos_dir else []

    lines = [
        "**CI**",
        f"- {ok}/{total} checks verts" + (f" · rouges : {'; '.join(reds)}" if reds else ""),
        "",
        "**Progression (faits git)**",
        f"- {prog['total']} projets · {prog['active']} actifs · moyenne {prog['avg']}% sur {prog['sections']} sections",
    ]
    if stale:
        lines += ["", f"**Stagnation >{STALE_DAYS}j**"]
        lines += [f"- {name} ({days}j)" for name, days in stale[:10]]

    divergence = db_epingle_divergence(Path(args.epingle))
    if divergence:
        lines += ["", "**Divergences daemon vs Epingle (>=15pts)**"]
        lines += divergence[:10]

    review = review_summary()
    if review:
        lines += [""] + review

    if args.actions_log:
        acts = actions_week(Path(args.actions_log))
        if acts:
            lines += ["", "**Auto-actions Kuro (7j)**"]
            lines += [f"- {a}" for a in acts[:20]]
        else:
            lines += ["", "**Auto-actions Kuro (7j)** : aucune"]

    report = "\n".join(lines)
    print(report)

    webhook = os.environ.get("DISCORD_WEBHOOK_URL")
    if not webhook:
        print("DISCORD_WEBHOOK_URL absent - rapport non poste")
        return 0
    payload = {
        "username": "Kuro",
        "embeds": [
            {
                "title": "[RAPPORT] Hebdo Kuro — " + datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                "description": report[:1900],
                "color": 3447003,
            }
        ],
    }
    try:
        req = urllib.request.Request(
            webhook,
            data=json.dumps(payload).encode(),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Kuro/1.0 (lambda-Section bot)",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"Discord: HTTP {resp.status}")
    except Exception as exc:
        print(f"Discord erreur: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
