# shellcheck shell=bash
# mint-gen, mint-anim and mint-bench: clients for sd-server. Source this from bash or zsh:  source cli/mint.sh
# Then: mint-gen "prompt" out.png [-m model] [-i input.png] [-r 1024x1024] [-S seed]   (mint-gen --help)
#       mint-anim "base prompt" "frame 2 change" [...] -o out.gif [--from first|prev|new]   (mint-anim --help)
#       mint-bench [--suite quick|full|large] [--runs 2]   (mint-bench --help)
#       mintui      the desktop app window (mintui --help)
# The work is done by cli/mint_gen.py, cli/mint_anim.py and cli/mint_bench.py; this file only defines the shell functions.

if [ -n "${BASH_SOURCE[0]:-}" ]; then
  _MINT_PY="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/mint_gen.py"
elif [ -n "${ZSH_VERSION:-}" ]; then
  # shellcheck disable=SC2296  # zsh-only expansion: path of the file being sourced
  _MINT_PY="$(cd "$(dirname "${(%):-%x}")" && pwd)/mint_gen.py"
fi

mint-gen() {
  python3 -I "$_MINT_PY" "$@"
}

mint-anim() {
  python3 -I "${_MINT_PY%/*}/mint_anim.py" "$@"
}

mint-bench() {
  python3 -I "${_MINT_PY%/*}/mint_bench.py" "$@"
}

mintui() {   # the desktop app: the web UI in its own window
  python3 -I "${_MINT_PY%/*}/../app/mintui.py" "$@"
}
