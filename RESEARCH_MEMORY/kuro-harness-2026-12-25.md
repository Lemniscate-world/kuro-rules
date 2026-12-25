# Research: Harness Evolution & Cross-Harness Scaling - Kuro - 2026-12-25

## Why this research

Kuro n'est pas un produit comme les autres : c'est le harness qui fait tourner
les autres. Une amélioration de règle se paie en tokens sur chaque session, une
mauvaise règle en régressions silencieuses. La recherche 005 (`005-kuro-harness`,
dans Horcruxe Labs) transforme la littérature sur les harness agents en
techniques testables par un évaluateur figé, sans toucher `kuro-rules` à
l'aveugle. Cette synthèse R81 clôt T1 (backfill + baseline h0 `eval_rules.py`
10/10, lock `frozen_eval.lock.json`) et fixe le cadre des expériences K001–K005
avant de démarrer K001 (compression des règles : tokens vs pass rate).

Fiches liées :

- `library/cards/arxiv-2610.26770.md` — HarnessPro (`T001`, `T002`, `T003`)
- `library/cards/arxiv-2610.29458.md` — Harness Scaling (`T004`, `T005`, `T006`)
- Registre : `library/techniques.yaml` ; DAG : `RESEARCH_TREE.md`,
  `recherches/005-kuro-harness/TREE.md` ; hypothèses :
  `recherches/005-kuro-harness/hypotheses/ledger.json`

## Landmark papers

1. **ReAct: Synergizing Reasoning and Acting in Language Models** (Yao et al.,
   2023) — fonde la boucle raisonnement/action et l'usage d'outils par l'agent :
   le harness (contexte, outils, observations) devient un facteur de performance
   à part entière.
2. **SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering**
   (Yang et al., 2024) — montre qu'une interface agent-ordinateur conçue
   change le pass rate à modèle constant ; le harness est un objet
   d'ingénierie mesurable.
3. **RHO: Recursive Harness Optimization** (Pan et al., 2026a, référence et
   baseline directe de HarnessPro) — boucle d'auto-amélioration du harness
   guidée par retours LLM, single round ; point de comparaison des gains
   HarnessPro.

## Recent frontier (2022-2026)

1. **HarnessPro: Recursive Harness Self-Improvement with Pareto Optimization
   for Performance-Cost Trade-offs** (Pan et al., 2026, arXiv:2610.26770) —
   évolution récursive d'un harness par agents spécialisés (trajectory analyzer,
   planner à priorités lite/medium/heavy, harness editor, test synthesizer),
   évaluateur **label-free figé** à base de tests LLM générés. Le papier mesure
   que ces tests retrouvent 83,3 % des échecs contre 41,7 % pour un judge LLM.
   Sélection : filtre plancher `PRval(h) >= PRval(h0)`, dominance Pareto, puis
   distance au carré pondérée normalisée (Marler & Arora) pour livrer trois
   operating points. GPT-5.5 × Codex : Terminal-Bench 2 heavy 80,8 % / $0,72 vs
   RHO 76,3 % / $1,09 ; SWE-Bench Pro heavy 80,7 % / $1,97 vs 80,0 % / $2,68 ;
   medium 79,0 % / $1,26 (−53 % de coût) ; lite 72,3 % / $0,80. Ablations :
   sans test synthesizer −3,4 à −10,0 pp ; sans planner perf en baisse et coût
   en hausse ; effort de raisonnement bas uniforme 80,0 % → 62,7 %. L'itération
   sur 3–4 epochs continue d'améliorer perf et coût.
2. **Harness Scaling for Generalizable Agentic Reinforcement Learning**
   (Bai et al., 2026, arXiv:2610.29458) — espace de harness factorisé en 5
   composantes (S prompt, T outils, O observations, C contexte, W workflow) × 3
   réalisations = 243 configs ; sous-ensemble OA(18,3⁵,2), λ=2, N=18 (borne de
   Rao N≥11) ; assignation locality-aware K=2 (ancre + plus proche en Hamming) ;
   GRPO/PPO sur Qwen3-4B/30B-A3B, 13,5K tâches. Gains in-space +9,80/+3,57 pp
   (4B) et +5,21/+4,90 pp (30B) ; transfert Claude Code 37,22 (4B) / 41,20
   (30B). Ablations : random-18 et les 243 configs font moins bien que le
   design structuré à 18 ; random assignment −2,32/−3,04 pp ; le harness de
   base reste quasi intact (−0,19 pp) tandis que l'in-space gagne +10,48 et
   Claude Code +3,60.
3. **Travaux adjacents cités, non lus en profondeur** — Recursive Harness
   Self-Improvement (Lee et al., 2026, arXiv:2607.15524) et Agentic Harness
   Engineering (Lin et al., 2026, arXiv:2604.25850) : confirmation que
   l'évolution/observabilité des harness est un front actif ; à traiter en
   fiches séparées si une technique candidate en émerge.

## Open problems in the field

- **Évaluation label-free** : les tests générés par LLM restent un proxy ; rien
  ne garantit qu'ils couvrent les régressions réelles d'un harness de règles
  textuelles. Chez nous l'évaluateur est déterministe et exécutable, pas généré.
- **Espace de harness non standardisé** : HarnessPro optimise du code de
  harness, Harness Scaling factorise des wrappers d'exécution ; un harness de
  règles versionnées (packs lite/medium/heavy, routing contexte) n'a pas
  d'axes canoniques.
- **Coût de la généralisation** : les gains viennent souvent de mécanismes
  dynamiques (routing d'effort, budget d'appels, hooks runtime) plus que d'une
  compression statique ; transposer au harness statique Kuro reste à prouver.
- **Taille des designs** : OA(18) est petit et propre à 5×3 ; le choix des
  axes et le nombre de configs utiles pour détecter un surfit restent ouverts.
- **Contamination** : la boucle d'évolution peut voir les tests ; le verrou par
  hash limite le risque sans supprimer l'adaptation au banc.

## What we learned

1. **Exécuter, ne pas demander** : un évaluateur exécutable figé (hash) est le
   socle ; un judge LLM seul laisse passer la majorité des échecs (41,7 % de
   rappel dans HarnessPro).
2. **Optimiser un front, pas un point** : plancher `PR(h) >= PR(h0)` puis
   Pareto perf/coût, et livrer un menu lite/medium/heavy adapté au budget.
3. **Ne pas copier une astuce isolée** : dynamic routing ou budget hooks seuls
   baissent le coût mais peuvent baisser le pass rate ; l'effort de
   raisonnement bas uniforme est une catastrophe (80 → 62,7 %).
4. **La généralisation se teste** : ≥3 configs orthogonales + harnesses
   black-box avant merge ; un design structuré (18 orthogonales) bat plus de
   configs aléatoires (243) et l'assignation locality-aware K=2 bat le tirage
   aléatoire.
5. **Attention au proxy** : notre provider `simulated` et nos 3 black-box
   réutilisent les mêmes checks `eval_rules` ; tant que le bench n'est pas
   nourri de vrais rollouts, il valide la plomberie, pas la généralisation.

## How we apply it

- `rules/rule_125_harness_evolution.md` encode le protocole : verrou
  `eval_rules.py` + `frozen_eval.lock.json`, plancher h0, Pareto, menu de packs,
  gate `harness_bench.py --check` (rejet si Pass@1 < 60 % ou < 3 configs).
- `scripts/evolve_rules.py` : coreset DPP et rapport Pareto ;
  `scripts/gen_rule_packs.py` : packs `lite` / `medium` / `heavy` ;
  `evals/harness_bench.py` : OA(18, 3⁵, 2) + 3 harnesses black-box ;
  `evals/harness_rollout.py` : trajectoires append-only jugées par le figé.
- Baseline `h0` gelée (re-mesurée 2026-12-25) : `pass_rate` 1,0 (10/10), packs lite 11 589 tokens /
  couverture 0,304, medium 55 389 / 0,949, heavy 58 593 / 1,0.
- Expériences : **K001** compression des règles (tokens vs pass rate, 3 configs,
  cible −15 % à pass_rate ≥ h0) — **exécutée et validée le 2026-12-25** :
  `c1-normalize` −3,1 %, `c2-archive` −14,6 %, `c3-progressive` lite −17,15 % /
  medium −19,26 % / heavy −18,92 %, pass_rate 1,0 (10/10), bench 36/36 (off),
  24/36 = 66,7 % ≥ gate 60 % (simulated), archive progressive disclosure sans
  perte (`rules/_details_2026-12-25.md`). Décision **adopt** : candidat sur
  `hyp/005-kuro-harness/K001-compression-regles` (commit `501b58f`, base `a746df7`,
  lock `e544c18b6716…`), packs et cibles régénérés, non mergé dans le working
  tree principal. Rapport `kuro-rules/reports/evolution_report_2026-12-25.json`,
  run `recherches/005-kuro-harness/benchmarks/runs/K001.json`.
  Restent : **K003** routing contexte ; **K004** judge LLM vs exécutable ;
  **K005** orchestration d'outils ; PR kuro-rules à proposer à l'humain.
  Chaque run est lié par `run_id`, commit, `lock_hash`, pass_rate, tokens, configs.

## Our potential innovation angle

Aucun des deux papiers ne traite un harness comme un **jeu de règles
versionnées** évalué par un **évaluateur déterministe scellé par hash** et
soumis à un **design orthogonal OA(18, 3⁵, 2)** avant merge. HarnessPro évolue
du code de harness jugé par des tests LLM générés ; Harness Scaling entraîne
une politique RL à travers des wrappers d'exécution. Notre angle : appliquer
le design factoriel au harness statique Kuro (packs, routing, budget de
contexte), coupler coreset DPP et compression pour choisir quelles règles
réécrire, et publier un critère falsifiable — un changement n'est adopté que
s'il tient simultanément le plancher h0, le front tokens/pass_rate et le gate
cross-harness. Si K001/K003/K004 montrent que le front statique ne bouge pas,
ce sera une connaissance négative publiable : le gain vient du runtime, pas
des packs.
