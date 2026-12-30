---
name: rule-100-session-compliance
description: Session compliance verification
trigger: always
scope: company
priority: 10
status: active
---

<!-- Generated from rules/rule_100_session_compliance.md — DO NOT EDIT. scope=company priority=10 status=active -->

# RULE 100: Session Compliance — Vérification Obligatoire en Début de Session
## Trigger
Au TOUT DÉBUT de chaque session de travail, avant toute autre action.
## Obligation
L'agent DOIT :
1. Lire rules/COMPLIANCE_CHECKLIST.md.
2. S'il existe un dossier docs/tracking/ ou un fichier docs/launch_plan_*.md, lire obligatoirement docs/tracking/acquisition_tracker.md et le plan de lancement en début de session afin de synchroniser sa mémoire sur les publications marketing et l'historique d'acquisition.
3. Vérifier TOUTES les règles 🔴🔴 MANDATORY.
4. Signaler dans le premier message de la session l'état de conformité.
5. Si une règle mandatory est en 🔴 VIOLATED, NE PAS commencer à travailler avant correction.
## Format du message de début de session
📋 Compliance Check — {DATE}
🔴🔴 Mandatory: X/16 ✅ | ⏳ Y pending | 🔴 Z violated
🔵 Optional: X/XX ✅
⚠️ Violations: (liste si existe)

## R100-A — Règles assurées par cron / CI (2026-12-30)
Toute règle vérifiable mécaniquement DOIT avoir un cron ou un gate CI
automatique, pas seulement la bonne volonté de l'agent. Un échec de cron = 
réparation immédiate avant de continuer.

| Règle | Automatisation | Fréquence |
|---|---|---|
| R85-B portfolio frais + complet (tous projets, sections, actifs, FR/EN) | workflow `Kuro` 04:23 UTC + `Portfolio Daily` 06:17 UTC + gate `check_portfolio_freshness.py` | quotidien |
| R11/R105 propagation des règles (drift AGENTS.md) | workflow `kuro-rules-guard` | quotidien 04:00 UTC |
| R30/R76/R101/R39/R64/R91 compliance | workflow `Kuro Rules Compliance` | quotidien 08:00 UTC |
| R5/R6/R18/R93/R102/R134 tests, lint, types, sécurité | workflow `Quality` | quotidien 05:30 UTC |
| R125 harness/eval gelé | workflow `Evals` | hebdo lundi 05:45 UTC |
| R80/R85 audit des règles | workflows `Rules Audit` (06:00) + `Rules Spec` (06:15) | hebdo lundi |
| R94/R120 posts X quotidiens | tâche Windows `KuroXDaily` 20:00 | quotidien |
| R126 revue espacée | tâche Windows `KuroReview` 07:30 | quotidien |
| R96/R121/R99 réponses + tracker | tâche Windows `KuroReplies` 09:00 (+ `replies-watch` serveur) | quotidien |
| R129 security gate avant lancement | `kuro_security.py` dans `KuroWeekly --full` | hebdo lundi 07:00 |
| R85-A statuts Actif vérifiés | audité avant publication + gate portfolio (bloc actifs) | à chaque maj |

Si une règle n'est pas automatisable mécaniquement (ex. R72b jugement de
clarté, R8 esprit critique, R104 création d'issues), elle reste dans la
checklist de session et son résultat doit être prouvé dans le rapport final.
