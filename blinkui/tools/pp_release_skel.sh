#!/bin/bash
# Release skeleton (docs/PLAN-paperplane-release.md step 3): adds to the image skel ($1) everything a brand
# new card needs, so first boot gives a working MinUI with no files copied from another card:
#   .system/rg35xxplus (+ res) from the MinUI fork skeleton, stock cores, extra Emus paks + cores,
#   region Roms folders (deploy/paperplane/release/folders.txt), Bios folders + help text, README/CREDITS.
# Called by pp_minui_image.sh when PP_RELEASE=1. Cores: tools/pp_release_cores.sh -> $W/relcores/output.
set -eu
SK=${1:?skel dir}; HERE=$(cd "$(dirname "$0")" && pwd); REL=$HERE/../deploy/paperplane/release
W=${W:-$HOME/retro/retro_work/os/pp-minui}; CO=$W/relcores/output
MINUI=${MINUI:-$HOME/retro/retro_work/src/MinUI}; P=rg35xxplus
need() { [ -f "$CO/$1" ] || { echo "missing core $1 (run pp_release_cores.sh)"; exit 1; }; }

# 1. MinUI system folder + resources
mkdir -p $SK/.system; rm -rf $SK/.system/$P $SK/.system/res
cp -r $MINUI/skeleton/SYSTEM/$P $SK/.system/; cp -r $MINUI/skeleton/SYSTEM/res $SK/.system/
find $SK/.system -name .keep -delete
# cores live on SYSTEM-A (/frontend/minui/cores, written by pp_minui_image.sh from $SC), not on GAMES: fast first
# start (nothing big to copy), more room on GAMES, updated with the system, can't be deleted by accident
SC=$W/syscores; rm -rf $SC; mkdir -p $SC
for c in fceumm gambatte gpsp picodrive snes9x2005_plus pcsx_rearmed; do need ${c}_libretro.so; cp $CO/${c}_libretro.so $SC/; done
# MinUI's version screen (shown while no systems have games) reads "<release>\n<commit>\n"
# line 1 = "BlinkUI <ver> <device>" (shown on the version screen, read by the Companion); set BLINKUI_VERSION=v0.1.0 for the tagged build
printf 'BlinkUI %s %s\n%s\n' "${BLINKUI_VERSION:-v0.1.0-dev}" "${BLINKUI_DEVICE:-RG28XX}" "${BLINKUI_COMMIT:-$(cd $MINUI && git rev-parse --short HEAD)}" > $SK/.system/version.txt

# 2. Emus paks: MinUI extras (stock scripts), then ours (scripts in the repo); cores beside them
E=$SK/Emus/$P; mkdir -p $E
for p in $MINUI/skeleton/EXTRAS/Emus/$P/*.pak; do cp -r "$p" $E/; done
for p in $REL/paks/*.pak; do cp -r "$p" $E/; done
core() { need $1_libretro.so; cp $CO/$1_libretro.so $SC/; }   # $2 = pak, kept for reading
core mgba MGBA; core mgba SGB; core mednafen_pce_fast PCE; core mednafen_pce_fast PCECD; core pokemini PKM
core race NGP; core race NGPC; core mednafen_supafaust SUPA; core mednafen_vb VB; core fake08 P8
core fbneo FBN; core fbneo CPS3; core fbalpha2012_cps1 CPS1; core fbalpha2012_cps2 CPS2
core fbalpha2012_neogeo NG; core mame2003_plus MAME; core puae2021 AMIGA
# GLES cores the image script put in the paks (DC/NAOMI/AW share DC.pak's, PSP, N64): move them too
for f in $E/*.pak/*_libretro.so; do [ -f "$f" ] && mv "$f" $SC/; done
# pak scripts: a core inside the pak still wins (user's own build), else the system copy
SYS=/frontend/minui/cores
for l in $E/*.pak/launch.sh; do
  sed -i -e 's|^CORES_PATH=$(dirname "$0")$|CORES_PATH=$(dirname "$0"); [ -f "$CORES_PATH/${EMU_EXE}_libretro.so" ] \|\| CORES_PATH='$SYS'|' \
    -e 's|"$B64/${EMU_EXE}_libretro.so"|"$([ -f "$B64/${EMU_EXE}_libretro.so" ] \&\& echo "$B64" \|\| echo '$SYS')/${EMU_EXE}_libretro.so"|' \
    -e 's|"$PAK/${EMU_EXE}_libretro.so"|"$([ -f "$PAK/${EMU_EXE}_libretro.so" ] \&\& echo "$PAK" \|\| echo '$SYS')/${EMU_EXE}_libretro.so"|' "$l"
done
find $E -name .keep -delete; chmod +x $E/*/launch.sh
echo "system cores: $(ls $SC | wc -l) files, $(du -sh $SC | cut -f1)"

# 3. Roms folders (regional names) + Bios folders with help text
rm -rf "$SK/Roms/Arcade (AW)"   # old dev-image name, replaced by the folder list
grep -v '^#' $REL/folders.txt | grep . | while IFS= read -r f; do mkdir -p "$SK/Roms/$f"; done
grep -v '^#' $REL/folders.txt | grep -o '([A-Z0-9]*)$' | tr -d '()' | sort -u | while read -r t; do
  case $t in NAOMI|AW) continue;; esac      # share Bios/DC
  mkdir -p $SK/Bios/$t; if [ -f $REL/bios/$t.txt ]; then cp $REL/bios/$t.txt "$SK/Bios/$t/README - BIOS.txt"; fi; done
mkdir -p $SK/Bios/DC/dc

# 4. top-level text
cp $REL/README.txt $REL/CREDITS.txt $SK/ 2>/dev/null || echo "note: README.txt/CREDITS.txt not written yet"
cp -r $REL/LICENSES $SK/ 2>/dev/null || echo "note: LICENSES folder missing"
# project page link (BLINKUI_REPO=https://github.com/<owner>/BlinkUI at publish; placeholder left in dev builds)
sed -i "s|BLINKUI_REPO_URL|${BLINKUI_REPO:-BLINKUI_REPO_URL}|g" $SK/README.txt $SK/CREDITS.txt
case "${BLINKUI_VERSION:-}" in v*-dev|"") ;; *) grep -q BLINKUI_REPO_URL $SK/README.txt && { echo "BLINKUI_REPO not set for a tagged build"; exit 1; } ;; esac
echo "release skel: $(find $SK -type f | wc -l) files, $(find $SK/Roms -mindepth 1 -maxdepth 1 -type d | wc -l) Roms folders, $(du -sh $SK | cut -f1)"
