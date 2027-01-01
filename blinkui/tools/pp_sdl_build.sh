#!/bin/bash
# Slim SDL2 + SDL2_image + SDL2_ttf for PaperPlane MinUI (armhf, docs/PLAN-paperplane-minui.md step 2).
# Debian's builds pull X11, wayland, pulse, dbus, tiff, webp, harfbuzz (~40 libs loaded at start).
# These: SDL2 video KMSDRM only (+ GLES2 renderer), audio ALSA only; SDL2_image PNG/JPG via built-in
# stb (no libpng/libjpeg); SDL2_ttf with vendored FreeType, no HarfBuzz. Same sonames, so drop-in.
# Sources: $W/sdl-src (release tarballs). Output: $W/sdl-out/usr/lib/arm-linux-gnueabihf
set -eu
W=${W:-$HOME/retro/retro_work/os/pp-minui}; S=$W/sysroot; SRC=$W/sdl-src; OUT=$W/sdl-out
G=/usr/lib/gcc-cross/arm-linux-gnueabihf/15/include
ML=usr/lib/arm-linux-gnueabihf
TC=$W/armhf.cmake
cat > $TC <<EOF
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR arm)
set(CMAKE_SYSROOT $S)
set(CMAKE_C_COMPILER arm-linux-gnueabihf-gcc)
set(CMAKE_C_FLAGS_INIT "-nostdinc -isystem $G -isystem $S/usr/include/arm-linux-gnueabihf -isystem $S/usr/include -isystem $OUT/usr/include -mcpu=cortex-a53 -mfpu=neon-fp-armv8 -mfloat-abi=hard")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "-L$OUT/$ML -L$S/$ML -Wl,-rpath-link,$S/$ML")
set(CMAKE_FIND_ROOT_PATH $OUT $S)
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
EOF
export PKG_CONFIG_LIBDIR=$S/$ML/pkgconfig:$S/usr/share/pkgconfig PKG_CONFIG_SYSROOT_DIR=$S
rm -rf $OUT $W/sdl-bld; mkdir -p $OUT $W/sdl-bld
# our SDL patch: SDL_KMSDRM_CONNECTOR (HDMI, parity plan round 3); applied once to the unpacked source
P=$(dirname "$(readlink -f "$0")")/pp_sdl_kmsdrm_connector.patch
grep -q KMSDRM_ConnectorIs $SRC/SDL2-2.32.10/src/video/kmsdrm/SDL_kmsdrmvideo.c || patch -d $SRC/SDL2-2.32.10 -p1 < "$P"
C="-DCMAKE_TOOLCHAIN_FILE=$TC -DCMAKE_BUILD_TYPE=MinSizeRel -DCMAKE_INSTALL_PREFIX=/usr -DCMAKE_INSTALL_LIBDIR=lib/arm-linux-gnueabihf"
b() { # name srcdir cmake-args...
  local n=$1 d=$2; shift 2
  cmake -S $d -B $W/sdl-bld/$n $C "$@" > $W/sdl-bld/$n.cfg.log 2>&1 || { tail -30 $W/sdl-bld/$n.cfg.log; exit 1; }
  make -C $W/sdl-bld/$n -j"$(nproc)" > $W/sdl-bld/$n.make.log 2>&1 || { tail -30 $W/sdl-bld/$n.make.log; exit 1; }
  make -C $W/sdl-bld/$n install DESTDIR=$OUT > /dev/null
}
b sdl2 $SRC/SDL2-2.32.10 -DSDL_SHARED=ON -DSDL_STATIC=OFF -DSDL_TEST=OFF \
  -DSDL_X11=OFF -DSDL_WAYLAND=OFF -DSDL_VULKAN=OFF -DSDL_OPENGL=OFF -DSDL_OPENGLES=ON -DSDL_KMSDRM=ON \
  -DSDL_RPI=OFF -DSDL_DIRECTFB=OFF -DSDL_OFFSCREEN=OFF -DSDL_DUMMYVIDEO=OFF \
  -DSDL_ALSA=ON -DSDL_PULSEAUDIO=OFF -DSDL_PIPEWIRE=OFF -DSDL_JACK=OFF -DSDL_SNDIO=OFF -DSDL_ESD=OFF \
  -DSDL_ARTS=OFF -DSDL_NAS=OFF -DSDL_LIBSAMPLERATE=OFF -DSDL_DISKAUDIO=OFF -DSDL_DUMMYAUDIO=OFF \
  -DSDL_LIBUDEV=OFF -DSDL_DBUS=OFF -DSDL_IBUS=OFF -DSDL_HIDAPI=OFF -DSDL_JOYSTICK=OFF -DSDL_HAPTIC=OFF \
  -DSDL_SENSOR=OFF -DSDL_POWER=OFF -DSDL_TSLIB=OFF -DSDL_LIBDECOR=OFF -DSDL_RENDER_D3D=OFF
b image $SRC/SDL2_image-2.8.8 -DBUILD_SHARED_LIBS=ON -DSDL2IMAGE_SAMPLES=OFF -DSDL2IMAGE_TESTS=OFF \
  -DSDL2IMAGE_DEPS_SHARED=OFF -DSDL2IMAGE_BACKEND_STB=ON -DSDL2IMAGE_VENDORED=OFF \
  -DSDL2IMAGE_PNG=ON -DSDL2IMAGE_JPG=ON -DSDL2IMAGE_AVIF=OFF -DSDL2IMAGE_JXL=OFF -DSDL2IMAGE_TIF=OFF \
  -DSDL2IMAGE_WEBP=OFF -DSDL2IMAGE_BMP=ON -DSDL2IMAGE_GIF=OFF -DSDL2IMAGE_LBM=OFF -DSDL2IMAGE_PCX=OFF \
  -DSDL2IMAGE_PNM=OFF -DSDL2IMAGE_QOI=OFF -DSDL2IMAGE_SVG=OFF -DSDL2IMAGE_TGA=OFF -DSDL2IMAGE_XCF=OFF \
  -DSDL2IMAGE_XPM=OFF -DSDL2IMAGE_XV=OFF -DSDL2_DIR=$OUT/$ML/cmake/SDL2
b ttf $SRC/SDL2_ttf-2.24.0 -DBUILD_SHARED_LIBS=ON -DSDL2TTF_SAMPLES=OFF -DSDL2TTF_VENDORED=ON \
  -DSDL2TTF_HARFBUZZ=OFF -DSDL2TTF_PLUTOSVG=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DFT_DISABLE_ZLIB=ON -DFT_DISABLE_BZIP2=ON -DFT_DISABLE_PNG=ON -DFT_DISABLE_HARFBUZZ=ON -DFT_DISABLE_BROTLI=ON -DSDL2_DIR=$OUT/$ML/cmake/SDL2
arm-linux-gnueabihf-strip --strip-unneeded $OUT/$ML/libSDL2*.so.*.*
for f in $OUT/$ML/libSDL2-2.0.so.0 $OUT/$ML/libSDL2_image-2.0.so.0 $OUT/$ML/libSDL2_ttf-2.0.so.0; do
  echo "$(basename $f) $(stat -Lc %s $f) NEEDED: $(readelf -d $f | sed -n 's/.*NEEDED.*\[\(.*\)\]/\1/p' | tr '\n' ' ')"
done
