# Marketing Day — 2026-12-10 — NeuralDBG

Statut : **en attente d'envoi** (publication et contacts préparés, non envoyés).

## 1. Projet

- Projet : **NeuralDBG** (`LambdaSection/NeuralDBG`, public, v1.3.2 sur PyPI).
- Avancée réelle : run du quickstart public le 2026-12-10 (torch 2.12.1+cpu,
  neuraldbg 1.3.1 local) — diagnostic en 5 steps d'un MLP saboté.
- Source : `quickstart.py` du dépôt + `neuraldbg_report.json` du run.
- Pourquoi ce projet : preuve immédiatement démontrable, dépôt public,
  v1.3.2 installable ; OpenQuant (45 %) reste contraint par l'anti-leak alpha
  et NeuroDose (27 %) a moins de matière cette semaine.
- Séance précédente : aucune (première séance R128).

## 2. Message

- Problème résolu : un entraînement PyTorch échoue (NaN, gradient qui
  disparaît ou explose) et l'on debug en regardant les courbes, sans savoir
  quelle couche et quel step sont responsables.
- Public : ingénieurs ML, chercheurs et indies qui entraînent des modèles
  PyTorch sans équipe MLOps dédiée.
- Intérêt maintenant : un run reproductible de 5 steps nomme la couche
  (`ReLU_1`) et le step (0) avec 95 % de confiance, en local.
- Catégorie : **Product demonstration**.

## 3. Preuve

- Type : démonstration exécutée + carte de diagnostic.
- Run : `python quickstart.py` (MLP 10→5→1, tous les poids forcés à `1e-8`).
- Sortie réelle :

```text
[95%] Root cause candidate: gradient vanishing originated in 'ReLU_1' at step 0
[95%] Root cause candidate: data distribution shift originated in 'Linear_0' at step 1
[85%] Gradient vanishing originated in layer 'ReLU_1' at step 0
```

- Fichiers :
  - `MARKETING_MEMORY/marketing-day-2026-12-10-neuraldbg/proof.png`
  - `MARKETING_MEMORY/marketing-day-2026-12-10-neuraldbg/quickstart-output.txt`
- Claims vérifiés : sortie console et `neuraldbg_report.json` du run.
- Limite assumée : modèle synthétique saboté, pas un modèle client. La carte
  l'indique (« weights deliberately set to 1e-8 »).
- Sanitization : aucun chemin local, token, email ou donnée personnelle dans
  les assets ; le cache de tenseurs du rapport n'est pas publié.

## 4. Publication

- Réseau principal : **X** (hub LambdaSection, anglais).
- Statut : **à publier par l'humain** (R120).
- Post principal (215 caractères) :

```text
I broke a 2-layer MLP on purpose: all weights set to 1e-8.

NeuralDBG named the failure in 5 steps: gradient vanishing in ReLU_1 at step 0, 95% confidence.

Runs locally. No dashboard.

#PyTorch #DeepLearning #MLOps
```

- Image : `proof.png` (1200×675, 16:9).
- Alt text : « NeuralDBG diagnostic card: a 2-layer MLP with all weights set to
  1e-8; root cause candidate is gradient vanishing in ReLU_1 at step 0 with
  95% confidence; a data distribution shift is also flagged in Linear_0 at
  step 1; loss history over 5 steps; the run is CPU-only and local. »
- Réponse (thread, lien hors post principal — R94) :

```text
Code + reproducible quickstart: https://github.com/LambdaSection/NeuralDBG
```

## 5. Contacts (3 maximum)

| Personne | Contexte / pourquoi elle | Canal | Envoyé le | Réponse |
|---|---|---|---|---|
| Panos Gkilis (TrainProof) | Évaluateur chaud, a répondu 10/10 ; bundle Linux promis le 11/10, toujours en retard | Email `bedvibe@bedvibe.studio` | — | — |
| tangyuan499-commits | A ouvert #208063 (GradScaler `scale=0` → gradients NaN), 0 réponse, 4-5/12 | Commentaire GitHub pytorch/pytorch#208063 | — | — |
| Gabriel Francisco (@soueuchico) | A staré NeuralDBG ; Senior Staff SWE + MSc IA, audience ML infra | DM X | — | — |

### Contact 1 — Panos (email, chaud)

Le brouillon `leads_pending/MAIL_PANOS_final_2026-11-08.txt` est prêt, avec la
pièce jointe `panos_repro_dfc23c60.zip`. **Corriger avant envoi** : la phrase
« Three weeks late » est devenue fausse (environ neuf semaines). Remplacer par
« Nine weeks late — my 48h promise of Oct 11 slipped. » puis relire la promesse
des 48 h. Ne pas envoyer sans validation humaine (leads_pending/SENT_local.md).

### Contact 2 — tangyuan499-commits (commentaire GitHub)

> Reproduced on Windows 11 / CPU with torch 2.12.1+cpu, using your script
> unchanged: `m.weight` is all NaN after one `step()`, and
> `scaler.get_scale()` stays `0.0`. So this is not platform-specific.
>
> The first non-finite values are already in `m.weight.grad` after
> `scaler.scale(loss).backward()`; `step()` is what writes them into the
> weights. A guard on non-finite `inv_scale` before the foreach unscale would
> catch it at the source.
>
> Happy to test a proposed patch on CPU/Windows if you open a PR.

### Contact 3 — Gabriel Francisco (DM X, tiède)

> Hey Gabriel — thanks for starring NeuralDBG. I just published a 5-step demo
> where it localizes a vanishing gradient to ReLU_1 at step 0 (95% confidence),
> fully local.
>
> Since you work on ML infra, I'd value your take — especially a training
> failure where it misses. No pitch, just feedback.

Si le DM est fermé, ne pas insister : passer à un autre stargazer ML
(`Zijie-Tian`, @zijie_tian) la semaine suivante. Un seul ping par personne.

## 6. Suite

- Résultat observable : à remplir après publication (vues, réponses, clics).
- Prochain projet pressenti : **OpenQuant** (45 %, Actif) si une avancée
  démontrable existe dans les 7 jours ; sinon NeuroDose (27 %, angle recherche).
- Statut : `incomplet` tant que la publication et les trois envois ne sont pas
  faits, puis `terminé` après tracking R99.

## 7. À logger dans R99 après envoi

Ajouter dans `docs/tracking/acquisition_tracker.md` :

- Section 1 (posts) : `2026-12-10 | X (hub) | NeuralDBG: vanishing gradient
  localized to ReLU_1 at step 0, 95% | <url> | à mesurer`.
- Section 3 (contacts) : une ligne par contact avec le canal et la date.
- Section 4 (suivi 24 h) : une échéance à J+1 pour chaque contact.

## 8. Note produit (hors marketing)

En testant le repro de #208063, NeuralDBG a classé les gradients NaN en
« gradient vanishing » (layer `root`, step 0). C'est une limite de détection à
traiter séparément (R127), pas un claim de cette séance. Ne pas l'utiliser en
communication tant que ce n'est pas corrigé.
