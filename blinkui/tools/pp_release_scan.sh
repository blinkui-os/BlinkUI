#!/bin/bash
# Release leak scan (docs/PLAN-paperplane-release.md step 4): fails if a release image or folder holds anything
# personal: names, home network addresses, keys, tokens, home paths, games/BIOS/art that must never ship.
# Usage: pp_release_scan.sh IMAGE.img | DIR [more...]     exit 0 = clean
set -u
# generic patterns here; personal words (names, domains) come from a local file that is never published
F_PRIV=${PP_SCAN_PRIVATE:-$HOME/.config/blinkui/scan-private.txt}   # one regex per line; "!word" = not for game lists
PRIV=$(grep -v -e '^#' -e '^$' "$F_PRIV" 2>/dev/null | sed 's/^!//' | paste -sd'|')
PRIV_LISTS=$(grep -v -e '^#' -e '^$' -e '^!' "$F_PRIV" 2>/dev/null | paste -sd'|')
[ -n "$PRIV" ] || echo "note: no private scan words ($F_PRIV): only generic patterns checked"
PAT="10\\.74\\.|192\\.168\\.0\\.|/home/[a-z]|BEGIN [A-Z ]*PRIVATE KEY|ssh-(rsa|ed25519) AAAA|ROMM_TOKEN=.|password=[^ .]${PRIV:+|$PRIV}"
BAD_EXT='\.(zip|7z|chd|iso|cso|pbp|gdi|cue|bin|md|sfc|smc|nes|gb|gbc|gba|z64|n64|pce|sms|gg|32x|adf|lha|srm|sav|state)$'
# game-title lists (Companion collection sources): real game names hit the family-name words, so these files get
# the same pattern without them (personal domains, addresses, paths, keys are still caught)
PAT_LISTS="10\\.74\\.|192\\.168\\.0\\.|/home/[a-z]|BEGIN [A-Z ]*PRIVATE KEY|ssh-(rsa|ed25519) AAAA|ROMM_TOKEN=.|password=[^ .]${PRIV_LISTS:+|$PRIV_LISTS}"
LISTS='/sources/[^/]*\.json$'
ALLOW_BIN='/(cores|Emus|PPSSPP)/|\.so(\.[0-9]+)*$|/lib/|/usr/'   # library/core files: names only, contents not grepped
fail=0
scan_dir() {
  local d=$1 hits
  hits=$(grep -rIlE -i "$PAT" "$d" 2>/dev/null | grep -vE "$ALLOW_BIN" | grep -vE "$LISTS" | grep -vE "/tools/pp_release_scan\.sh$")   # the scanner itself holds the patterns
  [ -n "$hits" ] && { echo "TEXT HITS in $d:"; echo "$hits" | head -20; echo "$hits" | tr '\n' '\0' | xargs -0 grep -IhoE -i "$PAT" | sort | uniq -c | head; fail=1; }
  hits=$(grep -rIlE -i "$PAT_LISTS" "$d" 2>/dev/null | grep -E "$LISTS")
  [ -n "$hits" ] && { echo "TEXT HITS in game lists:"; echo "$hits"; fail=1; }
  # personal strings inside our own programs (not third-party libs)
  while IFS= read -r f; do
    s=$(strings -n 5 "$f" | grep -E -i "$PAT" | head -3); [ -n "$s" ] && { echo "BINARY $f: $s"; fail=1; }
  done < <(find "$d" -type f \( -name '*.elf' -o -name 'ppmix' \) 2>/dev/null)
  hits=$(find "$d" -type f 2>/dev/null | grep -vE '/(Emus|cores|PPSSPP|\.system|docs)/|/lib|/usr/|/boot/|/README\.md$' | grep -iE "$BAD_EXT")
  [ -n "$hits" ] && { echo "GAME/SAVE-LIKE FILES in $d:"; echo "$hits" | head; fail=1; }
  hits=$(find "$d" \( -path '*/.media/*' -o -path '*/Saves/*' -o -path '*/Collections/*' \) -type f 2>/dev/null | head)
  [ -n "$hits" ] && { echo "MEDIA/SAVES/COLLECTIONS present:"; echo "$hits"; fail=1; }
  hits=$(find "$d/Bios" -type f 2>/dev/null | grep -v -e 'README - BIOS.txt' -e '/PSP/PPSSPP/')
  [ -n "$hits" ] && { echo "BIOS FILES present:"; echo "$hits"; fail=1; }
}
for t in "$@"; do
  if [ -f "$t" ] && [[ $t == *.img ]]; then
    T=$(mktemp -d); off=$(( $(fdisk -l "$t" | awk '/img2/{print $2}') ))
    dd if="$t" of=$T/sys.ext4 bs=512 skip=$off count=2097152 status=none
    debugfs -R "rdump /frontend $T" $T/sys.ext4 >/dev/null 2>&1; debugfs -R "rdump /boot $T" $T/sys.ext4 >/dev/null 2>&1
    rm -f $T/sys.ext4; echo "scanning image $t"; scan_dir $T; rm -rf $T
  elif [ -d "$t" ]; then echo "scanning $t"; scan_dir "$t"
  else echo "skip $t"; fi
done
[ $fail = 0 ] && echo "CLEAN" || { echo "LEAK SCAN FAILED"; exit 1; }
