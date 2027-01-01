#!/bin/bash
# Build minui.elf, minarch.elf and libmsettings.so for PaperPlaneOS (RG28XX) with Ubuntu's
# arm-linux-gnueabihf-gcc against the Debian 13 armhf sysroot made by pp_minui_image.sh work dir.
# Output: $W/bin. Ubuntu's own cross glibc headers/libs are kept out (-nostdinc, sysroot -L first).
set -eu
W=${W:-$HOME/retro/retro_work/os/pp-minui}; S=$W/sysroot
SRC=${SRC:-$HOME/retro/retro_work/src/MinUI/workspace}
G=/usr/lib/gcc-cross/arm-linux-gnueabihf/15/include
CC="arm-linux-gnueabihf-gcc --sysroot=$S -nostdinc -isystem $G -isystem $S/usr/include/arm-linux-gnueabihf -isystem $S/usr/include"
ARCH="-marm -mtune=cortex-a53 -mfpu=neon-fp-armv8 -mfloat-abi=hard -mcpu=cortex-a53"
LP="-L$S/usr/lib/arm-linux-gnueabihf -L$W/bin"
OUT=$W/bin; mkdir -p $OUT
P=rg35xxplus; HASH=$(cd $SRC/.. && git rev-parse --short HEAD); DATE=$(date +%Y.%m.%d)
# release plan step 2: PP_RELEASE=1 builds leave out the dev diagnostics (startup timing, audio log,
# profiler); the image builder refuses to make a release image from dev binaries (build-flavour)
if [ "${PP_RELEASE:-0}" = 1 ]; then DIAG=; FLAVOUR=release; else DIAG=-DPP_DIAG; FLAVOUR=dev; fi
DEF="-DPLATFORM=\"$P\" -DUSE_SDL2 -DPP_AUDIO_GUARD -DPP_INFO_SCREEN -DPP_FOLDER_ALIASES $DIAG -DBUILD_DATE=\"$DATE\" -DBUILD_HASH=\"$HASH\""
echo $FLAVOUR > $OUT/build-flavour
cd $SRC/$P/libmsettings
$CC $ARCH -O2 -fpic -shared -o $OUT/libmsettings.so msettings.c $LP -ldl -lrt -s
cp msettings.h $OUT/
cd $SRC/all/minui
$CC $ARCH -fomit-frame-pointer -I. -I../common -I../../$P/platform -I$OUT $DEF -Ofast -std=gnu99 \
  minui.c ../common/scaler.c ../common/utils.c ../common/api.c ../../$P/platform/platform.c \
  -o $OUT/minui.elf $LP -ldl -lmsettings -lSDL2 -lSDL2_image -lSDL2_ttf -lpthread -lm -lz
cd $SRC/all/minarch
$CC $ARCH -fomit-frame-pointer -I. -I./libretro-common/include -I../common -I../../$P/platform -I$OUT $DEF -Os -std=gnu99 \
  minarch.c ../common/scaler.c ../common/utils.c ../common/api.c ../../$P/platform/platform.c \
  -o $OUT/minarch.elf $LP -ldl -lmsettings -lSDL2 -lSDL2_image -lSDL2_ttf -lpthread -lm -lz
for f in $OUT/*.elf $OUT/libmsettings.so; do
  v=$(arm-linux-gnueabihf-readelf -V $f | grep -o 'GLIBC_2\.[0-9]*' | sort -uV | tail -1)
  echo "$(basename $f) $(stat -c %s $f) needs $v"
done
cd $SRC/$P/keymon
$CC $ARCH -Os -I. -I../../all/common -I../platform -I$OUT -DPLATFORM=\"$P\" keymon.c -o $OUT/keymon.elf $LP -lmsettings -lpthread -lrt -ldl -Wl,--gc-sections -s
echo "keymon.elf $(stat -c %s $OUT/keymon.elf)"
# Tools paks (parity plan): Set up card 2, Clock (date -s + hwclock -w to the pcf8563 RTC), HDMI test (hdmi-strip plan step 1)
for t in card2 clock hdmitest; do
  cd $SRC/all/$t
  $CC $ARCH -fomit-frame-pointer -I. -I../common -I../../$P/platform -I$OUT $DEF -Ofast -std=gnu99 \
    $t.c ../common/scaler.c ../common/utils.c ../common/api.c ../../$P/platform/platform.c \
    -o $OUT/$t.elf $LP -ldl -lmsettings -lSDL2 -lSDL2_image -lSDL2_ttf -lpthread -lm -lz -s
  echo "$t.elf $(stat -c %s $OUT/$t.elf)"
done
