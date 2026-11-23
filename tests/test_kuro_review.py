"""Tests kuro_review — R126 : révision espacée, KPI, cartes, CLI.

Hermétiques : état et Épinglé dans tmp_path, aucun appel réseau, git désactivé.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

import kuro_review as kr

TODAY = date(2026, 11, 20)

SAMPLE_EPINGLE = """# Épinglé Projets

## ⚡ Livrables Mensuels — Ne Jamais Oublier (R90)

| Projet | Section | Livrable | Fréquence | Partie prenante |
|--------|---------|----------|-----------|-----------------|
| **OpenQuant** | λ-2 | Modèle de trading | Mensuel | Interne |
| **Hermes** | λ-4 | Validation terrain | Mensuel | Commerçants |

## Liens

- dashboard

## λ-Section-1 — User Lambda Enter Real AI

> AI, Réseaux de Neurones

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **NeuralDBG** |  62%  | Actif | Debugger causal |
| **Astral** |  15%  | En Pause | Multi-repo |
| **Neural-Again** |  0%  | Archive | DSL obsolète |
| Vault |  0%  | Outil | Base de connaissances |
| Nwt | — | Externe | Third-party |

## Projets Tiers — Externes (Demeter Labs)

| Projet | Progression | Statut | Description |
|--------|-------------|--------|-------------|
| **DevDemeterDAO** | 40% | Actif | Governance report |
| **Hermes** | 25% | Actif | Validation terrain |
"""


@pytest.fixture()
def epingle(tmp_path: Path) -> Path:
    path = tmp_path / "Epingle_Projets.md"
    path.write_text(SAMPLE_EPINGLE, encoding="utf-8")
    return path


@pytest.fixture()
def parsed(epingle: Path) -> list[dict]:
    return kr.parse_epingle(epingle)


@pytest.fixture()
def state(tmp_path: Path, parsed: list[dict]) -> dict:
    st = kr.load_state(tmp_path / "state.json", TODAY)
    kr.sync_state(st, parsed, TODAY, git=False)
    return st


# --- Parsing ---------------------------------------------------------------


def test_parse_epingle_extrait_projets_et_sections(parsed):
    names = [p["name"] for p in parsed]
    assert names == [
        "NeuralDBG",
        "Astral",
        "Neural-Again",
        "Vault",
        "Nwt",
        "DevDemeterDAO",
        "Hermes",
    ]
    neural = next(p for p in parsed if p["name"] == "NeuralDBG")
    assert neural["progress"] == "62%"
    assert neural["status"] == "Actif"
    assert "λ-Section-1" in neural["section"]
    # Les lignes de la table R90 (pct "λ-2") ne sont pas des projets.
    assert "OpenQuant" not in names


def test_parse_epingle_dash_vaut_zero_pour_statut_projet(parsed):
    nwt = next(p for p in parsed if p["name"] == "Nwt")
    assert nwt["progress"] == "0%"
    assert nwt["status"] == "Externe"


def test_bucket_for():
    assert kr.bucket_for("Actif") == "active"
    assert kr.bucket_for("Archive") == "archive"
    assert kr.bucket_for("Archivé") == "archive"
    assert kr.bucket_for("En Pause") == "paused"
    assert kr.bucket_for("Outil") == "paused"
    assert kr.bucket_for("Prototypage") == "paused"


# --- Planification ---------------------------------------------------------


def test_interval_for():
    assert kr.interval_for("active", 0) == 1
    assert kr.interval_for("active", 3) == 16
    assert kr.interval_for("active", 7) == 320  # borné par MAX_BOX à l'usage
    assert kr.interval_for("paused", 0) == 2
    assert kr.interval_for("paused", 6) == 180  # 160 * 2 plafonné
    assert kr.interval_for("archive", 0) == 320


def test_next_box_lapse_et_caps():
    assert kr.next_box("active", 4, 0) == 0
    assert kr.next_box("active", 4, 1) == 4
    assert kr.next_box("active", 4, 2) == 5
    assert kr.next_box("active", 5, 3) == 6  # cap actif
    assert kr.next_box("paused", 5, 3) == 6
    assert kr.next_box("archive", 0, 3) == 2


# --- Sync ------------------------------------------------------------------


def test_sync_bootstrap_et_idempotence(tmp_path, parsed):
    path = tmp_path / "state.json"
    st = kr.load_state(path, TODAY)
    first = kr.sync_state(st, parsed, TODAY, git=False)
    assert len(first["added"]) == 7
    assert first["total"] == 7
    assert first["eligible"] == 6  # archive exclue

    neural = st["projects"]["neuraldbg"]
    assert neural["bucket"] == "active"
    assert neural["box"] == 0
    assert neural["next_due"] == TODAY.isoformat()  # bootstrap immédiat

    astral = st["projects"]["astral"]
    assert astral["bucket"] == "paused"
    assert astral["box"] == 2
    assert astral["next_due"] == (TODAY + timedelta(days=14)).isoformat()

    archive = st["projects"]["neural-again"]
    assert archive["bucket"] == "archive"
    assert archive["next_due"] == (TODAY + timedelta(days=320)).isoformat()

    assert st["projects"]["hermes"]["fixed"] == "monthly"
    assert st["projects"]["neuraldbg"]["fixed"] is None

    second = kr.sync_state(st, parsed, TODAY, git=False)
    assert second["added"] == []
    assert second["updated"] == []
    assert len(st["projects"]) == 7


def test_sync_reactivation_rend_immediatement_du(tmp_path, parsed):
    st = kr.load_state(tmp_path / "state.json", TODAY)
    kr.sync_state(st, parsed, TODAY, git=False)
    st["projects"]["astral"]["next_due"] = (TODAY + timedelta(days=60)).isoformat()

    reactivated = [dict(p) for p in parsed]
    for project in reactivated:
        if project["name"] == "Astral":
            project["status"] = "Actif"
    summary = kr.sync_state(st, reactivated, TODAY, git=False)

    assert "Astral" in summary["updated"]
    assert st["projects"]["astral"]["bucket"] == "active"
    assert st["projects"]["astral"]["next_due"] == TODAY.isoformat()


def test_sync_marque_les_orphelins(tmp_path, parsed):
    st = kr.load_state(tmp_path / "state.json", TODAY)
    kr.sync_state(st, parsed, TODAY, git=False)
    reduced = [p for p in parsed if p["name"] != "Vault"]
    summary = kr.sync_state(st, reduced, TODAY, git=False)
    assert summary["orphans"] == ["Vault"]
    assert st["projects"]["vault"]["orphan"] is True
    assert all(p["name"] != "Vault" for p in kr.due_projects(st, TODAY))


# --- Due -------------------------------------------------------------------


def test_due_exclut_archives_et_respecte_limit(state):
    due = kr.due_projects(state, TODAY)
    assert all(p["bucket"] != "archive" for p in due)
    assert len(kr.due_projects(state, TODAY, include_archives=True)) >= len(due)
    assert len(kr.due_projects(state, TODAY, limit=2)) == 2


def test_due_priorise_livrable_mensuel_puis_retard(state):
    state["projects"]["neuraldbg"]["next_due"] = (
        TODAY - timedelta(days=5)
    ).isoformat()
    state["projects"]["astral"]["next_due"] = (
        TODAY - timedelta(days=1)
    ).isoformat()
    state["projects"]["hermes"]["last_review"] = (
        TODAY - timedelta(days=40)
    ).isoformat()
    state["projects"]["hermes"]["next_due"] = (
        TODAY + timedelta(days=100)
    ).isoformat()
    state["projects"]["devdemeterdao"]["last_review"] = TODAY.isoformat()
    state["projects"]["devdemeterdao"]["next_due"] = (
        TODAY + timedelta(days=100)
    ).isoformat()

    due = kr.due_projects(state, TODAY)
    assert due[0]["name"] == "Hermes"
    assert due[0]["_reason"] == "livrable mensuel"
    assert due[0]["_overdue"] == 10
    assert due[1]["name"] == "NeuralDBG"
    assert due[1]["_overdue"] == 5


# --- Grade -----------------------------------------------------------------


def test_grade_replanifie_et_trace(state):
    event = kr.grade_project(state, "NeuralDBG", 2, TODAY)
    neural = state["projects"]["neuraldbg"]
    assert event["box_before"] == 0
    assert event["box_after"] == 1
    assert neural["last_review"] == TODAY.isoformat()
    assert neural["next_due"] == (TODAY + timedelta(days=3)).isoformat()
    assert neural["reviews"] == 1
    assert neural["streak"] == 1
    assert state["events"][-1]["grade"] == 2


def test_grade_zero_est_un_lapse(state):
    kr.grade_project(state, "NeuralDBG", 3, TODAY)
    event = kr.grade_project(state, "NeuralDBG", 0, TODAY)
    neural = state["projects"]["neuraldbg"]
    assert event["box_after"] == 0
    assert neural["lapses"] == 1
    assert neural["streak"] == 0
    assert neural["next_due"] == (TODAY + timedelta(days=1)).isoformat()


def test_grade_drift_compte_dans_le_kpi(state):
    kr.grade_project(
        state, "NeuralDBG", 1, TODAY, drift_note="le modèle n'est plus entraîné"
    )
    neural = state["projects"]["neuraldbg"]
    assert neural["drift_count"] == 1
    assert state["events"][-1]["drift"] is True
    assert "entraîné" in state["events"][-1]["note"]


def test_grade_livrable_mensuel_plafonne_a_30_jours(state):
    state["projects"]["devdemeterdao"]["box"] = 6
    kr.grade_project(state, "DevDemeterDAO", 3, TODAY)
    dev = state["projects"]["devdemeterdao"]
    assert dev["box"] == 6
    assert dev["interval_days"] == 160
    assert dev["next_due"] == (TODAY + timedelta(days=30)).isoformat()


def test_grade_projet_inconnu_est_explicite(state):
    with pytest.raises(kr.ReviewError, match="projet inconnu"):
        kr.grade_project(state, "Fantome", 2, TODAY)


def test_grade_archive_refuse(state):
    with pytest.raises(kr.ReviewError, match="archivé"):
        kr.grade_project(state, "Neural-Again", 2, TODAY)


# --- KPI -------------------------------------------------------------------


def test_stats_retention_drift_couverture(state):
    kr.grade_project(state, "NeuralDBG", 2, TODAY - timedelta(days=10))
    kr.grade_project(
        state, "NeuralDBG", 0, TODAY - timedelta(days=1), drift_note="drift X"
    )
    kr.grade_project(state, "Astral", 2, TODAY - timedelta(days=5))

    stats = kr.compute_stats(state, TODAY, window=30)
    assert stats["reviews_window"] == 3
    assert stats["retention"] == pytest.approx(2 / 3, abs=1e-3)
    assert stats["lapse_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert stats["drift_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert stats["coverage"] == pytest.approx(2 / 6, abs=1e-3)
    assert stats["coverage_active"] == pytest.approx(1 / 3, abs=1e-3)
    assert stats["recent_drift"][0]["project"] == "NeuralDBG"
    assert stats["top_lapses"][0]["name"] == "NeuralDBG"


def test_stats_fenetre_exclut_les_vieux_evenements(state):
    kr.grade_project(state, "NeuralDBG", 2, TODAY - timedelta(days=90))
    stats = kr.compute_stats(state, TODAY, window=30)
    assert stats["reviews_window"] == 0
    assert stats["retention"] == 0.0


def test_digest_contient_file_et_kpi(state):
    text = kr.digest_markdown(state, TODAY)
    assert "Revue espacée" in text
    assert "File du jour" in text
    assert "Couverture" in text
    assert "Hermes" in text


# --- Cartes ----------------------------------------------------------------


def test_card_creee_une_seule_fois_et_jamais_ecrasee(tmp_path, state):
    path, created = kr.ensure_card(tmp_path, state["projects"]["neuraldbg"])
    assert created is True
    assert path.exists()
    assert "Réponds **de mémoire**" in path.read_text(encoding="utf-8")

    path.write_text(path.read_text(encoding="utf-8") + "\nCUSTOM\n", encoding="utf-8")
    again, created_again = kr.ensure_card(tmp_path, state["projects"]["neuraldbg"])
    assert created_again is False
    assert again == path
    assert "CUSTOM" in again.read_text(encoding="utf-8")


# --- État ------------------------------------------------------------------


def test_state_roundtrip_atomique(tmp_path, state):
    path = tmp_path / "state.json"
    kr.save_state(path, state, TODAY)
    reloaded = kr.load_state(path, TODAY)
    assert set(reloaded["projects"]) == set(state["projects"])
    assert reloaded["updated"] == TODAY.isoformat()
    assert list(tmp_path.glob(".review-*.tmp")) == []


def test_state_corrompu_est_une_erreur_explicite(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{ pas du json", encoding="utf-8")
    with pytest.raises(kr.ReviewError, match="illisible"):
        kr.load_state(path, TODAY)


def test_state_dir_hors_home_refuse():
    with pytest.raises(kr.ReviewError, match="refusé"):
        kr.resolve_state_dir("/etc/kuro-review")


# --- CLI -------------------------------------------------------------------


def test_cli_sync_grade_due(tmp_path, epingle, capsys):
    state_dir = tmp_path / "state"
    common = ["--state-dir", str(state_dir), "--epingle", str(epingle)]

    assert kr.main(common + ["sync", "--apply", "--no-git"]) == 0
    assert "7 projets" in capsys.readouterr().out

    assert kr.main(common + ["grade", "NeuralDBG", "2"]) == 0
    out = capsys.readouterr().out
    assert "boîte 0 → 1" in out

    assert kr.main(common + ["due", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert isinstance(payload, list)
    assert all("name" in row for row in payload)
