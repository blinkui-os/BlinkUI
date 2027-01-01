#!/bin/bash
# LLVM-free armhf Mesa (panfrost only) for PaperPlane MinUI (docs/PLAN-paperplane-minui.md step 2).
# Debian's armhf Mesa links libLLVM (116 MB, ~5 s cold read at boot); this is ~15 MB.
# shader-cache disabled: its setup seeds a PRNG from /dev/urandom, which blocks until the kernel
# CRNG is ready (2.8 s after power-on on the RG28XX) = the 2.5 s stall in MinUI's video init.
# Needs: $W/mesa-src/mesa-25.0.7 (release tarball), $W/armhf.cross, $W/venv with meson + ninja + mako.
# Output: $W/mesa-out (usr/lib/arm-linux-gnueabihf), stripped.
set -eu
W=${W:-$HOME/retro/retro_work/os/pp-minui}; M=$W/mesa-src/mesa-25.0.7; B=$M/build
export PATH=$W/venv/bin:$PATH
OPTS="-Dplatforms= -Dgallium-drivers=panfrost -Dvulkan-drivers= -Dllvm=disabled -Dglx=disabled
 -Dglvnd=disabled -Dgbm=enabled -Degl=enabled -Dgles1=disabled -Dgles2=enabled -Dopengl=true
 -Dshared-glapi=enabled -Dshader-cache=disabled -Dexpat=enabled -Dzstd=disabled -Dvalgrind=disabled
 -Dlibunwind=disabled -Dlmsensors=disabled -Dxmlconfig=disabled -Dbuild-tests=false -Dtools=
 -Dgallium-va=disabled -Dgallium-vdpau=disabled -Dgallium-xa=disabled -Dgallium-opencl=disabled
 -Dgallium-rusticl=false -Dgallium-nine=false -Dteflon=false -Dperfetto=false -Dlegacy-x11=none
 -Dbuildtype=release -Dprefix=/usr -Dlibdir=lib/arm-linux-gnueabihf"
if [ -f $B/build.ninja ]; then meson configure $B $OPTS >/dev/null
else meson setup $B $M --cross-file $W/armhf.cross $OPTS > $W/mesa-setup.log; fi
ninja -C $B > $W/mesa-build.log 2>&1 || { tail -20 $W/mesa-build.log; exit 1; }
rm -rf $W/mesa-out; DESTDIR=$W/mesa-out meson install -C $B --quiet >/dev/null
find $W/mesa-out -name '*.so*' -type f -exec arm-linux-gnueabihf-strip --strip-unneeded {} +
du -sh $W/mesa-out/usr/lib/arm-linux-gnueabihf
