# shellcheck shell=bash
# sd-gen — client for sd-server. Source it from bash or zsh: source cli/sd-gen.sh
# Extracted unchanged from SD-GEN-SETUP.md §5. Default host: $SD_HOST or 127.0.0.1, port 8080.

sd-gen() {
  [ -n "$ZSH_VERSION" ] && setopt localoptions no_monitor
  local text="" out="output.png" host="${SD_HOST:-127.0.0.1}"
  local size="768x768" steps="4" cfg="1" seed="-1" img=""

  while [ $# -gt 0 ]; do
    case "$1" in
      -i|--image) img="$2"; shift 2 ;;
      -o|--out)   out="$2"; shift 2 ;;
      -r|--size)  size="$2"; shift 2 ;;
      -s|--steps) steps="$2"; shift 2 ;;
      -c|--cfg)   cfg="$2"; shift 2 ;;
      -S|--seed)  seed="$2"; shift 2 ;;
      -H|--host)  host="$2"; shift 2 ;;
      -h|--help)
        cat <<'HELP'
usage: sd-gen "prompt" [out.png] [options]

Options:
  -i, --image <file>    Input image to edit (uses /v1/images/edits)
  -o, --out <file>      Output filename (default: output.png)
  -r, --size <WxH>      Resolution, e.g. 768x768, 1024x1024 (default: 768x768)
  -s, --steps <int>     Diffusion steps (default: 4, for distilled FLUX.2 klein)
  -c, --cfg <float>     CFG scale (default: 1, for distilled FLUX.2 klein)
  -S, --seed <int>      RNG seed, -1 for random (default: -1)
  -H, --host <ip>       Server IP/hostname (default: $SD_HOST or 127.0.0.1)

Steps, CFG and seed are sent inside the prompt as <sd_cpp_extra_args>,
because the OpenAI-compatible endpoints ignore top-level steps/cfg/seed.
For the base model use e.g.: -s 20 -c 4
HELP
        return 0 ;;
      -*)
        echo "Unknown option: $1 (use --help)" >&2; return 1 ;;
      *)
        if [ -z "$text" ]; then text="$1"
        elif [ "$out" = "output.png" ]; then out="$1"
        else echo "Unexpected argument: $1" >&2; return 1
        fi
        shift ;;
    esac
  done

  [ -n "$text" ] || { echo 'usage: sd-gen "prompt" [out.png] [-i input.png] [-r 768x768] [-s 4] [-c 1]' >&2; return 1; }
  if [ -n "$img" ] && [ ! -f "$img" ]; then
    echo "Input image not found: $img" >&2; return 1
  fi

  local resp err rc start_ts elapsed spin i=0 curl_pid body full_prompt
  resp=$(mktemp) || return 1
  err=$(mktemp) || { rm -f "$resp"; return 1; }

  # Embed sampling params in the prompt (server strips this block before generating).
  full_prompt=$(python3 -c 'import json, sys
extra = {"seed": int(sys.argv[2]),
         "sample_params": {"sample_steps": int(sys.argv[3]),
                           "guidance": {"txt_cfg": float(sys.argv[4])}}}
print(sys.argv[1] + " <sd_cpp_extra_args>" + json.dumps(extra) + "</sd_cpp_extra_args>")' \
    "$text" "$seed" "$steps" "$cfg") || { rm -f "$resp" "$err"; return 1; }

  start_ts=$(date +%s)

  if [ -n "$img" ]; then
    curl -sS --fail-with-body "http://$host:8080/v1/images/edits" \
      -F "image=@$img" \
      --form-string "prompt=$full_prompt" \
      --form-string "size=$size" \
      --form-string "output_format=png" \
      -o "$resp" 2>"$err" &
    curl_pid=$!
  else
    body=$(python3 -c 'import json, sys
print(json.dumps({
  "prompt": sys.argv[1],
  "size": sys.argv[2],
  "n": 1,
  "output_format": "png"
}))' "$full_prompt" "$size") || { rm -f "$resp" "$err"; return 1; }

    curl -sS --fail-with-body "http://$host:8080/v1/images/generations" \
      -H "Content-Type: application/json" -d "$body" -o "$resp" 2>"$err" &
    curl_pid=$!
  fi

  spin='⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'
  while kill -0 "$curl_pid" 2>/dev/null; do
    elapsed=$(( $(date +%s) - start_ts ))
    printf "\r%s %s [%s, %s steps, cfg %s] on %s... (%ds)" \
      "${spin:$((i % 10)):1}" "$([ -n "$img" ] && echo Editing || echo Generating)" \
      "$size" "$steps" "$cfg" "$host" "$elapsed" >&2
    i=$((i + 1))
    sleep 0.2
  done

  wait "$curl_pid"
  rc=$?
  elapsed=$(( $(date +%s) - start_ts ))
  printf "\r\033[K" >&2

  if [ $rc -ne 0 ]; then
    cat "$err" "$resp" >&2
    rm -f "$resp" "$err"
    return 1
  fi
  rm -f "$err"

  python3 -c 'import sys,json,base64
d = json.load(open(sys.argv[1]))
img = base64.b64decode(d["data"][0]["b64_json"])
open(sys.argv[2], "wb").write(img)' "$resp" "$out" && echo "Saved to $out (${elapsed}s, ${steps} steps, cfg ${cfg})"
  rc=$?
  rm -f "$resp"
  return $rc
}
