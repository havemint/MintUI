#!/usr/bin/env bash
# Bundle a MintUI test report: the newest mint-bench JSON plus the install, build, smoke-test and
# sd-server logs, with your username, home folder and hostname replaced. See TESTING.md.
# Usage: scripts/tester-report.sh [install.log]        (install.log: what you saved with `| tee`)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE_DIR="${MINTUI_ENGINE:-$ROOT/engine/stable-diffusion.cpp}"
INSTALL_LOG="${1:-$ROOT/install.log}"
STAMP="$(date -u +%Y%m%d-%H%M%S)"
OUT="$ROOT/gen/bench/mintui-report-$STAMP"
mkdir -p "$OUT"

HOST="$(hostname 2>/dev/null || true)"
short() { printf '%s' "${1/#"$HOME"/\~}"; }
clean() {   # stdin -> stdout, without personal names and paths
  local sed_args=(-e "s#${HOME}#~#g")
  [ -n "${USER:-}" ] && [ ${#USER} -ge 3 ] && sed_args+=(-e "s#\\b${USER}\\b#<user>#g")
  [ -n "$HOST" ] && [ ${#HOST} -ge 3 ] && sed_args+=(-e "s#\\b${HOST}\\b#<host>#g")
  sed "${sed_args[@]}"
}
add() {     # add <name> <command...>: save the command's output, cleaned, if it printed anything
  local name="$1"; shift
  local text; text="$("$@" 2>/dev/null || true)"
  [ -n "$text" ] && printf '%s\n' "$text" | clean > "$OUT/$name" && echo "  + $name"
  return 0
}

echo "Collecting into $(short "$OUT")"
BENCH="$(ls -1t "$ROOT"/gen/bench/bench-*.json 2>/dev/null | head -1 || true)"
if [ -n "$BENCH" ]; then
  clean < "$BENCH" > "$OUT/$(basename "$BENCH")"; echo "  + $(basename "$BENCH")"
else
  echo "  ! no mint-bench result found: run 'source cli/mint.sh && mint-bench --suite full' first (if the install worked)"
fi
[ -f "$INSTALL_LOG" ] && add install.log cat "$INSTALL_LOG" \
  || echo "  ! no install log at $(short "$INSTALL_LOG") (fine if the install worked; next time use: ./install.sh ... 2>&1 | tee install.log)"
add build-tail.log      tail -n 80 "$ENGINE_DIR/build.log"
add smoke-tail.log      tail -n 80 "$ROOT/outputs/smoke/install-smoke.log"
add sd-server.log       sh -c 'journalctl -u sd-server -n 200 --no-pager -o short-iso | grep -viE "prompt"'   # never prompts
add sd-server-file.log  sh -c 'tail -n 200 "'"$ROOT"'/logs/sd-server.log" | grep -viE "prompt"'   # no systemd (rented containers)
add sd-server-status.txt systemctl status sd-server mintui-webui --no-pager -n 0
add devices.txt         "$ENGINE_DIR/build/bin/sd-cli" --list-devices
add vulkaninfo.txt      vulkaninfo --summary
add gpu.txt             sh -c 'lspci -nn | grep -E "(VGA compatible|3D|Display) controller"; command -v nvidia-smi >/dev/null && nvidia-smi'
add system.txt          sh -c 'cat /etc/os-release; uname -srm; free -g; nproc; df -h --output=size,avail,target "'"$ROOT"'"'
git -C "$ROOT" rev-parse --short HEAD > "$OUT/mintui-commit.txt" 2>/dev/null && echo "  + mintui-commit.txt"

TAR="$OUT.tar.gz"
tar -czf "$TAR" -C "$(dirname "$OUT")" "$(basename "$OUT")"
cat <<EOF

Done: $(short "$TAR")

Usernames, your home folder and the hostname are replaced, but please look through the folder
before you share it: $(short "$OUT")
Then attach the .tar.gz to a "Test report" issue: https://github.com/havemint/MintUI/issues/new/choose
EOF
