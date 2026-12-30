---
type: lesson
scope: company
applies_to: ["scripts/kuro_whatsapp_relay.py", ".env", "kuro_discord_channels.local.json"]
why: Discord supprime (webhooks 404, bot hors serveur) ; tout le flux doit arriver sur WhatsApp
promote_to_rule: false
---

# 2026-12-30 — Relais webhooks Discord -> WhatsApp (kuro-whatsapp-relay)

## Lesson

- Les webhooks Discord historique sont morts (404) et le bot Kuro n'est membre
  d'aucun serveur : ne rien re-cabler sur Discord.
- `kuro-whatsapp-relay.service` (user systemd sur gad-X550JK, ecoute LAN
  `0.0.0.0:8791`, chemin `/hook/<token>` lu dans `~/.kuro/whatsapp-relay.token`)
  accepte le format webhook Discord (`content`, `embeds`) et l'envoie sur
  WhatsApp via `openclaw message send --channel whatsapp --account kuro
  --target +22870782358`. Healthcheck : `GET /health`.
- `.env` local (PC) et `~/kuro-rules/.env` serveur : `DISCORD_WEBHOOK_URL` pointe
  vers le relais. `kuro_discord_channels.local.json` : les 20 webhooks projet
  pointent aussi vers le relais. Backups : `*.bak-20261230-discord`.

## How to apply

- Toute nouvelle automatisation qui "postait sur Discord" utilise simplement
  `DISCORD_WEBHOOK_URL` -> le relais ; ne plus creer de webhook Discord.
- Verifier : `curl http://192.168.1.84:8791/health`,
  `tail -n 20 ~/.kuro/whatsapp-relay.log`, `systemctl --user status kuro-whatsapp-relay`.
- Les runners GitHub Actions ne joignent pas le LAN : leurs anciens posts
  Discord echouent en 404 ; les automatisations PC/serveur hebdomadaires
  couvrent le meme contenu via le relais.
