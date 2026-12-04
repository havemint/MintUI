#!/usr/bin/env bash
# Quality checks for MintUI. GitHub runs this on every push and pull request (.github/workflows/ci.yml);
# run it yourself before pushing. Needs no GPU, engine or models.
#
# usage: scripts/check.sh
#
#   shell       shellcheck (warnings and errors) on every tracked *.sh
#   python      ruff: syntax errors, undefined names, unused imports (pipx install ruff)
#   javascript  node --check on every tracked *.js
#   json        every tracked *.json parses
#   pins        models.json: the engine commit and every model file are pinned (revision, sha256, size)
#   version     README.md, install.sh and webui/static/setup.md name the same version
#   size        no tracked file over 5 MB (model weights belong in models/, which git ignores)
#   secrets     no private keys or API tokens in tracked files
#   tests       python3 -m unittest discover -s tests
#
# A missing tool (shellcheck, ruff, node) skips its check here with a note; CI installs all of them.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

FAILED=() SKIPPED=()
step() { printf '\n\033[1m== %s\033[0m\n' "$1"; }
fail() { FAILED+=("$1"); echo "FAIL: $1"; }
skip() { SKIPPED+=("$1"); echo "skipped: $2"; }
files() { git ls-files -z -- "$@"; }

step shell
if command -v shellcheck >/dev/null; then
  files '*.sh' | xargs -0 shellcheck -S warning || fail shell
else skip shell "shellcheck not installed (sudo apt install shellcheck)"; fi

step python
if command -v ruff >/dev/null; then
  files '*.py' | xargs -0 ruff check --select E9,F --output-format concise || fail python
else skip python "ruff not installed (sudo apt install pipx && pipx install ruff)"; fi

step javascript
if command -v node >/dev/null; then
  while IFS= read -r -d '' f; do node --check "$f" || fail "javascript: $f"; done < <(files '*.js')
else skip javascript "node not installed"; fi

step json
while IFS= read -r -d '' f; do python3 -m json.tool "$f" >/dev/null || fail "json: $f"; done < <(files '*.json')

step pins
python3 - <<'PY' || fail pins
import json, re, sys
d = json.load(open("models.json"))
bad = []
if not re.fullmatch(r"[0-9a-f]{40}", d["engine"].get("commit", "")):
    bad.append("engine: commit is not a full 40-character git hash")
for mid, m in d["models"].items():
    for f in m["files"]:
        name = f"{mid}: {f.get('path', '?')}"
        if not re.fullmatch(r"[0-9a-f]{40}", f.get("revision", "")): bad.append(f"{name}: revision is not a full commit hash")
        if not re.fullmatch(r"[0-9a-f]{64}", f.get("sha256", "")): bad.append(f"{name}: sha256 missing or malformed")
        if not (isinstance(f.get("size"), int) and f["size"] > 0): bad.append(f"{name}: size missing")
print("\n".join(bad) or f"{sum(len(m['files']) for m in d['models'].values())} model files pinned, engine pinned")
sys.exit(1 if bad else 0)
PY

step version
V_README=$(grep -o -m1 'Status: v[0-9.]*-alpha' README.md | sed 's/Status: //')
V_INSTALL=$(grep -o -m1 'v[0-9.]*-alpha' install.sh)
V_SETUP=$(grep -o -m1 'Status: v[0-9.]*-alpha' webui/static/setup.md | sed 's/Status: //')
echo "README.md: ${V_README:-?}  install.sh: ${V_INSTALL:-?}  setup.md: ${V_SETUP:-?}"
[ -n "$V_README" ] && [ "$V_README" = "$V_INSTALL" ] && [ "$V_README" = "$V_SETUP" ] || fail "version labels differ"

step size
BIG=$(files | xargs -0 du -b 2>/dev/null | awk '$1 > 5*1024*1024 {print $2 " (" int($1/1048576) " MB)"}')
[ -z "$BIG" ] && echo "largest tracked file is under 5 MB" || { echo "$BIG"; fail "file over 5 MB"; }

step secrets
# Private keys, and tokens of the services MintUI touches (Hugging Face, GitHub, Stripe, Runpod, AWS).
PAT='-----BEGIN [A-Z ]*PRIVATE KEY-----|hf_[A-Za-z0-9]{30,}|gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,}|sk_live_[A-Za-z0-9]{20,}|rk_live_[A-Za-z0-9]{20,}|rpa_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}'
if git grep -I -n -E -e "$PAT" -- ':!scripts/check.sh'; then fail secrets; else echo "no keys or tokens found"; fi

step tests
python3 -m unittest discover -s tests || fail tests

echo
[ ${#SKIPPED[@]} -eq 0 ] || echo "skipped: ${SKIPPED[*]}"
if [ ${#FAILED[@]} -eq 0 ]; then echo "All checks passed."; else echo "FAILED: ${FAILED[*]}"; exit 1; fi
