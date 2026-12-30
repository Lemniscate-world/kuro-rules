# Stratégie — un blocage par projet, exécution séquentielle

Source de vérité : `blockers.local.json` (privé, gitignoré).
Chaque projet actif/validation a **un seul blocage courant** ; une seule tâche
est `active` à la fois. Une tâche `carried` est reportée : elle reste visible
dans la file et redevient active à son tour. Quand la tâche active est
terminée **avec preuve**, la suivante de la file passe `active` automatiquement.

## Prerequisites

- Fichiers locaux privés : `blockers.local.json`, `group_kpi.local.json`
  (gitignorés, jamais commités — R113).
- Gateway OpenClaw joignable pour l'envoi KPI (`openclaw message send`) ;
  sans gateway, l'échec est journalisé dans `group_kpi_state.local.json` et
  retenté au prochain passage.

## Steps

### 1. Suivre la file

Run `python scripts/kuro_strategy.py --blockers` pour voir la tâche active, la
file et le blocage courant de chaque projet.

### 2. Clôturer avec preuve et promouvoir

Run `python scripts/kuro_strategy.py --done S-001 --proof "..."`. Sans preuve
la clôture est refusée ; avec preuve la tâche suivante devient active.

### 3. Envoyer le KPI au groupe startup

Run `python scripts/kuro_kpi.py --send` (planifié lundi/jeudi) ou
`python scripts/kuro_kpi.py --send --force` pour un envoi immédiat.

## Commandes

```powershell
python scripts/kuro_strategy.py --blockers                  # tableau (active + file + par projet)
python scripts/kuro_strategy.py --done S-001 --proof "..."  # clôt l'active, promeut la suivante
python scripts/kuro_strategy.py --add-blocker Projet "Blocage" "Preuve attendue"
python scripts/kuro_strategy.py --snapshot                  # point d'historique (idempotent/jour)
python scripts/kuro_strategy.py --monthly                   # évolution vs mois précédent
python scripts/kuro_group.py --sync                         # ingère les messages du groupe startup
python scripts/kuro_kpi.py                                  # aperçu KPI (dry-run)
python scripts/kuro_kpi.py --send                           # envoi si dû (planning group_kpi.local.json)
python scripts/kuro_kpi.py --send --force                   # envoi immédiat
```

## Rituel

- **Mensuel (30 min)** : clôturer le verrou précédent (preuve ou `carried`/`dropped`),
  vérifier qu'il y a toujours 1 blocage par projet actif, ajuster la file.
- **Hebdomadaire (10 min)** : lire le KPI du groupe (lundi + jeudi par défaut) ;
  une seule action active ; tout le reste = parking.
- **Clôture** : jamais sans `--proof` (preuve vérifiable : facture, PR mergée,
  capture, log, test vert). Sans preuve, la tâche reste active.
- **Après succès** : `--done ID --proof "..."` promeut la suivante ; le KPI
  suivant (ou `kuro_kpi.py --send --force`) l'annonce au groupe.

## KPI groupe startup

- Config : `group_kpi.local.json` (cible WhatsApp + jours `[1,4]` + `min_hour`).
- État : `group_kpi_state.local.json` (`last_sent_date`, dernier échec).
- Envoi : gateway OpenClaw (`openclaw message send`), jamais de secret loggé.
- Messages du groupe lus : `kuro_group.py --sync` lit la file durable OpenClaw
  (`inbound.v1.pending.*`) et le transcript de session, écrit
  `group_messages.local.jsonl` + `group_signals.local.json` (blocages, problèmes,
  marché, actions). Le digest et le KPI reprennent le dernier signal.

## Sécurité

- `kuro_bot.py` refuse de démarrer sans `ALLOWED_CHANNEL_IDS` et `ALLOWED_USER_IDS`.
- OpenClaw : `requireMention=true` sur tous les groupes, `groupAllowFrom` limité
  au propriétaire, patterns de mention = noms explicites uniquement.
