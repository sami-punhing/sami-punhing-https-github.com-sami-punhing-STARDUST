#!/usr/bin/env bash
# Registers ASHENBOUND in the Linux desktop app launcher / search bar (freedesktop .desktop).
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
BIN="$ROOT/build/linux/Ashenbound.x86_64"
ICON_SRC="$ROOT/docs/app_icon.png"
if [ ! -x "$BIN" ]; then
  echo "Missing game executable: $BIN" >&2
  echo "Export it first: godot --headless --path \"$ROOT\" --export-release \"Linux\" build/linux/Ashenbound.x86_64" >&2
  exit 1
fi
APP_DIR="$HOME/.local/share/applications"
ICON_BASE="$HOME/.local/share/icons/hicolor"
mkdir -p "$APP_DIR" "$ICON_BASE/512x512/apps" "$ICON_BASE/256x256/apps" "$ICON_BASE/128x128/apps"
python3 - "$ICON_SRC" "$ICON_BASE" <<'PY'
import os, shutil, sys
src, base = sys.argv[1], sys.argv[2]
try:
    from PIL import Image
    im = Image.open(src).convert("RGBA")
    for sz in (512, 256, 128):
        out = os.path.join(base, f"{sz}x{sz}", "apps", "ashenbound.png")
        im.resize((sz, sz), Image.LANCZOS).save(out, optimize=True)
except Exception:
    for sz in (512, 256, 128):
        out = os.path.join(base, f"{sz}x{sz}", "apps", "ashenbound.png")
        shutil.copyfile(src, out)
PY
DESK="$APP_DIR/ashenbound.desktop"
cat > "$DESK" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=ASHENBOUND
GenericName=Dark Fantasy Action Roguelite
Comment=Play ASHENBOUND — dark-fantasy action roguelite
Exec="$BIN"
Path=$ROOT/build/linux
Icon=ashenbound
Terminal=false
Categories=Game;ActionGame;
Keywords=ashen bound;game;action;roguelite;platformer;dead cells;elarion;ember;
StartupNotify=true
EOF
chmod +x "$DESK"
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t "$ICON_BASE" >/dev/null 2>&1 || true
fi
echo "Installed ASHENBOUND desktop launcher: $DESK"
echo "Search for 'ASHENBOUND' in your application launcher / search bar."
