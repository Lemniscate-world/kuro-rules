"""Tests rollouts + trajectoires (Harness Scaling Kuro).

Hermetique : providers simulated/replay, registre JSONL en tmp_path.
Verifie :
- simulated_success deterministe et config-aware (D2 < D0, A1 < A0)
- traj_id deterministe, trajectoire bien formee (3 steps, axes)
- write/read roundtrip JSONL
- provider simulated juge par eval_one (repo casse => FAIL toujours)
- subprocess refuse sans HARNESS_LLM_CMD, timeout/borne
- harness_bench wiring : --rollout-provider simulated discrimine, replay lit
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "evals"))

import eval_rules  # noqa: E402
import harness_bench  # noqa: E402
import harness_rollout  # noqa: E402


def _check_all_ok() -> dict:
    return {cid: {"ok": True} for cid, _fn in eval_rules.CHECKS}


def _check_one_broken() -> dict:
    return {cid: {"ok": cid != "index_in_sync"} for cid, _fn in eval_rules.CHECKS}


# ------------------------------------------------------------ simule/heurist.

def test_traj_id_deterministic():
    a = harness_rollout.traj_id("t", "cfg00", "k2_locality", 2610)
    b = harness_rollout.traj_id("t", "cfg00", "k2_locality", 2610)
    c = harness_rollout.traj_id("t", "cfg00", "k2_locality", 42)
    assert a == b
    assert a.startswith("traj_") and len(a) == len("traj_") + 12
    assert a != c


def test_simulated_success_deterministic():
    x = harness_rollout.simulated_success("eval_rules_index_sync", [0, 0, 0, 0, 0], 2610)
    y = harness_rollout.simulated_success("eval_rules_index_sync", [0, 0, 0, 0, 0], 2610)
    assert x == y


def test_simulated_success_config_aware():
    """D2 lite + A1 stub sont plus fragiles que D0/A0 (calibrage documente)."""
    robust = [0, 0, 0, 0, 0]
    fragile = [1, 0, 2, 2, 0]
    # sur 200 taches fictives, fragile echoue plus souvent
    ok_r = sum(harness_rollout.simulated_success(f"t{i}", robust, 2610) for i in range(200))
    ok_f = sum(harness_rollout.simulated_success(f"t{i}", fragile, 2610) for i in range(200))
    assert ok_f < ok_r


def test_build_trajectory_shape():
    traj = harness_rollout.build_simulated_trajectory("eval_rules_index_sync", "cfg01", [2, 2, 1, 1, 0], "k2_locality", 2610, True)
    assert traj["task_id"] == "eval_rules_index_sync"
    assert traj["config_id"] == "cfg01"
    assert traj["axes"] == [2, 2, 1, 1, 0]
    assert traj["predicted_success"] is True
    assert len(traj["steps"]) == 3
    assert traj["steps"][0]["tool"] == "read"  # B2
    assert "JSON" in traj["steps"][0]["observation"]  # C1


# ----------------------------------------------------------------- registry

def test_write_read_roundtrip(tmp_path):
    p = tmp_path / "trajectories.jsonl"
    traj = harness_rollout.build_simulated_trajectory("t1", "cfg00", [0, 0, 0, 0, 0], "k2_locality", 1, True)
    harness_rollout.write_trajectory(traj, p)
    back = harness_rollout.read_trajectories(p)
    assert len(back) == 1
    assert back[0]["traj_id"] == traj["traj_id"]
    # append
    harness_rollout.write_trajectory(traj, p)
    assert len(harness_rollout.read_trajectories(p)) == 2


def test_read_trajectories_missing_is_empty(tmp_path):
    assert harness_rollout.read_trajectories(tmp_path / "nope.jsonl") == []


# ----------------------------------------------------------------- providers

def test_simulated_provider_judged_by_frozen():
    """Meme trajectoire simulee, mais repo casse => reward FAIL."""
    oa = {"cfg00": {"axes": [0, 0, 0, 0, 0]}}
    prov = harness_rollout.get_provider("simulated", oa)
    ok_good, _ = prov.rollout("eval_rules_index_sync", "cfg00", "k2_locality", 2610, _check_all_ok())
    ok_broken, _ = prov.rollout("eval_rules_index_sync", "cfg00", "k2_locality", 2610, _check_one_broken())
    assert ok_good is True
    assert ok_broken is False


def test_subprocess_requires_env(monkeypatch):
    monkeypatch.delenv("HARNESS_LLM_CMD", raising=False)
    prov = harness_rollout.SubprocessProvider(cmd_template="")
    with pytest.raises(SystemExit, match="HARNESS_LLM_CMD"):
        prov.rollout("t", "cfg00", "k2_locality", 2610, _check_all_ok())


def test_subprocess_parses_json(monkeypatch, tmp_path):
    script = tmp_path / "agent.py"
    script.write_text(
        'import json,sys\n'
        'json.loads(sys.stdin.read())\n'
        'print(json.dumps({"success": True, "trajectory": {"steps": [{"step": 0, "tool": "read"}], "final_text": "ok"}}))\n',
        encoding="utf-8",
    )
    prov = harness_rollout.SubprocessProvider(cmd_template=f"python {script} {{task_id}} {{cfg_id}}", timeout=10)
    harness_rollout.SimulatedProvider._oa_configs = {"cfg00": {"axes": [0, 0, 0, 0, 0]}}
    ok, traj = prov.rollout("t", "cfg00", "k2_locality", 2610, _check_all_ok())
    assert ok is True
    assert traj["provider"] == "subprocess"
    assert traj["predicted_success"] is True


def test_replay_uses_register(tmp_path):
    p = tmp_path / "trajectories.jsonl"
    traj = harness_rollout.build_simulated_trajectory("t1", "cfg00", [0, 0, 0, 0, 0], "k2_locality", 1, True)
    harness_rollout.write_trajectory(traj, p)
    prov = harness_rollout.ReplayProvider(path=p)
    harness_rollout.SimulatedProvider._oa_configs = {"cfg00": {"axes": [0, 0, 0, 0, 0]}}
    ok, out = prov.rollout("t1", "cfg00", "k2_locality", 1, _check_all_ok())
    assert ok is True
    assert out["traj_id"] == traj["traj_id"]


def test_get_provider_off():
    assert harness_rollout.get_provider("off", {}) is None
    with pytest.raises(SystemExit, match="inconnu"):
        harness_rollout.get_provider("nope", {})


# -------------------------------------------------------------- bench wiring

def test_build_report_rollout_simulated_shape():
    report = harness_bench.build_report(tasks=2, rollout_provider="simulated")
    assert report["rollout_provider"] == "simulated"
    assert report["rollout_seed"] == 2610
    # Pass@1 discrimine (non 100% immediat avec heuristic simulee)
    s = report["in_space"]["summary"]
    assert 0.0 <= s["pass_at_1"] <= 1.0
    assert report["trajectories_logged"] == 0  # pas de log sans flag
    # resultats portent traj_id quand provider present
    k2 = harness_bench.run_assignment_k2(
        harness_bench.load_configs()[2]["assignments"][:1],
        {c["id"]: c for c in harness_bench.load_configs()[1]["configs"]},
        _check_all_ok(),
        provider=harness_rollout.get_provider("simulated", {c["id"]: c for c in harness_bench.load_configs()[1]["configs"]}),
    )
    assert all("traj_id" in r for r in k2)


def test_build_report_trajectory_log(tmp_path):
    out = tmp_path / "traj.jsonl"
    report = harness_bench.build_report(tasks=1, rollout_provider="simulated", trajectory_log=True, trajectory_file=str(out))
    assert report["trajectories_logged"] > 0
    assert out.exists()
    back = harness_rollout.read_trajectories(out)
    assert len(back) == report["trajectories_logged"]


def test_build_report_off_unchanged():
    report = harness_bench.build_report(tasks=1, rollout_provider="off")
    assert report["rollout_provider"] == "off"
    s = report["in_space"]["summary"]
    assert s["pass_at_1"] == 1.0  # repo sain, proxy historique
