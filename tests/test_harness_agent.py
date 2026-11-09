"""Tests de l'agent subprocess Harness Scaling (scripts/harness_agent.py).

Hermetique : mode local (HARNESS_AGENT_USE_LLM != 1, hors reseau).
Verifie :
- contrat JSON stdin -> stdout {"success", "trajectory"}
- outils/steps alignes sur les axes B/C
- stochastique absent (deterministe par task+config+seed)
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT / "scripts" / "harness_agent.py"


def _run_agent(payload: dict, env_extra: dict | None = None) -> dict:
    import os

    env = dict(os.environ)
    env["HARNESS_AGENT_USE_LLM"] = "0"
    if env_extra:
        env.update(env_extra)
    proc = subprocess.run(
        [sys.executable, str(AGENT)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr[:500]
    assert proc.stdout.strip(), "agent sans sortie"
    return json.loads(proc.stdout)


def test_agent_contract():
    out = _run_agent({"task_id": "eval_rules_index_sync", "cfg_id": "cfg01",
                      "axes": [2, 2, 1, 1, 0], "variant": "k2_locality", "seed": 2610})
    assert "success" in out and isinstance(out["success"], bool)
    traj = out["trajectory"]
    assert "steps" in traj and "final_text" in traj
    assert len(traj["steps"]) == 3
    assert traj["steps"][0]["tool"] == "read"  # B2
    assert "cfg01" in traj["final_text"]


def test_agent_axes_reflect_observation():
    # C1 = JSON structure
    out = _run_agent({"task_id": "t", "cfg_id": "cfg01", "axes": [2, 2, 1, 1, 0],
                      "variant": "k2_locality", "seed": 2610})
    assert out["trajectory"]["steps"][0]["tool"] == "read"
    # B0 = view_file
    out0 = _run_agent({"task_id": "t", "cfg_id": "cfg02", "axes": [2, 0, 2, 2, 1],
                       "variant": "k2_locality", "seed": 2610})
    assert out0["trajectory"]["steps"][0]["tool"] == "view_file"


def test_agent_deterministic():
    payload = {"task_id": "t1", "cfg_id": "cfg00", "axes": [0, 0, 0, 0, 0],
               "variant": "k2_locality", "seed": 2610}
    a = _run_agent(payload)
    b = _run_agent(payload)
    assert a["success"] == b["success"]


def test_agent_invalid_stdin_fails_loud():
    import os

    env = dict(os.environ)
    env["HARNESS_AGENT_USE_LLM"] = "0"
    proc = subprocess.run([sys.executable, str(AGENT)], input="pas du json",
                          capture_output=True, text=True, env=env, timeout=30)
    assert proc.returncode != 0
