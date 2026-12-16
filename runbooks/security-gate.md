# Security Gate — revue sécurité avant lancement

Goal: sortir un `SECURITY_REVIEW.md` opposable avant un lancement L3, avec
scope autorisé, findings prouvés et zéro Critical/High ouvert.

Politique associée : `rules/rule_129_security_gate.md`.

## Prerequisites

- Dépôt du projet et liste des surfaces exposées (URLs, API, uploads, auth).
- Autorisation écrite du propriétaire du scope (actifs lambda-Section ou cible
  sous accord). Jamais de cible tierce, jamais de prod sans accord explicite.
- Skills Claude-BugHunter installées :
  `Get-ChildItem "$HOME\.agents\skills" -Filter "hunt-*"` doit lister les
  classes (commit épinglé `8107feba70652b4593099b6e69614e501dc5cc9c`, manifeste
  dans `$HOME\.agents\.skill-manifests\claude-bughunter.txt`).
- Pour un test live uniquement : instance ARTEX self-hosted
  (`http://localhost:8787`), tâche scopée sur les domaines autorisés, budget
  défini. Sinon, la revue reste statique/défensive.

## Steps

### 1. Cadrer le scope (écrit, avant tout probe)

1. Lister dans `SECURITY_REVIEW.md` : dépôts, URLs, environnements, dates.
2. Nommer le propriétaire qui autorise (ou la référence de l'accord écrit).
3. Exclure explicitement la production, les comptes réels et les tiers.
4. Sans ce cadre écrit, aucun outil offensif n'est lancé.

### 2. Revue défensive (par défaut)

1. Laisser les skills se déclencher par classe : `hunt-source-leak` (secrets,
   `.env`, source maps), `hunt-auth-bypass`, `hunt-idor`, `hunt-cors`,
   `hunt-csrf`, `hunt-file-upload`, `hunt-ssrf`, `hunt-llm-ai` si le produit a
   une surface IA.
2. Vérifier le code : contrôles d'accès sur chaque endpoint, validation des
   entrées, secrets dans l'historique git et les bundles JS, dépendances
   (`npm audit`, `pip-audit`, `bandit`).
3. Toute affirmation non prouvée reste `open` : appliquer la 7-Question Gate de
   `triage-validation` avant de qualifier un finding.

### 3. Test live autorisé (optionnel)

1. Créer une tâche ARTEX limitée au scope de l'étape 1, avec budget et gates
   d'approbation.
2. Récupérer uniquement les findings **vérifiés** avec leur preuve
   requête/réponse ; noter l'ID de tâche dans `SECURITY_REVIEW.md`.
3. Ne jamais importer un finding sans preuve ni tester hors du scope déclaré.

### 4. Rédiger le rapport

1. Ouvrir `SECURITY_REVIEW.md` à la racine du projet.
2. Remplir le tableau de findings :

   | ID | Classe | Gravité | Preuve | Statut | Échéance |
   |---|---|---|---|---|---|
   | S-01 | secrets / IDOR / SSRF | Critical / High / Medium / Low | `fichier:ligne` ou requête/réponse | open / fixed / accepted | date |

3. Lister les correctifs retenus et les findings acceptés (acceptation écrite
   datée).
4. Vérifier qu'aucun Critical/High n'est `open`.

### 5. Corriger et retester

1. Corriger les Critical/High en priorité, retester la preuve.
2. Passer le statut à `fixed` uniquement avec une preuve après correctif.
3. Tout finding qui revient ajoute un test de non-régression (R116).

### 6. Tracer dans Kuro

1. Ajouter `Sécurité: YYYY-MM-DD ✅` (ou `⚠️` si finding accepté) sur la ligne
   du projet dans `Epingle_Projets.md`.
2. Noter dans `SESSION_SUMMARY.md` : date, chemin du rapport, findings par
   gravité, prochaine revue (<= 90 jours).

## Expected outputs

- `SECURITY_REVIEW.md` complété avec scope, méthode, tableau et preuves.
- `Epingle_Projets.md` et `SESSION_SUMMARY.md` à jour.
- Zéro Critical/High `open`.

## Rollback

- Cible hors scope ou autorisation manquante : arrêter les probes, supprimer
  les collects, noter l'incident dans `SESSION_SUMMARY.md`.
- Secret exposé : révoquer la clé immédiatement, purger l'historique si besoin
  (R76/R88), puis reprendre le gate.
- Finding accepté mais bloquant : revenir à `bloqué`, ne pas lancer.
