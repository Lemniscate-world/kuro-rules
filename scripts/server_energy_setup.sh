#!/usr/bin/env bash
# server_energy_setup.sh - bootstrap energia du serveur Kuro (gad@192.168.1.84).
# A lancer UNE FOIS en root depuis le dossier deploye (~/kuro-energy) :
#   sudo bash ~/kuro-energy/server_energy_setup.sh
#
# Effets (idempotents) :
#   - installe tlp, powertop, bbswitch-dkms (best effort) ;
#   - ecran eteint (backlight=0) et dGPU NVIDIA hors tension (bbswitch + blacklist) ;
#   - desactive les services inutiles (bluetooth, cups, avahi, ModemManager, fwupd,
#     snapd, kerneloops, multipathd, rtkit, upower, apport...) et les services audio
#     utilisateur (pipewire/wireplumber/speech-dispatcher/snapd-desktop) ;
#   - capot ignore (logind) pour ne pas suspendre par accident ;
#   - installe /usr/local/sbin/kuro_powerd.py + /usr/local/bin/kuro-power +
#     kuro-power.service (gestion energie continue + veille nocturne intelligente) ;
#   - mesure la puissance package RAPL avant/apres et ecrit un rapport lisible.
#
# Ne touche pas : openclaw, litellm, kuro-api/daemon, kuro-watchdog, ssh, reseau.
set -uo pipefail

REPORT_DIR="/home/gad/kuro-energy"
REPORT="$REPORT_DIR/bootstrap-report.txt"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DAEMON_SRC="$SCRIPT_DIR/kuro_powerd.py"
TARGET_USER="gad"
TARGET_HOME="/home/gad"
TARGET_UID="$(id -u "$TARGET_USER" 2>/dev/null || echo 1000)"
USER_RUNTIME="/run/user/$TARGET_UID"

if [ "$(id -u)" -ne 0 ]; then
  echo "[FAIL] root requis : sudo bash $0" >&2
  exit 2
fi
if [ ! -f "$DAEMON_SRC" ]; then
  echo "[FAIL] kuro_powerd.py introuvable a cote du script ($DAEMON_SRC)" >&2
  exit 2
fi

mkdir -p "$REPORT_DIR"
log() { printf '%s\n' "$*" | tee -a "$REPORT"; }
section() { log ""; log "===== $* ====="; }

: > "$REPORT"
log "kuro-energy bootstrap $(date -u +%Y-%m-%dT%H:%M:%SZ) host=$(hostname) kernel=$(uname -r)"

measure_rapl() {
  python3 - "$1" <<'PY'
import sys, time
secs = float(sys.argv[1])
p = "/sys/class/powercap/intel-rapl:0/energy_uj"
try:
    a = int(open(p).read())
    t = time.time()
    time.sleep(secs)
    b = int(open(p).read())
    dt = time.time() - t
    print(f"{(b - a) / 1e6 / dt:.2f}")
except Exception as exc:
    print(f"n/a ({exc})")
PY
}

# --------------------------------------------------------------------- 1) baseline
section "1. BASELINE (avant modifications)"
BASELINE_W="$(measure_rapl 20)"
log "RAPL package CPU moyen 20s AVANT : ${BASELINE_W} W"
log "gpu avant   : $(cat /proc/acpi/bbswitch 2>/dev/null || echo 'bbswitch absent')"
log "backlight   : $(cat /sys/class/backlight/intel_backlight/brightness 2>/dev/null || echo n/a) / $(cat /sys/class/backlight/intel_backlight/max_brightness 2>/dev/null || echo n/a)"

# --------------------------------------------------------------------- 2) paquets
section "2. PAQUETS (tlp, powertop, bbswitch-dkms)"
export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a
apt-get update -qq >/dev/null 2>&1 || log "WARN apt-get update (reseau ?)"
if apt-get install -y -qq tlp powertop >/dev/null 2>&1; then
  log "OK installes : tlp powertop"
else
  log "WARN echec installation tlp/powertop (suite sans TLP)"
fi
if apt-get install -y -qq bbswitch-dkms >/dev/null 2>&1; then
  log "OK installe : bbswitch-dkms"
else
  log "WARN echec installation bbswitch-dkms (DKMS ? suite sans coupure dGPU)"
fi
log "dkms: $(dkms status 2>/dev/null | grep -i bbswitch | head -2 || echo 'aucun bbswitch')"

# --------------------------------------------------------------------- 3) TLP (AC only)
section "3. TLP (profil secteur)"
systemctl disable --now power-profiles-daemon.service >/dev/null 2>&1 || true
systemctl mask power-profiles-daemon.service >/dev/null 2>&1 || true
mkdir -p /etc/tlp.d
cat > /etc/tlp.d/99-kuro-power.conf <<'EOF'
# Kuro power - serveur portable sur secteur uniquement (pas de batterie)
CPU_SCALING_GOVERNOR_ON_AC=schedutil
CPU_ENERGY_PERF_POLICY_ON_AC=power
CPU_BOOST_ON_AC=0
RUNTIME_PM_ON_AC=auto
USB_AUTOSUSPEND=1
WIFI_PWR_ON_AC=on
SOUND_POWER_SAVE_ON_AC=1
NMI_WATCHDOG=0
EOF
systemctl enable tlp.service >/dev/null 2>&1 || true
systemctl restart tlp.service >/dev/null 2>&1 || tlp start >/dev/null 2>&1 || true
log "TLP: $(systemctl is-active tlp.service 2>/dev/null || echo inactif)"
tlp-stat -s 2>/dev/null | grep -E "State|Mode" | head -2 | tee -a "$REPORT" || true

# --------------------------------------------------------------------- 4) dGPU NVIDIA OFF
section "4. dGPU NVIDIA HORS TENSION"
systemctl mask --now nvidia-persistenced.service >/dev/null 2>&1 || true
cat > /etc/modprobe.d/99-kuro-nvidia-off.conf <<'EOF'
blacklist nvidia
blacklist nvidia_drm
blacklist nvidia_modeset
blacklist nvidia_uvm
blacklist nouveau
options bbswitch load_state=0
EOF
echo "bbswitch" > /etc/modules-load.d/bbswitch.conf
modprobe -r nvidia_drm nvidia_modeset nvidia_uvm nvidia >/dev/null 2>&1 || true
modprobe bbswitch >/dev/null 2>&1 || true
if [ -e /proc/acpi/bbswitch ]; then
  echo OFF > /proc/acpi/bbswitch 2>/dev/null || true
  log "bbswitch: $(cat /proc/acpi/bbswitch)"
else
  log "WARN /proc/acpi/bbswitch absent -> dGPU non coupee (modules nvidia decharges = deja un gain)"
fi
log "modules nvidia restants: $(lsmod | awk '$1 ~ /^nvidia/ {print $1}' | tr '\n' ' ')"
update-initramfs -u -k "$(uname -r)" >/dev/null 2>&1 || true

# --------------------------------------------------------------------- 5) services inutiles
section "5. SERVICES SYSTEME DESACTIVES"
SERVICES="bluetooth.service cups.service cups-browsed.service cups.socket avahi-daemon.service avahi-daemon.socket ModemManager.service fwupd.service fwupd-refresh.timer snapd.service snapd.socket snapd.seeded.service snapd.autoimport.service kerneloops.service multipathd.service multipathd.socket rtkit-daemon.service upower.service apport.service whoopsie.service"
for svc in $SERVICES; do
  if systemctl cat "$svc" >/dev/null 2>&1; then
    if systemctl disable --now "$svc" >/dev/null 2>&1; then
      log "OK disable $svc"
    else
      log "WARN disable $svc (echec ou deja inactif)"
    fi
  fi
done

# --------------------------------------------------------------------- 6) logind capot
section "6. LOGIND (capot ignore)"
mkdir -p /etc/systemd/logind.conf.d
cat > /etc/systemd/logind.conf.d/99-kuro-power.conf <<'EOF'
[Login]
HandleLidSwitch=ignore
HandleLidSwitchExternalPower=ignore
IdleAction=ignore
EOF
systemctl kill -s HUP systemd-logind >/dev/null 2>&1 || true
log "drop-in logind ecrit + reload HUP envoye"

# --------------------------------------------------------------------- 7) services audio/desktop user
section "7. SERVICES UTILISATEUR (gad) DESACTIVES"
if [ -d "$USER_RUNTIME" ]; then
  for unit in pipewire.service pipewire.socket pipewire-pulse.service pipewire-pulse.socket \
    wireplumber.service pipewire-media-session.service pulseaudio.service pulseaudio.socket \
    speech-dispatcher.service speech-dispatcher.socket xdg-document-portal.service \
    xdg-permission-store.service snapd.session-agent.service snapd.session-agent.socket \
    snap.snapd-desktop-integration.snapd-desktop-integration.service; do
    runuser -u "$TARGET_USER" -- env XDG_RUNTIME_DIR="$USER_RUNTIME" \
      DBUS_SESSION_BUS_ADDRESS="unix:path=$USER_RUNTIME/bus" \
      systemctl --user mask --now "$unit" >/dev/null 2>&1 && log "OK mask $unit" || true
  done
fi
for sid in $(loginctl list-sessions --no-legend 2>/dev/null | awk '$4=="seat0" {print $1}'); do
  loginctl terminate-session "$sid" >/dev/null 2>&1 && log "session console $sid terminee" || true
done

# --------------------------------------------------------------------- 7b) cibles de sommeil
section "7b. CIBLES DE SOMMEIL (unmask)"
systemctl unmask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null 2>&1 || true
log "suspend.target=$(systemctl is-enabled suspend.target 2>&1 || true)"

# --------------------------------------------------------------------- 8) daemon + config + unit
section "8. INSTALLATION KURO-POWER (daemon + CLI + service)"
install -m 755 "$DAEMON_SRC" /usr/local/sbin/kuro_powerd.py
cat > /usr/local/bin/kuro-power <<'EOF'
#!/bin/sh
exec python3 /usr/local/sbin/kuro_powerd.py "$@"
EOF
chmod 755 /usr/local/bin/kuro-power

if [ ! -f /etc/kuro-power.conf ]; then
  cat > /etc/kuro-power.conf <<'EOF'
# Configuration kuro-power (serveur Kuro)
# Plage nocturne en heure locale TIMEZONE ; reveil avant les crons OpenClaw essentiels.
ENABLED=1
TIMEZONE=Europe/Paris
NIGHT_START=00:00
NIGHT_END=06:45
PREP_MINUTES=5
GRACE_MINUTES=10
MIN_SLEEP_MINUTES=20
SLEEP_ENABLED=1
SLEEP_MAX_BUSY_PCT=60
SLEEP_FAIL_BACKOFF_MIN=5
CPU_MANAGE=1
CPU_CAP_KHZ=1900000
CPU_LOAD_UP=2.5
CPU_BUSY_UP_PCT=60
CPU_HOLD_SECONDS=45
SAMPLE_SECONDS=15
METRICS_EVERY=4
BACKLIGHT_DEVICE=intel_backlight
BACKLIGHT_BRIGHTNESS=0
INHIBIT_FILE=/home/gad/.kuro/power-inhibit
STATUS_FILE=/run/kuro-power/status.json
OPERATOR_STATUS_FILE=/home/gad/.kuro/power-status.json
LOG_FILE=/var/log/kuro-power.log
OPENCLAW_USER=gad
OPENCLAW_HOME=/home/gad
OPENCLAW_BIN=/home/gad/.npm-global/bin/openclaw
OPENCLAW_EVENTS_CACHE_SEC=60
WAKE_FALLBACK_TIMES=04:00
GPU_SWITCH=/proc/acpi/bbswitch
RAPL_PATH=/sys/class/powercap/intel-rapl:0/energy_uj
POWER_STATE_PATH=/sys/power/state
WAKEALARM_PATH=/sys/class/rtc/rtc0/wakealarm
EOF
  log "config creee: /etc/kuro-power.conf"
else
  log "config existante conservee: /etc/kuro-power.conf"
fi
chmod 644 /etc/kuro-power.conf

cat > /etc/systemd/system/kuro-power.service <<'EOF'
[Unit]
Description=Kuro power manager (CPU cap, ecran/dGPU, veille nocturne intelligente)
After=multi-user.target tlp.service systemd-logind.service

[Service]
Type=simple
ExecStart=/usr/local/sbin/kuro_powerd.py daemon
Restart=always
RestartSec=10
TimeoutStopSec=20

[Install]
WantedBy=multi-user.target
EOF

install -d -o "$TARGET_USER" -g "$TARGET_USER" "$TARGET_HOME/.kuro"
INHIBIT_FILE="$TARGET_HOME/.kuro/power-inhibit"
echo $(( $(date +%s) + 900 )) > "$INHIBIT_FILE"
chown "$TARGET_USER:$TARGET_USER" "$INHIBIT_FILE"
chmod 644 "$INHIBIT_FILE"

systemctl daemon-reload
systemctl enable kuro-power.service >/dev/null 2>&1 || true
systemctl restart kuro-power.service
sleep 5
log "kuro-power.service: $(systemctl is-active kuro-power.service 2>/dev/null || echo inconnu)"
log "inhibit actif 15 min (le temps de verifier) -> kuro-power release"

# --------------------------------------------------------------------- 9) mesure apres
section "9. APRES MODIFICATIONS"
sleep 10
AFTER_W="$(measure_rapl 20)"
log "RAPL package CPU moyen 20s APRES : ${AFTER_W} W"
log "gpu apres   : $(cat /proc/acpi/bbswitch 2>/dev/null || echo 'bbswitch absent')"
log "backlight   : $(cat /sys/class/backlight/intel_backlight/brightness 2>/dev/null || echo n/a)"
log "cpu governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo n/a)"
log "cpu maxfreq : $(cat /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq 2>/dev/null || echo n/a)"
log "services actifs: $(systemctl list-units --type=service --state=running --no-legend 2>/dev/null | wc -l)"

section "10. VERIFICATION"
kuro-power status 2>&1 | tee -a "$REPORT" || true
log ""
log "-- plan actuel --"
kuro-power plan 2>&1 | tee -a "$REPORT" || true
log ""
log "-- 5 dernieres lignes du journal kuro-power --"
tail -5 /var/log/kuro-power.log 2>/dev/null | tee -a "$REPORT" || true

chown -R "$TARGET_USER:$TARGET_USER" "$REPORT_DIR" 2>/dev/null || true
log ""
log "TERMINE. Rapport: $REPORT"

# --------------------------------------------------------------------- 11) test de reveil differe
# Suspend la machine 25s dans ~2 min (detache de la session SSH) pour prouver que
# l'alarme RTC reveille bien. KURO_SKIP_WAKE_TEST=1 pour ne pas le faire.
if [ "${KURO_SKIP_WAKE_TEST:-0}" != "1" ]; then
  WAKE_LOG="$REPORT_DIR/sleep-test.log"
  : > "$WAKE_LOG"
  chown "$TARGET_USER:$TARGET_USER" "$WAKE_LOG"
  if systemd-run --on-active=120s --unit=kuro-wake-test --collect \
      --property=Type=oneshot \
      --property=StandardOutput="append:$WAKE_LOG" \
      --property=StandardError="append:$WAKE_LOG" \
      /usr/local/bin/kuro-power sleep-test 25 >/dev/null 2>&1; then
    log "Test de reveil programme a +120s (suspension 25s) -> $WAKE_LOG"
  else
    log "WARN impossible de programmer le test de reveil (systemd-run)"
  fi
fi
