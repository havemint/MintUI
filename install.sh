#!/usr/bin/env bash
# MintUI installer (v0.6.1-alpha) — Linux (Debian/Ubuntu).
# Detects OS, GPU and memory, installs build dependencies, builds stable-diffusion.cpp at a
# pinned commit, downloads the models of a profile (pinned + sha256-verified), runs a smoke test.
# Safe to re-run: finished steps are verified and skipped.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODELS_JSON="$ROOT/models.json"
ENGINE_DIR="${MINTUI_ENGINE:-${SD_STUDIO_ENGINE:-$ROOT/engine/stable-diffusion.cpp}}"   # SD_STUDIO_*: the old names
MODELS_DIR="${MINTUI_MODELS:-${SD_STUDIO_MODELS:-$ROOT/models}}"
OUT_DIR="$ROOT/outputs/smoke"

PROFILE=auto BACKEND=auto DRY=0
SKIP_DEPS=0 SKIP_BUILD=0 SKIP_MODELS=0 SKIP_SMOKE=0 SERVICES=0 DESKTOP=0
SD_PORT=8080 WEBUI_PORT=7860
NEED_RELOGIN=0

usage() {
  cat <<'EOF'
usage: ./install.sh [options]

  --profile <name|auto>           models to download: lite, standard, extra, apache (see models.json); default auto
  --backend <vulkan|cpu|auto>     sd.cpp backend (default: auto, from detected GPU)
  --dry-run                       show what would happen; change nothing
  --skip-deps                     do not install system packages
  --skip-build                    do not build stable-diffusion.cpp
  --skip-models                   do not download models
  --skip-smoke                    do not run the smoke test
  --services                      also install and start the sd-server and mintui-webui system services
                                  (start at boot, 127.0.0.1 only; see scripts/install-services.sh)
  --sd-port <port>                port for sd-server with --services (default 8080)
  --webui-port <port>             port for the web UI with --services (default 7860)
  --desktop                       also add MintUI to your applications menu as a desktop app (installs
                                  python3-webview; see scripts/install-desktop.sh)
  -h, --help                      this help

Environment: MINTUI_ENGINE (sd.cpp checkout), MINTUI_MODELS (model folder).
Tested on: Ubuntu 26.04 with an AMD Radeon 8060S, and Ubuntu 24.04 with NVIDIA RTX 3070 to RTX 4090
(Vulkan) and CPU only. Everything else is untested.
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --profile) PROFILE="${2:?}"; shift 2 ;;
    --backend) BACKEND="${2:?}"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    --skip-deps) SKIP_DEPS=1; shift ;;
    --skip-build) SKIP_BUILD=1; shift ;;
    --skip-models) SKIP_MODELS=1; shift ;;
    --skip-smoke) SKIP_SMOKE=1; shift ;;
    --services) SERVICES=1; shift ;;
    --sd-port) SD_PORT="${2:?}"; shift 2 ;;
    --webui-port) WEBUI_PORT="${2:?}"; shift 2 ;;
    --desktop) DESKTOP=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
  esac
done
case "$BACKEND" in vulkan|cpu|auto) ;; *) echo "bad --backend: $BACKEND" >&2; exit 2 ;; esac

if [ -t 1 ]; then B=$'\033[1m' Y=$'\033[33m' R=$'\033[31m' N=$'\033[0m'; else B='' Y='' R='' N=''; fi
step() { printf '\n%s==> %s%s\n' "$B" "$*" "$N"; }
info() { printf '    %s\n' "$*"; }
warn() { printf '%s    warning: %s%s\n' "$Y" "$*" "$N" >&2; }
die()  { printf '%serror: %s%s\n' "$R" "$*" "$N" >&2; exit 1; }
run()  { if [ "$DRY" = 1 ]; then printf '    [dry-run] %s\n' "$*"; else "$@"; fi; }

command -v python3 >/dev/null || die "python3 is required (sudo apt-get install python3)"
[ -f "$MODELS_JSON" ] || die "models.json not found next to install.sh"
# With --services, check the ports now rather than after the downloads: a port that another program
# (often Docker on 8080) already uses would leave sd-server restarting in a loop.
if [ "$SERVICES" = 1 ]; then
  "$ROOT/scripts/install-services.sh" --check-ports --sd-port "$SD_PORT" --webui-port "$WEBUI_PORT" ||
    { [ "$DRY" = 1 ] && warn "a real run would stop here: port in use (see above)"; } || exit 1
fi
if [ "$PROFILE" != auto ] && ! python3 -I -c 'import json,sys; sys.exit(sys.argv[2] not in json.load(open(sys.argv[1]))["profiles"])' "$MODELS_JSON" "$PROFILE"; then
  echo "bad --profile: $PROFILE (choose from: $(python3 -I -c 'import json,sys; print(" ".join(json.load(open(sys.argv[1]))["profiles"]))' "$MODELS_JSON") or auto)" >&2; exit 2
fi

# json <python expression over `d`> — prints the result of reading models.json
# Parallel build jobs: the CPUs we may use and about 2 GiB of RAM per compiler. In containers nproc and
# /proc/meminfo can show the whole host (64+ cores), and that many compilers get killed for memory.
build_jobs() {
  local cpus mem q p lim f
  cpus=$(nproc)
  read -r q p 2>/dev/null < /sys/fs/cgroup/cpu.max ||
    { q=$(cat /sys/fs/cgroup/cpu/cpu.cfs_quota_us 2>/dev/null); p=$(cat /sys/fs/cgroup/cpu/cpu.cfs_period_us 2>/dev/null); }
  [[ "$q" =~ ^[0-9]+$ && "$p" =~ ^[0-9]+$ && "$p" -gt 0 && "$q" -gt 0 ]] && cpus=$(( (q + p - 1) / p < cpus ? (q + p - 1) / p : cpus ))
  mem=$(awk '/^MemAvailable:/ {print $2 * 1024}' /proc/meminfo)
  for f in /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory/memory.limit_in_bytes; do
    lim=$(cat "$f" 2>/dev/null) && [[ "$lim" =~ ^[0-9]+$ ]] && [ "$lim" -lt "$mem" ] && mem=$lim
  done
  mem=$(( mem / (2 * 1024 * 1024 * 1024) ))
  local j=$(( cpus < mem ? cpus : mem ))
  echo $(( j < 1 ? 1 : j ))
}
json() { python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); r=eval(sys.argv[2]); print("\n".join(map(str,r)) if isinstance(r,list) else r)' "$MODELS_JSON" "$1"; }

# ---------------------------------------------------------------- detect
step "Detecting system"
# shellcheck source=/dev/null
[ -r /etc/os-release ] && . /etc/os-release
OS_ID="${ID:-unknown}"; OS_LIKE="${ID_LIKE:-}"
APT=0; case " $OS_ID $OS_LIKE " in *" debian "*|*" ubuntu "*) APT=1 ;; esac
info "OS: ${PRETTY_NAME:-$OS_ID} ($(uname -m))"
[ "$(uname -s)" = Linux ] || die "this installer is for Linux; macOS/Windows are not supported yet"

RAM_GIB=$(awk '/^MemTotal:/ {printf "%d", $2/1048576 + 0.5}' /proc/meminfo)
GPU_VENDOR=none VRAM_GIB=0 GPU_NOTE=""
for dev in /sys/class/drm/card[0-9]*/device; do
  [ -r "$dev/vendor" ] || continue
  case "$(cat "$dev/vendor")" in
    0x1002) GPU_VENDOR=amd ;;
    0x8086) if [ "$GPU_VENDOR" = none ]; then GPU_VENDOR=intel; fi ;;
    0x10de) GPU_VENDOR=nvidia ;;
    *) continue ;;
  esac
  if [ -r "$dev/mem_info_vram_total" ]; then
    v=$(awk '{printf "%d", $1/1073741824 + 0.5}' "$dev/mem_info_vram_total")
    if [ "$v" -gt "$VRAM_GIB" ]; then VRAM_GIB=$v; fi
  fi
done
# NVIDIA: sysfs has no VRAM size, and containers often have no /sys/class/drm at all; ask the driver.
if [ "$GPU_VENDOR" != amd ] && command -v nvidia-smi >/dev/null 2>&1; then
  v=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits 2>/dev/null | sort -n | tail -1 | tr -d ' ')
  if [[ "$v" =~ ^[0-9]+$ ]] && [ "$v" -gt 0 ]; then
    GPU_VENDOR=nvidia
    v=$(( (v + 512) / 1024 ))
    if [ "$v" -gt "$VRAM_GIB" ]; then VRAM_GIB=$v; fi
  fi
fi
TOTAL_GIB=$((RAM_GIB + VRAM_GIB))
info "Memory: ${RAM_GIB} GiB RAM + ${VRAM_GIB} GiB dedicated VRAM = ${TOTAL_GIB} GiB"

if [ "$BACKEND" = auto ]; then
  case "$GPU_VENDOR" in
    amd)    BACKEND=vulkan; GPU_NOTE="tested (Radeon 8060S only)" ;;
    intel)  BACKEND=vulkan; GPU_NOTE="untested" ;;
    nvidia) BACKEND=vulkan; GPU_NOTE="tested on RTX 3070 (8 GB) to RTX 4090; CUDA is not supported by this installer yet" ;;
    none)   BACKEND=cpu;    GPU_NOTE="no GPU found; CPU generation is very slow" ;;
  esac
fi
info "GPU: $GPU_VENDOR -> backend $BACKEND ${GPU_NOTE:+($GPU_NOTE)}"

if [ "$PROFILE" = auto ]; then
  MIN=$(json 'd["auto_profile"]["min_total_gib"]')
  if [ "$TOTAL_GIB" -ge "$MIN" ]; then PROFILE=standard; else PROFILE=lite; fi
  info "Profile: $PROFILE (auto: standard needs >= ${MIN} GiB total; threshold not yet validated)"
else
  info "Profile: $PROFILE"
fi
mapfile -t MODEL_IDS < <(json "d['profiles']['$PROFILE']['models']")
info "Models: ${MODEL_IDS[*]}"
# Licence notes for models that are not Apache 2.0 (e.g. FLUX.2 klein 9B: non-commercial model licence)
while IFS= read -r note; do [ -n "$note" ] && warn "$note"; done < <(json "[d['models'][m]['title'] + ': ' + d['models'][m]['license_note'] for m in d['profiles']['$PROFILE']['models'] if d['models'][m].get('license_note')]")

# ---------------------------------------------------------------- deps
step "System packages"
mapfile -t PKGS < <(json 'd["engine"]["apt_build_deps"]')
mapfile -t -O "${#PKGS[@]}" PKGS < <(json 'd["engine"].get("apt_runtime_deps", [])')   # ffmpeg: web UI GIFs
[ "$BACKEND" = vulkan ] && mapfile -t -O "${#PKGS[@]}" PKGS < <(json 'd["engine"]["apt_vulkan_deps"]')
[ "$DESKTOP" = 1 ] && PKGS+=(python3-webview)   # the desktop app's window (WebKitGTK)
if [ "$SKIP_DEPS" = 1 ]; then
  info "skipped (--skip-deps). Needed: ${PKGS[*]}"
elif [ "$APT" != 1 ]; then
  die "automatic package install supports Debian/Ubuntu only. Install the equivalents of: ${PKGS[*]} then re-run with --skip-deps"
else
  MISSING=()
  for p in "${PKGS[@]}"; do
    dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q 'install ok installed' || MISSING+=("$p")
  done
  if [ "${#MISSING[@]}" -eq 0 ]; then
    info "all present: ${PKGS[*]}"
  else
    info "installing: ${MISSING[*]}"
    run sudo apt-get update -q
    run sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -q "${MISSING[@]}"
  fi
fi

if [ "$BACKEND" = vulkan ]; then
  RENDER_NODE=""
  for n in /dev/dri/renderD*; do if [ -e "$n" ]; then RENDER_NODE=$n; break; fi; done
  if [ -z "$RENDER_NODE" ]; then
    warn "no /dev/dri/renderD* device; the GPU driver may not be loaded"
  elif [ "$GPU_VENDOR" = nvidia ] && [ -r /dev/nvidiactl ] && [ -w /dev/nvidiactl ]; then
    # NVIDIA's own driver does its Vulkan work through /dev/nvidia*, not the render node
    info "GPU access OK (/dev/nvidiactl)"
  elif [ ! -r "$RENDER_NODE" ] || [ ! -w "$RENDER_NODE" ]; then
    NODE_GROUP=$(stat -c %G "$RENDER_NODE")
    ADD=(); for g in render video; do getent group "$g" >/dev/null && ADD+=("$g"); done
    if id -nG "$USER" | tr ' ' '\n' | grep -qx "$NODE_GROUP"; then
      info "$USER is in group $NODE_GROUP, but this session started before that (fresh login needed)"
      NEED_RELOGIN=1
    elif [ "$NODE_GROUP" = nogroup ] || [ "${#ADD[@]}" -eq 0 ]; then
      # e.g. a container whose user namespace does not map the node's owner: no group can grant access
      warn "cannot get access to $RENDER_NODE (owned by $(stat -c %U:%G "$RENDER_NODE")); generation may fall back to the CPU"
    else
      info "adding $USER to the ${ADD[*]} group(s) (GPU access)"
      run sudo usermod -aG "$(IFS=,; echo "${ADD[*]}")" "$USER"
      NEED_RELOGIN=1
    fi
  else
    info "GPU access OK ($RENDER_NODE)"
  fi
fi

# ---------------------------------------------------------------- build
step "stable-diffusion.cpp"
SD_REPO=$(json 'd["engine"]["repo"]')
SD_COMMIT=$(json 'd["engine"]["commit"]')
SD_CLI="$ENGINE_DIR/build/bin/sd-cli"
STAMP="$ENGINE_DIR/build/.mintui-build"
[ -e "$STAMP" ] || [ ! -e "$ENGINE_DIR/build/.sd-studio-build" ] || mv "$ENGINE_DIR/build/.sd-studio-build" "$STAMP"   # stamp from before the rename
WANT_STAMP="$SD_COMMIT $BACKEND"
if [ "$SKIP_BUILD" = 1 ]; then
  info "skipped (--skip-build)"
elif [ -x "$SD_CLI" ] && [ "$(cat "$STAMP" 2>/dev/null)" = "$WANT_STAMP" ]; then
  info "already built: ${SD_COMMIT:0:7} ($BACKEND) in $ENGINE_DIR"
else
  if [ ! -d "$ENGINE_DIR/.git" ]; then
    run mkdir -p "$(dirname "$ENGINE_DIR")"
    run git clone --quiet --recursive "$SD_REPO" "$ENGINE_DIR"
  fi
  run git -C "$ENGINE_DIR" fetch --quiet origin
  run git -C "$ENGINE_DIR" checkout --quiet "$SD_COMMIT"
  run git -C "$ENGINE_DIR" submodule update --quiet --init --recursive
  CMAKE_FLAGS=(-DCMAKE_BUILD_TYPE=Release)
  # CMake refuses a build folder whose cache was made at another path (the project folder was moved or renamed)
  CACHE="$ENGINE_DIR/build/CMakeCache.txt"
  if [ -f "$CACHE" ] && ! grep -qxF "CMAKE_CACHEFILE_DIR:INTERNAL=$ENGINE_DIR/build" "$CACHE"; then
    info "the project folder moved since the last build: clearing the CMake cache"
    run rm -rf "$CACHE" "$ENGINE_DIR/build/CMakeFiles"
  fi
  [ "$BACKEND" = vulkan ] && CMAKE_FLAGS+=(-DSD_VULKAN=ON)
  JOBS=$(build_jobs)
  info "building ${SD_COMMIT:0:7} ($BACKEND, $JOBS jobs); takes a few minutes. Log: $ENGINE_DIR/build.log"
  if [ "$DRY" = 1 ]; then
    run cmake -S "$ENGINE_DIR" -B "$ENGINE_DIR/build" "${CMAKE_FLAGS[@]}"
    run cmake --build "$ENGINE_DIR/build" --config Release -j"$JOBS"
  else
    t0=$SECONDS
    { cmake -S "$ENGINE_DIR" -B "$ENGINE_DIR/build" "${CMAKE_FLAGS[@]}" &&
      cmake --build "$ENGINE_DIR/build" --config Release -j"$JOBS"; } > "$ENGINE_DIR/build.log" 2>&1 ||
      { tail -20 "$ENGINE_DIR/build.log" >&2; die "build failed; see $ENGINE_DIR/build.log"; }
    echo "$WANT_STAMP" > "$STAMP"
    info "built in $((SECONDS - t0)) s"
  fi
fi
if [ "$DRY" = 0 ] && [ "$SKIP_BUILD" = 0 ]; then
  # a session that predates the render-group change cannot see the GPU; sudo -u starts a fresh one
  AS_USER=(); if [ "$NEED_RELOGIN" = 1 ]; then AS_USER=(sudo -u "$USER"); fi
  DEVICES=$("${AS_USER[@]}" "$SD_CLI" --list-devices 2>/dev/null | grep -vE '^ggml_' || true)
  printf '%s\n' "$DEVICES" | sed 's/^/    device: /'
  if [ "$BACKEND" = vulkan ] && ! grep -q '^Vulkan' <<<"$DEVICES"; then
    warn "built for Vulkan but no Vulkan device is visible; generation would fall back to the CPU"
  fi
fi

# ---------------------------------------------------------------- models
step "Models ($PROFILE)"
# one line per file: category_dir<TAB>repo<TAB>revision<TAB>path<TAB>sha256<TAB>size
# (stable-diffusion.cpp's model-dir layout, so sd-server can switch models per request)
mapfile -t FILES < <(json "[f'{d[\"layout\"][\"role_to_dir\"][f[\"role\"]]}\t{f[\"repo\"]}\t{f[\"revision\"]}\t{f[\"path\"]}\t{f[\"sha256\"]}\t{f[\"size\"]}' for m in d['profiles']['$PROFILE']['models'] for f in d['models'][m]['files']]")
if [ "$SKIP_MODELS" = 1 ]; then
  info "skipped (--skip-models)"
else
  NEED=0
  for line in "${FILES[@]}"; do
    IFS=$'\t' read -r cdir repo rev path sha size <<<"$line"
    [ -f "$MODELS_DIR/$cdir/$(basename "$path")" ] || NEED=$((NEED + size))
  done
  mkdir -p "$MODELS_DIR"
  FREE=$(df -B1 --output=avail "$MODELS_DIR" | tail -1)
  info "to download: $((NEED / 1073741824)) GiB, free: $((FREE / 1073741824)) GiB"
  [ "$NEED" -lt "$FREE" ] || die "not enough disk space in $MODELS_DIR"
  for line in "${FILES[@]}"; do
    IFS=$'\t' read -r cdir repo rev path sha size <<<"$line"
    run python3 -I "$ROOT/scripts/hf_fetch.py" "$repo" "$path" "$MODELS_DIR/$cdir" --revision "$rev" --expect-sha256 "$sha"
  done
fi

# ---------------------------------------------------------------- smoke test
SMOKE_MODEL="${MODEL_IDS[0]}"   # the profile's first model is its default
step "Smoke test ($SMOKE_MODEL, 512x512)"
if [ "$SKIP_SMOKE" = 1 ] || [ "$DRY" = 1 ]; then
  info "skipped"
else
  mkdir -p "$OUT_DIR"
  # model flags and recipe from models.json: --diffusion-model/--llm/--vae <file> ... --steps N --cfg-scale C [extra flags]
  mapfile -t MODEL_ARGS < <(json "[x for f in d['models']['$SMOKE_MODEL']['files'] for x in (f['flag'], '$MODELS_DIR/' + d['layout']['role_to_dir'][f['role']] + '/' + f['path'].split('/')[-1])] + ['--steps', str(d['models']['$SMOKE_MODEL']['recipe']['steps']), '--cfg-scale', str(d['models']['$SMOKE_MODEL']['recipe']['cfg'])] + d['models']['$SMOKE_MODEL']['recipe']['extra_flags']")
  SMOKE=("$SD_CLI" "${MODEL_ARGS[@]}" -p "a red apple on a wooden table, photo" -s 42 -W 512 -H 512 -o "$OUT_DIR/install-smoke.png")
  # new group membership only applies to new logins; sudo -u starts a fresh one
  if [ "$NEED_RELOGIN" = 1 ]; then SMOKE=(sudo -u "$USER" "${SMOKE[@]}"); fi
  rm -f "$OUT_DIR/install-smoke.png"
  t0=$SECONDS
  "${SMOKE[@]}" > "$OUT_DIR/install-smoke.log" 2>&1 ||
    { tail -20 "$OUT_DIR/install-smoke.log" >&2; die "smoke test failed; see $OUT_DIR/install-smoke.log"; }
  python3 -I -c 'import sys,struct; d=open(sys.argv[1],"rb").read(24); assert d[:8]==b"\x89PNG\r\n\x1a\n" and struct.unpack(">II",d[16:24])==(512,512)' \
    "$OUT_DIR/install-smoke.png" || die "smoke test produced no valid 512x512 PNG"
  if [ "$BACKEND" = vulkan ] && ! grep -q 'Vulkan0' "$OUT_DIR/install-smoke.log"; then
    die "smoke test ran, but not on the GPU (no Vulkan0 in $OUT_DIR/install-smoke.log)"
  fi
  info "OK in $((SECONDS - t0)) s -> $OUT_DIR/install-smoke.png"
fi

# ---------------------------------------------------------------- services
if [ "$SERVICES" = 1 ]; then
  step "Services"
  SVC=("$ROOT/scripts/install-services.sh" --sd-port "$SD_PORT" --webui-port "$WEBUI_PORT"); [ "$DRY" = 1 ] && SVC+=(--dry-run)
  "${SVC[@]}" || die "service setup failed"
fi

# ---------------------------------------------------------------- desktop app
if [ "$DESKTOP" = 1 ]; then
  step "Desktop app"
  DSK=("$ROOT/scripts/install-desktop.sh" --user "${SUDO_USER:-$USER}"); [ "$DRY" = 1 ] && DSK+=(--dry-run)
  "${DSK[@]}" || die "desktop app setup failed"
fi

# ---------------------------------------------------------------- done
step "Done"
info "sd-cli:    $SD_CLI"
info "sd-server: $ENGINE_DIR/build/bin/sd-server"
info "models:    $MODELS_DIR (${MODEL_IDS[*]})"
[ "$NEED_RELOGIN" = 1 ] && warn "log out and back in so your user can use the GPU without sudo"
if [ "$SERVICES" = 1 ]; then info "next: open http://127.0.0.1:$WEBUI_PORT, or: source cli/mint.sh; mint-gen \"a prompt\" out.png"
  [ "$SD_PORT" = 8080 ] || info "sd-server is on port $SD_PORT: run export SD_PORT=$SD_PORT before mint-gen, mint-anim and mint-bench"
  [ "$WEBUI_PORT" = 7860 ] || info "the web UI is on port $WEBUI_PORT: run export MINTUI_PORT=$WEBUI_PORT before the desktop app"
else info "next: ./install.sh --services (or see README.md to start the server by hand)"; fi
if [ "$DESKTOP" = 1 ]; then info "desktop app: open MintUI from your applications menu, or run ~/.local/bin/mintui"; fi
