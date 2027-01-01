# Release licences and sources (PaperPlane MinUI, RG28XX)

Step 0 of docs/PLAN-paperplane-release.md. Rule: every binary in the release image has a named source
(repo + commit) and licence, and anything GPL that we changed has its change published.
Never shipped: BIOS, games, .media art/text, RomM data, collections built from our library.

## Base system: PaperPlaneOS v0.2.0 (GPL-3.0)
- Source: https://github.com/PaperPlaneOS/paperplane (tag/commit of v0.2.0 to be mirrored in the public repo,
  plus the Linux kernel source it builds, so the GPL offer does not depend on them staying online).
- We ship their kernel, device tree, init, gamessetup, ALSA config, Mesa and arm64 SDL from the released
  image, unmodified apart from: kernel command line (extlinux), /frontend/minui (ours), files removed by
  tools/pp_strip.txt. Our image scripts (tools/pp_minui_image.sh etc.) are the "how it was made".
- Third-party libraries inside it keep their own licences (glibc LGPL, Mesa MIT, SDL2 zlib, ALSA LGPL,
  busybox GPL-2.0).

## Front end: MinUI fork (no licence upstream)
- Upstream https://github.com/shauninman/MinUI (archived Nov 2025) has no licence file. Author's profile:
  "feel free to fork or learn from any of my repos". We publish as a fork with upstream history kept,
  credit in README, "unofficial, not made or endorsed by Shaun Inman" on every page and in the image.
- Our own changes: offered under the same terms (no extra licence claimed over upstream code).

## Cores (all libretro, built by tools/pp_release_cores.sh and tools/pp_hwcores_build.sh)
Commits for the stock set come from relcores/manifest.tsv at build time (pinned to 2024-12-09, MinUI's
last patch refresh). Non-commercial = free to share, never sell, never bundle with paid products.
| Core | System(s) | Licence | Source |
|---|---|---|---|
| fceumm | NES/Famicom | GPL-2.0 | libretro/libretro-fceumm |
| gambatte | Game Boy/Color | GPL-2.0 | libretro/gambatte-libretro |
| gpsp | GBA | GPL-2.0 | libretro/gpsp |
| mgba | GBA, SGB | MPL-2.0 | libretro/mgba |
| picodrive | MD, SMS, GG, Mega-CD, 32X | non-commercial (MAME-style) | irixxxx/picodrive |
| snes9x2005_plus | SNES | non-commercial (Snes9x) | libretro/snes9x2005 |
| mednafen_supafaust | SNES | GPL-2.0 | libretro/supafaust |
| pcsx_rearmed | PlayStation | GPL-2.0 | libretro/pcsx_rearmed |
| mednafen_pce_fast | PC Engine (+CD) | GPL-2.0 | libretro/beetle-pce-fast-libretro |
| mednafen_vb | Virtual Boy | GPL-2.0 | libretro/beetle-vb-libretro |
| pokemini | Pokemon Mini | GPL-3.0 | libretro/PokeMini |
| race | Neo Geo Pocket (Color) | GPL-2.0 | libretro/race |
| fake08 | PICO-8 | MIT | jtothebell/fake-08 |
| fbneo | Arcade (FBN), CPS3 | non-commercial | libretro/FBNeo |
| fbalpha2012_cps1 / _cps2 / _neogeo | CPS1, CPS2, Neo Geo | non-commercial | libretro/fbalpha2012_* |
| mame2003_plus | Arcade (MAME) | non-commercial (MAME) | libretro/mame2003-plus-libretro |
| puae2021 | Amiga | GPL-2.0 | OUR FORK https://github.com/blinkui-os/libretro-uae (blinkui)|
| parallel_n64 | N64 | GPL-2.0, Angrylion renderer non-commercial | libretro/parallel-n64 3c5da52 |
| flycast (old renderer) | Dreamcast, NAOMI, Atomiswave | GPL-2.0 | libretro/flycast 0f1e1e38 |
| ppsspp | PSP | GPL-2.0 | hrydgard/ppsspp v1.20.4 + deploy/paperplane/patches/ppsspp-v1.20.4-libretro.patch |
PPSSPP assets (fonts, UI atlas, shaders) shipped in Bios/PSP/PPSSPP: part of PPSSPP, GPL-2.0.

## What has to be published with the release
1. MinUI fork source (public repo), incl. the build scripts for image and cores.
2. Our PUAE fork (public), our PPSSPP patch (in the repo).
3. PaperPlane v0.2.0 source + kernel source mirror: tools/pp_gpl_sources.py makes the source bundle (release asset),
   PaperPlane/menu git bundles + all pinned upstream archives + Debian sources + every core we build.
4. CREDITS.txt inside the image (GAMES root) with this table and links; LICENSES/ folder with full texts.

## Collection lists shipped in the Companion (pc-tools/companion/sources, checked 2027-01-01)
- smdb.json: from the Hardware Target Game Database SMDBs (github.com/frederic-mahe/Hardware-Target-Game-Database),
  GPL-3.0. The converted file stays GPL-3.0; credit + link shown in the app and docs.
- amigavision.json: AmigaVision lists (github.com/amigavision/AmigaVision), MIT. Credit + link shown.
- arcade.json: zr00da curated set (Unlicense); Progetto Snaps bestgames.ini / series.ini / catver.ini (AntoPISA):
  no licence stated, widely redistributed (libretro ships catver); shipped with credit, removed on request.
  Optional: include AntoPISA in the courtesy notes before going public.
