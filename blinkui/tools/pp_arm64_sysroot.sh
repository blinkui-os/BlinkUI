#!/bin/bash
# Debian 13 arm64 sysroot (headers + libs) for 64-bit builds that run on PaperPlaneOS's own 64-bit
# runtime (its SDL2/Mesa): minarch64 + 64-bit GLES cores (step 2b, DC/NAOMI/AW). Rootless apt, like
# pp_minui_image.sh. Output: $W/sysroot64.
set -eu
W=${W:-$HOME/retro/retro_work/os/pp-minui}; A=$W/apt64; S=$W/sysroot64
PKGS="libc6-dev libstdc++-14-dev libsdl2-dev libsdl2-image-dev libsdl2-ttf-dev zlib1g-dev libegl-dev libgles-dev libdrm-dev libasound2-dev libcurl4-openssl-dev"
mkdir -p $A/{state/lists/partial,cache/archives/partial,etc/apt.conf.d,etc/preferences.d}
[ -f $A/state/status ] || : > $A/state/status
K=/usr/share/keyrings/debian-archive-keyring.gpg
[ -f $K ] && O="signed-by=$K" || O="trusted=yes"
echo "deb [arch=arm64 $O] https://deb.debian.org/debian trixie main" > $A/etc/sources.list
cat > $A/apt.conf <<EOF
Dir::State "$A/state"; Dir::State::status "$A/state/status"; Dir::Cache "$A/cache";
Dir::Etc::SourceList "$A/etc/sources.list"; Dir::Etc::SourceParts "/nonexistent";
Dir::Etc::Parts "$A/etc/apt.conf.d"; Dir::Etc::PreferencesParts "$A/etc/preferences.d";
APT::Architecture "arm64"; APT::Architectures { "arm64"; }; Debug::NoLocking "true";
APT::Install-Recommends "false";
EOF
export APT_CONFIG=$A/apt.conf
apt-get -qq update 2>/dev/null
apt-get -qq install -y --download-only $PKGS >/dev/null
rm -rf $S; mkdir -p $S
for d in $A/cache/archives/*.deb; do dpkg-deb -x "$d" $S; done
# absolute symlinks -> relative to the sysroot
find $S -type l -lname '/*' | while read -r l; do ln -sfn "$S$(readlink "$l")" "$l"; done
[ -e $S/lib ] || ln -s usr/lib $S/lib   # usrmerge: libc.so script names /lib/...
echo "sysroot64: $(du -sh $S | cut -f1), SDL2 $(grep -m1 'define SDL_PATCHLEVEL' $S/usr/include/SDL2/SDL_version.h)"
