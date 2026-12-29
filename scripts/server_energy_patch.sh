#!/usr/bin/env bash
# Patch 1 kuro-power : unmask des cibles de sommeil + daemon avec repli noyau + test reveil.
set -uo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo "[FAIL] root requis" >&2
  exit 2
fi
echo "suspend.target avant: $(systemctl is-enabled suspend.target 2>&1 || true)"
systemctl unmask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null 2>&1 || true
systemctl daemon-reload
echo "suspend.target apres: $(systemctl is-enabled suspend.target 2>&1 || true)"
install -m 755 /home/gad/kuro-energy/kuro_powerd.py /usr/local/sbin/kuro_powerd.py
systemctl restart kuro-power.service
sleep 3
echo "kuro-power: $(systemctl is-active kuro-power.service)"
WAKE_LOG=/home/gad/kuro-energy/sleep-test2.log
: > "$WAKE_LOG"
chown gad:gad "$WAKE_LOG"
systemd-run --on-active=20s --unit=kuro-wake-test2 --collect \
  --property=Type=oneshot \
  --property=StandardOutput="append:$WAKE_LOG" \
  --property=StandardError="append:$WAKE_LOG" \
  /usr/local/bin/kuro-power sleep-test 25 >/dev/null 2>&1 \
  && echo "test reveil programme a +20s (25s de suspension) -> $WAKE_LOG" \
  || echo "WARN systemd-run a echoue"
