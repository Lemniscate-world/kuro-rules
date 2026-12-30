---
name: rule-133-server-energy
description: 'Serveur Kuro : kuro-power, veille nocturne, ecran clavier, dGPU off,
  garde-fous et preuves'
trigger: always
scope: company
priority: 3
status: active
---

<!-- Generated from rules/rule_133_server_energy.md — DO NOT EDIT. scope=company priority=3 status=active -->

# RULE 133: Serveur Kuro — sobriété énergétique permanente (kuro-power) — MANDATORY

## Problem

Le serveur `gad@192.168.1.84` (laptop ASUS X550JK headless, secteur uniquement)
tourne 24/7 pour OpenClaw, LiteLLM et les crons Kuro. Sans politique explicite,
l'écran reste allumé, la dGPU NVIDIA consomme pour rien, les services desktop
tournent, le CPU reste au maximum et la machine dort rarement. Les décisions
d'économie d'énergie se perdent si elles ne sont pas écrites et automatisées :
un futur agent remet `suspend.target` en mask, rouvre une session oubliée ou
supprime le daemon sans savoir pourquoi il existe.

## Rule

Toute intervention sur l'énergie du serveur passe par `kuro-power` et respecte
ces invariants. Ils sont toujours actifs (pas de date d'expiration).

### 1. Système en place (ne pas casser sans remplacement prouvé)

| Élément | Attendu |
|---|---|
| `kuro-power.service` | actif, daemon `/usr/local/sbin/kuro_powerd.py`, config `/etc/kuro-power.conf` |
| Écran | `backlight=0` au repos ; le clavier rallume l'écran `SCREEN_AWAKE_MINUTES` (5 min) |
| dGPU NVIDIA | `OFF` via `bbswitch`, modules `nvidia*` déchargés/blacklistés, `nvidia-persistenced` masqué |
| TLP | actif en mode AC (`schedutil`, EPP `power`, boost off, WiFi power save, SATA ALPM) |
| CPU | plafond `CPU_CAP_KHZ` (1,9 GHz) au repos, boost temporaire sur charge |
| Services | bluetooth/cups/avahi/ModemManager/fwupd/snapd/kerneloops/multipathd/rtkit/upower/apport désactivés ; audio/desktop user masqués |
| Veille nocturne | `NIGHT_START`–`NIGHT_END` (00:00–06:45 `Europe/Paris`) ; réveil avant chaque cron OpenClaw essentiel (heartbeats exclus), jamais sous session active, inhibit, ou charge CPU élevée |
| Réveil | `SLEEP_END ... rc=0` attesté par `kuro-power sleep-test 25` après tout changement de code de veille |

### 2. Garde-fous opérateur

- Ne jamais laisser une session SSH/console **active** pendant la plage nocturne ;
  une session inactive >= 15 min (`SESSION_IDLE_BLOCK_MINUTES`) est ignorée
  volontairement. Une session active bloque la veille (`blocked:session`).
- Maintenance de nuit ou longue opération : `kuro-power inhibit <minutes>` avant,
  `kuro-power release` après.
- Ne jamais masquer `sleep.target` / `suspend.target`.
- Changement de politique : modifier la config ou le daemon, mettre à jour ce
  rule + `docs/SERVER_ENERGY.md` + `tests/test_kuro_powerd.py` dans le même
  changement, puis `kuro-power sleep-test 25` et vérifier le réveil réseau.

### 3. Vérifications obligatoires

```bash
kuro-power status     # etat, fenetre, plan, ecran, GPU, sessions, dernier sommeil
kuro-power plan       # prochain plan de sommeil (dry-run)
grep -E "SLEEP_START|SLEEP_END|SLEEP_FAIL|METRICS" /var/log/kuro-power.log | tail -n 20
systemctl is-active kuro-power tlp
cat /proc/acpi/bbswitch
cat /sys/class/backlight/intel_backlight/brightness
```

Après toute modification du code : `python -m pytest tests/test_kuro_powerd.py -q`
et `python -m ruff check scripts/kuro_powerd.py tests/test_kuro_powerd.py`.

### 4. Incident de référence (R116)

Le 2026-12-29, `systemctl suspend` a rendu la main avant la suspension réelle :
l'alarme RTC effacée trop tôt a laissé la machine endormie sans réveil jusqu'à
une action physique. Le daemon attend désormais la confirmation
`CLOCK_REALTIME - CLOCK_MONOTONIC >= 2 s` avant d'effacer l'alarme. Ce garde ne
doit jamais être retiré sans preuve de réveil (`kuro-power sleep-test 25`).

### 5. Limites assumées

Pendant le sommeil, SSH/WhatsApp/Telegram sont indisponibles jusqu'au réveil
(03:55 pour *Memory Dreaming*, 06:45 pour les crons de 07:00). L'autologin
console n'est pas activé par défaut (accès physique aux secrets + garde de
veille). Toute exception doit être explicite, temporaire et documentée.

### 6. Radar énergie quotidien (amélioration continue)

Deux automatisations tournent chaque jour, sans intervention humaine :

| Élément | Horaire | Rôle |
|---|---|---|
| `kuro-energy-audit.timer` (systemd --user, serveur) | 09:15 `Europe/Paris` | exécute `~/kuro-energy/kuro_energy_audit.py` (copie repo `scripts/kuro_energy_audit.py`) → `~/kuro-energy/radar/audit-latest.md` + `.json` |
| cron OpenClaw `energy-radar-daily` (isolated, annonce WhatsApp compte `kuro` vers `+22870782358`) | 08:30 UTC (09:30 Paris hiver) | relit l'audit, cherche sur le web (2-3 requêtes), écrit `~/kuro-energy/radar/AAAA-MM-JJ.md`, envoie un digest WhatsApp |

L'audit vérifie : daemon actif, TLP, écran, dGPU OFF, WiFi power save actif
sur l'interface réellement up, modules bluetooth/webcam absents, aucun échec
de veille, absence de réveils anticipés, cycles/minutes de sommeil et RAPL
moyen/max sur 24 h. Le radar **propose** (classé impact/risque) mais ne
modifie jamais `/etc`, ne fait jamais `sudo` et ne change pas la veille.

Si l'audit ou le cron manque : redéployer `scripts/kuro_energy_audit.py`
(tests `tests/test_kuro_energy_audit.py`) + unités `kuro-energy-audit.*` et
recréer le cron `energy-radar-daily` (prompt dans
`~/kuro-energy/energy_radar_prompt.txt`). Toute action issue du radar repasse
par les invariants de la section 1 et une preuve (statut/journal/test).
