# shellcheck shell=bash
# Old name, kept so existing `source cli/sd-gen.sh` lines keep working: the commands are now
# mint-gen, mint-anim and mint-bench in cli/mint.sh. The old command names still work for now,
# with a note. This file will be removed in a later release.
if [ -n "${BASH_SOURCE[0]:-}" ]; then
  # shellcheck source=cli/mint.sh disable=SC1091
  . "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/mint.sh"
elif [ -n "${ZSH_VERSION:-}" ]; then
  # shellcheck disable=SC2296,SC1091
  . "$(cd "$(dirname "${(%):-%x}")" && pwd)/mint.sh"
fi

sd-gen()   { echo "sd-gen is now mint-gen" >&2;     mint-gen "$@"; }
sd-anim()  { echo "sd-anim is now mint-anim" >&2;   mint-anim "$@"; }
sd-bench() { echo "sd-bench is now mint-bench" >&2; mint-bench "$@"; }
