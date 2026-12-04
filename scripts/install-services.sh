#!/usr/bin/env bash
# Install two systemd system services that start at boot, both on 127.0.0.1 only:
#   sd-server  stable-diffusion.cpp server, starts with the default model from models.json
#              (other models are loaded per request, no restart needed)
#   mintui-webui   the web UI (webui/server.py)
# Existing unit files are backed up next to themselves as <name>.bak.<date> before being replaced.
# usage: scripts/install-services.sh [--dry-run] [--user NAME] [--webui-port 7860] [--sd-port 8080]
#        scripts/install-services.sh --check-ports [--webui-port N] [--sd-port N]   only check that both ports are free
#        scripts/install-services.sh --uninstall   stop, disable and remove both services (models and images stay)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENGINE="${MINTUI_ENGINE:-${SD_STUDIO_ENGINE:-$ROOT/engine/stable-diffusion.cpp}}/build/bin/sd-server"
MODELS="${MINTUI_MODELS:-${SD_STUDIO_MODELS:-$ROOT/models}}"
RUN_USER="${SUDO_USER:-$USER}" WEBUI_PORT=7860 SD_PORT=8080 DRY=0 CHECK_ONLY=0 UNINSTALL=0
UNITS=/etc/systemd/system

while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --user) RUN_USER="${2:?}"; shift 2 ;;
    --webui-port) WEBUI_PORT="${2:?}"; shift 2 ;;
    --sd-port) SD_PORT="${2:?}"; shift 2 ;;
    --check-ports) CHECK_ONLY=1; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    -h|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

die() { echo "error: $*" >&2; exit 1; }

if [ "$UNINSTALL" = 1 ]; then
  for u in mintui-webui sd-server; do
    [ -f "$UNITS/$u.service" ] || { echo "$u: not installed"; continue; }
    if [ "$DRY" = 1 ]; then echo "would stop, disable and remove $UNITS/$u.service"; continue; fi
    sudo systemctl disable --now "$u.service" 2>/dev/null || true
    sudo rm -f "$UNITS/$u.service"
    sudo systemctl reset-failed "$u.service" 2>/dev/null || true
    echo "removed $u"
  done
  [ "$DRY" = 1 ] || sudo systemctl daemon-reload
  exit 0
fi
for p in "$SD_PORT" "$WEBUI_PORT"; do
  [[ "$p" =~ ^[0-9]+$ && "$p" -ge 1 && "$p" -le 65535 ]] || die "bad port: $p"
done
[ "$SD_PORT" != "$WEBUI_PORT" ] || die "--sd-port and --webui-port must differ (both are $SD_PORT)"

# Who listens on a TCP port in a way that blocks 127.0.0.1:<port>. Prints "free", "ours" (one of MintUI's
# own services, which the restart below replaces), or the other program, e.g. "docker-proxy (pid 812, docker.service)".
port_holder() {  # port
  local port=$1 line pid unit
  local pick='$4 ~ "^(0\\.0\\.0\\.0|\\*|\\[::\\]|127\\.0\\.0\\.1|\\[::1\\]|\\[::ffff:127\\.0\\.0\\.1\\]):" port "$"'
  line=$(ss -Hltnp 2>/dev/null | awk -v port="$port" "$pick" | head -1)
  [ -n "$line" ] || { echo free; return; }
  pid=$(grep -o 'pid=[0-9]*' <<<"$line" | head -1 | cut -d= -f2 || true)
  if [ -z "$pid" ]; then   # ss shows another user's process only to root
    line=$(sudo -n ss -Hltnp 2>/dev/null | awk -v port="$port" "$pick" | head -1)
    pid=$(grep -o 'pid=[0-9]*' <<<"$line" | head -1 | cut -d= -f2 || true)
  fi
  [ -n "$pid" ] || { echo "a program of another user (to see it: sudo ss -ltnp 'sport = :$port')"; return; }
  unit=$(sed -n 's#.*/\([^/]*\.service\)$#\1#p' "/proc/$pid/cgroup" 2>/dev/null | head -1)
  case "$unit" in sd-server.service|mintui-webui.service|sd-webui.service) echo ours; return ;; esac
  echo "$(ps -o comm= -p "$pid" 2>/dev/null || echo '?') (pid $pid${unit:+, $unit})"
}
# Fails, naming the program, when a port is taken by something else: sd-server would otherwise report
# "listening", exit at once, and be restarted by systemd forever.
check_ports() {
  local bad=0 h
  h=$(port_holder "$SD_PORT")
  if [ "$h" != free ] && [ "$h" != ours ]; then
    echo "error: port $SD_PORT (for sd-server) is already used by $h." >&2
    echo "       Pick another port with --sd-port, for example --sd-port 18080, and for the terminal commands" >&2
    echo "       (mint-gen, mint-anim, mint-bench) set: export SD_PORT=18080" >&2
    bad=1
  fi
  h=$(port_holder "$WEBUI_PORT")
  if [ "$h" != free ] && [ "$h" != ours ]; then
    echo "error: port $WEBUI_PORT (for the web UI) is already used by $h." >&2
    echo "       Pick another port with --webui-port, for example --webui-port 17860, and for the desktop app" >&2
    echo "       set: export MINTUI_PORT=17860" >&2
    bad=1
  fi
  return $bad
}
if [ "$CHECK_ONLY" = 1 ]; then check_ports; exit; fi
[ -x "$ENGINE" ] || die "sd-server not built: $ENGINE (run ./install.sh first)"
id "$RUN_USER" >/dev/null 2>&1 || die "no such user: $RUN_USER"
command -v systemctl >/dev/null || die "systemd is required"

# Default model's files, in the --model-dir layout (role -> category folder).
mapfile -t ARGS < <(python3 -I - "$ROOT/models.json" "$MODELS" <<'PY'
import json, os, sys
d = json.load(open(sys.argv[1])); models = sys.argv[2]
path = lambda f: os.path.join(models, d["layout"]["role_to_dir"][f["role"]], os.path.basename(f["path"]))
# the model marked default if installed, else the first installed one
order = sorted(d["models"], key=lambda k: not d["models"][k].get("default"))
mid = next((k for k in order if all(os.path.isfile(path(f)) for f in d["models"][k]["files"])), None)
if not mid: sys.exit("no installed model")
for f in d["models"][mid]["files"]:
    print(f["flag"]); print(path(f))
PY
) || die "default model files are missing (run ./install.sh)"

GROUPS_LINE=""
for g in render video; do getent group "$g" >/dev/null && GROUPS_LINE="$GROUPS_LINE $g"; done

SERVER_UNIT=$(cat <<EOF
[Unit]
Description=stable-diffusion.cpp server (MintUI)
After=network.target systemd-udevd.service
# If the MintUI folder was moved or deleted, skip the start ("start condition unmet" in
# systemctl status) instead of failing and retrying forever. Re-run this script from the new folder.
ConditionPathExists=$ENGINE
# Retry a failed start (e.g. GPU not ready at boot), but give up after 10 failures in 20 minutes
# (e.g. the port is taken) instead of looping forever: systemctl status then says start-limit-hit.
StartLimitIntervalSec=20min
StartLimitBurst=10

[Service]
Type=simple
User=$RUN_USER
SupplementaryGroups=${GROUPS_LINE# }
WorkingDirectory=$ROOT
# Starts with the default model; others are selected per request from --model-dir.
ExecStart=$ENGINE --listen-ip 127.0.0.1 --listen-port $SD_PORT --model-dir $MODELS ${ARGS[*]}
# Wait up to 60 s for a GPU device (any render node, or NVIDIA's control device) so sd.cpp does not silently start on the CPU at boot
ExecStartPre=/bin/sh -c 'for i in \$(seq 60); do for n in /dev/dri/renderD* /dev/nvidiactl; do [ -e "\$n" ] && exit 0; done; sleep 1; done; echo "GPU device missing" >&2; exit 1'
# on-failure (not always): a manual stop stays stopped
Restart=on-failure
RestartSec=10
NoNewPrivileges=yes
ProtectSystem=strict
ReadWritePaths=-$ROOT/outputs -$ROOT/logs
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
EOF
)

WEBUI_UNIT=$(cat <<EOF
[Unit]
Description=MintUI web UI
After=network.target sd-server.service
Wants=sd-server.service
ConditionPathExists=$ROOT/webui/server.py
StartLimitIntervalSec=5min
StartLimitBurst=10

[Service]
Type=simple
User=$RUN_USER
WorkingDirectory=$ROOT/webui
ExecStart=/usr/bin/python3 -I $ROOT/webui/server.py --bind 127.0.0.1 --port $WEBUI_PORT --sd-host 127.0.0.1 --sd-port $SD_PORT
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
ProtectSystem=strict
ReadWritePaths=-$ROOT/gen -$ROOT/state
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
EOF
)

if [ "$DRY" = 1 ]; then
  check_ports || echo "(a real run would stop here)"
  echo "would write $UNITS/sd-server.service:"; printf '%s\n' "$SERVER_UNIT" | sed 's/^/    /'
  echo "would write $UNITS/mintui-webui.service:";  printf '%s\n' "$WEBUI_UNIT" | sed 's/^/    /'
  [ -d "$UNITS/sd-server.service.d" ] && echo "would move aside the drop-in folder $UNITS/sd-server.service.d"
  [ -f "$UNITS/sd-webui.service" ] && echo "would disable the old sd-webui service and keep its file as $UNITS/sd-webui.service.bak.<date>"
  echo "would run: systemctl daemon-reload; enable both; restart both"
  exit 0
fi

check_ports || exit 1
sudo -u "$RUN_USER" mkdir -p "$ROOT/outputs" "$ROOT/logs" "$ROOT/gen/web-ui" "$ROOT/state"
stamp=$(date +%Y%m%d-%H%M%S)
install_unit() {  # name content
  local f="$UNITS/$1"
  if [ -f "$f" ] && ! printf '%s\n' "$2" | sudo cmp -s - "$f"; then sudo cp -p "$f" "$f.bak.$stamp"; echo "backed up $f -> $f.bak.$stamp"; fi
  printf '%s\n' "$2" | sudo tee "$f" >/dev/null
  echo "wrote $f"
}
install_unit sd-server.service "$SERVER_UNIT"
# The web UI service was called sd-webui before the rename to MintUI: stop it and keep its file as a backup.
if [ -f "$UNITS/sd-webui.service" ]; then
  sudo systemctl disable --now sd-webui.service 2>/dev/null || true
  sudo mv "$UNITS/sd-webui.service" "$UNITS/sd-webui.service.bak.$stamp"
  echo "replaced the old sd-webui service (kept as $UNITS/sd-webui.service.bak.$stamp)"
fi
install_unit mintui-webui.service "$WEBUI_UNIT"
# An older setup kept ExecStart in a drop-in, which would override the unit above.
if [ -d "$UNITS/sd-server.service.d" ]; then
  sudo mv "$UNITS/sd-server.service.d" "$UNITS/sd-server.service.d.bak.$stamp"
  echo "moved old drop-ins to $UNITS/sd-server.service.d.bak.$stamp"
fi
sudo systemctl daemon-reload
sudo systemctl enable sd-server.service mintui-webui.service
sudo systemctl restart sd-server.service
sudo systemctl restart mintui-webui.service

for _ in $(seq 90); do
  curl -fsS "http://127.0.0.1:$SD_PORT/v1/models" >/dev/null 2>&1 && curl -fsS "http://127.0.0.1:$WEBUI_PORT/api/status" >/dev/null 2>&1 && break
  sleep 1
done
echo "sd-server: $(systemctl is-active sd-server) ($(systemctl is-enabled sd-server) at boot), http://127.0.0.1:$SD_PORT"
echo "mintui-webui:  $(systemctl is-active mintui-webui) ($(systemctl is-enabled mintui-webui) at boot), http://127.0.0.1:$WEBUI_PORT"
if journalctl -u sd-server -n 200 --no-pager -o cat 2>/dev/null | grep -q 'ggml_vulkan: No devices found'; then
  echo "warning: sd-server cannot see the GPU and runs on the CPU (is $RUN_USER in the render group?)" >&2
fi
