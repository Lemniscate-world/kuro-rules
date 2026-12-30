# Credibility Acceleration Template — [Project Name]

> Adopted strategy: prove the tool's utility in public while building it, by
> solving real, complex, known problems — challenges, competitions, benchmarks,
> real-world datasets, upstream bugs — instead of interviews.

## 1. Credibility Plan (`credibility_plan.md`)

- **Project**: [name]
- **Tool / wedge**: [one line]
- **Problem it proves to solve**: [one line]
- **Challenge sourcing**: link to `challenges/SOURCING.md` (or project equivalent)
- **Target challenge #1**: [name, platform, URL, deadline, prize if any]
- **Why this challenge**: [data profile fit, known complexity, accessibility]
- **Public artifact**: [report / notebook / PR / benchmark link]
- **Success metric**: [e.g. 7/7 injected bugs detected, 0 false positives, leaderboard rank, merged PR]
- **Time-box**: [days]
- **Fallback challenge**: [name + URL]

## 2. Challenge Sourcing Notes

| Candidate | Platform | Deadline | Data profile / why it fits | Score /20 | Status |
| --- | --- | --- | --- | ---: | --- |
| | | | | | |

Scoring (0-4 each): problem/data-quality intensity, access & reproducibility,
deadline fit, proof value (prize/visibility), effort fit.

## 3. Proof Ledger (`credibility_results.md`)

| Date | Proof type | Artifact URL | Metric | Reproducible? | Notes |
| --- | --- | --- | --- | --- | --- |
| | challenge / benchmark / PR / report / adoption | | | yes/no | |

Proof types: challenge/competition solved, public benchmark/leaderboard,
merged PR or accepted issue, real-world dogfooding report, open-data bug report,
dated adoption signal (downloads/stars/issues/users).

## 4. Decision (`decision.md`)

- Verdict: GO / ADJUST / NO-GO
- Evidence for:
- Evidence against:
- Next challenge or next feature:
- Date + reviewer:

## Quick Reference — Credibility Acceleration Gate (R2)

- No interviews required. Public, reproducible, measurable proof is the gate.
- Phase 0-10%: `credibility_plan.md` first, no production code before it.
- Default gate: 3 public proofs (or 1 strong proof: competition solved,
  benchmark result, merged PR, real-world report).
- Every challenge must produce: evidence + product gap (issue/test) + public artifact.
- Negative signal: classify failure type first (R64), do not kill immediately.
- Competitions do not replace adoption/willingness-to-pay signals.
