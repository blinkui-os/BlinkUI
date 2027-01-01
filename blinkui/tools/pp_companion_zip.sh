#!/bin/bash
# Build the BlinkUI Companion download: out/blinkui-companion-<version>.zip (one folder, double-click a Start file).
# Contents: companion helper + page + collection sources, the two PC scripts it reuses, the user docs. Leak-scanned.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd); REL=$HERE/../deploy/paperplane/release; C=$REL/pc-tools/companion
VER=$(python3 -c "import re;print(re.search(r'VERSION = \"([^\"]+)\"', open('$C/blinkui_companion.py').read()).group(1))")
OUT=$HERE/../out; mkdir -p "$OUT"; T=$(mktemp -d); D="$T/BlinkUI Companion"; mkdir -p "$D/docs"
cp "$C"/*.py "$C"/*.bat "$C"/*.command "$C"/*.sh "$D"/; cp -r "$C/web" "$C/sources" "$D"/
cp "$REL"/pc-tools/blinkui-gameinfo.py "$REL"/pc-tools/blinkui-collections.py "$D"/
cp "$REL"/docs/*.md "$D/docs"/; cp "$REL"/CREDITS.txt "$D"/ 2>/dev/null || true
find "$D" -name __pycache__ -prune -exec rm -rf {} +
"$HERE"/pp_release_scan.sh "$D" || { echo "LEAK SCAN FAILED: nothing built"; rm -rf "$T"; exit 1; }
rm -f "$OUT/blinkui-companion-$VER.zip"; (cd "$T" && zip -qr9 "$OUT/blinkui-companion-$VER.zip" "BlinkUI Companion")
rm -rf "$T"; ls -la "$OUT/blinkui-companion-$VER.zip"
