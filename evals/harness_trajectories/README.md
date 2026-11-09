# Trajectoires de rollouts (Harness Scaling Kuro)

Registre append-only des trajectoires d'agent jugement par l'evaluateur fige.

| Fichier | Role |
|---|---|
| `schema.json` | Schema canonique d'une trajectoire (`traj_id`, steps, axes, provider) |
| `trajectories.jsonl` | **Genere** : une ligne par rollout, append-only. Ignore par git (voir `.gitignore`). Reproductible via `traj_id` + seed. |

## Usage

```bash
# Simule (config-aware, deterministe, hors reseau)
python evals/harness_bench.py --rollout-provider simulated --trajectory-log --tasks 5

# Subprocess local (commande utilisateur, aucun reseau par defaut)
HARNESS_LLM_CMD='python mon_agent.py {task_id} {cfg_id}' python evals/harness_bench.py --rollout-provider subprocess

# Rejoue le registre
python evals/harness_bench.py --rollout-provider replay

# Proxy historique (aucun rollout, Pass@1=100% sur repo sain)
python evals/harness_bench.py
```

## Regle

- Une trajectoire propose, l'evaluateur fige (`eval_rules.py`, hash scelle) juge. Le provider ne juge jamais lui-meme.
- `traj_id = traj_<sha12(task|cfg|variant|seed)>` deterministe.
- `trajectories.jsonl` est append-only : ne jamais reecrire l'historique, ajout d'un batch = ajout de lignes.
- Ne pas committer un dump > 1 MB ; les simulees sont reproductibles via seed.
