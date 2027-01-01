#!/bin/bash
# BlinkUI public source sync (release plan step 1): copies everything needed to rebuild a BlinkUI image from
# this (private, personal) repo into the MinUI fork under blinkui/, which is what goes public. Same layout as
# here (blinkui/tools, blinkui/deploy/paperplane, blinkui/docs) so the scripts run unchanged.
# Private URLs are swapped for public ones, prebuilt cores (*.so) are left out (the scripts rebuild them),
# then the leak scan must pass. Nothing is committed or pushed: review with git -C $FORK diff, then commit.
# Usage: PUBLIC_PUAE_REPO=https://github.com/<owner>/libretro-uae [PUBLIC_PUAE_REF=blinkui] tools/pp_public_sync.sh
set -eu
HERE=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$HERE/.." && pwd)
FORK=${FORK:-$HOME/retro/retro_work/src/MinUI}
PUBLIC_PUAE_REPO=${PUBLIC_PUAE_REPO:-https://github.com/BLINKUI_OWNER/libretro-uae}   # set at publish (step 8)
PUBLIC_PUAE_REF=${PUBLIC_PUAE_REF:-blinkui}   # branch name of the public PUAE fork
DST=$FORK/blinkui

TOOLS="pp_minui_image.sh pp_minui_build.sh pp_minarch64_build.sh pp_release_cores.sh pp_release_skel.sh
pp_release_scan.sh pp_hwcores_build.sh pp_mesa_build.sh pp_sdl_build.sh pp_arm64_sysroot.sh pp_strip.txt
pp_sdl_kmsdrm_connector.patch pp_gpl_sources.py pp_companion_zip.sh pp_public_sync.sh"
DEPLOY="AW.pak DC.pak N64.pak NAOMI.pak PSP.pak patches release"
DOCS="RELEASE-licences.md"

rm -rf "$DST"; mkdir -p "$DST/tools" "$DST/deploy/paperplane" "$DST/docs"
for f in $TOOLS; do cp -p "$REPO/tools/$f" "$DST/tools/"; done
rsync -a "$REPO/tools/pp_minui_frontend" "$DST/tools/"
for d in $DEPLOY; do
  rsync -a --exclude '*.so' --exclude '*.elf' --exclude '*.so.*' --exclude 'lib64/' --exclude '__pycache__/' --exclude '*.pyc' \
    "$REPO/deploy/paperplane/$d" "$DST/deploy/paperplane/"
done
for f in $DOCS; do cp -p "$REPO/docs/$f" "$DST/docs/"; done

# private -> public
sed -i -e "s|PUAE_REPO=\${PUAE_REPO:-[^}]*}|PUAE_REPO=\${PUAE_REPO:-$PUBLIC_PUAE_REPO}|" \
       -e "s|PUAE_REF=\${PUAE_REF:-[^}]*}|PUAE_REF=\${PUAE_REF:-$PUBLIC_PUAE_REF}|" "$DST/tools/pp_release_cores.sh"
sed -i "s|OUR FORK [^|]*libretro-uae[^|]*|OUR FORK $PUBLIC_PUAE_REPO ($PUBLIC_PUAE_REF)|" "$DST/docs/RELEASE-licences.md"

cat > "$DST/README.md" <<'EOF'
# BlinkUI build files

BlinkUI is an unofficial MinUI fork on a PaperPlaneOS base. It is not made or endorsed by Shaun Inman
(MinUI) or the PaperPlaneOS developers. The MinUI code is in `workspace/` and `skeleton/` of this repository;
this folder holds everything else needed to make a BlinkUI card image.

- `tools/pp_arm64_sysroot.sh`, `pp_sdl_build.sh`, `pp_mesa_build.sh`: build environment, SDL2 (with
  `pp_sdl_kmsdrm_connector.patch`) and Mesa for the 64-bit GLES player.
- `tools/pp_minui_build.sh`, `pp_minarch64_build.sh`: MinUI, MinArch and tools for PaperPlaneOS
  (`PP_RELEASE=1` leaves out the developer diagnostics).
- `tools/pp_release_cores.sh`, `pp_hwcores_build.sh`: every emulator core, from source at pinned commits
  (our patches: `deploy/paperplane/patches`).
- `tools/pp_minui_image.sh`: edits the released PaperPlaneOS image into a BlinkUI image
  (`PP_STRIP=1 PP_RELEASE=1` for a public release): kernel command line, `/frontend/minui` with
  `tools/pp_minui_frontend/start.sh`, files removed by `tools/pp_strip.txt`, the card skeleton from
  `deploy/paperplane/release` (region folders, BIOS help, README, CREDITS).
- `tools/pp_release_scan.sh`: checks an image for anything that must never ship (games, BIOS, personal data).
- `deploy/paperplane/release/pc-tools`: the BlinkUI Companion (PC app) and the game info tool.
- `docs/RELEASE-licences.md`: every component, its licence and its source.

## Build an image
So far only built on one Ubuntu PC (Ubuntu's `gcc-arm-linux-gnueabihf` and `gcc-aarch64-linux-gnu`, plus
e2fsprogs, meson, ninja, python3). Work files go to `$W` (default `~/retro/retro_work/os/pp-minui`). Order:
1. Download `paperplane-rg28xx-0.2.0.img.xz` (PaperPlaneOS v0.2.0 release) and point `PP_XZ` at it. The
   scripts still assume our folder layout in places: set `WORK`/`W` and check paths at the top of each.
   `tools/pp_minui_image.sh` makes the Debian 13 armhf sysroot (rootless apt) that later steps build against.
2. `tools/pp_sdl_build.sh`, `tools/pp_mesa_build.sh`, then `tools/pp_arm64_sysroot.sh`.
3. `PP_RELEASE=1 tools/pp_minui_build.sh` and `PP_RELEASE=1 tools/pp_minarch64_build.sh`.
4. `tools/pp_release_cores.sh`, `tools/pp_release_cores.sh extras`, `tools/pp_hwcores_build.sh <core>`.
5. `BLINKUI_VERSION=vX.Y.Z BLINKUI_REPO=<this repo's URL> PP_STRIP=1 PP_RELEASE=1 tools/pp_minui_image.sh`,
   then `tools/pp_release_scan.sh <image>` (must say clean).
Problems building: open an Issue with the failing step and its last lines of output.

## GPL source
The kernel, boot loader and base system come unmodified from PaperPlaneOS (GPL-3.0). Each release also
carries a source bundle made by `tools/pp_gpl_sources.py`: PaperPlaneOS and its menu at the tag the image is
based on, every upstream archive its build pins, the Debian source packages behind its libraries, and the
exact source of every core BlinkUI builds. Together with this repository that is the complete source.
EOF

echo "synced into $DST: $(find "$DST" -type f | wc -l) files, $(du -sh "$DST" | cut -f1)"
"$HERE/pp_release_scan.sh" "$DST"
grep -rq BLINKUI_OWNER "$DST" && echo "NOTE: PUBLIC_PUAE_REPO not set yet (placeholder BLINKUI_OWNER in pp_release_cores.sh)"
git -C "$FORK" status --short -- blinkui | head -5
