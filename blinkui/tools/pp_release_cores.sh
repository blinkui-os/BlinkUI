#!/bin/bash
# Release cores for PaperPlane MinUI (docs/PLAN-paperplane-release.md step 3): every armhf libretro core
# a fresh card needs, built from source so each binary has a known repo + commit + licence.
# Stock MinUI set: MinUI's own recipe (workspace/rg35xx/cores makefile + patches, platform=rg35xx), with
# CROSS_COMPILE pointing at wrappers that add our Debian 13 armhf sysroot (same compiler as pp_minui_build.sh).
# Output: $R/output/*.so + $R/manifest*.tsv (core, repo, commit).
# Usage: pp_release_cores.sh [stock core...] | pp_release_cores.sh extras [extra core...]
set -eu
PATCHES=$(cd "$(dirname "$0")/../deploy/paperplane/patches" && pwd)
W=${W:-$HOME/retro/retro_work/os/pp-minui}; S=$W/sysroot; R=$W/relcores
MINUI=${MINUI:-$HOME/retro/retro_work/src/MinUI/workspace}
G=/usr/lib/gcc-cross/arm-linux-gnueabihf/15/include
SYSI="-isystem $G -isystem $S/usr/include/arm-linux-gnueabihf -isystem $S/usr/include"
CXXI="-isystem /usr/arm-linux-gnueabihf/include/c++/15 -isystem /usr/arm-linux-gnueabihf/include/c++/15/arm-linux-gnueabihf -isystem /usr/arm-linux-gnueabihf/include/c++/15/backward"
L="-L$S/usr/lib/arm-linux-gnueabihf -L$S/lib/arm-linux-gnueabihf -Wl,-rpath-link,$S/usr/lib/arm-linux-gnueabihf"
mkdir -p $R/wrap
printf '#!/bin/sh\nexec arm-linux-gnueabihf-gcc --sysroot=%s -nostdinc %s "$@" %s\n' "$S" "$SYSI" "$L" > $R/wrap/arm-pp-gcc
printf '#!/bin/sh\nexec arm-linux-gnueabihf-g++ --sysroot=%s -nostdinc %s %s "$@" %s -static-libstdc++\n' "$S" "$CXXI" "$SYSI" "$L" > $R/wrap/arm-pp-g++
for t in as strip ld objcopy; do ln -sf $(command -v arm-linux-gnueabihf-$t) $R/wrap/arm-pp-$t; done
# LTO cores (pcsx_rearmed, picodrive): archives need the plugin-aware gcc-ar/gcc-ranlib/gcc-nm, else the .so comes out empty
for t in ar ranlib nm; do ln -sf $(command -v arm-linux-gnueabihf-gcc-$t) $R/wrap/arm-pp-$t; done
chmod +x $R/wrap/arm-pp-gcc $R/wrap/arm-pp-g++
# a core is only OK if it exports the libretro entry points (an empty .so built "successfully" before)
okcore() { arm-linux-gnueabihf-nm -D --defined-only "$1" 2>/dev/null | grep -q ' retro_run$'; }

# MinUI recipe, copied (same layout, so its ../../all paths work) so the fork's tree stays clean
for d in rg35xx all; do mkdir -p $R/workspace/$d/cores; cp $MINUI/$d/cores/makefile $R/workspace/$d/cores/
  rm -rf $R/workspace/$d/cores/patches; cp -r $MINUI/$d/cores/patches $R/workspace/$d/cores/; done
CORES_ALL="fceumm gambatte gpsp pcsx_rearmed picodrive snes9x2005_plus mednafen_pce_fast mednafen_vb fake-08 mednafen_supafaust mgba pokemini race"
# our source patches for stock cores (deploy/paperplane/patches/<core>-*.patch) run after MinUI's own ones
for c in $CORES_ALL; do for pf in $PATCHES/$c-*.patch; do [ -f "$pf" ] || continue
  mkdir -p $R/workspace/all/cores/patches/$c; cp "$pf" $R/workspace/all/cores/patches/$c/900-blinkui-$(basename "$pf"); done; done
sed -i 's|^PROCS = .*|PROCS = -j'"$(nproc)"'|' $R/workspace/all/cores/makefile
# MinUI pins no commits and its patches date from 2024-12-08: check out each core as it was then
PIN=${PIN:-2024-12-09}
sed -i 's|cd src \&\& git clone $(if $($1_HASH),,--depth 1) --recursive $$($(1)_REPO) $(1)|cd src \&\& git clone --recursive $$($(1)_REPO) $(1) \&\& cd $(1) \&\& git checkout -q $$$$(git rev-list -1 --before='"$PIN"' HEAD) \&\& git submodule update -q --init --recursive|' $R/workspace/all/cores/makefile
grep -q "rev-list -1 --before" $R/workspace/all/cores/makefile || { echo "pin sed failed"; exit 1; }
# libretro/mgba mixes in upstream mGBA history, so "before the date" lands on an upstream commit with no
# Makefile.libretro: pin it to the last libretro commit that has it (2024-10-16)
sed -i 's|^include ../../all/cores/makefile|mgba_HASH = 187f3a957\n&|' $R/workspace/rg35xx/cores/makefile
# Extras (not in stock MinUI): name|repo|ref (commit/branch, HEAD = latest)|build dir|make args|output .so
ARMF="-marm -mcpu=cortex-a53 -mfpu=neon-fp-armv8 -mfloat-abi=hard"
XCC="CC=$R/wrap/arm-pp-gcc $ARMF"; XCXX="CXX=$R/wrap/arm-pp-g++ $ARMF"
# our PUAE fork (public with the release; tools/pp_public_sync.sh swaps in the public URL + branch)
PUAE_REPO=${PUAE_REPO:-https://github.com/BLINKUI_OWNER/libretro-uae}; PUAE_REF=${PUAE_REF:-blinkui}
EXTRAS="fbneo|https://github.com/libretro/FBNeo|8b3b3d8b56b0|src/burner/libretro|platform=unix|fbneo_libretro.so
fbalpha2012_cps1|https://github.com/libretro/fbalpha2012_cps1|5542c18|.|-f makefile.libretro platform=unix|fbalpha2012_cps1_libretro.so
fbalpha2012_cps2|https://github.com/libretro/fbalpha2012_cps2|e3f3ae4|.|-f makefile.libretro platform=unix|fbalpha2012_cps2_libretro.so
fbalpha2012_neogeo|https://github.com/libretro/fbalpha2012_neogeo|e092097037d4|.|-f Makefile platform=unix|fbalpha2012_neogeo_libretro.so
mame2003_plus|https://github.com/libretro/mame2003-plus-libretro|d97e113e5|.|platform=unix ARCH=arm|mame2003_plus_libretro.so
puae2021|$PUAE_REPO|$PUAE_REF|.|platform=rpi|puae2021_libretro.so"
extra() { # build one extra core
  local line n repo ref dir args so; line=$(echo "$EXTRAS" | grep "^$1|") || return 2
  IFS='|' read -r n repo ref dir args so <<< "$line"; mkdir -p $R/extras; cd $R/extras
  [ -d $n ] || git clone -q --recursive $repo $n
  cd $n; [ "$ref" = HEAD ] || { git checkout -q $ref && git submodule update -q --init --recursive; }
  # our source patches (deploy/paperplane/patches/<core>-*.patch), published with the release
  for pf in $PATCHES/$n-*.patch; do [ -f "$pf" ] || continue
    git apply -R --check "$pf" 2>/dev/null || git apply "$pf" || return 1; done
  cd $dir; make $args clean >/dev/null 2>&1 || true
  nice make -j"$(nproc)" $args "$XCC" "$XCXX" AR=$R/wrap/arm-pp-ar > $R/$n.log 2>&1 || return 1
  mkdir -p $R/output; cp $so $R/output/
}
if [ "${1:-}" = extras ]; then shift; fail=""
  for c in ${*:-fbneo fbalpha2012_cps1 fbalpha2012_cps2 fbalpha2012_neogeo mame2003_plus puae2021}; do
    if extra $c; then echo "OK $c"; else echo "FAIL $c (log $R/$c.log)"; fail="$fail $c"; fi; done
  : > $R/manifest-extras.tsv
  for d in $R/extras/*/; do (cd $d && printf '%s\t%s\t%s\n' "$(basename $d)" "$(git remote get-url origin)" "$(git rev-parse HEAD)") >> $R/manifest-extras.tsv; done
  for c in $R/output/*.so; do $R/wrap/arm-pp-strip --strip-unneeded $c 2>/dev/null
    v=$(arm-linux-gnueabihf-readelf -V $c | grep -oE 'GLIBC_2\.[0-9]+' | sort -uV | tail -1); echo "$(basename $c) $(stat -c %s $c) needs $v"
    okcore $c || { echo "  EMPTY: no retro_run exported"; fail="$fail $(basename $c)"; }; done
  [ -z "$fail" ] || { echo "FAILED:$fail"; exit 1; }; exit 0
fi
cd $R/workspace/rg35xx/cores
# platform via UNION_PLATFORM (env), as MinUI's toolchain does: PLATFORM= on the command line would also override
# the cores' own PLATFORM variable in sub-makes (pcsx_rearmed/picodrive then built without their libretro frontend)
CORES=${*:-$CORES_ALL}
fail=""
for c in $CORES; do
  if UNION_PLATFORM=rg35xx nice make CROSS_COMPILE=$R/wrap/arm-pp- $c > $R/$c.log 2>&1; then echo "OK $c"; else echo "FAIL $c (log $R/$c.log)"; fail="$fail $c"; fi
done
mkdir -p $R/output; cp $R/workspace/rg35xx/cores/output/*.so $R/output/ 2>/dev/null || true
: > $R/manifest.tsv
for d in src/*/; do c=$(basename $d); (cd $d && printf '%s\t%s\t%s\n' "$c" "$(git remote get-url origin)" "$(git rev-parse HEAD)") >> $R/manifest.tsv; done
for f in $R/output/*.so; do $R/wrap/arm-pp-strip --strip-unneeded $f
  v=$(arm-linux-gnueabihf-readelf -V $f | grep -oE 'GLIBC_2\.[0-9]+' | sort -uV | tail -1); echo "$(basename $f) $(stat -c %s $f) needs $v"
  okcore $f || { echo "  EMPTY: no retro_run exported"; fail="$fail $(basename $f)"; }; done
[ -z "$fail" ] || { echo "FAILED:$fail"; exit 1; }
