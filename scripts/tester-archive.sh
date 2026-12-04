#!/usr/bin/env bash
# Make the archive to email a tester while the repository is private: the committed state of HEAD,
# unpacking to a mintui/ folder. Usage: scripts/tester-archive.sh   -> gen/mintui-<commit>.tar.gz
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REV="$(git -C "$ROOT" rev-parse --short HEAD)"
[ -z "$(git -C "$ROOT" status --porcelain --untracked-files=no)" ] || echo "note: uncommitted changes are NOT included"
mkdir -p "$ROOT/gen"
OUT="$ROOT/gen/mintui-$REV.tar.gz"
git -C "$ROOT" archive --format=tar.gz --prefix=mintui/ -o "$OUT" HEAD
echo "$OUT ($(du -h "$OUT" | cut -f1)). Tester: tar -xzf $(basename "$OUT") && cd mintui"
