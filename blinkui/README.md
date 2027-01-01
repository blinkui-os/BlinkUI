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

## GPL source
The kernel, boot loader and base system come unmodified from PaperPlaneOS (GPL-3.0). Each release also
carries a source bundle made by `tools/pp_gpl_sources.py`: PaperPlaneOS and its menu at the tag the image is
based on, every upstream archive its build pins, the Debian source packages behind its libraries, and the
exact source of every core BlinkUI builds. Together with this repository that is the complete source.
