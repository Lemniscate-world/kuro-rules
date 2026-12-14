# Semaine 1 — NeuralDBG : pourquoi un gradient disparaît

Objectif : pouvoir expliquer, en 3 phrases et avec un exemple, pourquoi un
gradient peut disparaître et comment NeuralDBG le localise.

Source unique : le dépôt `NeuralDBG`, `quickstart.py`, le rapport du run.
Durée : 10-15 min par jour. Un concept par jour, pas plus.

## Lundi — Qu'est-ce qu'un gradient ?

- Idée : la dérivée de la loss par rapport à un paramètre ; sa taille dit
  comment et combien corriger.
- À faire : lancer un step, afficher la norme de `p.grad` pour un paramètre.
- Note (3 phrases) :
- Question :

## Mardi — Que fait la rétropropagation ?

- Idée : la règle de la chaîne ; le gradient d'une couche précoce est un
  produit de dérivées des couches suivantes.
- À faire : afficher la norme des gradients par couche.
- Note (3 phrases) :
- Question :

## Mercredi — Pourquoi 1e-8 fait disparaître le gradient ?

- Idée : des poids minuscules produisent des activations minuscules ; les
  produits et ReLU peuvent rendre le gradient sous le seuil numérique.
- À faire : comparer `weights=1e-8` et `weights=1e-2`.
- Note (3 phrases) :
- Question :

## Jeudi — C'est quoi une norme de gradient par couche ?

- Idée : un scalaire qui résume la santé d'une couche ; plus lisible qu'une
  courbe de loss globale.
- À faire : calculer la norme à chaque step, repérer la première chute.
- Note (3 phrases) :
- Question :

## Vendredi — Que rajoute NeuralDBG ?

- Idée : hooks + événements + classement d'hypothèses ; il localise la
  première transition, pas seulement le symptôme final.
- À faire : lire `events` et `hypotheses` dans le rapport ; retrouver
  `ReLU_1` dans le modèle.
- Note (3 phrases) :
- Question :

## Samedi — Rédiger

- 500 mots : problème → run concret → ce que la sortie veut dire → limite.
- Une capture (`proof.png`) et une phrase de légende.
- Vérifier chaque chiffre dans le rapport.

## Dimanche — Publier ou carnet

- Test des 3 phrases sans notes.
- 3/3 : publier l'article (R110).
- Sinon : publier un carnet de recherche avec la question ouverte.
- Revue : une chose comprise, une chose floue, le thème de la semaine 2.
