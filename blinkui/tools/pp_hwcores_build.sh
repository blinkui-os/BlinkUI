#!/bin/bash
# GLES ("hardware render") libretro cores for PaperPlane MinUI, armhf (docs/PLAN-paperplane-minui.md step 2b).
# Built like our MinUI binaries: Ubuntu arm-linux-gnueabihf-gcc 15 + the Debian 13 armhf sysroot (Debian
# libs FIRST on -L, else Ubuntu's glibc 2.43 libm leaks in). Sources in $SRC/<core>, output $OUT.
# Usage: pp_hwcores_build.sh parallel_n64 [more...]
set -eu
W=${W:-$HOME/retro/retro_work/os/pp-minui}; S=$W/sysroot
SRC=${SRC:-$HOME/retro/retro_work/src/hwcores}; OUT=$W/hwcores; mkdir -p $OUT
G=/usr/lib/gcc-cross/arm-linux-gnueabihf/15/include
SYSI="-isystem $G -isystem $S/usr/include/arm-linux-gnueabihf -isystem $S/usr/include"
CXXI="-isystem /usr/arm-linux-gnueabihf/include/c++/15 -isystem /usr/arm-linux-gnueabihf/include/c++/15/arm-linux-gnueabihf -isystem /usr/arm-linux-gnueabihf/include/c++/15/backward"
L="-L$S/usr/lib/arm-linux-gnueabihf -L$S/lib/arm-linux-gnueabihf -Wl,-rpath-link,$S/usr/lib/arm-linux-gnueabihf"
CC="arm-linux-gnueabihf-gcc --sysroot=$S -nostdinc $SYSI $L"
CXX="arm-linux-gnueabihf-g++ --sysroot=$S -nostdinc $CXXI $SYSI $L -static-libstdc++"
check() { # glibc must be <= 2.41 (Debian 13)
  local f=$1 v; v=$(arm-linux-gnueabihf-readelf -V $f | grep -oE 'GLIBC_2\.[0-9]+' | sort -uV | tail -1)
  echo "$(basename $f) $(stat -c %s $f) needs $v, NEEDED: $(arm-linux-gnueabihf-readelf -d $f | sed -n 's/.*NEEDED.*\[\(.*\)\]/\1/p' | tr '\n' ' ')"
  case $v in GLIBC_2.4[2-9]) echo "  TOO NEW for Debian 13"; return 1;; esac
}
for core in "$@"; do case $core in
  parallel_n64)
    cd $SRC/parallel-n64; make clean >/dev/null 2>&1 || true
    # -marm: the ARM dynarec calls C helpers; Ubuntu gcc's default Thumb code there = "Illegal instruction"
    make -j"$(nproc)" platform=rpi3-mesa HAVE_PARALLEL=0 HAVE_PARALLEL_RSP=0 CC="$CC -marm" CXX="$CXX -marm" AS=arm-linux-gnueabihf-as \
      > $SRC/parallel_n64.log 2>&1 || { tail -20 $SRC/parallel_n64.log; exit 1; }
    arm-linux-gnueabihf-strip --strip-unneeded parallel_n64_libretro.so; cp parallel_n64_libretro.so $OUT/
    check $OUT/parallel_n64_libretro.so ;;
  flycast) # libretro's Flycast fork, now "parallel-dc": Dreamcast + NAOMI + Atomiswave -> parallel_dc_libretro.so
    # -marm: Ubuntu gcc defaults to Thumb, whose calls can't reach the ARM dynarec asm (relocation truncated)
    cd $SRC/flycast; rm -f parallel_dc_libretro.so
    make -j"$(nproc)" platform=rpi3 HAVE_OPENMP=0 HAVE_VULKAN=0 CC="$CC -marm" CXX="$CXX -marm" \
      CC_AS="$CC -c -marm -mcpu=cortex-a53 -mfpu=neon-fp-armv8 -mfloat-abi=hard" \
      > $SRC/flycast.log 2>&1 || { tail -20 $SRC/flycast.log; exit 1; }
    arm-linux-gnueabihf-strip --strip-unneeded parallel_dc_libretro.so; cp parallel_dc_libretro.so $OUT/
    check $OUT/parallel_dc_libretro.so ;;
  flycastold) # libretro/flycast at 0f1e1e38 (2026-10-05): LAST commit with the old run-ahead threaded renderer
    # (synchronous_rendering=disabled lets emulation run full speed and drop frames, like the stock OS core).
    # 4bd929c9 replaced it with one frame per retro_run. 64-bit, output $W/hwcores64/flycast_old_libretro.so
    S64=$W/sysroot64; O64=$W/hwcores64; mkdir -p $O64; G64=/usr/lib/gcc-cross/aarch64-linux-gnu/15/include
    I64="-isystem $G64 -isystem $S64/usr/include/aarch64-linux-gnu -isystem $S64/usr/include"
    X64="-isystem /usr/aarch64-linux-gnu/include/c++/15 -isystem /usr/aarch64-linux-gnu/include/c++/15/aarch64-linux-gnu -isystem /usr/aarch64-linux-gnu/include/c++/15/backward"
    L64="-L$S64/usr/lib/aarch64-linux-gnu -Wl,-rpath-link,$S64/usr/lib/aarch64-linux-gnu"
    C64="aarch64-linux-gnu-gcc --sysroot=$S64 -nostdinc $I64 $L64"
    OLDC="-std=gnu17 -Wno-error=implicit-function-declaration -Wno-error=incompatible-pointer-types -Wno-error=int-conversion"
    cd ${OLDSRC:-$SRC/flycast-old}; rm -f flycast_libretro.so
    make -j"$(nproc)" platform=arm64_cortex_a53_gles2 HAVE_OPENMP=0 HAVE_VULKAN=0 CC="$C64 $OLDC" \
      CXX="aarch64-linux-gnu-g++ --sysroot=$S64 -nostdinc $X64 $I64 $L64 -static-libstdc++" CC_AS="$C64 -c" \
      > $SRC/flycast-old.log 2>&1 || { tail -20 $SRC/flycast-old.log; exit 1; }
    aarch64-linux-gnu-strip --strip-unneeded flycast_libretro.so; cp flycast_libretro.so $O64/flycast_${OLDNAME:-old}_libretro.so
    v=$(aarch64-linux-gnu-readelf -V $O64/flycast_${OLDNAME:-old}_libretro.so | grep -oE 'GLIBC_2\.[0-9]+' | sort -uV | tail -1)
    echo "flycast_${OLDNAME:-old}_libretro.so (64) $(stat -c %s $O64/flycast_${OLDNAME:-old}_libretro.so) needs $v" ;;
  flycast64) # same core, 64-bit (arm64 dynarec, far faster), for minarch64 on PaperPlane's own arm64 runtime
    # source: git worktree $SRC/flycast64 of $SRC/flycast; sysroot: pp_arm64_sysroot.sh; output $W/hwcores64
    S64=$W/sysroot64; O64=$W/hwcores64; mkdir -p $O64; G64=/usr/lib/gcc-cross/aarch64-linux-gnu/15/include
    I64="-isystem $G64 -isystem $S64/usr/include/aarch64-linux-gnu -isystem $S64/usr/include"
    X64="-isystem /usr/aarch64-linux-gnu/include/c++/15 -isystem /usr/aarch64-linux-gnu/include/c++/15/aarch64-linux-gnu -isystem /usr/aarch64-linux-gnu/include/c++/15/backward"
    L64="-L$S64/usr/lib/aarch64-linux-gnu -Wl,-rpath-link,$S64/usr/lib/aarch64-linux-gnu"
    C64="aarch64-linux-gnu-gcc --sysroot=$S64 -nostdinc $I64 $L64"
    cd $SRC/flycast64; rm -f parallel_dc_libretro.so
    make -j"$(nproc)" platform=arm64_cortex_a53_gles2 HAVE_OPENMP=0 HAVE_VULKAN=0 CC="$C64" \
      CXX="aarch64-linux-gnu-g++ --sysroot=$S64 -nostdinc $X64 $I64 $L64 -static-libstdc++" CC_AS="$C64 -c" \
      > $SRC/flycast64.log 2>&1 || { tail -20 $SRC/flycast64.log; exit 1; }
    aarch64-linux-gnu-strip --strip-unneeded parallel_dc_libretro.so; cp parallel_dc_libretro.so $O64/
    v=$(aarch64-linux-gnu-readelf -V $O64/parallel_dc_libretro.so | grep -oE 'GLIBC_2\.[0-9]+' | sort -uV | tail -1)
    echo "parallel_dc_libretro.so (64) $(stat -c %s $O64/parallel_dc_libretro.so) needs $v" ;;
  ppsspp) # PPSSPP libretro v1.20.4, 64-bit GLES2 (requests a GLES2 context, own emu thread), for minarch64.
    # Source: git clone --depth 1 --branch v1.20.4 --recurse-submodules --shallow-submodules hrydgard/ppsspp
    # Output: $W/hwcores64/ppsspp_libretro.so + $W/hwcores64/ppsspp-assets (-> Bios/PSP/PPSSPP on GAMES)
    O64=$W/hwcores64; mkdir -p $O64; cd $SRC/ppsspp
    cmake -S . -B build-a64 -DCMAKE_TOOLCHAIN_FILE=$W/arm64.cmake \
      -DCMAKE_BUILD_TYPE=Release -DLIBRETRO=ON -DUSING_GLES2=ON -DUSING_EGL=OFF -DUSING_X11_VULKAN=OFF \
      -DUSE_WAYLAND_WSI=OFF -DUSE_VULKAN_DISPLAY_KHR=OFF -DUSE_DISCORD=OFF -DUSE_MINIUPNPC=OFF \
      -DUSE_SYSTEM_LIBPNG=OFF -DUSE_SYSTEM_ZSTD=OFF -DUSE_SYSTEM_LIBZIP=OFF -DHEADLESS=OFF -DUNITTEST=OFF \
      -DUSE_CCACHE=OFF -DUSE_FFMPEG=ON -DUSE_SYSTEM_FFMPEG=OFF -DCMAKE_SHARED_LINKER_FLAGS="-L$W/sysroot64/usr/lib/aarch64-linux-gnu -Wl,-rpath-link,$W/sysroot64/usr/lib/aarch64-linux-gnu -static-libstdc++ -Wl,--exclude-libs,ALL -Wl,--version-script=$SRC/ppsspp/libretro/link.T" \
      > $SRC/ppsspp-cmake.log 2>&1
    # --exclude-libs: hide the static libstdc++ symbols. Exported, they mix with PaperPlane's libstdc++.so (loaded by
    # Mesa) and std::locale crashes in retro_init (CreateRandMAC ostream, device-found 2026-12-30)
    nice cmake --build build-a64 --target ppsspp_libretro -j"$(nproc)" > $SRC/ppsspp-build.log 2>&1 ||
      { grep -m5 -E ' error' $SRC/ppsspp-build.log; exit 1; }
    so=$(find build-a64 -name ppsspp_libretro.so | head -1)
    aarch64-linux-gnu-strip --strip-unneeded -o $O64/ppsspp_libretro.so $so
    rm -rf $O64/ppsspp-assets; cp -r build-a64/assets $O64/ppsspp-assets
    v=$(aarch64-linux-gnu-readelf -V $O64/ppsspp_libretro.so | grep -oE 'GLIBC_2\.[0-9]+' | sort -uV | tail -1)
    echo "ppsspp_libretro.so (64) $(stat -c %s $O64/ppsspp_libretro.so) needs $v, NEEDED: $(aarch64-linux-gnu-readelf -d $O64/ppsspp_libretro.so | sed -n 's/.*NEEDED.*\[\(.*\)\]/\1/p' | tr '\n' ' ')" ;;
  *) echo "unknown core $core"; exit 1 ;;
esac; done
