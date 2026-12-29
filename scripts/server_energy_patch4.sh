#!/usr/bin/env bash
# Patch 4 kuro-power : reveil ecran sur touche clavier (login console local).
set -uo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo "[FAIL] root requis" >&2
  exit 2
fi
install -m 755 /home/gad/kuro-energy/kuro_powerd.py /usr/local/sbin/kuro_powerd.py
systemctl restart kuro-power.service
sleep 3
echo "kuro-power: $(systemctl is-active kuro-power.service)"
grep -E "screen watcher|daemon start" /var/log/kuro-power.log | tail -n 4
echo "backlight actuel: $(cat /sys/class/backlight/intel_backlight/brightness 2>/dev/null)"
echo "READY: appuie sur une touche du clavier du laptop pour tester"
