# shellcheck shell=bash
# sd-gen: client for sd-server. Source it from bash or zsh:  source cli/sd-gen.sh
# Then: sd-gen "prompt" out.png [-m model] [-i input.png] [-r 1024x1024] [-S seed]   (sd-gen --help)
# The work is done by cli/sd_gen.py; this file only defines the shell function.

if [ -n "${BASH_SOURCE[0]:-}" ]; then
  _SD_GEN_PY="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/sd_gen.py"
elif [ -n "${ZSH_VERSION:-}" ]; then
  # shellcheck disable=SC2296  # zsh-only expansion: path of the file being sourced
  _SD_GEN_PY="$(cd "$(dirname "${(%):-%x}")" && pwd)/sd_gen.py"
fi

sd-gen() {
  python3 -I "$_SD_GEN_PY" "$@"
}
