# shellcheck shell=bash
# sd-gen, sd-anim and sd-bench: clients for sd-server. Source this from bash or zsh:  source cli/sd-gen.sh
# Then: sd-gen "prompt" out.png [-m model] [-i input.png] [-r 1024x1024] [-S seed]   (sd-gen --help)
#       sd-anim "base prompt" "frame 2 change" [...] -o out.gif [--from first|prev|new]   (sd-anim --help)
#       sd-bench [--suite quick|full] [--runs 2]   (sd-bench --help)
# The work is done by cli/sd_gen.py, cli/sd_anim.py and cli/sd_bench.py; this file only defines the shell functions.

if [ -n "${BASH_SOURCE[0]:-}" ]; then
  _SD_GEN_PY="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/sd_gen.py"
elif [ -n "${ZSH_VERSION:-}" ]; then
  # shellcheck disable=SC2296  # zsh-only expansion: path of the file being sourced
  _SD_GEN_PY="$(cd "$(dirname "${(%):-%x}")" && pwd)/sd_gen.py"
fi

sd-gen() {
  python3 -I "$_SD_GEN_PY" "$@"
}

sd-anim() {
  python3 -I "${_SD_GEN_PY%/*}/sd_anim.py" "$@"
}

sd-bench() {
  python3 -I "${_SD_GEN_PY%/*}/sd_bench.py" "$@"
}
