# Marketing Day — 75 minutes pour rendre un projet visible

Goal: terminer la séance avec **une publication réellement exploitable** et
**trois personnes susceptibles de s'intéresser au projet**. Pas de logo, pas de
refonte du site, pas de préparation de 30 publications.

Politique associée : `rules/rule_128_marketing_day.md`.

## Prerequisites

- Un projet actif choisi dans `Epingle_Projets.md` (NeuralDBG, OpenQuant,
  NeuroDose ou autre projet Actif/Validation).
- `TRUTH_DAILY.md` du jour lu : les chiffres publiés en viennent.
- Accès au dépôt du projet et à un moyen de capture (screenshot, terminal,
  téléphone pour une vidéo courte).
- Un réseau principal décidé à l'avance (X, Reddit, Discord, HN ou blog).
- Le template `MARKETING_MEMORY/marketing-day-template.md` ouvert.

## Steps

### 1. Choisir le projet — 15 min

1. Lister les projets actifs et leur dernière avancée réelle des sept derniers jours.
2. Éliminer ceux sans preuve démontrable cette semaine.
3. Choisir un seul projet et noter la raison en une phrase.
4. Vérifier la rotation : éviter le même projet que la séance précédente.

Output attendu : `Projet: <nom> — <avancée datée et sourcée>`.

### 2. Trouver le message — 15 min

Répondre par écrit à trois questions, une phrase chacune :

1. Quel problème ce projet résout-il ?
2. Pour qui ?
3. Qu'est-ce qui le rend intéressant maintenant ?

Choisir ensuite une catégorie : Build in public, Technical insight, Product
demonstration ou Research & vision. Vérifier chaque affirmation contre
`TRUTH_DAILY.md` et le dépôt ; supprimer tout claim non sourcé.

Output attendu : un paragraphe de trois phrases et la catégorie retenue.

### 3. Créer la preuve — 25 min

1. Capturer le travail réel : capture d'écran, démonstration, schéma ou vidéo ≤ 30 s.
2. Montrer un avant/après ou un chiffre vérifiable quand c'est possible.
3. Anonymiser secrets, chemins locaux, emails et données personnelles (R94-v2).
4. Si c'est un prototype, l'écrire dans la preuve elle-même.
5. Sauver l'asset dans `outputs/assets/` ou dans le dossier de session.

Output attendu : un fichier asset et une légende factuelle.

### 4. Publier et distribuer — 20 min

1. Rédiger le post ; pour X, un brouillon peut venir de
   `python scripts/gen_x_posts.py --apply --only <Projet>`, puis être réécrit.
2. Faire valider le texte (R120), puis publier sur le réseau principal choisi.
3. Choisir trois personnes concernées par le problème (pas des influenceurs).
4. Envoyer trois messages personnalisés : contexte, lien, question ouverte.
5. Logger chaque action dans `docs/tracking/acquisition_tracker.md` dans les
   5 min (R99).
6. Remplir la session dans
   `MARKETING_MEMORY/marketing-day-YYYY-MM-DD-<projet>.md`.

Output attendu : URL de publication, trois contacts, tracker à jour.

## Expected outputs

- `MARKETING_MEMORY/marketing-day-YYYY-MM-DD-<projet>.md` complété.
- Une publication en ligne.
- Trois contacts tracés.
- `docs/tracking/acquisition_tracker.md` mis à jour.

## Rollback

- Publication erronée : éditer ou supprimer immédiatement, corriger dans le même
  canal, noter l'incident dans la session.
- Fuite de secret : révoquer la clé, retirer le post, appliquer R76 et R88.
- Séance interrompue : noter `incomplet`, ne pas inventer de preuve ; reprendre
  la séquence projet/message/preuve à la prochaine séance.
