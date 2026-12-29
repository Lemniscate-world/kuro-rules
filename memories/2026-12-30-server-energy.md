---
type: lesson
scope: company
applies_to: ["scripts/kuro_powerd.py", "scripts/server_energy_setup.sh", "rules/rule_133_server_energy.md"]
why: le serveur laptop gad-X550JK sert 24/7 ; chaque watt evite est un gain permanent
promote_to_rule: true
---

# 2026-12-30 — Serveur Kuro : sobriete energetique (kuro-power)

## Lesson

- Le serveur `gad@192.168.1.84` (ASUS X550JK, Ubuntu headless, secteur seul) est
  gere par `kuro-power.service` (`/usr/local/sbin/kuro_powerd.py`, config
  `/etc/kuro-power.conf`, CLI `kuro-power`). Ecran off + reveil clavier 5 min,
  dGPU OFF (bbswitch), TLP AC, cap CPU 1,9 GHz, services inutiles desactives,
  veille nocturne 00:00-06:45 Europe/Paris avec reveil avant les crons OpenClaw.
- `systemctl suspend` peut rendre la main AVANT la suspension reelle : ne jamais
  effacer l'alarme RTC tant que l'ecart `CLOCK_REALTIME - CLOCK_MONOTONIC`
  n'a pas confirme le dodo (incident 20:48 le 29/12, corrige). Valider tout
  changement de veille par `kuro-power sleep-test 25` -> `SLEEP_END ... rc=0`.
- Les sessions SSH/console actives bloquent la veille (securite) ; depuis
  patch5, celles inactives >= 15 min ne bloquent plus. Maintenance : poser
  `kuro-power inhibit <minutes>` puis `kuro-power release`.

## How to apply

- Lire `rules/rule_133_server_energy.md` avant toute intervention energie/serveur.
- Verifications : `kuro-power status`, `kuro-power plan`,
  `tail -n 20 /var/log/kuro-power.log`, `kuro-power status | grep ecran`.
- Ne pas remasquer `suspend.target` ; ne pas laisser une session interactive
  ouverte pendant la plage nocturne sauf besoin (ou poser un inhibit explicite).
