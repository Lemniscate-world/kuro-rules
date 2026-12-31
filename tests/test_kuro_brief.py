"""Tests kuro_brief — parsing Epingle, resume, detection d'activite, rendu."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kuro_brief as kb  # noqa: E402


def test_parse_epingle_extrait_progress_statut_desc():
    text = (
        "| Projet | Progression | Statut | Description |\n"
        "|--------|-------------|--------|-------------|\n"
        "| **LifeTrack** | 85% | Actif | Suivi des habitudes. |\n"
        "| Haki | 0% | Archive | Ancien nom. |\n"
    )
    rows = kb.parse_epingle(text)
    assert rows["lifetrack"]["progress"] == "85%"
    assert rows["lifetrack"]["status"] == "Actif"
    assert rows["haki"]["status"] == "Archive"


def test_summarize_text_prefixe_resume_compact():
    raw = (
        "# Session Summary - 2026-12-30\n"
        "**Editor**: opencode\n\n"
        "## Resume compact\n"
        "Bot startup corrige + portfolio bilingue.\n\n"
        "## Francais\n"
        "Details..."
    )
    out = kb.summarize_text(raw)
    assert "Bot startup corrige" in out
    assert len(out) <= 241


def test_summarize_text_repli_premier_paragraphe():
    raw = "# Titre\n\n**Editor**: opencode\n\nUn paragraphe utile.\n"
    assert kb.summarize_text(raw) == "Un paragraphe utile."


def test_fmt_age():
    assert kb.fmt_age(0.5) == "il y a 30 min"
    assert kb.fmt_age(5.4) == "il y a 5 h"
    assert kb.fmt_age(72) == "il y a 3 j"
    assert kb.fmt_age(None) == "activite inconnue"


def test_detect_active_trie_par_recence(tmp_path):
    now = 1_800_000_000.0
    old = tmp_path / "Old"
    fresh = tmp_path / "Fresh"
    for repo, age_h in ((old, 48), (fresh, 2)):
        (repo / ".git").mkdir(parents=True)
        (repo / ".git" / "index").write_text("x")
        ts = now - age_h * 3600
        import os
        os.utime(repo / ".git" / "index", (ts, ts))
    res = kb.detect_active({"Old": old, "Fresh": fresh}, now)
    assert [r["name"] for r in res] == ["Fresh", "Old"]
    assert res[0]["source"] == "git"


def test_detect_active_ignore_trop_ancien(tmp_path):
    now = 1_800_000_000.0
    repo = tmp_path / "Ancient"
    (repo / ".git").mkdir(parents=True)
    (repo / ".git" / "index").write_text("x")
    ts = now - 60 * 86400
    import os
    os.utime(repo / ".git" / "index", (ts, ts))
    assert kb.detect_active({"Ancient": repo}, now) == []


def test_main_out_ecrit_utf8_sans_mojibake(tmp_path, monkeypatch):
    out = tmp_path / "brief.md"
    fake = {"generated_at": "2026-12-31 09:00", "cwd": "C:/x", "current": None,
            "active": [], "epingle": {},
            "db": {"projects": {}, "alerts": [], "missing_summary": 0}}
    monkeypatch.setattr(kb, "build_brief", lambda cwd, max_active=5: fake)
    monkeypatch.setattr(kb, "render_brief", lambda data: "Projet — « mémoire » …")
    monkeypatch.setattr("sys.argv", ["kuro_brief.py", "--cwd", str(tmp_path), "--out", str(out)])
    assert kb.main() == 0
    text = out.read_text(encoding="utf-8")
    assert "Projet — « mémoire » …" in text


def test_render_brief_contient_projet_courant_et_actifs():
    data = {
        "generated_at": "2026-12-31 09:00",
        "cwd": "C:/x/LifeTrack",
        "current": {
            "name": "LifeTrack", "path": "C:/x/LifeTrack",
            "facts": {"branch": "main", "dirty": 2, "changed": ["src/a.ts"],
                      "last_commit": "feat: test", "last_commit_age": 1.0},
            "epingle": {"progress": "85%", "status": "Actif", "desc": "Suivi."},
            "db": {},
        },
        "active": [{"name": "OpenQuant", "age_hours": 3.0, "source": "git"}],
        "epingle": {},
        "db": {"projects": {}, "alerts": [], "missing_summary": 64},
    }
    text = kb.render_brief(data)
    assert "Projet courant : LifeTrack" in text
    assert "branche main" in text
    assert "OpenQuant" in text
    assert "missing_summary" in text
    assert len(text) <= kb.MAX_BRIEF_CHARS
