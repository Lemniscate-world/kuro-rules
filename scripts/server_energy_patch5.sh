#!/usr/bin/env bash
# Patch 5 kuro-power :
#  - sessions inactives (>= 15 min) ne bloquent plus la veille ;
#  - WiFi power save actif (iw + NetworkManager conf) ;
#  - bluetooth + webcam decharges/blacklistes (inutilises sur serveur) ;
#  - SATA ALPM med_power_with_dipm via TLP.
set -uo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo "[FAIL] root requis" >&2
  exit 2
fi

install -m 755 /home/gad/kuro-energy/kuro_powerd.py /usr/local/sbin/kuro_powerd.py

if ! grep -q '^SESSION_IDLE_BLOCK_MINUTES=' /etc/kuro-power.conf; then
  echo 'SESSION_IDLE_BLOCK_MINUTES=15' >> /etc/kuro-power.conf
fi

# WiFi power save : runtime + persistant NetworkManager
iw dev 2>/dev/null | awk '$1=="Interface"{print $2}' | while read -r iface; do
  iw dev "$iface" set power_save on >/dev/null 2>&1 || true
done
cat > /etc/NetworkManager/conf.d/99-kuro-wifi-powersave.conf <<'EOF'
[connection]
wifi.powersave = 3
EOF
systemctl reload NetworkManager >/dev/null 2>&1 || true

# Bluetooth + webcam inutilises
cat > /etc/modprobe.d/99-kuro-unused.conf <<'EOF'
blacklist bluetooth
blacklist btusb
blacklist btrtl
blacklist btintel
blacklist btbcm
blacklist rfcomm
blacklist uvcvideo
EOF
modprobe -r btusb bluetooth uvcvideo >/dev/null 2>&1 || true

# SATA ALPM (SSD) via TLP
if ! grep -q '^SATA_LINKPWR_ON_AC=' /etc/tlp.d/99-kuro-power.conf 2>/dev/null; then
  echo 'SATA_LINKPWR_ON_AC=med_power_with_dipm' >> /etc/tlp.d/99-kuro-power.conf
fi
tlp start >/dev/null 2>&1 || systemctl restart tlp.service >/dev/null 2>&1 || true

systemctl restart kuro-power.service
sleep 3

echo "kuro-power: $(systemctl is-active kuro-power.service)"
echo "CONFIG: $(grep -E '^SESSION_IDLE_BLOCK_MINUTES=' /etc/kuro-power.conf)"
echo "WIFI: $(iw dev wlp3s0 get power_save 2>&1 || true)"
echo "MODULES: $(lsmod | awk '$1 ~ /^(bluetooth|btusb|uvcvideo)$/ {print $1}' | tr '\n' ' ')"
echo "SATA: $(for f in /sys/class/scsi_host/host*/link_power_management_policy; do cat "$f" 2>/dev/null; done | sort -u | tr '\n' ' ')"
echo "WHO -U: $(who -u 2>/dev/null | tr '\n' '|')"
kuro-power status 2>/dev/null | sed -n '1,11p'
echo "READY"
