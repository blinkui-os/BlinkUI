#!/bin/sh
# N64 inside minarch via GLES hardware rendering (PaperPlaneOS only; docs/PLAN-paperplane-minui.md step 2b)
EMU_EXE=parallel_n64
CORES_PATH=$(dirname "$0")
###############################
EMU_TAG=$(basename "$(dirname "$0")" .pak)
ROM="$1"
case "$ROM" in *.arc) ROM="${ROM%%/Roms/*}/$(cat "$ROM")";; esac  # collection stub -> real game
mkdir -p "$BIOS_PATH/$EMU_TAG"
mkdir -p "$SAVES_PATH/$EMU_TAG"
HOME="$USERDATA_PATH"
cd "$HOME"
export PP_DPAD_ANALOG=1  # no analog stick on the RG28XX: d-pad also moves the N64 stick (steering, Mario)
nice -20 minarch.elf "$CORES_PATH/${EMU_EXE}_libretro.so" "$ROM" > "$LOGS_PATH/$EMU_TAG.txt" 2>&1
