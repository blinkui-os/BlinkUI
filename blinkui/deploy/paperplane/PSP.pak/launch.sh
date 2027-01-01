#!/bin/sh
# PSP inside minarch via GLES hardware rendering: PPSSPP libretro v1.20.4, 64-bit (tools/pp_hwcores_build.sh
# ppsspp), run by the 64-bit minarch64.elf on PaperPlane's own arm64 SDL2/Mesa, like DC.pak
# (docs/PLAN-paperplane-minui.md step 2b item 5). The stock-OS RetroArch hand-off is launch-stock.sh.
# PPSSPP assets (fonts, UI atlas, shaders, compat.ini) must be in Bios/PSP/PPSSPP (the image skel puts them there);
# PSP memory stick = Saves/PSP (game saves in Saves/PSP/PSP/SAVEDATA).
PAK=$(dirname "$0")
echo "$(date +%T) $0 $*" >> "$LOGS_PATH/pp-launch.txt"
[ -e /sys/class/power_supply/axp20x-usb ] || exec "$PAK/launch-stock.sh" "$@"
EMU_EXE=ppsspp
EMU_TAG=$(basename "$PAK" .pak)
ROM="$1"
case "$ROM" in *.arc) ROM="${ROM%%/Roms/*}/$(cat "$ROM")";; esac  # collection stub -> real game
mkdir -p "$BIOS_PATH/$EMU_TAG" "$SAVES_PATH/$EMU_TAG"
# GPU at full clock while playing (panfrost devfreq; back to ondemand after)
GOV=/sys/class/devfreq/1800000.gpu/governor
OLDGOV=$(cat $GOV 2>/dev/null); echo performance > $GOV 2>/dev/null
command -v perfwrap >/dev/null && export PP_PROF=1   # test builds: sampling profile -> pp-prof.txt
HOME="$USERDATA_PATH"
cd "$HOME"
FM=/frontend/minui; MA="$FM/bin/minarch64.elf"; LP="$FM/lib64:/usr/lib/aarch64-linux-gnu"
B64=$(cd "$PAK/../DC.pak" && pwd)                     # older images: minarch64 lives in DC.pak
[ -x "$MA" ] || { MA="$B64/minarch64.elf"; LP="$B64/lib64:/usr/lib/aarch64-linux-gnu"; }
LD_LIBRARY_PATH="$LP" nice -20 $(command -v perfwrap) "$MA" \
  "$PAK/${EMU_EXE}_libretro.so" "$ROM" > "$LOGS_PATH/$EMU_TAG-$(basename "$ROM" | cut -c1-24).txt" 2>&1
[ -n "$OLDGOV" ] && echo "$OLDGOV" > $GOV 2>/dev/null
