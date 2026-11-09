#!/usr/bin/env python3
"""Rollout provider + registre de trajectoires (Harness Scaling Kuro).

Le papier (arXiv:2610.29458) entraine une politique par reinforcement
learning a travers le harness : un rollout = (tache, harness, trajectoire
d'outils/observations, reward). Ici :

- le rollout propose une trajectoire d'agent (actions + outils + observations) ;
- le reward est juge UNIQUEMENT par l'evaluateur fige eval_rules.py
  (jamais par un judge LLM, jamais par le provider lui-meme) ;
- la trajectoire est journalisee en JSONL append-only dans
  evals/harness_trajectories/trajectories.jsonl pour reproduction.

Providers :
  - simulated : heuristique deterministe, config-aware (sans LLM, hors reseau).
    La fragilite par axe (A1 stub, D2 lite, C2 tronque...) decroit la
    proba de succes. Ce n'est PAS un LLM : c'est un stand-in testable.
  - subprocess : commande locale configuree par HARNESS_LLM_CMD (template
    avec {task_id} {cfg_id} {axes}). Aucun reseau par defaut : l'utilisateur
    branche son CLI local. Timeout borne, sortie analysee en JSON restrictif.
  - replay : rejoue le registre (relit trajectories.jsonl).

Usage (via harness_bench.py) :
  python evals/harness_bench.py --rollout-provider simulated --trajectory-log
  python evals/harness_bench.py --rollout-provider subprocess --tasks 2
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "evals"))

from kuro_paths import confine_arg  # noqa: E402

TRAJ_DIR = ROOT / "evals" / "harness_trajectories"
TRAJ_FILE = TRAJ_DIR / "trajectories.jsonl"
SCHEMA_FILE = TRAJ_DIR / "schema.json"

# Fragilite simulee par axe (visible, versionnee, PAS un LLM) : A1 stub
# manque d'index, D2 lite manque de regles compressees, C2 tronque perd
# des details, B2 noms differents. Le reste est robuste. Sommes gardees
# < 1.0 pour que simulated ne rende jamais Pass@1 = 0.
AXIS_FAIL_P = {
    "A": {0: 0.00, 1: 0.08, 2: 0.02},
    "B": {0: 0.00, 1: 0.02, 2: 0.03},
    "C": {0: 0.00, 1: 0.02, 2: 0.05},
    "D": {0: 0.00, 1: 0.02, 2: 0.10},
    "E": {0: 0.02, 1: 0.03, 2: 0.02},
}
AXES = ["A", "B", "C", "D", "E"]


def traj_id(task_id: str, cfg_id: str, variant: str, seed: int) -> str:
    raw = f"{task_id}|{cfg_id}|{variant}|{seed}".encode()
    return "traj_" + hashlib.sha256(raw).hexdigest()[:12]


def simulated_success(task_id: str, cfg_axes: list[int], seed: int) -> bool:
    """Succes simule : succes de base * fragilite config * aleatoire stable.

    base = 1.0 sur repo sain (l'evaluateur juge apres) ; fragilite = sum
    des penalites par axe. Aleatoire seed stable (hashlib, pas hash() python
    randomise par PYTHONHASHSEED) par (task, config) pour reproductibilite."""
    raw = f"{task_id}|{tuple(cfg_axes)}|{seed}".encode()
    stable = int.from_bytes(hashlib.sha256(raw).digest()[:4], "big")
    rng = random.Random(stable)
    frag = sum(AXIS_FAIL_P[AXES[i]][cfg_axes[i]] for i in range(5))
    frag = min(frag, 0.55)
    return rng.random() >= frag


def build_simulated_trajectory(task_id: str, cfg_id: str, cfg_axes: list[int],
                               variant: str, seed: int, success: bool) -> dict:
    """Trajectoire d'agent lisible pour inspection humaine / CI.

    steps : [outil appele -> observation -> raisonnement]. Les outils et
    observations suivent l'axe B/C de la config (view_file / MCP / direct,
    markdown / JSON / tronque) pour que la variation soit visible."""
    tid = traj_id(task_id, cfg_id, variant, seed)
    a, b, c, d, e = cfg_axes
    tool = ["view_file", "search_graph", "read"][b] if b < 3 else "read"
    obs = {
        0: f"MD brut: @{task_id} (pas de metadonnees)",
        1: f'JSON: {{"check":"index_in_sync","ok":{str(success).lower()}}}',
        2: f"tronque: metriques uniquement, detail ignore ({'ok' if success else 'ko'})",
    }[c]
    prompt = ["AGENTS.md complet", "stub universel", "pack budgete"][a]
    ctx = ["full", "index+R1", "lite"][d]
    wf = ["mom-gate", "babysit", "pipeline"][e]
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    steps = [
        {"step": 0, "tool": tool, "args": {"path": "rules/"},
         "observation": obs, "thought": f"prompt={prompt} ctx={ctx} wf={wf}"},
        {"step": 1, "tool": tool, "args": {"path": f"tasks/{task_id}"},
         "observation": obs, "thought": "tache appliquee dans ce harness"},
        {"step": 2, "tool": "submit", "args": {},
         "observation": f"trajectoire soumise success={success}", "thought": "fin"},
    ]
    return {
        "traj_id": tid,
        "task_id": task_id,
        "config_id": cfg_id,
        "axes": list(cfg_axes),
        "variant": variant,
        "seed": seed,
        "provider": "simulated",
        "generated_at": now,
        "steps": steps,
        "final_text": f"[{cfg_id}] {task_id} {'OK' if success else 'KO'} (simule)",
        "predicted_success": bool(success),
    }


class Env:
    """Contexte minimal passe aux providers (replay: lecture seule)."""

    def __init__(self, check_by_id: dict, oa_configs: dict[str, dict]):
        self.check_by_id = check_by_id
        self.oa_configs = oa_configs


class SimulatedProvider:
    """Heuristique config-aware deterministe. Ne touche jamais a
    eval_rules.py : le succes simule est ENSUITE juge par eval_one()."""

    name = "simulated"

    def rollout(self, task_id: str, cfg_id: str, variant: str, seed: int,
                check_by_id: dict) -> tuple[bool, dict]:
        import harness_bench  # import paresse : evite le cycle

        cfg = self._lookup(cfg_id)
        cfg_axes = cfg["axes"] if cfg else [0, 0, 0, 0, 0]
        base_ok = harness_bench.eval_one(task_id, check_by_id)
        sim_ok = simulated_success(task_id, cfg_axes, seed) if base_ok else False
        traj = build_simulated_trajectory(task_id, cfg_id, cfg_axes, variant, seed, sim_ok)
        # reward = sim_ok ET jugement fige (base_ok deja inclus)
        return bool(sim_ok and base_ok), traj

    def _lookup(self, cfg_id: str) -> dict | None:
        # lue depuis OA si chargee globalement, sinon vide
        oa = getattr(SimulatedProvider, "_oa_configs", {})
        return oa.get(cfg_id) if isinstance(oa, dict) else None


# injection lazy de oa_configs pour SimulatedProvider
SimulatedProvider._oa_configs = {}


class SubprocessProvider:
    """Provider CLI local : HARNESS_LLM_CMD.

    Template python str.format sur un JSON d'entree {"task_id","cfg_id",
    "axes","variant"} ecrit sur stdin, sortie lue sur stdout comme JSON
    restrictif {"success": bool, "trajectory": {...}}. Timeout 120s.
    Aucun reseau : c'est la commande de l'utilisateur qui parle au reseau,
    pas ce module.
    """

    name = "subprocess"

    def __init__(self, cmd_template: str | None = None, timeout: int = 120):
        self.cmd_template = cmd_template or os.environ.get("HARNESS_LLM_CMD") or ""
        self.timeout = timeout

    def rollout(self, task_id: str, cfg_id: str, variant: str, seed: int,
                check_by_id: dict) -> tuple[bool, dict]:
        if not self.cmd_template:
            raise SystemExit(
                "[rollout] SubprocessProvider : HARNESS_LLM_CMD manquant. "
                "Ex: HARNESS_LLM_CMD='python mon_agent.py {task_id} {cfg_id}'")
        cfg = getattr(SimulatedProvider, "_oa_configs", {}).get(cfg_id, {})
        cfg_axes = cfg.get("axes", [0, 0, 0, 0, 0])
        payload = json.dumps({"task_id": task_id, "cfg_id": cfg_id,
                              "axes": list(cfg_axes), "variant": variant,
                              "seed": seed}, ensure_ascii=False)
        cmd = self.cmd_template.format(task_id=task_id, cfg_id=cfg_id,
                                       axes=" ".join(str(x) for x in cfg_axes))
        try:
            # shell=True : chemins Windows avec espaces/backslashes
            # (HARNESS_LLM_CMD est une commande utilisateur, pas LLM).
            proc = subprocess.run(cmd, input=payload, capture_output=True,
                                  text=True, timeout=self.timeout, shell=True)
        except subprocess.TimeoutExpired:
            raise SystemExit(f"[rollout] SubprocessProvider timeout ({self.timeout}s) pour {task_id}")
        if proc.returncode != 0:
            raise SystemExit(f"[rollout] SubprocessProvider exit {proc.returncode} : {proc.stderr[:500]}")
        try:
            data = json.loads(proc.stdout)
            success = bool(data["success"])
            traj = data.get("trajectory") or {}
        except (ValueError, KeyError) as exc:
            raise SystemExit(f"[rollout] SubprocessProvider : sortie inattendue ({exc!r}) : {proc.stdout[:500]}")
        traj = {"traj_id": traj_id(task_id, cfg_id, variant, seed),
                "task_id": task_id, "config_id": cfg_id, "axes": list(cfg_axes),
                "variant": variant, "seed": seed, "provider": "subprocess",
                "steps": traj.get("steps", []),
                "final_text": traj.get("final_text", str(success)),
                "predicted_success": success}
        # reward juge par l'evaluateur fige, pas par le provider
        import harness_bench
        frozen = harness_bench.eval_one(task_id, check_by_id)
        return bool(success and frozen), traj


class ReplayProvider:
    """Rejoue le registre : chaque trajectoire journalisee est relue."""

    name = "replay"

    def __init__(self, path: Path = TRAJ_FILE):
        self.path = path

    def rollout(self, task_id: str, cfg_id: str, variant: str, seed: int,
                check_by_id: dict) -> tuple[bool, dict]:
        import harness_bench

        replay = read_trajectories(self.path)
        for t in replay:
            if t.get("task_id") == task_id and t.get("config_id") == cfg_id:
                frozen = harness_bench.eval_one(task_id, check_by_id)
                return bool(t.get("predicted_success") and frozen), t
        # pas de replay : fallback simule pour que la bench ne casse pas
        cfg = getattr(SimulatedProvider, "_oa_configs", {}).get(cfg_id, {})
        cfg_axes = cfg.get("axes", [0, 0, 0, 0, 0])
        base_ok = harness_bench.eval_one(task_id, check_by_id)
        sim_ok = simulated_success(task_id, cfg_axes, seed) if base_ok else False
        traj = build_simulated_trajectory(task_id, cfg_id, cfg_axes, variant, seed, sim_ok)
        traj["provider"] = "replay+simulated"
        return bool(sim_ok and base_ok), traj


def write_trajectory(traj: dict, path: Path | None = None) -> Path:
    p = confine_arg(str(path) if path else str(TRAJ_FILE),
                    [ROOT, Path(tempfile.gettempdir()).resolve()])
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(traj, ensure_ascii=False) + "\n")
    return p


def read_trajectories(path: Path | None = None) -> list[dict]:
    p = confine_arg(str(path) if path else str(TRAJ_FILE),
                    [ROOT, Path(tempfile.gettempdir()).resolve()])
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def get_provider(name: str, oa_configs: dict[str, dict] | None = None) -> Any:
    """Fabrique simple, sans registre de plugin (stdlib only)."""
    if oa_configs is not None:
        SimulatedProvider._oa_configs = oa_configs
    if name == "simulated":
        return SimulatedProvider()
    if name == "subprocess":
        return SubprocessProvider()
    if name == "replay":
        return ReplayProvider()
    if name in ("off", "none", ""):
        return None
    raise SystemExit(f"[rollout] provider inconnu : {name} (simulated|subprocess|replay|off)")
