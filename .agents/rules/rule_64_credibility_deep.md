---
name: rule-64-credibility-deep
description: 'RULE 64: Negative Credibility Signal - Deep Verification Protocol'
trigger: always
scope: company
priority: 2
status: active
---

<!-- Generated from rules/rule_64_credibility_deep.md — DO NOT EDIT. scope=company priority=2 status=active -->

# RULE 64: Negative Credibility Signal - Deep Verification Protocol
## Trigger: a challenge/benchmark proof fails, scores low, or external traction is negative.
## DO NOT immediately declare the project dead.
## Step 1: Classify the Failure Type
Type | Signal | Meaning
------ | -------- | ---------
A - Wrong challenge | "This dataset/problem is not what the tool is for" | Wrong domain or challenge, not wrong tool
B - Wrong proof | "The proof exists but is not visible/reproducible" | Framing or artifact problem, not wrong tool
C - Wrong timing | "The challenge closed / problem outdated" | Pick another live challenge or pivot
D - Real rejection | Tool fails repeatedly across challenges / no real gap | Genuine NO-GO signal
E - Noise | One bad run, incomplete data, judge issue | Not a real rejection; rerun or refine
## Step 2: Deep Verification (for Type A, B, C, E only)
1. Reframe the challenge: list 3+ live challenges whose data profile matches the tool.
2. Reframe the proof: is the artifact public, reproducible, measurable? Fix report/metric.
3. Desk Research: search platforms (Kaggle, Zindi, DrivenData, AIcrowd, open data) with new keywords.
4. Tool/competitor signal: do comparable tools exist and get adopted? What gap remains?
## Step 3: Evidence Threshold
Continue if you find at least 2 of:
- 3+ matching live challenges in the last 12 months
- 1+ measurable success on a public dataset (reproducible report)
- 2+ external signals: stars, downloads, issues, forks, users
- 1+ merged PR / accepted issue / accepted benchmark result
## Step 4: Final Decision Matrix
Type D failure (2+ instances across distinct challenges) -> NO-GO, document in KNOWLEDGE_BASE/
Type A + new domain shows measurable success -> PIVOT challenge domain, not tool
Type B + reproducible report published -> PIVOT proof framing, not tool
Type C -> PIVOT to an active challenge or adjacent problem
All evidence missing after deep verification -> NO-GO
## Enforcement
IF credibility signal negative:
DO NOT: Immediately declare project dead
DO: Classify failure type first
DO: Run deep verification for Type A/B/C/E
DO: Document findings either way in credibility_results.md and KNOWLEDGE_BASE/
