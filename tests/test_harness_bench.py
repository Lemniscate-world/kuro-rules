"""Tests de la bench cross-harness (evals/harness_bench.py, Harness Scaling Kuro).

Hermetique : les configs sont validees en lecture seule, l'evaluateur fige
n'est jamais modifie (le runner ne fait que l'appeler).

Verifie :
- OA(18, 3^5, 2) : 18 configs, chaque niveau 6x/axe, chaque paire 2x/paire d'axes
- assignment K=2 : anchors distincts, distances 1-2/2, paires valides
- black-box : 3 harnesses externes jamais vus en training
- runner : rapport genere, Pass@1 calcule, verrou respecte
- controls : Repeat-2 / Random / N=243 mesures (pas juste documentes)
"""

import itertools
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "evals"))

import harness_bench  # noqa: E402
import eval_rules  # noqa: E402

CONFIGS_DIR = ROOT / "evals" / "harness_configs"


def load(name: str) -> dict:
    return json.loads((CONFIGS_DIR / name).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- OA design

def test_oa_has_18_configs():
    oa = load("orthogonal_18.json")
    assert len(oa["configs"]) == 18


def test_oa_unique():
    oa = load("orthogonal_18.json")
    axes_tuples = [tuple(c["axes"]) for c in oa["configs"]]
    assert len(set(axes_tuples)) == 18


def test_oa_per_axis_balance():
    """Chaque niveau apparait exactement 6 fois par axe (18/3)."""
    oa = load("orthogonal_18.json")
    for axis in range(5):
        counts = Counter(c["axes"][axis] for c in oa["configs"])
        assert counts == {0: 6, 1: 6, 2: 6}, f"axe {axis}: {counts}"


def test_oa_pairwise_balance():
    """Chaque paire de niveaux (9 combos) apparait 2x pour chaque paire d'axes."""
    oa = load("orthogonal_18.json")
    for a, b in itertools.combinations(range(5), 2):
        counts = Counter((c["axes"][a], c["axes"][b]) for c in oa["configs"])
        assert len(counts) == 9, f"paire {a},{b}: {len(counts)} combos"
        assert set(counts.values()) == {2}, f"paire {a},{b}: {dict(counts)}"


def test_axes_has_5_factors_3_levels():
    axes = load("axes.json")
    assert set(axes["axes"].keys()) == {"A", "B", "C", "D", "E"}
    for ax in axes["axes"].values():
        assert set(ax["levels"].keys()) == {"0", "1", "2"}


def test_axes_files_exist():
    axes = load("axes.json")
    for ax in axes["axes"].values():
        for lvl in ax["levels"].values():
            p = ROOT / lvl["file"]
            assert p.exists(), f"{lvl['file']} manquant"


# ------------------------------------------------------- assignment K=2

def test_assignment_k2():
    assign = load("assignment_k2.json")
    assert assign["K"] == 2
    pairs = assign["assignments"]
    assert len(pairs) >= 10
    # anchors parmi les configs avec un vrai voisin a distance 2
    oa = {c["id"]: c for c in load("orthogonal_18.json")["configs"]}
    anchors = {a["anchor"] for a in pairs}
    assert anchors <= {"cfg01", "cfg02", "cfg07", "cfg08", "cfg10", "cfg11", "cfg12", "cfg13"}


def test_assignment_distances_local():
    """Distance de Hamming du voisin = 2 (plus proche reelle dans l'OA).

    Dans un OA(18, 3^5, 2) parfait, les distances intra-OA vont de 2 a 5.
    Les paires locality-aware sont celles a distance minimale (2) — 9 paires.
    """
    oa = {c["id"]: c for c in load("orthogonal_18.json")["configs"]}
    assign = load("assignment_k2.json")
    for a in assign["assignments"]:
        anchor_axes = oa[a["anchor"]]["axes"]
        neighbor_axes = oa[a["pair"][1]]["axes"]
        dist = harness_bench.hamming(anchor_axes, neighbor_axes)
        assert dist == 2, f"{a['task_id']}: dist={dist}"
        assert a["distances"][1] == dist


# -------------------------------------------------------------- black-box

def test_blackbox_three_unseen():
    bb = load("blackbox_bench.json")
    harnesses = bb["external_harnesses"]
    assert len(harnesses) == 3
    for h in harnesses:
        assert h["seen_in_training"] is False
        assert h["held_out_from"] == "orthogonal_18.json"
    ids = {h["id"] for h in harnesses}
    assert ids == {"blackbox_claude_code", "blackbox_gemini_cli", "blackbox_cursor"}


def test_blackbox_files_exist():
    bb = load("blackbox_bench.json")
    for h in bb["external_harnesses"]:
        assert (ROOT / h["file"]).exists()


# ------------------------------------------------------------------- runner

def test_hamming():
    assert harness_bench.hamming([0, 0, 0, 0, 0], [0, 0, 0, 0, 0]) == 0
    assert harness_bench.hamming([0, 0, 0, 0, 0], [1, 0, 0, 0, 0]) == 1
    assert harness_bench.hamming([0, 1, 2, 0, 1], [2, 0, 1, 2, 0]) == 5


def test_lock_ok():
    lock = harness_bench.check_lock()
    assert lock["eval_sha256"] == eval_rules.eval_sha256()


def test_build_report_shape():
    report = harness_bench.build_report(tasks=3)
    assert report["evaluator_locked"] is True
    assert "in_space" in report and "black_box" in report
    s = report["in_space"]["summary"]
    assert s["total"] == 6  # 3 taches x K=2
    assert 0.0 <= s["pass_at_1"] <= 1.0
    assert set(s["by_config"].keys()) <= {f"cfg{i:02d}" for i in range(18)}
    assert set(s["by_axis"].keys()) == {"A", "B", "C", "D", "E"}
    # black-box : 3 harnesses x 10 checks
    for h in report["black_box"]["harnesses"]:
        assert h["summary"]["total"] == 10
        assert h["seen_in_training"] is False
    # controls mesures
    ctrl = report["controls"]
    assert set(ctrl.keys()) == {"repeat_2", "random_assignment", "n_243"}
    for name, v in ctrl.items():
        assert v["pass_at_1"] is not None
        assert 0.0 <= v["pass_at_1"] <= 1.0
        assert isinstance(v["beats_k2"], float)
    # K=2 est au moins egal aux controles sur le repo sain (proxy 100%)
    assert ctrl["repeat_2"]["pass_at_1"] == s["pass_at_1"]
    assert ctrl["random_assignment"]["pass_at_1"] == s["pass_at_1"]
    assert ctrl["n_243"]["total"] == 3 * 243


def test_build_report_tasks_limit():
    report = harness_bench.build_report(tasks=1)
    assert report["in_space"]["summary"]["total"] == 2


def test_main_writes_report(tmp_path, monkeypatch):
    out = tmp_path / "report.json"
    monkeypatch.setattr(harness_bench, "DEFAULT_REPORT", out)
    assert harness_bench.main([]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["evaluator"]["pass_rate"] == 1.0
    assert data["in_space"]["summary"]["pass_at_1"] >= 0.0


def test_main_check_passes(tmp_path):
    """Le repo reel est sain -> --check passe (Pass@1=100% proxy deterministe)."""
    out = tmp_path / "r.json"
    assert harness_bench.main(["--check", "--report", str(out)]) == 0


def test_main_in_space_only(tmp_path):
    out = tmp_path / "r.json"
    assert harness_bench.main(["--in-space-only", "--report", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "in_space" in data
    assert "black_box" not in data


def test_main_blackbox_only(tmp_path):
    out = tmp_path / "r.json"
    assert harness_bench.main(["--blackbox-only", "--report", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "black_box" in data
    assert "in_space" not in data


def test_build_report_skip_controls():
    report = harness_bench.build_report(tasks=1, skip_controls=True)
    assert report["controls"] == {"skipped": True, "note": "skip-controls : in-space seul (provider subprocess, budget LLM borne)"}
    assert report["conclusion"]["organized_diversity_wins"] is None


def test_main_skip_controls(tmp_path):
    out = tmp_path / "r.json"
    assert harness_bench.main(["--skip-controls", "--report", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["controls"].get("skipped") is True


# -------------------------------------------------------------- controls

def _fake_eval_summary(ok_map: dict[str, bool]) -> dict:
    """Fausse sortie d'evaluateur pour tester la discrimination des controles."""
    return {"checks": [{"id": cid, "ok": ok} for cid, ok in ok_map.items()]}


def test_controls_discriminate_on_broken_check():
    """Si un check casse, les controles doivent diverger de facon coherente.

    Ici on mute index_in_sync -> FAIL en synthese : run_* doivent reflecter
    le FAIL (pass_at_1 < 1.0) et les deltas doivent rester coherents.
    """
    oa = {c["id"]: c for c in load("orthogonal_18.json")["configs"]}
    assign = load("assignment_k2.json")["assignments"][:3]
    # repo casse : index_in_sync FAIL
    ok_map = {cid: (cid != "index_in_sync") for cid, _fn in eval_rules.CHECKS}
    check_by_id = {cid: {"ok": ok} for cid, ok in ok_map.items()}
    k2 = harness_bench.run_assignment_k2(assign, oa, check_by_id)
    rep = harness_bench.run_repeat2(assign, oa, check_by_id)
    rnd = harness_bench.run_random_assignment(assign, oa, check_by_id, seed=2610)
    n243 = harness_bench.run_n243(assign, oa, check_by_id, limit=20)
    for results in (k2, rep, rnd, n243):
        s = harness_bench.summarize(results, oa)
        # au moins une tache mappe sur index_in_sync -> pass_at_1 < 1.0
        assert s["pass_at_1"] < 1.0
        assert s["passed"] < s["total"]


def test_repeat2_same_total_as_k2():
    oa = {c["id"]: c for c in load("orthogonal_18.json")["configs"]}
    assign = load("assignment_k2.json")["assignments"]
    ok_map = {cid: True for cid, _fn in eval_rules.CHECKS}
    check_by_id = {cid: {"ok": ok} for cid, ok in ok_map.items()}
    k2 = harness_bench.run_assignment_k2(assign, oa, check_by_id)
    rep = harness_bench.run_repeat2(assign, oa, check_by_id)
    assert len(k2) == len(assign) * 2
    assert len(rep) == len(assign) * 2
    # Repeat-2 : les 2 steps partagent le meme config_id
    for i in range(0, len(rep), 2):
        assert rep[i]["config_id"] == rep[i + 1]["config_id"]
        assert rep[i]["config_id"] == assign[i // 2]["anchor"]


def test_random_assignment_reproducible():
    oa = {c["id"]: c for c in load("orthogonal_18.json")["configs"]}
    assign = load("assignment_k2.json")["assignments"]
    ok_map = {cid: True for cid, _fn in eval_rules.CHECKS}
    check_by_id = {cid: {"ok": ok} for cid, ok in ok_map.items()}
    a = harness_bench.run_random_assignment(assign, oa, check_by_id, seed=2610)
    b = harness_bench.run_random_assignment(assign, oa, check_by_id, seed=2610)
    assert [r["config_id"] for r in a] == [r["config_id"] for r in b]
    # seed different -> paires differentes (au moins une)
    c = harness_bench.run_random_assignment(assign, oa, check_by_id, seed=999)
    assert [r["config_id"] for r in a] != [r["config_id"] for r in c] or len(a) == 0


def test_n243_covers_full_factorial():
    oa = {c["id"]: c for c in load("orthogonal_18.json")["configs"]}
    assign = load("assignment_k2.json")["assignments"][:1]
    ok_map = {cid: True for cid, _fn in eval_rules.CHECKS}
    check_by_id = {cid: {"ok": ok} for cid, ok in ok_map.items()}
    results = harness_bench.run_n243(assign, oa, check_by_id, limit=None)
    # 1 tache x 243 = 243 resultats, tous pass
    assert len(results) == 243
    s = harness_bench.summarize(results)
    assert s["total"] == 243 and s["pass_at_1"] == 1.0


def test_task_to_check_mapping():
    assert harness_bench.task_to_check("eval_rules_index_sync") == "index_in_sync"
    assert harness_bench.task_to_check("eval_rules_utf8") == "utf8_rules"
    assert harness_bench.task_to_check("eval_posts_lint") == "checklist_mandatory_listed"
    assert harness_bench.task_to_check("metadata_valid") == "metadata_valid"
    assert harness_bench.task_to_check("rule_hygiene") == "rule_files_hygiene"
    assert harness_bench.task_to_check("session_summary") == "session_summary_exists"
    assert harness_bench.task_to_check("gitignore_sensitive") == "gitignore_sensitive"
    assert harness_bench.task_to_check("unknown_task") == "index_in_sync"
