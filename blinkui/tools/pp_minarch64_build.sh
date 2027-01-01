#!/bin/bash
# 64-bit minarch for PaperPlaneOS (step 2b): runs on the OS's own arm64 SDL2/Mesa, for the heavy GLES
# cores (DC/NAOMI/AW), whose 64-bit dynarecs are far faster than the arm32 ones. Shares the 32-bit
# libmsettings shared memory with keymon (plain ints, same layout). Output: $W/bin64/minarch64.elf
set -eu
W=${W:-$HOME/retro/retro_work/os/pp-minui}; S=$W/sysroot64
SRC=${SRC:-$HOME/retro/retro_work/src/MinUI/workspace}
G=/usr/lib/gcc-cross/aarch64-linux-gnu/15/include
CC="aarch64-linux-gnu-gcc --sysroot=$S -nostdinc -isystem $G -isystem $S/usr/include/aarch64-linux-gnu -isystem $S/usr/include"
ARCH="-mcpu=cortex-a53"
OUT=$W/bin64; mkdir -p $OUT
LP="-L$S/usr/lib/aarch64-linux-gnu -L$S/lib/aarch64-linux-gnu -L$OUT -Wl,-rpath-link,$S/usr/lib/aarch64-linux-gnu"
P=rg35xxplus; HASH=$(cd $SRC/.. && git rev-parse --short HEAD); DATE=$(date +%Y.%m.%d)
# release plan step 2: PP_RELEASE=1 builds leave out the dev diagnostics (startup timing, audio log,
# profiler); the image builder refuses to make a release image from dev binaries (build-flavour)
if [ "${PP_RELEASE:-0}" = 1 ]; then DIAG=; FLAVOUR=release; else DIAG=-DPP_DIAG; FLAVOUR=dev; fi
DEF="-DPLATFORM=\"$P\" -DUSE_SDL2 -DPP_AUDIO_GUARD -DPP_FOLDER_ALIASES $DIAG -DBUILD_DATE=\"$DATE\" -DBUILD_HASH=\"$HASH\""
echo $FLAVOUR > $OUT/build-flavour
cd $SRC/$P/libmsettings
$CC $ARCH -O2 -fpic -shared -o $OUT/libmsettings.so msettings.c $LP -ldl -lrt -s
cp msettings.h $OUT/
cd $SRC/all/minarch
$CC $ARCH -fomit-frame-pointer -I. -I./libretro-common/include -I../common -I../../$P/platform -I$OUT $DEF -Os -std=gnu99 \
  minarch.c ../common/scaler.c ../common/utils.c ../common/api.c ../../$P/platform/platform.c \
  -o $OUT/minarch64.elf $LP -ldl -lmsettings -lSDL2 -lSDL2_image -lSDL2_ttf -lpthread -lm -lz
v=$(aarch64-linux-gnu-readelf -V $OUT/minarch64.elf | grep -o 'GLIBC_2\.[0-9]*' | sort -uV | tail -1)
echo "minarch64.elf $(stat -c %s $OUT/minarch64.elf) needs $v"
