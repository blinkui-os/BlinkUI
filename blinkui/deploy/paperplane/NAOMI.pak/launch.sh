#!/bin/sh
# Dreamcast / NAOMI / Atomiswave inside minarch via GLES hardware rendering (parallel-dc = libretro's Flycast
# fork). PaperPlaneOS only (docs/PLAN-paperplane-minui.md step 2b); the stock-OS RetroArch hand-off is
# launch-stock.sh, used when this isn't PaperPlane.
# 64-bit: the 64-bit core lives in DC.pak (shared by all three); minarch64.elf + lib64/libmsettings.so come from
# SYSTEM-A (/frontend/minui, image builds from 2026-12-29 night) or, on older images, from DC.pak. They run on
# PaperPlane's own arm64 SDL2/Mesa; the arm64 dynarec is far faster than the arm32 one.
PAK=$(dirname "$0")
echo "$(date +%T) $0 $*" >> "$LOGS_PATH/pp-launch.txt"
[ -e /sys/class/power_supply/axp20x-usb ] || exec "$PAK/launch-stock.sh" "$@"
B64=$(cd "$PAK/../DC.pak" && pwd)
EMU_EXE=flycast_old   # 64-bit: flycast_old (libretro/flycast 0f1e1e38, old async renderer), flycast (upstream), parallel_dc (our fork); flycast32 = stock 32-bit (hangs)
[ -s "$B64/core.txt" ] && EMU_EXE=$(cat "$B64/core.txt")   # A/B testing: one core name in DC.pak/core.txt (applies to DC, NAOMI and AW)
EMU_TAG=$(basename "$PAK" .pak)
ROM="$1"
case "$ROM" in *.arc) ROM="${ROM%%/Roms/*}/$(cat "$ROM")";; esac  # collection stub -> real game
# the core reads BIOS/VMU from <Bios/TAG>/dc/: all three systems share Bios/DC (dc_boot, naomi.zip, awbios.zip)
mkdir -p "$BIOS_PATH/DC" "$BIOS_PATH/$EMU_TAG/dc" "$SAVES_PATH/$EMU_TAG"
# NAOMI/AW: Bios/<TAG>/dc shows Bios/DC/dc (the folder the README names); DC reads it directly. Drop any old
# bind first (v0.1.0 bound Bios/DC one level too high, so NAOMI/AW found no BIOS and crashed).
umount "$BIOS_PATH/$EMU_TAG/dc" 2>/dev/null
[ "$EMU_TAG" = DC ] || mount --bind "$BIOS_PATH/DC/dc" "$BIOS_PATH/$EMU_TAG/dc"
# GPU at full clock while playing (panfrost devfreq; back to ondemand after)
GOV=/sys/class/devfreq/1800000.gpu/governor
OLDGOV=$(cat $GOV 2>/dev/null); echo performance > $GOV 2>/dev/null
command -v perfwrap >/dev/null && export PP_PROF=1   # test builds: sampling profile -> pp-prof.txt
HOME="$USERDATA_PATH"
cd "$HOME"
case "$EMU_EXE" in
*32) MA=minarch.elf; LP="$B64/lib32:$LD_LIBRARY_PATH" ;;           # 32-bit core: our armhf minarch + runtime
*)   FM=/frontend/minui; MA="$FM/bin/minarch64.elf"; LP="$FM/lib64:/usr/lib/aarch64-linux-gnu"
     [ -x "$MA" ] || { MA="$B64/minarch64.elf"; LP="$B64/lib64:/usr/lib/aarch64-linux-gnu"; } ;;
esac
LD_LIBRARY_PATH="$LP" nice -20 $(command -v perfwrap) "$MA" \
  "$B64/${EMU_EXE}_libretro.so" "$ROM" > "$LOGS_PATH/$EMU_TAG-$(basename "$ROM" | cut -c1-24).txt" 2>&1
[ -n "$OLDGOV" ] && echo "$OLDGOV" > $GOV 2>/dev/null
