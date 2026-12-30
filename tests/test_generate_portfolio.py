"""Tests generate_portfolio — parsing Laboratoire + sync README (R116).

Regression: la section Laboratoire (Horcruxe Labs, russel-agent) etait ignoree
par parse_epingle -> 2 projets absents du portfolio (72 au lieu de 74).
"""

import generate_portfolio as gp


def test_parse_epingle_includes_laboratoire(tmp_path):
    epingle = tmp_path / "Epingle.md"
    epingle.write_text(
        "## λ-Section-1 — Test\n"
        "> AI, Réseaux de Neurones\n\n"
        "| Projet | Progression | Statut | Description |\n"
        "|--------|-------------|--------|-------------|\n"
        "| **Alpha** | 10% | Actif | demo |\n\n"
        "---\n\n"
        "## Laboratoire — Horcruxe Labs (Recherche)\n\n"
        "> Recherche personnelle publiable\n\n"
        "| Projet | Progression | Statut | Description |\n"
        "|--------|-------------|--------|-------------|\n"
        "| **Horcruxe Labs** | 55% | Actif | labo |\n"
        "| **russel-agent** | 37% | Actif | provenance |\n",
        encoding="utf-8",
    )
    sections = gp.parse_epingle(epingle)
    lab = [s for s in sections if "Laboratoire" in s["name"]]
    assert len(lab) == 1
    assert [p["name"] for p in lab[0]["projects"]] == ["Horcruxe Labs", "russel-agent"]
    assert sum(len(s["projects"]) for s in sections) == 3


def test_section_sid():
    assert gp.section_sid("&#955;-Section-4 &mdash; G&S Solutions") == "4"
    assert gp.section_sid("Projets Tiers &mdash; Externes (Demeter Labs)") == "tiers"
    assert gp.section_sid("Laboratoire &mdash; Horcruxe Labs (Recherche)") == "labo"


def test_sync_readme_explicit_path(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(
        "> **10 projets · 3 sections · Auto-généré depuis Epingle_Projets.md**\n\n"
        "| **S-1 Foo** | AI | [Alpha](https://github.com/LambdaSection/Alpha) (5%), G&S Solutions (1%) |\n\n"
        "- **[Alpha](https://github.com/LambdaSection/Alpha)** (AI) **[5% - Actif]**\n",
        encoding="utf-8",
    )
    sections = [{
        "name": "&#955;-Section-1 &mdash; Foo",
        "theme": "",
        "projects": [
            {"name": "Alpha", "pct": 42, "status": "Actif", "desc": ""},
            {"name": "G&S Solutions", "pct": 6, "status": "Actif", "desc": ""},
        ],
    }]
    gp.sync_readme(sections, readme)
    text = readme.read_text(encoding="utf-8")
    assert "2 projets · 1 sections" in text
    assert "Alpha) (42%)" in text
    assert "G&S Solutions (6%)" in text
    assert "[42% - Actif]" in text
