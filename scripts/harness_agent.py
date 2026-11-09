#!/usr/bin/env python3
"""Agent subprocess Harness Scaling — vrai runner local (HARNESS_LLM_CMD).

Contrat (subprocess provider, evals/harness_rollout.py) :
  ENTREE  stdin JSON {"task_id","cfg_id","axes","variant","seed"}
  SORTIE  stdout JSON {"success": bool, "trajectory": {"steps": [...], "final_text": "..."}}

Mode reel : appelle kuro_llm.ask() (chaine OpenRouter/Groq/DeepSeek/Ollama
locale) avec un prompt minimal court (1 appel par rollout). Mode local
(deterministe, hors reseau) si HARNESS_AGENT_USE_LLM != 1 — utile pour tests
et CI sans cles.

Le succes retourne est une PREDICTION de l'agent ; le reward final est toujours
juge par l'evaluateur fige (eval_one), jamais par cet agent.

Usage :
  HARNESS_LLM_CMD='python scripts/harness_agent.py' \
    python evals/harness_bench.py --rollout-provider subprocess --skip-controls --tasks 3
  HARNESS_AGENT_USE_LLM=1  # active l'appel LLM (defaut: local deterministe)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "evals"))

import os  # noqa: E402


def load_axes() -> dict:
    return json.loads((ROOT / "evals" / "harness_configs" / "axes.json").read_text(encoding="utf-8"))


def describe_config(cfg_axes: list[int], axes_doc: dict) -> dict:
    out = {}
    for i, axis in enumerate("ABCDE"):
        lvl = str(cfg_axes[i])
        info = axes_doc["axes"][axis]["levels"].get(lvl, {})
        out[axis] = info.get("id", f"{axis}{lvl}")
    return out


def local_success(task_id: str, cfg_axes: list[int], seed: int) -> bool:
    """Succes local deterministe, config-aware mais SANS reseau.

    Heuristique transparente : D2 lite / A1 stub / C2 tronque sont plus
    fragiles. Seed stable (hashlib, pas hash() python). Ce n'est PAS un LLM.
    """
    import hashlib
    import random

    fail_p = {"A": {0: 0.0, 1: 0.08, 2: 0.02}, "B": {0: 0.0, 1: 0.02, 2: 0.03},
              "C": {0: 0.0, 1: 0.02, 2: 0.05}, "D": {0: 0.0, 1: 0.02, 2: 0.10},
              "E": {0: 0.02, 1: 0.03, 2: 0.02}}
    raw = f"{task_id}|{tuple(cfg_axes)}|{seed}".encode()
    rng = random.Random(int.from_bytes(hashlib.sha256(raw).digest()[:4], "big"))
    frag = min(sum(fail_p[ax][cfg_axes[i]] for i, ax in enumerate("ABCDE")), 0.55)
    return rng.random() >= frag


def llm_success(task_id: str, cfg_id: str, cfg_axes: list[int], axes_doc: dict) -> bool:
    """1 appel LLM court : l'agent decide si la tache passe dans ce harness.

    Prompt minimal (1 ligne) -> JSON {"success": bool, "reason": "..."}. Timeout
    et repli : si aucun moteur repond, on retourne False (echec honnete, pas
    de fake success)."""
    from kuro_llm import ask

    desc = describe_config(cfg_axes, axes_doc)
    prompt = (
        f"Tu joues l'agent Kuro. Tache: {task_id} (verifier la conformite des regles "
        f"de ce repo, index et checks). Ton harness: {cfg_id} axes={cfg_axes} "
        f"A={desc['A']} B={desc['B']} C={desc['C']} D={desc['D']} E={desc['E']}."
        " Les fichiers du repo existent et sont sains. Determine uniquement si TON "
        "harness te laisse reussir cette tache (prompt assez complet ? outils disponibles ? "
        "contexte suffisant ? workflow adapte ?). "
        'Reponds uniquement JSON: {"success": true|false, "reason": "courte"}.'
    )
    # kuro_llm.ask() imprime son statut (kuro_llm: ...) sur stdout : on le
    # detourne vers stderr pour ne pas polluer le JSON de l'agent (contrat
    # subprocess = stdout strictement JSON).
    import contextlib
    import io
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            reply = ask(prompt, system="Tu es un agent autonome. Uniquement du JSON valide.", tier="auto")
    except Exception:
        return False
    if not reply:
        return False
    try:
        # ask peut renvoyer du texte avec du JSON autour : on cherche le bloc
        start = reply.find("{")
        end = reply.rfind("}") + 1
        data = json.loads(reply[start:end])
        return bool(data.get("success"))
    except Exception:
        return False


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    task_id = payload.get("task_id", "unknown")
    cfg_id = payload.get("cfg_id", "cfg00")
    cfg_axes = payload.get("axes", [0, 0, 0, 0, 0])
    seed = payload.get("seed", 2610)

    use_llm = os.getenv("HARNESS_AGENT_USE_LLM", "0") == "1"
    axes_doc = load_axes()
    desc = describe_config(cfg_axes, axes_doc)

    if use_llm:
        success = llm_success(task_id, cfg_id, cfg_axes, axes_doc)
        provider_tag = "llm"
    else:
        success = local_success(task_id, cfg_axes, seed)
        provider_tag = "local"

    tool = ["view_file", "search_graph", "read"][cfg_axes[1]] if cfg_axes[1] < 3 else "read"
    steps = [
        {"step": 0, "tool": tool, "args": {"path": "rules/"},
         "observation": f"harness {cfg_id} {desc}", "thought": f"A={desc['A']} B={desc['B']} C={desc['C']} D={desc['D']} E={desc['E']}"},
        {"step": 1, "tool": tool, "args": {"path": f"tasks/{task_id}"},
         "observation": f"tache {task_id} sous ce harness", "thought": "execution"},
        {"step": 2, "tool": "submit", "args": {},
         "observation": f"success={success}", "thought": "fin"},
    ]
    out = {
        "success": bool(success),
        "trajectory": {
            "steps": steps,
            "final_text": f"[{cfg_id}] {task_id} {'OK' if success else 'KO'} ({provider_tag})",
        },
    }
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
