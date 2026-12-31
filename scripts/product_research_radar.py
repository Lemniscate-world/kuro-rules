#!/usr/bin/env python3
"""product_research_radar.py — veille scientifique hebdomadaire par produit.

Interroge Crossref (API publique, sans clé) pour chaque thème défini dans
config/product_research_topics.json et écrit un rapport markdown dans
RESEARCH_MEMORY/ (daté + latest). Zéro dépendance externe.

Usage:
    python scripts/product_research_radar.py [--days 180] [--rows 4]
        [--project LifeTrack] [--out-dir RESEARCH_MEMORY] [--no-write]

Robustesse cron : chaque requête a un timeout, retry/backoff sur 429/5xx,
et une source en erreur n'interrompt jamais le rapport.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config" / "product_research_topics.json"
DEFAULT_OUT = ROOT / "RESEARCH_MEMORY"
UA = "KuroProductResearch/1.0 (mailto:research@lifetrack.local)"
CROSSREF = "https://api.crossref.org/works"


def fetch_crossref(query: str, since: str, rows: int) -> list[dict]:
    params = {
        "query.bibliographic": query,
        "filter": f"from-pub-date:{since},type:journal-article",
        "rows": str(rows),
        "sort": "relevance",
        "select": "DOI,title,author,issued,container-title,is-referenced-by-count,URL",
        "mailto": "research@lifetrack.local",
    }
    url = CROSSREF + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            items = ((data.get("message") or {}).get("items") or [])
            out = []
            for it in items:
                title = it.get("title")
                if isinstance(title, list):
                    title = title[0] if title else ""
                if not title:
                    continue
                authors = []
                for a in (it.get("author") or [])[:4]:
                    name = " ".join(x for x in (a.get("given"), a.get("family")) if x).strip()
                    if name:
                        authors.append(name)
                year = None
                parts = ((it.get("issued") or {}).get("date-parts") or [[]])
                if parts and parts[0]:
                    year = parts[0][0]
                journal = it.get("container-title")
                if isinstance(journal, list):
                    journal = journal[0] if journal else ""
                out.append({
                    "title": str(title).strip(),
                    "authors": authors,
                    "year": year,
                    "journal": journal or "",
                    "doi": it.get("DOI") or "",
                    "url": it.get("URL") or (f"https://doi.org/{it.get('DOI')}" if it.get("DOI") else ""),
                    "cited": it.get("is-referenced-by-count", 0),
                })
            return out
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            break
        except Exception as exc:  # network/timeout/json
            last_err = exc
            time.sleep(1.0 * (attempt + 1))
    print(f"  ! Crossref failed for {query!r}: {last_err}", file=sys.stderr)
    return []


def load_config(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def build_report(config: dict, days: int, rows: int, project_filter: str | None) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    lines = [
        f"# Product Research Radar — {stamp}",
        "",
        f"Fenêtre : articles de journal publiés depuis **{since}** ({days} jours). "
        "Source : Crossref. Triage humain/agent requis (R135) : BUILD / TEST / IGNORE.",
        "",
    ]
    any_project = False
    for project, spec in config.items():
        if project_filter and project.lower() != project_filter.lower():
            continue
        any_project = True
        themes = spec.get("themes") or []
        lines.append(f"## {project}")
        lines.append("")
        if not themes:
            lines.append("_Aucun thème configuré._")
            lines.append("")
            continue
        for theme in themes:
            name = theme.get("name") or "Thème"
            queries = theme.get("queries") or []
            lines.append(f"### {name}")
            lines.append("")
            seen: set[str] = set()
            items: list[dict] = []
            for q in queries:
                for item in fetch_crossref(q, since, rows):
                    key = (item.get("doi") or item["title"]).lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    items.append(item)
                time.sleep(0.35)
            if not items:
                lines.append("_Aucun résultat récent (ou source indisponible)._")
                lines.append("")
                continue
            for it in items[: rows]:
                authors = ", ".join(it["authors"]) if it["authors"] else "auteurs n.c."
                year = it["year"] or "n.d."
                journal = f" *{it['journal']}*" if it["journal"] else ""
                link = it["url"] or (f"https://doi.org/{it['doi']}" if it["doi"] else "")
                title = it["title"]
                cite = f"**{title}**" if not link else f"**[{title}]({link})**"
                lines.append(
                    f"- {cite} — {authors} ({year}){journal} · cité {it['cited']}× · DOI `{it['doi']}`"
                )
            lines.append("")
    if not any_project:
        lines.append("_Aucun projet correspondant dans la config._")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Veille scientifique produit (R135)")
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--rows", type=int, default=4)
    ap.add_argument("--project", default=None)
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT))
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()

    config = load_config(Path(args.config))
    report = build_report(config, args.days, args.rows, args.project)
    print(report)
    if not args.no_write:
        out_dir = Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        dated = out_dir / f"product-research-{stamp}.md"
        latest = out_dir / "product-research-latest.md"
        dated.write_text(report, encoding="utf-8")
        latest.write_text(report, encoding="utf-8")
        print(f"Rapport écrit : {dated} + {latest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
