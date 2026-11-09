#!/usr/bin/env python3
"""Bench cross-harness (Harness Scaling Kuro, arXiv:2610.29458).

Mesure la generalisation d'un harness de regles a travers la variation :
- meme tache, 5 axes varies (A-E) en OA(18, 3^5, 2) ;
- assignation locality-aware K=2 (hamming distance 1-2) ;
- transfert black-box sur harnesses jamais vus (Claude Code, Gemini, Cursor).

L'evaluateur est FIGE : evals/eval_rules.py (hash scelle dans
evals/frozen_eval.lock.json). Ce runner ne le modifie jamais — il l'appelle
en lecture seule et ajoute la couche cross-harness par-dessus.

Usage :
  python evals/harness_bench.py                 # bench complete -> JSON
  python evals/harness_bench.py --check         # CI : exit 1 si sous seuil
  python evals/harness_bench.py --in-space-only # in-space seulement
  python evals/harness_bench.py --blackbox-only # black-box seulement
  python evals/harness_bench.py --tasks 5       # limite a N taches (debug)

Sortie : evals/harness_bench_report.json (deterministe, hors reseau).
Exit 0 = bench executee, 1 = --check et seuil non atteint, 2 = verrou casse.
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "evals"))

import eval_rules  # noqa: E402  (evaluateur fige, import pur)
from kuro_paths import confine_arg  # noqa: E402

CONFIGS_DIR = ROOT / "evals" / "harness_configs"
AXES_PATH = CONFIGS_DIR / "axes.json"
OA_PATH = CONFIGS_DIR / "orthogonal_18.json"
ASSIGN_PATH = CONFIGS_DIR / "assignment_k2.json"
BLACKBOX_PATH = CONFIGS_DIR / "blackbox_bench.json"
SCHEMA_PATH = CONFIGS_DIR / "bench_schema.json"
DEFAULT_REPORT = ROOT / "evals" / "harness_bench_report.json"
LOCK_PATH = ROOT / "evals" / "frozen_eval.lock.json"

PASS_AT_1_FLOOR = 0.60  # seuil CI : si Pass@1 in-space < 60%, cross-harness casse

# Rollout provider : off par defaut (proxy deterministe historique).
# simulated / subprocess / replay via harness_rollout (import paresse pour
# eviter le cycle harness_bench <-> harness_rollout).
ROLLOUT_SEED = 2610


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check_lock() -> dict:
    """Le verrou de l'evaluateur fige doit exister et matcher."""
    if not LOCK_PATH.exists():
        raise SystemExit("[bench] VERROU ABSENT : evals/eval_rules.py --freeze requis")
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    if lock.get("eval_sha256") != eval_rules.eval_sha256():
        raise SystemExit("[bench] REFUSE : l'evaluateur fige a ete modifie. Re-freeze explicite requis (rule_125).")
    return lock


def hamming(a: list[int], b: list[int]) -> int:
    return sum(1 for x, y in zip(a, b) if x != y)


# --------------------------------------------------------- task -> check map

def task_to_check(task_id: str) -> str:
    """Mapping deterministe tache -> check fige de eval_rules.py."""
    if task_id.startswith("eval_rules_"):
        mapping = {
            "index_sync": "index_in_sync",
            "utf8": "utf8_rules",
            "mojibake": "no_mojibake_rules",
            "checklist": "checklist_no_violated",
        }
        return mapping.get(task_id.replace("eval_rules_", ""), "index_in_sync")
    if task_id.startswith("eval_posts_"):
        return "checklist_mandatory_listed"
    if task_id.startswith("metadata"):
        return "metadata_valid"
    if task_id.startswith("rule_hygiene"):
        return "rule_files_hygiene"
    if task_id.startswith("session"):
        return "session_summary_exists"
    if task_id.startswith("gitignore"):
        return "gitignore_sensitive"
    return "index_in_sync"


def eval_one(task_id: str, check_by_id: dict) -> bool:
    """Un rollout = un check deterministe fige (proxy, voir doc)."""
    return bool(check_by_id.get(task_to_check(task_id), {}).get("ok", False))


def _get_rollout_provider(name, oa_configs):
    """Fabrique lazy de provider rollout (None si off/absent)."""
    if not name or name in ("off", "none", ""):
        return None
    import harness_rollout  # noqa: E402
    return harness_rollout.get_provider(name, oa_configs)


def _rollout_or_proxy(provider, task_id, cfg_id, variant, check_by_id, seed=ROLLOUT_SEED, trajectories=None):
    """Un provider remplace eval_one si present, sinon proxy actuel."""
    if provider is None:
        return eval_one(task_id, check_by_id), None, None
    ok, traj = provider.rollout(task_id, cfg_id, variant, seed, check_by_id)
    if trajectories is not None:
        trajectories.append(traj)
    return bool(ok), (traj.get("traj_id") if isinstance(traj, dict) else None), getattr(provider, "name", "unknown")


def run_assignment_k2(assignments, oa_configs, check_by_id, provider=None, seed=ROLLOUT_SEED, trajectories=None):
    """Les K=2 locality-aware du papier : anchor + voisin a distance 2."""
    results = []
    for a in assignments:
        task_id = a["task_id"]
        cid = task_to_check(task_id)
        for idx, cfg_id in enumerate(a["pair"]):
            ok, traj_id_val, prov_name = _rollout_or_proxy(provider, task_id, cfg_id, "k2_locality", check_by_id, seed, trajectories)
            cfg = oa_configs[cfg_id]
            entry = {
                "task_id": task_id,
                "config_id": cfg_id,
                "axes": cfg.get("name") or f"{cfg['A']} {cfg['B']} {cfg['C']} {cfg['D']} {cfg['E']}",
                "anchor": idx == 0,
                "pass": bool(ok),
                "check_id": cid,
                "hamming_from_anchor": a["distances"][idx] if idx < len(a["distances"]) else 0,
                "variant": "k2_locality",
            }
            if traj_id_val is not None:
                entry["traj_id"] = traj_id_val
                entry["provider"] = prov_name
            results.append(entry)
    return results


def run_repeat2(assignments, oa_configs, check_by_id, provider=None, seed=ROLLOUT_SEED, trajectories=None):
    """Controle Repeat-2 : meme harness (l'anchor) 2x, schedule identique a K=2.

    Si K=2 > Repeat-2, le gain vient de la variation du harness, pas de la
    repetition (papier s.9). Ici on garde le meme seed d'eval : seul le pair
    change ([anchor, anchor] au lieu de [anchor, voisin])."""
    results = []
    for a in assignments:
        task_id = a["task_id"]
        cid = task_to_check(task_id)
        anchor = a["anchor"]
        cfg = oa_configs[anchor]
        for idx in range(2):
            ok, traj_id_val, prov_name = _rollout_or_proxy(provider, task_id, anchor, "repeat2", check_by_id, seed, trajectories)
            entry = {
                "task_id": task_id,
                "config_id": anchor,
                "axes": cfg.get("name") or f"{cfg['A']} {cfg['B']} {cfg['C']} {cfg['D']} {cfg['E']}",
                "anchor": idx == 0,
                "pass": bool(ok),
                "check_id": cid,
                "hamming_from_anchor": 0,
                "variant": "repeat2",
            }
            if traj_id_val is not None:
                entry["traj_id"] = traj_id_val
                entry["provider"] = prov_name
            results.append(entry)
    return results


def run_random_assignment(assignments, oa_configs, check_by_id, seed=ROLLOUT_SEED, provider=None, trajectories=None):
    """Controle negatif : assignation aleatoire (meme budget, sans locality).

    Pour chaque tache, on pioche [cfg aleatoire, cfg aleatoire] (sans
    remplacement, != pair locality-aware si possible), seed fixe 2610 —
    reproductible, pas truque : locality-aware doit battre ce controle."""
    cfg_ids = sorted(oa_configs.keys())
    rng = random.Random(seed)
    results = []
    for a in assignments:
        task_id = a["task_id"]
        cid = task_to_check(task_id)
        pair = rng.sample(cfg_ids, 2)
        for idx, cfg_id in enumerate(pair):
            ok, traj_id_val, prov_name = _rollout_or_proxy(provider, task_id, cfg_id, "random_assignment", check_by_id, seed, trajectories)
            cfg = oa_configs[cfg_id]
            entry = {
                "task_id": task_id,
                "config_id": cfg_id,
                "axes": cfg.get("name") or f"{cfg['A']} {cfg['B']} {cfg['C']} {cfg['D']} {cfg['E']}",
                "anchor": idx == 0,
                "pass": bool(ok),
                "check_id": cid,
                "hamming_from_anchor": hamming(oa_configs[pair[0]]["axes"], cfg["axes"]),
                "variant": "random_assignment",
            }
            if traj_id_val is not None:
                entry["traj_id"] = traj_id_val
                entry["provider"] = prov_name
            results.append(entry)
    return results


def run_n243(assignments, oa_configs, check_by_id, limit=243, provider=None, seed=ROLLOUT_SEED, trajectories=None):
    """Controle N=243 : tout le factoriel 3^5 (243 configs).

    Le papier montre un pic a N=18, pas a 243 (Fig. 3) : 243 degrade malgre
    plus de couverture, car le budget d'optimisation est fixe. Ici : chaque
    tache est evaluee sur toutes les combinaisons (ou `limit` d'entre elles,
    seed fixe) — meme budget de checks, juste N qui change."""
    # construit le factoriel complet 3^5, id deterministe
    all_axes = list(itertools.product([0, 1, 2], repeat=5))
    if limit is not None and limit < len(all_axes):
        rng = random.Random(2610)
        chosen = rng.sample(all_axes, limit)
        # inclut toujours les 18 OA pour comparaison directe
        oa_axes = [tuple(c["axes"]) for c in oa_configs.values()]
        missing = [a for a in oa_axes if a not in chosen]
        chosen = chosen + missing
    else:
        chosen = all_axes
    results = []
    # Provider lookup : les full_* ne sont pas dans l'OA, on les injecte
    # temporarirement pour le provider simule/subprocess/replay.
    original_oa = None
    if provider is not None:
        import harness_rollout  # noqa: E402
        original_oa = dict(getattr(harness_rollout.SimulatedProvider, "_oa_configs", {}))
        ext = dict(original_oa)
        for axes_tuple in chosen:
            cfg_id = "full_" + "".join(str(x) for x in axes_tuple)
            if cfg_id not in ext:
                ext[cfg_id] = {"axes": list(axes_tuple), "A": f"A{axes_tuple[0]}", "B": f"B{axes_tuple[1]}", "C": f"C{axes_tuple[2]}", "D": f"D{axes_tuple[3]}", "E": f"E{axes_tuple[4]}"}
        harness_rollout.SimulatedProvider._oa_configs = ext
    for a in assignments:
        task_id = a["task_id"]
        cid = task_to_check(task_id)
        for axes_tuple in chosen:
            cfg_id = "full_" + "".join(str(x) for x in axes_tuple)
            axes_name = " ".join(f"{'ABCDE'[i]}{axes_tuple[i]}" for i in range(5))
            ok, traj_id_val, prov_name = _rollout_or_proxy(provider, task_id, cfg_id, "n243", check_by_id, seed, trajectories)
            entry = {
                "task_id": task_id,
                "config_id": cfg_id,
                "axes": axes_name,
                "anchor": cfg_id == f"full_{''.join(str(x) for x in oa_configs[a['anchor']]['axes'])}",
                "pass": bool(ok),
                "check_id": cid,
                "hamming_from_anchor": hamming(list(axes_tuple), oa_configs[a["anchor"]]["axes"]),
                "variant": "n243",
            }
            if traj_id_val is not None:
                entry["traj_id"] = traj_id_val
                entry["provider"] = prov_name
            results.append(entry)
    if provider is not None and original_oa is not None:
        import harness_rollout  # noqa: E402
        harness_rollout.SimulatedProvider._oa_configs = original_oa
    return results


def load_configs() -> tuple[dict, dict, list, dict]:
    axes = load_json(AXES_PATH)
    oa = load_json(OA_PATH)
    assign = load_json(ASSIGN_PATH)
    blackbox = load_json(BLACKBOX_PATH)
    return axes, oa, assign, blackbox


def run_evaluator(root: Path = ROOT) -> dict:
    """Appelle l'evaluateur fige (lecture seule, deterministe, hors reseau)."""
    return eval_rules.evaluate(root)


def score_assignment(assignments, oa_configs, eval_summary, provider=None, seed=ROLLOUT_SEED, trajectories=None):
    """Score Pass@1 par config : simule une tache = un check de l'evaluateur.

    Main : K=2 locality-aware (anchor + voisin a distance 2).
    Voir run_assignment_k2 / run_repeat2 / run_random_assignment / run_n243
    pour les variantes controles (Repeat-2, Random, N=243).
    """
    check_by_id = {c["id"]: c for c in eval_summary["checks"]}
    results = run_assignment_k2(assignments, oa_configs, check_by_id, provider=provider, seed=seed, trajectories=trajectories)
    return summarize(results, oa_configs)


def summarize(results: list[dict], oa_configs: dict[str, dict] | None = None) -> dict:
    total = len(results)
    passed = sum(1 for r in results if r["pass"])
    by_config = defaultdict(lambda: {"total": 0, "passed": 0})
    by_axis = defaultdict(lambda: defaultdict(lambda: {"total": 0, "passed": 0}))
    by_check = defaultdict(lambda: {"total": 0, "passed": 0})
    axis_letters = ["A", "B", "C", "D", "E"]
    for r in results:
        by_config[r["config_id"]]["total"] += 1
        by_check[r["check_id"]]["total"] += 1
        if r["pass"]:
            by_config[r["config_id"]]["passed"] += 1
            by_check[r["check_id"]]["passed"] += 1
        if oa_configs and r["config_id"] in oa_configs:
            cfg = oa_configs[r["config_id"]]
            for i, axis in enumerate(axis_letters):
                lvl_id = cfg.get(axis, f"{axis}{cfg['axes'][i]}")
                by_axis[axis][lvl_id]["total"] += 1
                if r["pass"]:
                    by_axis[axis][lvl_id]["passed"] += 1
    by_config_rate = {k: (v["passed"] / v["total"] if v["total"] else 0.0) for k, v in by_config.items()}
    by_check_rate = {k: (v["passed"] / v["total"] if v["total"] else 0.0) for k, v in by_check.items()}
    by_axis_rate = {}
    for axis, levels in by_axis.items():
        by_axis_rate[axis] = {}
        for lvl_id, v in levels.items():
            by_axis_rate[axis][lvl_id] = v["passed"] / v["total"] if v["total"] else 0.0
    return {
        "total": total,
        "passed": passed,
        "pass_at_1": passed / total if total else 0.0,
        "by_config": by_config_rate,
        "by_axis": by_axis_rate,
        "by_check": by_check_rate,
    }


def run_blackbox(blackbox, eval_summary, oa_configs, provider=None, seed=ROLLOUT_SEED, trajectories=None):
    """Transfer black-box : evalue les harnesses externes avec le meme evaluateur.

    Les harnesses externes ne sont jamais vus pendant l'entrainement, mais
    l'evaluateur fige reste le meme (c'est le point : on mesure la conformite
    des regles dans un wrapper different, pas la qualite du wrapper).
    """
    harnesses = []
    for h in blackbox["external_harnesses"]:
        check_by_id = {c["id"]: c for c in eval_summary["checks"]}
        # Pour le transfert, on approxime chaque tache black-box par un check
        # deterministe : les 10 checks de eval_rules sont executables dans
        # n'importe quel harness (ils ne dependent que de rules/, AGENTS.md, etc.)
        results = []
        for cid, c in check_by_id.items():
            if provider is None:
                results.append({
                    "harness_id": h["id"],
                    "check_id": cid,
                    "pass": bool(c["ok"]),
                    "detail": c["detail"],
                    "seen_in_training": h["seen_in_training"],
                })
            else:
                # Rollout black-box : pseudo-config derivee du harness externe
                # (A1/B0/C0/D1/E2 pour claude_code...). On injecte la config
                # pour le provider, puis rollout comme pour in-space.
                import harness_rollout  # noqa: E402
                bb_cfg_id = f"bb_{h['id']}"
                bb_axes = []
                for ax in ("A", "B", "C", "D", "E"):
                    key = {"A": "system_prompt", "B": "tool_interface", "C": "observation", "D": "context_management", "E": "workflow"}[ax]
                    val = h.get(key, "")
                    # "A1_stub_universal" -> 1
                    try:
                        bb_axes.append(int(val[1]) if len(val) > 1 else 0)
                    except (ValueError, IndexError):
                        bb_axes.append(0)
                harness_rollout.SimulatedProvider._oa_configs[bb_cfg_id] = {"axes": bb_axes, "A": h.get("system_prompt", "A0"), "B": h.get("tool_interface", "B0"), "C": h.get("observation", "C0"), "D": h.get("context_management", "D0"), "E": h.get("workflow", "E0")}
                ok, traj_id_val, prov_name = _rollout_or_proxy(provider, cid, bb_cfg_id, "blackbox", check_by_id, seed, trajectories)
                results.append({
                    "harness_id": h["id"],
                    "check_id": cid,
                    "pass": bool(ok),
                    "detail": c["detail"],
                    "seen_in_training": h["seen_in_training"],
                    "traj_id": traj_id_val,
                    "provider": prov_name,
                })
        total = len(results)
        passed = sum(1 for r in results if r["pass"])
        harnesses.append({
            "id": h["id"],
            "label": h["label"],
            "file": h["file"],
            "seen_in_training": h["seen_in_training"],
            "results": results,
            "summary": {"total": total, "passed": passed, "pass_at_1": passed / total if total else 0.0},
        })
    # Comparaison avec les baselines mono-harness (pas de vrai RL ici — on
    # documente les chiffres cibles du papier comme reference)
    avg_bb = sum(h["summary"]["pass_at_1"] for h in harnesses) / len(harnesses) if harnesses else 0.0
    return {
        "harnesses": harnesses,
        "comparison": {
            "harness_scaling_pass_at_1": round(avg_bb, 3),
            "sft_blackbox_mono_pass_at_1": None,  # a mesurer : entrainement reel
            "rl_blackbox_mono_pass_at_1": None,   # a mesurer : entrainement reel
            "beats_both": None,
        },
    }


def build_report(in_space_only=False, blackbox_only=False, tasks=None, rollout_provider=None, rollout_seed=ROLLOUT_SEED, trajectory_log=False, trajectory_file=None, skip_controls=False):
    check_lock()
    axes, oa, assign, blackbox = load_configs()
    oa_configs = {c["id"]: c for c in oa["configs"]}
    assignments = assign["assignments"]
    if tasks:
        assignments = assignments[:tasks]

    eval_summary = run_evaluator()

    provider = _get_rollout_provider(rollout_provider, oa_configs)
    trajectories: list[dict] = []
    prov_name = getattr(provider, "name", "off") if provider is not None else "off"

    report: dict = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "harness_scaling_version": "1",
        "axes_ref": "evals/harness_configs/axes.json",
        "oa_ref": "evals/harness_configs/orthogonal_18.json",
        "assignment_ref": "evals/harness_configs/assignment_k2.json",
        "blackbox_ref": "evals/harness_configs/blackbox_bench.json",
        "rollout_provider": prov_name,
        "rollout_seed": rollout_seed,
        "evaluator_locked": True,
        "evaluator": {
            "total": eval_summary["total"],
            "passed": eval_summary["passed"],
            "pass_rate": eval_summary["pass_rate"],
            "checks": eval_summary["checks"],
        },
    }

    if not blackbox_only:
        in_space = score_assignment(assignments, oa_configs, eval_summary, provider=provider, seed=rollout_seed, trajectories=trajectories)
        report["in_space"] = {
            "results": [],  # detail complet dans le runner verbose
            "summary": in_space,
        }
        # detail par assignation pour run verbose
        detail = []
        check_by_id = {c["id"]: c for c in eval_summary["checks"]}
        for a in assignments:
            detail.append({
                "task_id": a["task_id"],
                "anchor": a["anchor"],
                "pair": a["pair"],
                "distances": a["distances"],
            })
        report["in_space"]["assignments_detail"] = detail

    if not in_space_only:
        report["black_box"] = run_blackbox(blackbox, eval_summary, oa_configs, provider=provider, seed=rollout_seed, trajectories=trajectories)

    # Controls mesures (Repeat-2 / Random / N=243) — memes taches, meme
    # budget de seeds, meme evaluateur : seule la variante change. Si K=2
    # reste au-dessus des trois, la variation organisee est prouvee sur
    # ce proxy deterministe. Avec un repo casse (check FAIL), les deltas
    # deviennent visibles et non-triviaux.
    if skip_controls:
        # --skip-controls : bench legere (provider subprocess = cher).
        # In-space suffit pour le premier branage reel ; les controles
        # restent a mesurer en simule/off (cheap).
        report["controls"] = {"skipped": True, "note": "skip-controls : in-space seul (provider subprocess, budget LLM borne)"}
    else:
        check_by_id = {c["id"]: c for c in eval_summary["checks"]}
        k2_results = run_assignment_k2(assignments, oa_configs, check_by_id, provider=provider, seed=rollout_seed, trajectories=trajectories)
        repeat2_results = run_repeat2(assignments, oa_configs, check_by_id, provider=provider, seed=rollout_seed, trajectories=trajectories)
        random_results = run_random_assignment(assignments, oa_configs, check_by_id, seed=rollout_seed, provider=provider, trajectories=trajectories)
        n243_results = run_n243(assignments, oa_configs, check_by_id, provider=provider, seed=rollout_seed, trajectories=trajectories)

        k2_summary = summarize(k2_results, oa_configs)
        repeat2_summary = summarize(repeat2_results, oa_configs)
        random_summary = summarize(random_results, oa_configs)
        n243_summary = summarize(n243_results)  # pas de by_axis OA (configs full_*)

        report["controls"] = {
            "repeat_2": {
                "pass_at_1": round(repeat2_summary["pass_at_1"], 3),
                "total": repeat2_summary["total"],
                "passed": repeat2_summary["passed"],
                "note": "meme harness (anchor) 2x, schedule identique a K=2",
                "expected_vs_k2": "K=2 > Repeat-2 => variation > repetition",
                "beats_k2": round(k2_summary["pass_at_1"] - repeat2_summary["pass_at_1"], 3),
            },
            "random_assignment": {
                "pass_at_1": round(random_summary["pass_at_1"], 3),
                "total": random_summary["total"],
                "passed": random_summary["passed"],
                "note": "assignation aleatoire (seed 2610), meme budget, sans locality",
                "expected_vs_k2": "K=2 > Random => organisation compte",
                "beats_k2": round(k2_summary["pass_at_1"] - random_summary["pass_at_1"], 3),
            },
            "n_243": {
                "pass_at_1": round(n243_summary["pass_at_1"], 3),
                "total": n243_summary["total"],
                "passed": n243_summary["passed"],
                "note": "tout le factoriel 3^5 (243 configs), budget tenu",
                "expected_vs_k2": "N=18 >= N=243 => pic a 18, pas a 243 (papier Fig. 3)",
                "beats_k2": round(k2_summary["pass_at_1"] - n243_summary["pass_at_1"], 3),
            },
        }

    if trajectory_log and trajectories:
        import harness_rollout  # noqa: E402
        # Deduplique par traj_id : K2 est calcule 2x (in_space + controls)
        seen = {}
        for t in trajectories:
            seen[t.get("traj_id", f"nope_{len(seen)}")] = t
        uniq = list(seen.values())
        for t in uniq:
            harness_rollout.write_trajectory(t, Path(trajectory_file) if trajectory_file else None)
        report["trajectories_logged"] = len(uniq)
        report["trajectory_file"] = trajectory_file or "evals/harness_trajectories/trajectories.jsonl"
    else:
        report["trajectories_logged"] = 0
        report["trajectory_file"] = None

    if not blackbox_only:
        p1 = report["in_space"]["summary"]["pass_at_1"]
        ctrl = report["controls"]
        if ctrl.get("skipped"):
            report["conclusion"] = {
                "in_space_gain_pts": round(p1 - eval_summary["pass_rate"], 3),
                "blackbox_gain_pts": None,
                "organized_diversity_wins": None,
                "controls_deltas": {},
                "note": "skip-controls : controles non mesures (budget LLM borne). In-space seul fait foi.",
                "next_actions": ["Mesurer les controles en simule/off, puis en subprocess sur echantillon reduit."],
            }
            return report
        report["conclusion"] = {
            "in_space_gain_pts": round(p1 - eval_summary["pass_rate"], 3),
            "blackbox_gain_pts": None,
            "organized_diversity_wins": (
                ctrl["repeat_2"]["beats_k2"] > 0
                and ctrl["random_assignment"]["beats_k2"] > 0
                and ctrl["n_243"]["beats_k2"] >= 0
            ) if ctrl["repeat_2"]["pass_at_1"] is not None else False,
            "controls_deltas": {
                "repeat_2": ctrl["repeat_2"]["beats_k2"],
                "random_assignment": ctrl["random_assignment"]["beats_k2"],
                "n_243": ctrl["n_243"]["beats_k2"],
            },
            "note": (
                "Proxy deterministe (provider off) : les 10 checks passent => Pass@1=100% partout et deltas=0. "
                "Avec --rollout-provider simulated, la fragilite config-aware decroit le Pass@1 de facon discriminante "
                "(voir docs/harness_scaling_kuro.md). Avec subprocess, des vrais rollouts locaux remplacent eval_one()."
            ),
            "next_actions": [
                "Lancer de vrais runs agent (subprocess) sur les 18 configs pour remplacer le proxy deterministe.",
                "Tester le transfert black-box reel (Claude Code / Gemini CLI) avec des rollouts.",
            ],
        }
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Bench cross-harness Harness Scaling Kuro")
    parser.add_argument("--check", action="store_true", help="CI : exit 1 si Pass@1 < seuil")
    parser.add_argument("--report", default=None, help="fichier rapport JSON")
    parser.add_argument("--in-space-only", action="store_true")
    parser.add_argument("--blackbox-only", action="store_true")
    parser.add_argument("--tasks", type=int, default=None, help="limite a N taches")
    parser.add_argument("--rollout-provider", default=None, choices=["off", "simulated", "subprocess", "replay"], help="provider de rollout (off=proxy deterministe)")
    parser.add_argument("--rollout-seed", type=int, default=2610, help="seed fixe pour rollouts (defaut 2610)")
    parser.add_argument("--trajectory-log", action="store_true", help="journaliser les trajectoires (JSONL)")
    parser.add_argument("--trajectory-file", default=None, help="fichier JSONL cible (defaut evals/harness_trajectories/trajectories.jsonl)")
    parser.add_argument("--skip-controls", action="store_true", help="sauter Repeat-2/Random/N=243 (bench legere, provider subprocess)")
    args = parser.parse_args(argv)

    report = build_report(args.in_space_only, args.blackbox_only, args.tasks,
                          rollout_provider=args.rollout_provider, rollout_seed=args.rollout_seed,
                          trajectory_log=args.trajectory_log, trajectory_file=args.trajectory_file,
                          skip_controls=args.skip_controls)

    out = (confine_arg(args.report, [ROOT, Path(tempfile.gettempdir()).resolve()])
           if args.report else DEFAULT_REPORT)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    ev = report["evaluator"]
    print(f"[bench] evaluateur fige OK ; eval_rules {ev['passed']}/{ev['total']} ({ev['pass_rate']:.0%}) provider={report.get('rollout_provider','off')}")
    if report.get("trajectories_logged"):
        print(f"[bench] trajectoires journalisees : {report['trajectories_logged']} -> {report.get('trajectory_file')}")

    if "controls" in report and not report["controls"].get("skipped"):
        c = report["controls"]
        for name in ("repeat_2", "random_assignment", "n_243"):
            v = c[name]
            print(f"[bench] control {name:18} Pass@1={v['pass_at_1']:.0%} "
                  f"({v['passed']}/{v['total']}) delta_vs_k2={v['beats_k2']:+.3f}")
    elif "controls" in report and report["controls"].get("skipped"):
        print("[bench] controls : skip (--skip-controls)")

    if not args.blackbox_only and "in_space" in report:
        s = report["in_space"]["summary"]
        print(f"[bench] in-space : {s['passed']}/{s['total']} Pass@1={s['pass_at_1']:.0%}")
        for cfg_id, rate in sorted(s["by_config"].items()):
            print(f"    - {cfg_id}: {rate:.0%}")
        for axis, levels in s["by_axis"].items():
            worst = min(levels.items(), key=lambda kv: kv[1])
            print(f"    axe {axis} : plus faible {worst[0]} = {worst[1]:.0%}")

    if not args.in_space_only and "black_box" in report:
        bb = report["black_box"]
        for h in bb["harnesses"]:
            print(f"[bench] black-box {h['id']:28} {h['summary']['passed']}/{h['summary']['total']} Pass@1={h['summary']['pass_at_1']:.0%} (seen={h['seen_in_training']})")

    try:
        shown = out.relative_to(ROOT)
    except ValueError:
        shown = out
    print(f"[bench] rapport : {shown}")

    if args.check and "in_space" in report:
        if report["in_space"]["summary"]["pass_at_1"] < PASS_AT_1_FLOOR:
            print(f"[bench] SEUIL NON ATTEINT : Pass@1 < {PASS_AT_1_FLOOR:.0%}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
