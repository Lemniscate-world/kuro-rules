---
name: rule-130-progressive-table
description: Tableau progressif des liens mis à jour à chaque prompt — MANDATORY
trigger: always
scope: company
priority: 4
status: active
---

<!-- Generated from rules/rule_130_progressive_table.md — DO NOT EDIT. scope=company priority=4 status=active -->

# RULE 130: Tableau Progressif des Liens — Mis à Jour à Chaque Prompt — MANDATORY

## Problem

Dans une session longue, les concepts, décisions, fichiers et preuves
s'empilent dans des messages séparés. L'utilisateur doit redemander « où on en
est ? » et l'IA suppose que le lien entre `ctx_hash`, le cache, le test et la
prochaine étape est évident. Résultat : on répète, on oublie une branche, et
une correction peut contredire une décision prise dix prompts plus tôt. Les
règles R118 (clarté) et R127 (un problème à la fois) ne disent pas comment
conserver la carte vivante de ce qui est lié à quoi.

## Rule

**Chaque projet tient un tableau progressif des liens, stocké dans un fichier
versionné et mis à jour à chaque prompt.** Le tableau relie : concept → état →
preuve → liens avec les autres lignes → prochaine étape. Il est affiché (ou sa
version active) dans la réponse.

### 1. Colonnes obligatoires

| # | Concept | C'est quoi (définition simple) | État | Preuve | Liens | Prochaine étape |
|---|---|---|---|---|---|---|

- **#** : identifiant stable (`C1`, `C2`, ...) pour citer une ligne.
- **Concept** : nom court en langage utilisateur.
- **C'est quoi** : définition simple, sans jargon non défini (R118).
- **État** : `idée`, `en cours`, `fait`, `bloqué`, `obsolète`.
- **Preuve** : `fichier:ligne`, test, commande, log ou date. Jamais « ça marche ».
- **Liens** : lignes liées (`→ C4`, `dépend de C2`, `cause C7`), pour suivre la chaîne.
- **Prochaine étape** : une action concrète ou `—` si terminé.

### 2. Emplacement

- Par défaut : `docs/PROGRESSIVE_TABLE.md` (sinon `PROGRESSIVE_TABLE.md` à la racine).
- Le fichier est versionné avec le projet, pas un fichier temporaire.
- Si un tableau existe déjà dans le projet, on le met à jour au lieu d'en créer un second.

### 3. Mise à jour à chaque prompt

1. **Avant de répondre** : relire la table et repérer la ligne active.
2. **Pendant le travail** : ajouter toute nouvelle ligne (concept, fichier, décision,
   erreur) ; mettre à jour l'état et la preuve des lignes touchées ; créer les
   liens explicites entre lignes.
3. **Une ligne ne se supprime pas** : elle passe en `obsolète` avec la date et
   le lien vers son remplaçant (traçabilité).
4. **Chaque prompt** : mettre à jour le fichier si un fait, un état, un lien ou
   une preuve change ; sinon le dire (« table inchangée, ligne active C4 »).
5. **Affichage** : inclure dans la réponse la version courte (lignes actives)
   ou le tableau complet s'il tient en quelques lignes ; jamais de renvoi muet
   vers un tableau invisible.
6. **Preuve obligatoire** : une ligne `fait` sans preuve vérifiable reste `en cours`.

### 4. Exemple concret

| # | Concept | C'est quoi | État | Preuve | Liens | Prochaine étape |
|---|---|---|---|---|---|---|
| C1 | Plafond 2 $/mois | Argent réel max pour les API LLM | fait | `OpenQuant/.env` + solde DeepSeek | → C2, C3 | alerte à 1,50 $ |
| C2 | Cache sémantique | Réutilise une réponse locale si question + contexte proches | fait | 8 entrées / 3 hits après reset | ← C1 ; → C4 | surveiller le taux de hit |
| C3 | `ctx_hash` | Empreinte du contexte ; identique = seule condition pour relire une réponse | fait | `episode/brain.py` | ← C1 ; → C4 | garder le hash stable de `should_continue` |
| C4 | Hash stable `should_continue` | Hash de perf + erreurs trading, pas du snapshot complet | fait | test `test_call_transmet_cache_ctx_stable` | ← C2, C3 | aucun |

Lecture : `C1` finance `C2` et `C3` ; `C2` ne peut lire une réponse que si `C3`
est identique ; `C4` rend ce contexte stable pour la méthode répétitive.

### 5. Anti-patterns

- ❌ Tableau mis à jour seulement en fin de session.
- ❌ Ligne « fait » sans fichier, test ou commande.
- ❌ Lignes sans liens entre elles : liste plate, pas une carte.
- ❌ Définitions avec jargon non expliqué.
- ❌ Réponse qui dit « comme expliqué avant » sans redonner la ligne active.
- ✅ Un nouvel élément = une nouvelle ligne + ses liens + sa preuve + sa suite.

## Verification

- [ ] Le fichier tableau existe et contient les 7 colonnes obligatoires.
- [ ] Chaque ligne a un ID, un état et une preuve ou une action.
- [ ] Les liens entre lignes sont explicites (`→ Cx`, `← Cx`).
- [ ] Le fichier est à jour après le dernier prompt.
- [ ] La réponse affiche la version active du tableau.
- [ ] Aucune ligne supprimée sans passage en `obsolète` daté.

## References

- R118 : clarté permanente — définir chaque terme, une idée par étape.
- R127 : un seul problème à la fois — la ligne active montre l'ordre.
- R116 : regression guards — la preuve empêche de croire un fait non vérifié.
- R115 : validation pipeline — preuves progressives avant de conclure.

---

**Créée**: 2026-12-25
**Source**: demande utilisateur — « un tableau progressif suivant les liens entre tout, mis à jour à chaque prompt ».
**Applies to**: toutes les sessions projet.
**Enforcement**: MANDATORY — tableau mis à jour et affiché à chaque prompt.
