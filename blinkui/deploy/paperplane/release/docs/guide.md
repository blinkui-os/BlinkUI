# BlinkUI guide (Anbernic RG28XX)

BlinkUI is an unofficial fork of MinUI running on a PaperPlaneOS base: MinUI's simple menu with a fast
modern system underneath (about 2 seconds from power-on to the menu, HDMI out, and Dreamcast, NAOMI,
Atomiswave and PSP on top of MinUI's systems). Neither Shaun Inman (MinUI) nor the PaperPlaneOS team made
or support it: please report problems here, not to them.

## 1. Install (new card)
1. Download `blinkui-rg28xx-<version>.img.xz` and its `.sha256` from the Releases page.
2. Write it to a microSD card (8 GB or larger) with Raspberry Pi Imager ("Use custom") or balenaEtcher.
   This erases the card.
3. Put the card in slot 1 (TF1) and turn the device on. The first start makes the GAMES partition
   (fills the rest of the card) and copies in the folders; then the menu shows. It is empty: that is normal.
4. Turn the device off, put the card in your PC and open the GAMES drive.

## The Companion (recommended)
Download the BlinkUI Companion (Releases page) and start it with the card in your PC. It checks folders, BIOS
and game files, fills game info and collections, and updates the card. See [companion.md](companion.md).

## 2. Add games
- Put each game in its system's folder under `Roms`. Every system has a folder for each regional name
  (Sega Mega Drive and Sega Genesis, NEC PC Engine and NEC TurboGrafx-16, Nintendo SNES and Nintendo Super
  Famicom...). Use whichever you like: the menu shows that name. Both use the same emulator and saves.
- Folders you leave empty are hidden in the menu.
- Folder names from other firmwares (genesis, megadrive, snes, psx, ...) also work.
- Which files work: [romsets.md](romsets.md). BIOS: each folder in `Bios` has a README naming the files.
- A second card in slot 2: Tools > Set up card 2 adds the same Roms folders to it; its games show up
  together with card 1's.

## 3. Use it
| Button | In the menu | In a game |
|---|---|---|
| A / B | open / back | game buttons |
| Y | add or remove a favourite | game button |
| SELECT | game info (picture and details, if you added them) | game button |
| MENU | | pause menu: save, load, options, quit |
| Power | short press: sleep, hold: off | same |
- **Favourites**: Y on a game; they appear in Favourites on the home screen, in the order added.
- **Recently Played**: on the home screen, newest first.
- **Collections**: lists of games across systems (series, genres). See [collections.md](collections.md).
- **Game info**: SELECT shows box art and details. You add them yourself: [game-info.md](game-info.md).
- **Vertical arcade games**: Options > TATE Mode. Auto turns tall games only; pick which way you hold it.
- **HDMI**: plug in a cable and the picture and sound move to the TV, even mid-game. Tools > HDMI test
  checks the cable, screen and sound.

## 4. Update
Easiest: the BlinkUI Companion's Update screen ([companion.md](companion.md)) backs up your saves and puts the
new version on the card without touching your games.
By hand instead: copy `Saves`, `.userdata` (save states and settings, hidden folder) and your games to the
PC, write the new image as in step 1, start once, copy them back.

## 5. Limits
- Made for and tested on the RG28XX. Other H700 handhelds will get their own image in a future release:
  do not write the RG28XX image to another device.
- N64, Dreamcast/NAOMI/Atomiswave and PSP: many games run, heavy ones do not. See [Tested games](tested-games.md).
- No Wi-Fi features and no scraping on the device.
- Unsupported hobby project: no promises, best-effort answers.

## 6. Problems and building it yourself
- Report problems as an Issue on the GitHub project page: device, BlinkUI version (first line of `.system/version.txt` on the card),
  system and game name, what happened. Please do not report them to MinUI or PaperPlaneOS.
- Build an image yourself: see `blinkui/README.md` in the repository (needs a Linux PC).

## Credits
MinUI by Shaun Inman. PaperPlaneOS by its team (GPL-3.0). Emulators by the libretro and core authors.
Full list: CREDITS.txt on the card. Licence texts: the LICENSES folder on the card ([here](../LICENSES/README.txt)).
