<p align="center"><img src="docs/brand/wordmark-light-background.png" alt="BlinkUI" width="420"></p>

<p align="center"><b>Min(imal)UI, Maximum Gaming.</b> Blink and you're playing.<br>
<a href="https://blinkui-os.github.io/BlinkUI/">Website</a> · <a href="https://github.com/blinkui-os/BlinkUI/releases/latest">Download</a> · <a href="https://github.com/blinkui-os/BlinkUI/issues">Report a problem</a></p>

# BlinkUI

**BlinkUI is an unofficial MinUI fork on a PaperPlaneOS base.** It is not made or
endorsed by Shaun Inman (MinUI) or the PaperPlaneOS developers: please report problems here, not to them.

MinUI's simple, clean menu on a fast modern system: about 2 seconds from power-on to the menu, more
systems, and a few well-chosen extras.

**Devices:** made for and tested on the Anbernic RG28XX. More H700 handhelds (RG34XX, RG35XX, RG40XX and others)
are planned, each with its own BlinkUI image. Please do not put the RG28XX image on another device.

- **Download**: the Releases page (card image, Companion, GPL source bundle).
- **Guide**: [install, add games, use, update](blinkui/deploy/paperplane/release/docs/guide.md);
  [which game files to use](blinkui/deploy/paperplane/release/docs/romsets.md);
  [all features](blinkui/deploy/paperplane/release/docs/features.md);
  [tested games](blinkui/deploy/paperplane/release/docs/tested-games.md).
- **Build it yourself / licences**: [blinkui/README.md](blinkui/README.md),
  [blinkui/docs/RELEASE-licences.md](blinkui/docs/RELEASE-licences.md).

## New compared with MinUI
**Systems MinUI does not support:**
- Nintendo 64
- Sega Mega-CD, Sega Super 32X, Sega Dreamcast, Sega NAOMI
- Sammy Atomiswave
- Sony PlayStation Portable
- SNK Neo Geo
- Capcom Play System 1, 2 and 3 (CPS1, CPS2, CPS3)
- Commodore Amiga
- Arcade: one list for MAME 2003-Plus, FinalBurn Neo, Sega NAOMI and Sammy Atomiswave

**Features:** favourites (Y), a game info screen (SELECT), TATE mode, a second SD card, regional folder names
(a Mega Drive folder shows as Mega Drive, a Genesis folder as Genesis), HDMI that follows the cable mid-game,
and the PC Companion. Full list: [features](blinkui/deploy/paperplane/release/docs/features.md).

## Systems
| Maker | Systems |
|---|---|
| Nintendo | NES / Famicom, Famicom Disk System, SNES / Super Famicom, Game Boy, Game Boy Color, Super Game Boy, Game Boy Advance, Virtual Boy, Pokémon mini, Nintendo 64 |
| Sega | SG-1000, Master System / Mark III, Game Gear, Mega Drive / Genesis, Mega-CD / Sega CD, 32X, Dreamcast, NAOMI |
| NEC | PC Engine / TurboGrafx-16, PC Engine CD / TurboGrafx-CD |
| Sony | PlayStation, PSP |
| SNK | Neo Geo, Neo Geo Pocket, Neo Geo Pocket Color |
| Arcade | One Arcade list: MAME 2003-Plus, FinalBurn Neo, Sega NAOMI and Sammy Atomiswave. Also Capcom CPS1, CPS2, CPS3 |
| Other | Commodore Amiga, PICO-8 |

Nintendo 64, Dreamcast, NAOMI, Atomiswave and PSP run many games but not the heaviest: see
[tested games](blinkui/deploy/paperplane/release/docs/tested-games.md). Folder names and BIOS files for each
system: [the website](https://blinkui-os.github.io/BlinkUI/#systems) or the
[guide](blinkui/deploy/paperplane/release/docs/guide.md).

No games, BIOS files or artwork are included or linked. Several emulators are non-commercial: BlinkUI is
free and must never be sold.

## How it was made
BlinkUI is a hobby project by someone who is not a developer by trade. It was built with a lot of help from
AI (Claude): most commits say so in their "Co-Authored-By" line. Every release is tested on a real RG28XX
(fresh-card install, each system started) and checked for leaked personal data, but support is best-effort.

## Credits
BlinkUI builds on [MinUI](https://github.com/shauninman/MinUI) by Shaun Inman (its original README: [MINUI-README.md](MINUI-README.md)) and [PaperPlaneOS](https://github.com/PaperPlaneOS/paperplane) (GPL-3.0). Emulators by the libretro and core authors: see `CREDITS.txt` and the `LICENSES` folder on the card.
