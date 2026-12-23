# LEARNING — comprendre ce que je construis

## Le problème

Trop de projets, trop d'outils, trop d'informations. Le blog n'est pas le but :
c'est la **preuve** que le sujet est compris. Une publication qui dépasse la
compréhension est une dette, pas un actif.

## La règle des 3 phrases (gate de publication)

Avant de publier, répondre sans notes :

1. **Le concept** : ce que ça fait, en mots simples.
2. **L'exemple** : où ça se voit dans NeuralDBG, avec un chiffre ou une capture.
3. **La limite** : ce que ça ne prouve pas, ou quand ça échoue.

3/3 → article publiable. Sinon → **carnet de recherche** (question ouverte,
pas de claim). C'est la même honnêteté que R128.

## Le cycle de 7 jours

| Quand | Durée | Action | Sortie |
|---|---|---|---|
| Lun-Jeu | 10-15 min | Une micro-étude : un concept, un exemple, 3 phrases | Une note dans `week-01.md` |
| Ven | 10 min | Test sans notes : expliquer le concept à voix haute | Les trous identifiés |
| Sam | 20 min | Rédiger 500 mots + une capture | Un brouillon d'article |
| Dim | 15 min | Publier si 3/3, sinon carnet ; revue + thème suivant | Article ou carnet |

Un seul projet par cycle : **NeuralDBG** pour les 4 prochaines semaines.
Un seul concept par jour. Une seule question ouverte à la fois.

## La boucle de Feynman (10 min)

1. Expliquer avec des mots simples, sans jargon.
2. Repérer la phrase où tu bluffes.
3. Retourner à **une** source (un fichier, une doc, un test).
4. Réexpliquer.
5. Écrire les 3 phrases dans le carnet.

Si tu ne peux pas expliquer, le concept est trop gros : le découper.

## Le rendez-vous du dimanche — 23:30 (Lomé), ici dans OpenCode

Un seul rappel, chaque dimanche à 23:30, 10 minutes maximum. Pas de rappel
quotidien.

Règle personnelle (2026-12-20) : **ne jamais mettre un rappel en pause**. Si
l'horaire ne convient pas, on change l'heure, pas la suspension.

Déroulé :

- Semaine vide : pas de test, on propose un seul concept de 5 minutes (le gradient).
- Notes remplies : test des 3 phrases sans notes (concept, exemple NeuralDBG
  avec un chiffre, limite).
- 3/3 : plan d'article de 500 mots + capture ; sinon carnet de recherche et on
  repousse.
- Ne rien publier sans validation humaine (R120).

Trois questions quand il y a du travail :

1. Qu'as-tu compris, en une phrase ?
2. Où as-tu l'impression de bluffer ?
3. Quelle question reste ouverte ?

## Où le blog est publié

Sur le blog existant, pas sur une nouvelle plateforme :
https://lemniscate-world.github.io/Lemniscate-world/blog/

Le brouillon vit dans `LEARNING/neuraldbg/`. Je prépare le fichier Markdown et
l'entrée d'index ; tu relis et tu valides ; ensuite on pousse. Si le test des 3
phrases n'est pas passé, rien n'est publié : la note reste privée et on repousse.

## Medium — un miroir, pas un deuxième blog

Ordre fixe : le blog existant d'abord, Medium ensuite. On importe l'URL de
l'article avec « Import a story » ; Medium ajoute automatiquement le lien
canonique vers l'original. Même texte, même image, aucun rewrite.

- Une fois par semaine, le lundi — jamais les billets auto-générés.
- Import manuel de 5 minutes : pas d'API Medium stable, donc pas d'automatisation.
- Vérifier après publication que la page Medium pointe bien vers l'URL originale.
- Si le miroir devient une charge, on le coupe : le blog canonique suffit.

## Le dimanche n'est pas une deadline

Le dimanche est un point de contrôle, pas une obligation. Si le concept n'est
pas prêt, on écrit « reporté » et on continue la semaine suivante. Un blog
publié trop tôt est une dette ; un blog reporté ne coûte rien.

## Le parking à idées

Tout ce qui n'est pas le concept du jour va dans `parking-lot.md`. On ne perd
pas l'idée, on ne l'ajoute pas à la charge mentale. On la reprend le dimanche.

## Ce qu'on ne fait pas

- Pas 3 projets en parallèle : un seul, quatre semaines.
- Pas 30 posts : un article par semaine.
- Pas de nouveau dashboard : un fichier Markdown.
- Pas de publication sans les 3 phrases.
- Pas de réponse à toutes les questions : une par jour.

## Semaine 1

`LEARNING/neuraldbg/week-01.md` — pourquoi un gradient disparaît.
