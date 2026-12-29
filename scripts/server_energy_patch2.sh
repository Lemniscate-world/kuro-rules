#!/usr/bin/env bash
# Patch 2 kuro-power : corrige la course systemctl/suspend (alarme RTC effacee trop tot)
# + retest de reveil 20 s programme a +10 s.
set -uo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo "[FAIL] root requis" >&2
  exit 2
fi
systemctl unmask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null 2>&1 || true
install -m 755 /home/gad/kuro-energy/kuro_powerd.py /usr/local/sbin/kuro_powerd.py
systemctl restart kuro-power.service
sleep 3
echo "kuro-power: $(systemctl is-active kuro-power.service)"
echo "suspend.target: $(systemctl is-enabled suspend.target 2>&1 || true)"
WAKE_LOG=/home/gad/kuro-energy/sleep-test3.log
: > "$WAKE_LOG"
chown gad:gad "$WAKE_LOG"
systemd-run --on-active=10s --unit=kuro-wake-test3 --collect \
  --property=Type=oneshot \
  --property=StandardOutput="append:$WAKE_LOG" \
  --property=StandardError="append:$WAKE_LOG" \
  /usr/local/bin/kuro-power sleep-test 20 >/dev/null 2>&1 \
  && echo "test reveil programme a +10s (suspension 20s) -> $WAKE_LOG" \
  || echo "WARN systemd-run a echoue"
