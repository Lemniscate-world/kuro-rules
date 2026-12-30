---
name: rule-02-credibility-acceleration
description: 'RULE 2: Credibility Acceleration Gate - Full Detail'
trigger: always
scope: company
priority: 2
status: active
---

<!-- Generated from rules/rule_02_credibility_acceleration.md — DO NOT EDIT. scope=company priority=2 status=active -->

# RULE 2: Credibility Acceleration Gate - Full Detail
## Principle
Mom Test interviews are replaced everywhere by **Credibility Acceleration**:
prove the utility of a tool in public while building it, by solving real,
complex, known problems (challenges, competitions, benchmarks, real-world
datasets, upstream bugs) and publishing reproducible proof.
No interviews are required. Proof must be public, reproducible and measurable.
## Project Classification (ask FIRST)
- client-requested -> R2 = N/A, proceed
- verified-problem -> R2 = N/A, proceed
- personal -> R2 = N/A, proceed
- open-source utility / build useful first (validation by usage: stars/forks/issues/PRs) -> R2 = N/A, proceed
- startup / unknown -> R2 ACTIVE, read below
## Gate: 0-10% phase
No production code before the **Credibility Plan** exists.
Allowed: desk research (R75), challenge sourcing, credibility_plan.md,
credibility_results.md, decision.md, brainstorm in ideas.md.
Required files:
- `credibility_plan.md`: which real challenge/problem will be solved, target
  public artifact, success metric, deadline, sourcing channels
- `credibility_results.md`: proof ledger (artifact URL, commands, dataset
  SHA256, metric, date, links)
- `decision.md`: GO / ADJUST / NO-GO
## Default Gate: 3 public credibility proofs (or 1 strong proof)
- 1 competition/challenge solved with public report or notebook (Kaggle, Zindi,
  DrivenData, AIcrowd, DataCastle, Tianchi, Devpost, DataFest, EU Datathon)
- 1 merged PR or accepted issue in a major OSS project
- 1 reproducible public benchmark/leaderboard result
- 1 real-world dataset problem solved with reproducible report (e.g. injected
  bugs detected, 0 false positives)
- 1 dated adoption signal (downloads, stars, issues, users)
## Accepted Credibility Proofs
Type | Required Evidence | Weight
----- | ----------------- | ------
Challenge/competition solved | public submission/report, ranking or prize, reproducible code | 2
Public benchmark / leaderboard | reproducible result + dataset hash + leaderboard link | 2
Upstream OSS PR / issue | merged PR or accepted bug/issue link | 2
Real-world proof (dogfooding) | public report, reproducible script, dataset hash, measured bug detection | 1
Open-data bug report | public issue accepted by maintainer | 1
Adoption signal | downloads/stars/issues/users, dated | 1
Desk research (R75) | 10+ verified sources, 3+ behavioral proofs | 1 (pre-gate only)
## Challenge Sourcing (mandatory)
A Credibility Plan MUST name where challenges are found and how they are
selected (see the project's challenge sourcing document, e.g. `challenges/SOURCING.md`):
- competitions: Kaggle, Zindi, DrivenData, AIcrowd, DataCastle, Tianchi, Devpost, DataFest, EU Datathon
- benchmarks / leaderboards: own reproducible benchmark or public leaderboard
- real-world public datasets with known issues (open data portals, UCI, scikit-learn)
- upstream bugs / issues in OSS projects
- community bounties / hackathons
Sourcing discipline: score each candidate (data-quality/problem intensity, access,
deadline, proof value, effort fit, prize/prestige), time-box, pick one, publish.
## Alternatives / Hybrid
- Desk Research (R75) = 1 proof unit, used to find/qualify problems before the gate.
- Expert calls are optional, never required.
- Desk research alone does not replace public proof at L2.
## Pivot Process (1-day)
1. Credibility scan 4h: list 3+ candidate challenges, score them, pick one
2. MVP Prototype 4h: 1 feature that solves part of the challenge
3. Decision: GO / NO-GO / ADJUST in decision.md
## Enforcement
IF startup/unknown AND phase 0-10%:
- credibility_plan.md missing -> STOP, write the plan, progress <= 10%
- plan names no real challenge/problem -> STOP
- plan has no public artifact or metric -> STOP
IF client/verified/personal: mark N/A, proceed without artifacts.
DO NOT ask for Mom Test interviews. Credibility Acceleration is the default everywhere.
