"""Tests check_portfolio_freshness — gate quotidien R85-B (hermetique)."""
from datetime import date
from pathlib import Path

import check_portfolio_freshness as cf
import generate_portfolio as gp
import portfolio_i18n as i18n

EPINGLE = Path(__file__).resolve().parent.parent / "Epingle_Projets.md"


def _sections():
    return gp.parse_epingle(EPINGLE)


def test_freshness_ok_sur_site_genere(tmp_path):
    sections = _sections()
    outp = tmp_path / "index.html"
    gp.generate(sections, outp, "30 Décembre 2026", "30 December 2026")
    html = outp.read_text(encoding="utf-8")
    errors = cf.check_html(html, sections, date(2026, 12, 30))
    assert errors == []
    assert cf.check_sections_dir(tmp_path / "sections", sections, base=tmp_path) == []


def test_freshness_detecte_date_perimee(tmp_path):
    sections = _sections()
    outp = tmp_path / "index.html"
    gp.generate(sections, outp, "29 Décembre 2026", "29 December 2026")
    html = outp.read_text(encoding="utf-8")
    errors = cf.check_html(html, sections, date(2026, 12, 30))
    assert any("date du jour absente" in e for e in errors)


def test_freshness_detecte_actif_absent(tmp_path):
    sections = _sections()
    outp = tmp_path / "index.html"
    gp.generate(sections, outp, "30 Décembre 2026", "30 December 2026")
    html = outp.read_text(encoding="utf-8")
    name = cf.active_projects(sections)[0]["name"]
    html = html.replace(f'class="active-name">{name}<', 'class="active-name">ABSENT<')
    errors = cf.check_html(html, sections, date(2026, 12, 30))
    assert any("projet actif absent" in e for e in errors)


def test_descriptions_fr_en_couvrent_tous_les_projets():
    names = {p["name"].strip().lower() for s in _sections() for p in s["projects"]}
    assert names <= set(i18n.PROJECT_DESC_FR)
    assert names <= set(i18n.PROJECT_DESC_EN)
    assert set(i18n.PROJECT_DESC_FR) == set(i18n.PROJECT_DESC_EN)
