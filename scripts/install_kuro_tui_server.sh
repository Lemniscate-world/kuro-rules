#!/usr/bin/env bash
# install_kuro_tui_server.sh — installe Bun + kuro-tui (OpenTUI, R134) sur le
# serveur et ouvre le TUI par defaut dans toute session interactive (SSH/console).
#
# - Launcher : ~/bin/kuro-tui (utilise ~/.bun/bin/bun + ~/kuro-rules/apps/kuro-tui)
# - Auto-ouverture : ~/.bashrc (bloc "kuro-tui-default", idempotent)
#   Desactiver ponctuellement : KURO_NO_TUI=1 ssh gad@192.168.1.84
#   Langue par defaut : KURO_TUI_LANG=fr|en (defaut fr) ; touche "l" pour basculer.
set -euo pipefail

REPO_DIR="${KURO_REPO_DIR:-$HOME/kuro-rules}"
APP_DIR="$REPO_DIR/apps/kuro-tui"
BUN_BIN="$HOME/.bun/bin/bun"
BUN_JS="$HOME/.bun/bin/bun"

if [ ! -f "$APP_DIR/index.ts" ]; then
  echo "ERREUR: $APP_DIR introuvable (synchroniser kuro-rules d'abord)" >&2
  exit 1
fi

if [ ! -x "$BUN_BIN" ]; then
  echo "Installation de Bun..."
  curl -fsSL https://bun.sh/install | bash
fi
"$BUN_BIN" --version

cd "$APP_DIR"
"$BUN_BIN" install --frozen-lockfile

mkdir -p "$HOME/bin"
cat > "$HOME/bin/kuro-tui" <<EOF
#!/usr/bin/env bash
for repo in "\$HOME/kuro-rules" "\$HOME/Documents/kuro-rules"; do
  if [ -f "\$repo/apps/kuro-tui/index.ts" ]; then
    exec "$BUN_JS" "\$repo/apps/kuro-tui/index.ts" "\$@"
  fi
done
echo "kuro-tui introuvable (apps/kuro-tui/index.ts)" >&2
exit 1
EOF
chmod +x "$HOME/bin/kuro-tui"

if ! grep -q "kuro-tui-default" "$HOME/.bashrc" 2>/dev/null; then
  cat >> "$HOME/.bashrc" <<'EOF'

# kuro-tui-default (R134): TUI OpenTUI par defaut en shell interactif serveur
if [[ $- == *i* ]] && [[ -t 0 && -t 1 ]] && [[ -z "${KURO_NO_TUI:-}" ]] \
   && [[ -z "${KURO_TUI_DONE:-}" ]] && [[ -x "$HOME/bin/kuro-tui" ]]; then
  export KURO_TUI_DONE=1
  "$HOME/bin/kuro-tui" --lang "${KURO_TUI_LANG:-fr}"
fi
EOF
fi

echo "OK: kuro-tui installe (bun $("$BUN_BIN" --version))"
echo "Test non-TTY : $HOME/bin/kuro-tui --lang en | head -n 3"
