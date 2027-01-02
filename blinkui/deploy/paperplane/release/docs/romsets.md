# Which game files to use

Each emulator only runs game files made for it. This page says, per system, which set to collect, in which
format, and which BIOS it needs. It names sets and versions only: where to get them is up to you, and you
should only use games you own.

Checking your files: a free set checker (Igir, RomVault or clrmamepro) compares your files with a DAT
(a list of the right files and checksums). Pick the DAT named below, point the checker at your folder,
and it tells you what is right, wrong or missing. Worked example at the end.

## Cartridge systems: No-Intro sets
| Folder (any regional name) | Files | BIOS |
|---|---|---|
| Famicom / NES | .nes, .zip | Disk System games (.fds): disksys.rom |
| Super Famicom / SNES (and "accurate") | .sfc, .smc, .zip | none |
| Game Boy, Game Boy Color, Super Game Boy | .gb, .gbc, .zip | none |
| Game Boy Advance (both) | .gba, .zip | optional gba_bios.bin |
| Virtual Boy | .vb, .zip | none |
| Pokemon Mini | .min, .zip | optional bios.min |
| Nintendo 64 | .z64, .n64, .v64 (unzipped is faster) | none |
| SG-1000, Mark III / Master System, Game Gear | .sg, .sms, .gg, .zip | none |
| Mega Drive / Genesis | .md, .gen, .bin, .zip | none |
| Super 32X / 32X | .32x, .zip | none |
| PC Engine / TurboGrafx-16 | .pce, .zip | none |
| Neo Geo Pocket (Color) | .ngp, .ngc, .zip | none |

## Disc systems: Redump sets
| Folder | Files | BIOS |
|---|---|---|
| PlayStation | .chd (best), .pbp, .cue+.bin; multi-disc: one .m3u listing the discs | optional scph5501/5502/5500.bin |
| Mega-CD / Sega CD | .chd, .cue+.bin | required bios_CD_E/U/J.bin |
| PC Engine CD / TurboGrafx-CD | .chd, .cue+.bin | required syscard3.pce |
| Dreamcast | .chd (best), .gdi | required dc_boot.bin in Bios/DC/dc |
| PSP | .iso, .cso, .chd | none (already included) |

## Arcade: the set version must match the emulator exactly
Arcade games are zip files named after the game's short name (sf2.zip). A set from a different emulator
version often fails even if the name is right. Keep each folder to its own set:
- **Arcade (MAME)** folder: MAME 2003-Plus set. DAT: `metadata/mame2003-plus-roms.zip` (an XML DAT inside) in the
  mame2003-plus-libretro repository at commit d97e113e5b8e. Samples and hiscore.dat optional.
- **Arcade (FBN)** folder and **Capcom CPS3**: FinalBurn Neo set. DAT: `dats/FinalBurn Neo (ClrMame Pro XML,
  Arcade only).dat` in the FBNeo repository at commit 8b3b3d8b56b0. Neo Geo games here also need
  neogeo.zip from the same set.
- **Capcom CPS1**: FB Alpha 0.2.97.29 set. **Capcom CPS2**: FB Alpha 0.2.97.28 set (modern FBNeo CPS2
  sets with .key files do NOT work here: put those in Arcade (FBN) instead).
- **SNK Neo Geo**: FB Alpha 0.2.97.29 set + its neogeo.zip. Newer sets: use Arcade (FBN).
- **Arcade (NAOMI)** and **Arcade (AW)** (Sega NAOMI, Sammy Atomiswave): current MAME sets (zip, plus .chd for GD-ROM games, in a folder
  with the game's short name). naomi.zip / awbios.zip from the same MAME version, in Bios/DC/dc.
The Arcade (MAME), Arcade (FBN), Arcade (NAOMI) and Arcade (AW) folders show as one "Arcade" list in the menu.

Tip: if a game will not start in one arcade folder, try it in Arcade (FBN) (most games run there).

## Others
- Amiga: .adf disk images, or WHDLoad .lha packs. Kickstart ROMs in Bios/AMIGA (see its README).
- PICO-8: .p8 or .p8.png carts.

## Worked example: checking a Mega Drive folder with Igir
1. Install Igir (needs Node.js): `npm install -g igir`.
2. Get the No-Intro Sega Mega Drive DAT (free from the No-Intro DAT-o-MATIC site).
3. `igir report --dat "Sega - Mega Drive - Genesis.dat" --input "Roms/Sega Mega Drive (MD)"`
4. The report lists every file as matched, unknown (not in the DAT) or bad (damaged). Unknown files are
   often hacks or other regions' dumps: they may still work.

## Tested on the RG28XX
Light systems (8/16-bit, GBA, PS1, PC Engine, Neo Geo) run full speed. N64, Dreamcast/NAOMI/Atomiswave and
PSP depend on the game: see [Tested games](tested-games.md). Heavy 3D arcade boards are not supported.
