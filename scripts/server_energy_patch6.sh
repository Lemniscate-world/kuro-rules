#!/usr/bin/env bash
# Patch 6 kuro-power : finitions patch5 (WiFi power save persistant + modules bt/webcam).
set -uo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo "[FAIL] root requis" >&2
  exit 2
fi

# 1) Blacklist elargie + dechargement effectif (ordre dependances)
cat > /etc/modprobe.d/99-kuro-unused.conf <<'EOF'
blacklist bluetooth
blacklist btusb
blacklist btrtl
blacklist btintel
blacklist btbcm
blacklist btmtk
blacklist rfcomm
blacklist bnep
blacklist ath3k
blacklist uvcvideo
EOF
rfkill block bluetooth >/dev/null 2>&1 || true
for m in bnep rfcomm ath3k btusb bluetooth uvcvideo; do
  modprobe -r "$m" >/dev/null 2>&1 || true
done
modprobe -r bluetooth >/dev/null 2>&1 || true
modprobe -r uvcvideo >/dev/null 2>&1 || true

# 2) WiFi power save : NetworkManager dispatcher (up/reconnect/resume)
IW_BIN="$(command -v iw || echo /usr/sbin/iw)"
cat > /etc/NetworkManager/dispatcher.d/99-kuro-wifi-powersave <<EOF
#!/bin/sh
IFACE="\$1"
ACTION="\$2"
case "\$ACTION" in
  up|dhcp4-change|connectivity-change)
    "$IW_BIN" dev "\$IFACE" set power_save on >/dev/null 2>&1 || true
    ;;
esac
EOF
chmod 755 /etc/NetworkManager/dispatcher.d/99-kuro-wifi-powersave
chown root:root /etc/NetworkManager/dispatcher.d/99-kuro-wifi-powersave

# 3) Application immediate sur les interfaces WiFi actives
for iface in $(iw dev 2>/dev/null | awk '$1=="Interface"{print $2}'); do
  "$IW_BIN" dev "$iface" set power_save on >/dev/null 2>&1 || true
done
systemctl reload NetworkManager >/dev/null 2>&1 || true

sleep 1
echo "WIFI: $(iw dev wlp3s0 get power_save 2>&1 || true)"
echo "MODULES: $(lsmod | awk '$1 ~ /^(bluetooth|btusb|uvcvideo|bnep|rfcomm|ath3k)$/ {print $1}' | tr '\n' ' ')"
echo "RFKILL: $(rfkill list bluetooth 2>/dev/null | tr '\n' ' ')"
echo "DONE"
