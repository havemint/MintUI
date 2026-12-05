#!/usr/bin/env bash
# Benchmark MintUI on a rented machine over SSH: check the GPU, copy this checkout, install, start
# sd-server, run mint-bench, bundle the report and copy it back. See docs/RENTED-GPU.md.
#
# usage: scripts/remote-bench.sh [options] <user@host>
#   -p, --port N         SSH port (Vast.ai and RunPod give one)
#   -i, --identity FILE  SSH key
#   --check              only the preflight: GPU, Vulkan, RAM, disk; installs nothing of MintUI
#   --profile NAME       lite, standard, extra (default: extra, the full benchmark)
#   --backend NAME       auto, vulkan, cpu (default: auto)
#   --suite NAME         quick, full or large (default: full; large = 1024/2048/4096 images, needs a big GPU)
#   --note TEXT          stored in the result, e.g. "vast.ai RTX 3060, container"
#   --sd-port N          port for sd-server on the machine (default 8080; e.g. 18080 if Docker holds 8080)
#   --fetch              only copy back the report of an earlier run (e.g. after your connection dropped)
#   --out DIR            where reports go (default: gen/bench/rented)
# The remote side runs under nohup, so a dropped connection does not stop it; re-run with --fetch.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PORT=22 KEY="" MODE=run PROFILE=extra BACKEND=auto SUITE=full NOTE="" SD_PORT=8080 OUT="$ROOT/gen/bench/rented" TARGET=""
while [ $# -gt 0 ]; do
  case "$1" in
    -p|--port) PORT="${2:?}"; shift 2 ;;
    -i|--identity) KEY="${2:?}"; shift 2 ;;
    --check) MODE=check; shift ;;
    --fetch) MODE=fetch; shift ;;
    --profile) PROFILE="${2:?}"; shift 2 ;;
    --backend) BACKEND="${2:?}"; shift 2 ;;
    --suite) SUITE="${2:?}"; shift 2 ;;
    --note) NOTE="${2:?}"; shift 2 ;;
    --sd-port) SD_PORT="${2:?}"; shift 2 ;;
    --out) OUT="${2:?}"; shift 2 ;;
    -h|--help) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) TARGET="$1"; shift ;;
  esac
done
[ -n "$TARGET" ] || { echo "usage: scripts/remote-bench.sh [options] <user@host>  (--help)" >&2; exit 2; }
case "$PROFILE" in lite|standard|extra) ;; *) echo "bad --profile: $PROFILE" >&2; exit 2 ;; esac
case "$BACKEND" in auto|vulkan|cpu) ;; *) echo "bad --backend: $BACKEND" >&2; exit 2 ;; esac
case "$SUITE" in quick|full|large) ;; *) echo "bad --suite: $SUITE" >&2; exit 2 ;; esac
[[ "$SD_PORT" =~ ^[0-9]+$ ]] && [ "$SD_PORT" -ge 1024 ] && [ "$SD_PORT" -le 65535 ] || { echo "bad --sd-port: $SD_PORT (1024-65535)" >&2; exit 2; }

SSH=(ssh -p "$PORT" -o StrictHostKeyChecking=accept-new -o ServerAliveInterval=30)
SCP=(scp -P "$PORT" -o StrictHostKeyChecking=accept-new)
[ -n "$KEY" ] && SSH+=(-i "$KEY") && SCP+=(-i "$KEY")
rsh() { "${SSH[@]}" "$TARGET" "$@"; }
say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }

# ---------------------------------------------------------------- preflight (also run before every benchmark)
preflight() {
  say "Preflight on $TARGET"
  rsh "bash -s -- $SD_PORT" <<'REMOTE'
set -u
SD_PORT=$1
S=""; [ "$(id -u)" = 0 ] || S=sudo
if command -v apt-get >/dev/null; then
  NEED=""; for p in python3 git curl ca-certificates vulkan-tools pciutils; do
    dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q 'install ok installed' || NEED="$NEED $p"; done
  [ "$(id -u)" = 0 ] && ! command -v sudo >/dev/null && NEED="$NEED sudo"   # install.sh calls sudo
  if [ -n "$NEED" ]; then echo "installing:$NEED"; $S apt-get update -qq >/dev/null && DEBIAN_FRONTEND=noninteractive $S apt-get install -y -qq $NEED >/dev/null; fi
else
  echo "FAIL: no apt-get; MintUI's installer needs Debian or Ubuntu"; exit 3
fi
. /etc/os-release; echo "os:     $PRETTY_NAME, kernel $(uname -r)"
echo "cpu:    $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | sed 's/^ //') ($(nproc) threads)"
echo "ram:    $(awk '/MemTotal/ {printf "%.1f GiB", $2/1048576}' /proc/meminfo)"
echo "disk:   $(df -BG --output=avail "$HOME" | tail -1 | tr -d ' ') free in $HOME"
echo "init:   $(ps -p 1 -o comm=)"
if ! command -v ss >/dev/null; then
  echo "port:   not checked (no ss command); if sd-server will not start, try --sd-port"
elif ss -ltnH "sport = :$SD_PORT" 2>/dev/null | grep -q .; then
  echo "port:   $SD_PORT is already in use (Docker often holds 8080): pick a free one with --sd-port, e.g. --sd-port 18080"; echo "PORT_BUSY"
else
  echo "port:   $SD_PORT is free for sd-server"
fi
if command -v nvidia-smi >/dev/null; then
  nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv,noheader | sed 's/^/gpu:    /'
  CAPS=$(tr '\0' '\n' < /proc/1/environ 2>/dev/null | sed -n 's/^NVIDIA_DRIVER_CAPABILITIES=//p')   # SSH sessions do not inherit it
  echo "caps:   NVIDIA_DRIVER_CAPABILITIES=${CAPS:-${NVIDIA_DRIVER_CAPABILITIES:-<unset>}}"
  # Containers often have the NVIDIA Vulkan library but no ICD file telling the Vulkan loader about it.
  ICD=$(ls /usr/share/vulkan/icd.d/nvidia_icd*.json /etc/vulkan/icd.d/nvidia_icd*.json 2>/dev/null | head -1)
  LIB=$(ldconfig -p 2>/dev/null | awk '/libGLX_nvidia.so.0 /{print $NF; exit}')
  if [ -z "$ICD" ] && [ -n "$LIB" ]; then
    API=$(nvidia-smi -q 2>/dev/null | awk -F': ' '/Vulkan/ {print $2; exit}'); API=${API:-1.3.0}
    $S mkdir -p /etc/vulkan/icd.d
    printf '{"file_format_version":"1.0.1","ICD":{"library_path":"libGLX_nvidia.so.0","api_version":"%s"}}\n' "$API" | $S tee /etc/vulkan/icd.d/nvidia_icd.json >/dev/null
    echo "fixed:  wrote /etc/vulkan/icd.d/nvidia_icd.json (the NVIDIA Vulkan library was there, its ICD file was not)"
  fi
  # Headless containers: the GLX entry point fails (ERROR_INCOMPATIBLE_DRIVER) without a display,
  # while the EGL one works. Seen on Runpod (RTX 3090, driver 580). The runtime mounts the GLX ICD file
  # read-only, so add an EGL ICD beside it; the loader skips the failing one. Only if no GPU is visible.
  if ! vulkaninfo --summary 2>/dev/null | grep -q 'PHYSICAL_DEVICE_TYPE_\(DISCRETE\|INTEGRATED\)_GPU' &&
     ldconfig -p 2>/dev/null | grep -q 'libEGL_nvidia.so.0 '; then
    SRC=$(grep -l libGLX_nvidia /etc/vulkan/icd.d/nvidia_icd*.json /usr/share/vulkan/icd.d/nvidia_icd*.json 2>/dev/null | head -1)
    if [ -n "$SRC" ]; then
      sed 's/libGLX_nvidia\.so\.0/libEGL_nvidia.so.0/' "$SRC" > /tmp/nvidia_egl_icd.json
      if VK_DRIVER_FILES=/tmp/nvidia_egl_icd.json VK_ICD_FILENAMES=/tmp/nvidia_egl_icd.json vulkaninfo --summary 2>/dev/null | grep -q 'PHYSICAL_DEVICE_TYPE_DISCRETE_GPU' &&
         $S mkdir -p /usr/share/vulkan/icd.d && $S cp /tmp/nvidia_egl_icd.json /usr/share/vulkan/icd.d/nvidia_egl_icd.json; then
        echo "fixed:  added /usr/share/vulkan/icd.d/nvidia_egl_icd.json (NVIDIA's GLX Vulkan entry needs a display; EGL does not)"
      else
        echo "tried:  the EGL Vulkan entry point did not help either"
      fi
    fi
  fi
else
  lspci -nn 2>/dev/null | grep -E '(VGA compatible|3D|Display) controller' | sed 's/^/gpu:    /' || echo "gpu:    none found"
fi
VK=$(vulkaninfo --summary 2>/dev/null | awk '/deviceType/ {t=$3} /deviceName/ {sub(/^[^=]*= /,""); if (t != "PHYSICAL_DEVICE_TYPE_CPU") print}')
if [ -n "$VK" ]; then printf '%s\n' "$VK" | sed 's/^/vulkan: /'; echo "VULKAN_OK"
else echo "vulkan: no GPU visible to Vulkan (only llvmpipe, or vulkaninfo failed)"; echo "VULKAN_MISSING"; fi
REMOTE
}

fetch() {
  mkdir -p "$OUT"
  local tgz gpu
  tgz=$(rsh 'ls -1t ~/mintui/gen/bench/mintui-report-*.tar.gz 2>/dev/null | head -1') || true
  [ -n "$tgz" ] || { echo "no report on $TARGET yet (still running? see: ${SSH[*]} $TARGET tail -f mintui/run.log)" >&2; return 1; }
  gpu=$(rsh "nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1" | tr -c 'A-Za-z0-9\n' '-' | tr -s '-' | sed 's/^-//; s/-$//') || true
  local dest; dest="$OUT/${gpu:-machine}-$(basename "$tgz")"
  "${SCP[@]}" "$TARGET:$tgz" "$dest"
  "${SCP[@]}" "$TARGET:mintui/run.log" "${dest%.tar.gz}.run.log" 2>/dev/null || true
  echo "saved $dest"
  python3 "$ROOT/scripts/bench_table.py" "$dest" 2>/dev/null || true
}

if [ "$MODE" = fetch ]; then fetch; exit; fi

PF=$(preflight | tee /dev/stderr) || { echo "preflight failed" >&2; exit 3; }
if [ "$MODE" = check ]; then
  grep -q PORT_BUSY <<<"$PF" && echo -e "\nPort $SD_PORT is taken: add --sd-port with a free port to the real run."
  grep -q VULKAN_OK <<<"$PF" && echo -e "\nGood: Vulkan sees the GPU." || echo -e "\nVulkan does not see the GPU: see docs/RENTED-GPU.md, 'If Vulkan sees no GPU'."
  exit 0
fi
if grep -q PORT_BUSY <<<"$PF"; then
  echo -e "\nStopping: port $SD_PORT is taken on $TARGET. Re-run with --sd-port and a free port, e.g. --sd-port 18080." >&2
  exit 5
fi
if [ "$BACKEND" != cpu ] && ! grep -q VULKAN_OK <<<"$PF"; then
  echo -e "\nStopping: Vulkan does not see a GPU, so the benchmark would run on the CPU." >&2
  echo "Fix it (docs/RENTED-GPU.md, 'If Vulkan sees no GPU'), destroy this instance and rent another, or use --backend cpu." >&2
  exit 4
fi

# ---------------------------------------------------------------- copy the code (the repo is private: no clone there)
say "Copying MintUI $(git -C "$ROOT" rev-parse --short HEAD) to $TARGET:~/mintui"
[ -z "$(git -C "$ROOT" status --porcelain --untracked-files=no)" ] || echo "note: uncommitted changes are NOT copied (git archive HEAD)"
rsh 'mkdir -p ~/mintui && rm -f ~/mintui/DONE'
git -C "$ROOT" archive --format=tar HEAD | rsh 'tar -x -C ~/mintui'

# ---------------------------------------------------------------- the remote job, under nohup
say "Starting install + benchmark (profile $PROFILE, backend $BACKEND, suite $SUITE)"
rsh "cat > ~/mintui/run.sh" <<REMOTE
#!/usr/bin/env bash
# written by scripts/remote-bench.sh
set -uo pipefail
cd ~/mintui
echo "== install \$(date -u +%FT%TZ)"
T0=\$SECONDS
./install.sh --profile $PROFILE --backend $BACKEND 2>&1 | tee install.log
RC=\${PIPESTATUS[0]}
echo "== install exit \$RC after \$((SECONDS - T0)) s"
if [ "\$RC" = 0 ]; then
  ARGS=\$(python3 -I - models.json models <<'PY'
import json, os, sys
d = json.load(open(sys.argv[1])); models = sys.argv[2]
path = lambda f: os.path.join(models, d["layout"]["role_to_dir"][f["role"]], os.path.basename(f["path"]))
order = sorted(d["models"], key=lambda k: not d["models"][k].get("default"))
mid = next(k for k in order if all(os.path.isfile(path(f)) for f in d["models"][k]["files"]))
print(" ".join(x for f in d["models"][mid]["files"] for x in (f["flag"], path(f))))
PY
)
  mkdir -p logs
  echo "== sd-server \$(date -u +%FT%TZ)"
  nohup engine/stable-diffusion.cpp/build/bin/sd-server --listen-ip 127.0.0.1 --listen-port $SD_PORT --model-dir models \$ARGS > logs/sd-server.log 2>&1 &
  for i in \$(seq 300); do curl -sf http://127.0.0.1:$SD_PORT/v1/models >/dev/null && break; sleep 1; done
  echo "== mint-bench $SUITE \$(date -u +%FT%TZ)"
  python3 cli/mint_bench.py --port $SD_PORT --suite $SUITE --note $(printf '%q' "$NOTE") 2>&1
  echo "== bench exit \$?"
fi
scripts/tester-report.sh install.log
echo "\$RC" > DONE
echo "== done \$(date -u +%FT%TZ)"
REMOTE
rsh 'chmod +x ~/mintui/run.sh && cd ~/mintui && nohup ./run.sh > run.log 2>&1 < /dev/null & echo started'

# ---------------------------------------------------------------- follow it
say "Following progress (Ctrl-C stops watching only; the job keeps running, then use --fetch)"
last=""
until rsh 'test -f ~/mintui/DONE' 2>/dev/null; do
  line=$(rsh 'grep -E "^(==|==>|  [a-z0-9-]+: )" ~/mintui/run.log 2>/dev/null | tail -1' 2>/dev/null || true)
  [ -n "$line" ] && [ "$line" != "$last" ] && printf '%s  %s\n' "$(date +%H:%M:%S)" "$line" && last="$line"
  sleep 30
done
rc=$(rsh 'cat ~/mintui/DONE')
[ "$rc" = 0 ] || echo "install failed (exit $rc); the report still has the logs"
fetch
cat <<EOF

Reminder: the rented machine is still billing. Destroy the instance in the provider's console now.
EOF
