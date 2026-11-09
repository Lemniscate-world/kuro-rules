# Harness configs — Kuro (Harness Scaling, arXiv:2610.29458)

Facteurisation des harnesses Kuro en 5 axes × 3 niveaux, design orthogonal
OA(18, 3⁵, 2), assignation locality-aware K=2, bench black-box.

| Fichier | Rôle |
|---|---|
| `axes.json` | Canonique : 5 axes × 3 niveaux (définitions + fichiers) |
| `orthogonal_18.json` | Les 18 configs d'entraînement (OA force 2 vérifiée) |
| `oa_gen.py` | Générateur déterministe de l'OA (greedy + interchange local) |
| `assignment_k2.json` | K=2 locality-aware : anchor + voisin à distance 2 |
| `blackbox_bench.json` | 3 harnesses externes jamais vus (Claude Code, Gemini, Cursor) |
| `bench_schema.json` | Schéma du rapport de bench `evals/harness_bench_report.json` |

Runner : `evals/harness_bench.py` · Tests : `tests/test_harness_bench.py` ·
Doc : `docs/harness_scaling_kuro.md`

**Règle d'usage** : ces fichiers sont versionnés et figés par version.
Tout changement d'axe/niveau/config = nouvelle version + entrée dans
`revision_log` des JSON concernés. L'évaluateur fige (`eval_rules.py`)
n'est jamais modifié par la bench.
