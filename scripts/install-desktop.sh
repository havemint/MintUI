#!/usr/bin/env bash
# Add MintUI to a user's applications menu (Linux desktop): a launcher with the MintUI icon that
# opens the web UI in its own window (app/mintui.py, needs python3-webview). Installs only into that
# user's home, no system files:
#   ~/.local/share/mintui/        the app (a copy, so it works even if this folder is not readable by that user)
#   ~/.local/share/applications/mintui.desktop, ~/.local/share/icons/hicolor/*/apps/mintui.*
#   ~/.local/bin/mintui           to open it from a terminal
# usage: scripts/install-desktop.sh [--user NAME] [--uninstall] [--dry-run]
#   --user NAME   install for another user (needs sudo), e.g. the desktop user when this folder belongs to a service user
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="${USER:-$(id -un)}" UNINSTALL=0 DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --user) TARGET="${2:?}"; shift 2 ;;
    --uninstall) UNINSTALL=1; shift ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

die() { echo "error: $*" >&2; exit 1; }
HOME_DIR="$(getent passwd "$TARGET" | cut -d: -f6)"; [ -n "$HOME_DIR" ] && [ -d "$HOME_DIR" ] || die "no such user: $TARGET"
GROUP="$(id -gn "$TARGET")"
SHARE="$HOME_DIR/.local/share" APPDIR="$HOME_DIR/.local/share/mintui" BIN="$HOME_DIR/.local/bin/mintui"
DESKTOP="$SHARE/applications/mintui.desktop" ICONS="$SHARE/icons/hicolor"
FILES=("$APPDIR/mintui.py" "$APPDIR/mintui.png" "$DESKTOP" "$BIN" "$ICONS/512x512/apps/mintui.png"
       "$ICONS/192x192/apps/mintui.png" "$ICONS/scalable/apps/mintui.svg")

AS=(); [ "$TARGET" = "$(id -un)" ] || AS=(sudo -u "$TARGET")          # run as the target user
run() { if [ "$DRY" = 1 ]; then echo "would run: $*"; else "$@"; fi; }
put() {  # src dest mode; folders are made as the target user, so they stay theirs
  run "${AS[@]}" mkdir -p "$(dirname "$2")"
  if [ "$TARGET" = "$(id -un)" ]; then run install -m "$3" "$1" "$2"
  else run sudo install -o "$TARGET" -g "$GROUP" -m "$3" "$1" "$2"; fi
}
refresh() {
  if command -v update-desktop-database >/dev/null; then run "${AS[@]}" update-desktop-database -q "$SHARE/applications" || true; fi
  if command -v gtk-update-icon-cache >/dev/null && [ -f "$ICONS/index.theme" ]; then run "${AS[@]}" gtk-update-icon-cache -q "$ICONS" || true; fi
}

if [ "$UNINSTALL" = 1 ]; then
  for f in "${FILES[@]}"; do [ -e "$f" ] && run "${AS[@]}" rm -f "$f"; done
  [ -d "$APPDIR/webview" ] && echo "kept the window's saved settings in $APPDIR/webview (remove by hand if wanted)"
  refresh; echo "MintUI removed from the applications menu of $TARGET"; exit 0
fi

python3 -c "import webview" 2>/dev/null || echo "note: python3-webview is not installed, so MintUI opens in the browser (sudo apt install python3-webview)" >&2

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/mintui" <<EOF
#!/bin/sh
# MintUI desktop app (installed by $ROOT/scripts/install-desktop.sh)
MINTUI_ROOT="\${MINTUI_ROOT:-$ROOT}" exec python3 -I "$APPDIR/mintui.py" "\$@"
EOF
cat > "$tmp/mintui.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=MintUI
GenericName=Image Generator
Comment=Make, edit and animate images on this machine with stable-diffusion.cpp
Exec=$BIN
Icon=mintui
Terminal=false
Categories=Graphics;2DGraphics;RasterGraphics;
Keywords=image;generate;edit;gif;ai;stable diffusion;flux;
StartupNotify=true
StartupWMClass=mintui
EOF
if command -v desktop-file-validate >/dev/null; then desktop-file-validate "$tmp/mintui.desktop"; fi

B="$ROOT/webui/static/brand"
put "$ROOT/app/mintui.py" "$APPDIR/mintui.py" 644
put "$B/icon-512.png" "$APPDIR/mintui.png" 644
put "$B/icon-512.png" "$ICONS/512x512/apps/mintui.png" 644
put "$B/icon-192.png" "$ICONS/192x192/apps/mintui.png" 644
put "$B/mark.svg" "$ICONS/scalable/apps/mintui.svg" 644
put "$tmp/mintui" "$BIN" 755
put "$tmp/mintui.desktop" "$DESKTOP" 644
refresh
[ "$DRY" = 1 ] && exit 0
echo "MintUI added to the applications menu of $TARGET (search for MintUI). From a terminal: $BIN"
