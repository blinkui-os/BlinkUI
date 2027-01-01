#!/bin/bash
# PaperPlane + MinUI image (docs/PLAN-paperplane-minui.md, step 2).
# PaperPlane rg28xx image, plus a small Debian 13 armhf (32-bit) runtime (libc, libstdc++, ALSA,
# libdrm) with OUR LLVM-free Mesa (panfrost) and slim SDL2 (KMSDRM+ALSA), plus the PaperPlane
# builds of minui/minarch/keymon/libmsettings in /frontend/minui, with frontend=minui on the
# kernel line. Cores, paks and resources still come from the rg35xxplus .system on GAMES. No root needed: SYSTEM-A is edited as a file with e2fsprogs (debugfs/resize2fs).
# MinUI itself (.system, Roms, ...) lives on the GAMES partition, copied there after first boot.
#
# Step 2b (GLES cores): minarch64 + lib64/libmsettings in /frontend/minui (64-bit, PaperPlane's own arm64
# SDL2/Mesa), and /frontend/minui/skel = files start.sh copies onto GAMES once per image (paks + cores from
# deploy/paperplane, empty Roms folders; games themselves are too big for SYSTEM-A and stay on GAMES).
# Usage: tools/pp_minui_image.sh            -> $WORK/out/rg28xx-pp-minui-<date>.img
#        PP_STRIP=1 tools/pp_minui_image.sh -> ...-strip.img without PaperPlane's own front end (pp_strip.txt)
set -euo pipefail
PP_XZ=${PP_XZ:-$HOME/retro/retro_work/os/paperplane/paperplane-rg28xx-0.2.0.img.xz}
WORK=${WORK:-$HOME/retro/retro_work/os/pp-minui}
HERE=$(cd "$(dirname "$0")" && pwd)
FRONT=$HERE/pp_minui_frontend          # start.sh lives here
B=$HOME/retro/retro_work/builds
BIN=$WORK/bin                    # tools/pp_minui_build.sh output
MESA=$WORK/mesa-out SDLO=$WORK/sdl-out   # our Mesa build, tools/pp_sdl_build.sh output
SEEDS="$BIN/minui.elf $BIN/minarch.elf $BIN/keymon.elf $BIN/libmsettings.so $BIN/ppmix"
# Loaded with dlopen (SDL2 KMSDRM + ALSA, Mesa GBM, libmsettings ALSA), so not in any NEEDED list
DLOPEN="libgbm.so.1 libEGL.so.1 libGLESv2.so.2 libdrm.so.2 libasound.so.2 gbm/dri_gbm.so
 libstdc++.so.6 libdl.so.2 libpthread.so.0 librt.so.1"   # last line: NEEDED by cores (dlopened by minarch)
# libstdc++/libgcc for C++ cores. SDL2 + Mesa are ours (overlaid below), not Debian's.
PKGS="libc6 zlib1g libdrm2 libasound2t64 libgcc-s1 libstdc++6"
ML=usr/lib/arm-linux-gnueabihf
mkdir -p "$WORK"/{apt,out}; cd "$WORK"

echo "== 1. armhf packages (Debian 13, rootless apt)"
A=$WORK/apt
mkdir -p $A/{state/lists/partial,cache/archives/partial,etc/apt.conf.d,etc/preferences.d}
[ -f $A/state/status ] || : > $A/state/status
K=/usr/share/keyrings/debian-archive-keyring.gpg
[ -f $K ] && O="signed-by=$K" || O="trusted=yes"   # HTTPS from deb.debian.org; no keyring on Ubuntu
echo "deb [arch=armhf $O] https://deb.debian.org/debian trixie main" > $A/etc/sources.list
cat > $A/apt.conf <<EOF
Dir::State "$A/state"; Dir::State::status "$A/state/status"; Dir::Cache "$A/cache";
Dir::Etc::SourceList "$A/etc/sources.list"; Dir::Etc::SourceParts "/nonexistent";
Dir::Etc::Parts "$A/etc/apt.conf.d"; Dir::Etc::PreferencesParts "$A/etc/preferences.d";
APT::Architecture "armhf"; APT::Architectures { "armhf"; }; Debug::NoLocking "true";
APT::Install-Recommends "false";
EOF
export APT_CONFIG=$A/apt.conf
apt-get -qq update 2>/dev/null
apt-get -qq install -y --download-only $PKGS >/dev/null
rm -rf root32; mkdir root32
# only PKGS and their dependencies (the cache also holds the -dev sysroot packages)
for p in $(apt-get -s install $PKGS | sed -n 's/^Inst \([^ :]*\).*/\1/p'); do
  d=$(ls $A/cache/archives/${p}_*_armhf.deb $A/cache/archives/${p}_*_all.deb 2>/dev/null | head -1 || true)
  [ -n "$d" ] || { echo "no .deb for $p"; exit 1; }; dpkg-deb -x "$d" root32
done
# our Mesa + SDL2 libraries (runtime files only, no headers/pkgconfig/cmake)
for O in $MESA $SDLO; do
  (cd $O && find $ML -maxdepth 2 \( -name '*.so.*' -o -name 'libgallium-*.so' -o -name 'dri_gbm.so' \) \
     \( -type f -o -type l \)) | while read -r f; do mkdir -p root32/$(dirname $f); cp -a $O/$f root32/$f; done
done
[ -e root32/$ML/libSDL2-2.0.so.0 ] && [ -e root32/$ML/libgbm.so.1 ] || { echo "Mesa/SDL overlay missing"; exit 1; }

echo "== 2. library closure"
L=root32/$ML
todo=$(for f in $SEEDS; do readelf -d "$f" | sed -n 's/.*NEEDED.*\[\(.*\)\]/\1/p'; done | sort -u)
todo="$todo $DLOPEN"; seen=" "; missing=""
while [ -n "${todo// /}" ]; do
  set -- $todo; n=$1; shift; todo="$*"
  case "$seen" in *" $n "*) continue;; esac; seen="$seen$n "
  [ "$n" = libmsettings.so ] && continue                 # ours, goes to /frontend/minui/lib
  [ -e "$L/$n" ] || { missing="$missing $n"; continue; }
  for m in $(readelf -d "$L/$n" | sed -n 's/.*NEEDED.*\[\(.*\)\]/\1/p'); do todo="$todo $m"; done
done
[ -z "$missing" ] || { echo "MISSING:$missing"; exit 1; }
# every name plus its symlink chain
files=$(for n in $seen; do [ "$n" = libmsettings.so ] && continue; p=$L/$n; [ -e "$p" ] || continue
  while [ -L "$p" ]; do echo "${p#root32/}"; p=$(dirname "$p")/$(readlink "$p"); done; echo "${p#root32/}"; done | sort -u)
echo "$(echo "$files" | wc -l) files, $(cd root32 && du -cshL $files | tail -1 | cut -f1)"

echo "== 3. SYSTEM-A"
xz -dkc "$PP_XZ" > pp.img
read -r P2S P2N < <(sfdisk -d pp.img | sed -n 's/^pp.img2 : start= *\([0-9]*\), size= *\([0-9]*\).*/\1 \2/p')
dd if=pp.img of=sysA.ext4 bs=512 skip=$P2S count=$P2N status=none
e2fsck -fy sysA.ext4 >/dev/null || [ $? -le 1 ]
resize2fs sysA.ext4 ${P2N}s >/dev/null 2>&1            # fill the 1 GB partition (was 640 MB)
debugfs -R 'cat /boot/extlinux/extlinux.conf' sysA.ext4 2>/dev/null > extlinux.conf
grep -q 'frontend=paperplane' extlinux.conf
sed 's/frontend=paperplane/frontend=minui/' extlinux.conf > extlinux.minui

C=debugfs.cmds; : > $C
mk() { echo "mkdir \"$1\"" >> $C; own "$1"; }
own() { echo "sif \"$1\" uid 0" >> $C; echo "sif \"$1\" gid 0" >> $C; }
# release plan: PaperPlane's GAMES template (its Roms short names, States, Screenshots, Update, PaperPlane/, README)
# emptied, so first boot makes an empty GAMES and only BlinkUI's skeleton (start.sh) fills it
rm -rf ppgames; mkdir ppgames; debugfs -R "rdump /usr/share/paperplane/games $PWD/ppgames" sysA.ext4 >/dev/null 2>&1
(cd ppgames/games && find . -mindepth 1 -depth) | while IFS= read -r p; do
  q="/usr/share/paperplane/games/${p#./}"
  if [ -d "ppgames/games/$p" ]; then echo "rmdir \"$q\"" >> $C; else echo "rm \"$q\"" >> $C; fi; done
# release plan: BlinkUI name on every screen PaperPlane's boot scripts can show, and their GAMES/PaperPlane folder
# moved to the hidden .userdata/paperplane. PaperPlane stays credited in CREDITS/docs.
mkdir -p brand
for f in /init /lib/paperplane/boot.sh /etc/os-release /lib/paperplane/boot-record.sh /lib/paperplane/livelog.sh /lib/paperplane/powerhold.sh; do
  b=brand/$(basename $f); debugfs -R "cat $f" sysA.ext4 2>/dev/null > $b
  m=$(debugfs -R "stat $f" sysA.ext4 2>/dev/null | sed -n 's/.*Mode: *\(0[0-7]*\).*/\1/p')
  sed -i -e 's/ PaperPlane could not start/ BlinkUI could not start/' -e 's/ PaperPlane stopped/ BlinkUI stopped/' \
    -e 's/ PaperPlane: %s exited/ BlinkUI: %s exited/' -e 's/ PaperPlane: menu exited/ BlinkUI: menu exited/' \
    -e 's/^NAME="PaperPlane"/NAME="BlinkUI"/' -e 's/^PRETTY_NAME="PaperPlane"/PRETTY_NAME="BlinkUI (on PaperPlaneOS)"/' $b
  # boot logs/settings: GAMES/PaperPlane -> hidden GAMES/.userdata/paperplane (only the network tools, unused
  # here, still name GAMES/PaperPlane; they are not in these files)
  case $f in /lib/paperplane/*) sed -i 's#PaperPlane/#.userdata/paperplane/#g' $b;; esac
  echo "rm $f" >> $C; echo "write $b $f" >> $C; own $f; echo "sif $f mode 0100${m#0}" >> $C
done
for d in /usr/lib/arm-linux-gnueabihf /usr/lib/arm-linux-gnueabihf/gbm /mnt/sdcard /frontend/minui /frontend/minui/bin /frontend/minui/lib /frontend/minui/lib64; do mk $d; done
for f in $files; do
  if [ -L root32/$f ]; then echo "symlink /$f $(readlink root32/$f)" >> $C
  else echo "write root32/$f /$f" >> $C; own /$f; fi
done
# 32-bit loader where armhf programs look for it
echo "write root32/usr/lib/ld-linux-armhf.so.3 /usr/lib/ld-linux-armhf.so.3" >> $C; own /usr/lib/ld-linux-armhf.so.3
echo "symlink /lib/ld-linux-armhf.so.3 /usr/lib/ld-linux-armhf.so.3" >> $C
# our PaperPlane builds (no glvnd: our Mesa's libEGL is the real one)
for f in minui.elf minarch.elf keymon.elf ppmix; do
  echo "write $BIN/$f /frontend/minui/bin/$f" >> $C; own /frontend/minui/bin/$f
  echo "sif /frontend/minui/bin/$f mode 0100755" >> $C; done
echo "write $FRONT/nice /frontend/minui/bin/nice" >> $C; own /frontend/minui/bin/nice   # no nice in PaperPlane
echo "sif /frontend/minui/bin/nice mode 0100755" >> $C
echo "write $BIN/libmsettings.so /frontend/minui/lib/libmsettings.so" >> $C; own /frontend/minui/lib/libmsettings.so
# step 2b: 64-bit minarch (tools/pp_minarch64_build.sh) for the GLES cores
B64=$WORK/bin64
echo "write $B64/minarch64.elf /frontend/minui/bin/minarch64.elf" >> $C; own /frontend/minui/bin/minarch64.elf
echo "sif /frontend/minui/bin/minarch64.elf mode 0100755" >> $C
echo "write $B64/libmsettings.so /frontend/minui/lib64/libmsettings.so" >> $C; own /frontend/minui/lib64/libmsettings.so
# skeleton for GAMES (start.sh copies it once per image, see skel.stamp)
D=$HERE/../deploy/paperplane SK=$WORK/skel; rm -rf $SK; E=$SK/Emus/rg35xxplus
mkdir -p "$E" "$SK/Roms/Arcade (AW)"
for p in DC NAOMI AW; do mkdir -p $E/$p.pak; cp $D/$p.pak/launch.sh $D/$p.pak/default.cfg $E/$p.pak/; done
cp $D/DC.pak/flycast_old_libretro.so $E/DC.pak/
if [ -f $D/PSP.pak/ppsspp_libretro.so ]; then      # PSP (step 2b item 5), only once built
  mkdir -p $E/PSP.pak "$SK/Roms/Sony PSP (PSP)" $SK/Bios/PSP
  cp $D/PSP.pak/launch.sh $D/PSP.pak/default.cfg $D/PSP.pak/ppsspp_libretro.so $E/PSP.pak/
  cp -r $WORK/hwcores64/ppsspp-assets $SK/Bios/PSP/PPSSPP    # PPSSPP fonts/UI atlas/shaders, <system>/PPSSPP
fi
# N64 (parallel_n64 in 32-bit minarch, GLES)
mkdir -p $E/N64.pak; cp $D/N64.pak/launch.sh $D/N64.pak/default.cfg $D/N64.pak/parallel_n64_libretro.so $E/N64.pak/
# Tools paks (parity plan): Set up card 2, Clock (PaperPlane builds; replace the stock-OS Clock.pak)
T=$SK/Tools/rg35xxplus; mkdir -p "$T/Set up card 2.pak" $T/Clock.pak
cp $BIN/card2.elf "$T/Set up card 2.pak/"; cp $BIN/clock.elf $T/Clock.pak/
printf '#!/bin/sh\ncd "$(dirname "$0")"\n./card2.elf\n' > "$T/Set up card 2.pak/launch.sh"
printf '#!/bin/sh\ncd "$(dirname "$0")"\n./clock.elf\n' > $T/Clock.pak/launch.sh
chmod +x "$T/Set up card 2.pak/launch.sh" $T/Clock.pak/launch.sh
# HDMI test (docs/PLAN-paperplane-hdmi-strip.md step 1): screen/mode/sound route + tone, logs to pp-start.txt.
# Dev images only (release plan step 2).
if [ "${PP_RELEASE:-0}" != 1 ]; then
mkdir -p "$T/HDMI test.pak"; cp $BIN/hdmitest.elf "$T/HDMI test.pak/"
printf '#!/bin/sh\ncd "$(dirname "$0")"\n./hdmitest.elf\n' > "$T/HDMI test.pak/launch.sh"; chmod +x "$T/HDMI test.pak/launch.sh"
fi
# release plan step 3: PP_RELEASE=1 adds the full MinUI .system, all cores/paks, region folders, Bios help
if [ "${PP_RELEASE:-0}" = 1 ]; then
  for b in $BIN $B64; do [ "$(cat $b/build-flavour 2>/dev/null)" = release ] ||
    { echo "$b holds dev binaries: rebuild with PP_RELEASE=1 tools/pp_minui_build.sh + pp_minarch64_build.sh"; exit 1; }; done
  W=$WORK $HERE/pp_release_skel.sh $SK
  mk /frontend/minui/cores    # all cores on SYSTEM-A (pp_release_skel.sh fills $WORK/syscores)
  for f in $WORK/syscores/*.so; do echo "write $f /frontend/minui/cores/$(basename $f)" >> $C; own /frontend/minui/cores/$(basename $f); done
fi
(cd $SK && find . -type f -exec md5sum {} + | sort -k2) > skel.stamp
mk /frontend/minui/skel
(cd $SK && find . -mindepth 1 -type d | sort) | while read -r d; do mk "/frontend/minui/skel/${d#./}"; done
(cd $SK && find . -type f | sort) | while read -r f; do
  echo "write \"$SK/${f#./}\" \"/frontend/minui/skel/${f#./}\"" >> $C; own "/frontend/minui/skel/${f#./}"; done
echo "write skel.stamp /frontend/minui/skel.stamp" >> $C; own /frontend/minui/skel.stamp
echo "skel: $(cd $SK && find . -type f | wc -l) files, $(du -sh $SK | cut -f1)"
# release plan step 2: release images get start.sh without its dev-only blocks (pp-dev hook, pp-trace)
if [ "${PP_RELEASE:-0}" = 1 ]; then
  sed '/^# dev-only {/,/^# } dev-only$/d' $FRONT/start.sh > start.release.sh
  ! grep -q -E 'pp-dev|pp-trace' start.release.sh || { echo "start.sh: dev hook left in release"; exit 1; }
  echo "write start.release.sh /frontend/minui/start.sh" >> $C
else
  echo "write $FRONT/start.sh /frontend/minui/start.sh" >> $C
fi
own /frontend/minui/start.sh
echo "sif /frontend/minui/start.sh mode 0100755" >> $C
echo "rm /boot/extlinux/extlinux.conf" >> $C
echo "write extlinux.minui /boot/extlinux/extlinux.conf" >> $C; own /boot/extlinux/extlinux.conf
echo "sif /boot/extlinux/extlinux.conf mode 0100644" >> $C
# hdmi-strip plan step 6: PP_STRIP=1 drops PaperPlane's own menu, cores, RetroArch and the arm64 libraries
# only they use (tools/pp_strip.txt). The text-menu fallback does not exist in this base image either way.
if [ "${PP_STRIP:-0}" = 1 ]; then
  grep '^/' $HERE/pp_strip.txt | while IFS= read -r f; do echo "rm \"$f\"" >> $C; done
  sed -n 's/^dir //p' $HERE/pp_strip.txt | while IFS= read -r d; do echo "rmdir \"$d\"" >> $C; done
  echo "strip: $(grep -c '^/' $HERE/pp_strip.txt) files, $(grep -c '^dir ' $HERE/pp_strip.txt) dirs"
fi
debugfs -w -f $C sysA.ext4 > debugfs.log 2>&1
if grep -E 'rror|not found|exists' debugfs.log | grep -v -E '^debugfs:? ' ; then echo "debugfs problems above"; exit 1; fi
e2fsck -fn sysA.ext4 > fsck.log 2>&1 || { tail fsck.log; exit 1; }
debugfs -R 'cat /boot/extlinux/extlinux.conf' sysA.ext4 2>/dev/null | grep -o 'frontend=[a-z]*'

echo "== 4. image"
dd if=sysA.ext4 of=pp.img bs=512 seek=$P2S conv=notrunc status=none
OUT=out/rg28xx-pp-minui-$(date +%Y%m%d-%H%M)$([ "${PP_STRIP:-0}" = 1 ] && echo -strip)$([ "${PP_RELEASE:-0}" = 1 ] && echo -release).img
echo "SYSTEM-A free: $(( $(debugfs -R stats sysA.ext4 2>/dev/null | sed -n "s/^Free blocks: *//p") * 4 / 1024 )) MB"
mv pp.img "$OUT"; rm -f sysA.ext4
echo "$WORK/$OUT"
