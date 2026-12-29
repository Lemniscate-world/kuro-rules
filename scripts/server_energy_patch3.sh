#!/usr/bin/env bash
# Patch 3 kuro-power : garde wake_too_soon (<5s au lieu de <20s) + retest reveil 25s.
set -uo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo "[FAIL] root requis" >&2
  exit 2
fi
install -m 755 /home/gad/kuro-energy/kuro_powerd.py /usr/local/sbin/kuro_powerd.py
systemctl restart kuro-power.service
sleep 2
echo "kuro-power: $(systemctl is-active kuro-power.service)"
WAKE_LOG=/home/gad/kuro-energy/sleep-test4.log
: > "$WAKE_LOG"
chown gad:gad "$WAKE_LOG"
systemd-run --on-active=10s --unit=kuro-wake-test4 --collect \
  --property=Type=oneshot \
  --property=StandardOutput="append:$WAKE_LOG" \
  --property=StandardError="append:$WAKE_LOG" \
  /usr/local/bin/kuro-power sleep-test 25 >/dev/null 2>&1 \
  && echo "test reveil programme a +10s (suspension 25s) -> $WAKE_LOG" \
  || echo "WARN systemd-run a echoue"
