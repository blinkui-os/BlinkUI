#!/bin/sh

EMU_EXE=fbalpha2012_neogeo
CORES_PATH=$(dirname "$0")

###############################


EMU_TAG=$(basename "$(dirname "$0")" .pak)
ROM="$1"
case "$ROM" in *.arc) ROM="${ROM%%/Roms/*}/$(cat "$ROM")";; esac  # collection stub -> real zip
mkdir -p "$BIOS_PATH/$EMU_TAG"
mkdir -p "$SAVES_PATH/$EMU_TAG"
HOME="$USERDATA_PATH"
cd "$HOME"
nice -20 minarch.elf "$CORES_PATH/${EMU_EXE}_libretro.so" "$ROM" > "$LOGS_PATH/$EMU_TAG.txt" 2>&1
