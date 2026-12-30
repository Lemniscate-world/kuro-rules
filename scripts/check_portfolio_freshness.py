#!/usr/bin/env python3
"""check_portfolio_freshness.py — gate quotidien du portfolio (R85-B).

Verifie que le portfolio genere est :
  - frais : date du jour visible (Mis à jour le ...);
  - complet : tous les projets d'Epingle_Projets.md presents, toutes les
    sections actives presentes avec leurs pages dans sections/ ;
  - rigoureux : bloc « Projets actifs en ce moment » = exactement les projets
    de statut Actif, descriptions FR/EN en langage clair presentes ;
  - bilingue : selecteur FR/EN et attributs de traduction presents.

Usage :
  python scripts/check_portfolio_freshness.py \
      --index ~/Documents/Lemniscate-world/index.html \
      --epingle Epingle_Projets.md \
      --sections-dir ~/Documents/Lemniscate-world/sections
  python scripts/check_portfolio_freshness.py --url https://lemniscate-world.github.io/Lemniscate-world/
"""
from __future__ import annotations

import argparse
import html as _html
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import generate_portfolio as gp  # noqa: E402
import portfolio_i18n as i18n  # noqa: E402

MONTHS_FR = {
    1: "Janvier", 2: "Février", 3: "Mars", 4: "Avril", 5: "Mai", 6: "Juin",
    7: "Juillet", 8: "Août", 9: "Septembre", 10: "Octobre", 11: "Novembre", 12: "Décembre",
}


def french_date(day: date) -> str:
    return f"{day.day:02d} {MONTHS_FR[day.month]} {day.year}"


def active_sections(sections):
    return [s for s in sections if s["projects"]]


def active_projects(sections):
    return [
        p for s in sections for p in s["projects"]
        if p["status"].strip().lower() == "actif"
    ]


def check_html(html: str, sections, today: date | None = None) -> list[str]:
    """Verifie le contenu HTML du dashboard. Retourne la liste des erreurs."""
    errors: list[str] = []
    today = today or date.today()
    expected_date = french_date(today)
    if f"Mis à jour le {expected_date}" not in html:
        errors.append(f"date du jour absente (attendu: Mis à jour le {expected_date})")

    projects = [p for s in sections for p in s["projects"]]
    rows = html.count('<tr data-search="')
    if rows != len(projects):
        errors.append(f"lignes projets {rows} != Epingle {len(projects)}")

    secs = active_sections(sections)
    blocks = html.count('class="section-block"')
    if blocks != len(secs):
        errors.append(f"blocs sections {blocks} != {len(secs)}")
    for sec in secs:
        sid = gp.section_sid(sec["name"])
        if f'id="bloc-{sid}"' not in html:
            errors.append(f"section manquante dans le dashboard: S-{sid}")

    actives = active_projects(sections)
    cards = html.count('class="active-card"')
    if cards != len(actives):
        errors.append(f"cartes actifs {cards} != statuts Actif {len(actives)}")
    for p in actives:
        marker = f'class="active-name">{_html.escape(p["name"])}<'
        if marker not in html:
            errors.append(f"projet actif absent du bloc actifs: {p['name']}")

    for token in ('class="lang-switch"', 'data-fr="', 'data-en="', 'data-i18n="'):
        if token not in html:
            errors.append(f"marqueur bilingue manquant: {token}")

    for p in projects:
        key = p["name"].strip().lower()
        if key not in i18n.PROJECT_DESC_FR or key not in i18n.PROJECT_DESC_EN:
            errors.append(f"description FR/EN manquante: {p['name']}")
    return errors


def check_sections_dir(sections_dir: Path, sections) -> list[str]:
    errors: list[str] = []
    secs = active_sections(sections)
    idx = sections_dir / "index.html"
    if not idx.exists():
        return [f"index des sections manquant: {idx}"]
    idx_html = idx.read_text(encoding="utf-8", errors="replace")
    cards = idx_html.count('class="world-card"')
    if cards != len(secs):
        errors.append(f"cartes sections {cards} != {len(secs)}")
    if 'class="lang-switch"' not in idx_html:
        errors.append("selecteur FR/EN absent de sections/index.html")
    for sec in secs:
        sid = gp.section_sid(sec["name"])
        page = sections_dir / f"s-{sid}" / "index.html"
        if not page.exists():
            errors.append(f"page section manquante: sections/s-{sid}/index.html")
            continue
        page_html = page.read_text(encoding="utf-8", errors="replace")
        if '<tr data-search="' not in page_html and sec["projects"]:
            errors.append(f"page section vide ou invalide: s-{sid}")
        if 'class="lang-switch"' not in page_html:
            errors.append(f"selecteur FR/EN absent de s-{sid}")
    return errors


def fetch_url(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "KuroPortfolioCheck/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gate fraicheur/completude portfolio (R85-B)")
    ap.add_argument("--index", default=str(gp.LOCAL_OUTPUT))
    ap.add_argument("--epingle", default=str(ROOT / "Epingle_Projets.md"))
    ap.add_argument("--sections-dir", default=None)
    ap.add_argument("--url", default=None, help="verifie la page live au lieu du fichier local")
    ap.add_argument("--date", default=None, help="date attendue YYYY-MM-DD (defaut aujourd'hui)")
    args = ap.parse_args(argv)

    epingle = Path(args.epingle)
    if not epingle.exists():
        print(f"[FAIL] Epingle introuvable: {epingle}")
        return 1
    sections = gp.parse_epingle(epingle)
    today = date.fromisoformat(args.date) if args.date else date.today()
    errors: list[str] = []

    if args.url:
        try:
            html = fetch_url(args.url)
        except Exception as exc:
            print(f"[FAIL] URL inaccessible: {args.url} ({exc})")
            return 1
        errors.extend(check_html(html, sections, today))
    else:
        index_path = Path(args.index)
        if not index_path.exists():
            print(f"[FAIL] index introuvable: {index_path}")
            return 1
        html = index_path.read_text(encoding="utf-8", errors="replace")
        errors.extend(check_html(html, sections, today))
        sections_dir = Path(args.sections_dir) if args.sections_dir else index_path.parent / "sections"
        errors.extend(check_sections_dir(sections_dir, sections))

    total = sum(len(s["projects"]) for s in sections)
    secs = len(active_sections(sections))
    actives = len(active_projects(sections))
    if errors:
        print(f"[FAIL] Portfolio non conforme ({len(errors)} erreur(s)) :")
        for err in errors:
            print(f"  - {err}")
        return 1
    print(
        f"[OK] Portfolio frais et complet : {total} projets · {secs} sections · "
        f"{actives} actifs vérifiés · date {french_date(today)} · FR/EN OK"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
