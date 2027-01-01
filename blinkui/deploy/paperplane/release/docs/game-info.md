# Game info (SELECT on a game)

The info screen shows a picture and details for the selected game. Nothing is included: you add them once
from your PC with the BlinkUI Companion (Game info screen, nothing else to install; see
[companion.md](companion.md)), or with the command-line script `blinkui-gameinfo.py` (Python 3.8+ and Pillow: `pip install pillow`). Pick one route:

| Route | Account | You get |
|---|---|---|
| A. Quick (libretro) | none | box art, title, year, maker, genre, players |
| B. Best (Skraper) | free ScreenScraper account | all of A plus the game's description |

Run with the card in your PC. Every command is a dry run first (shows per system how many games it found);
add `--apply` to write. Run it again after adding games; files already there are kept (`--force` rewrites).

## A. Quick: no account
`python3 blinkui-gameinfo.py libretro /path/to/GAMES --apply`
Uses the free libretro database and thumbnail site (needs internet). Works best with the advised sets
(romsets.md): games are matched by checksum or by their No-Intro / Redump name. Arcade zips are matched by
their short name (sf2.zip). Downloads are cached in ~/.cache/blinkui.

## B. Best: Skraper
1. Get Skraper (skraper.net, Windows; runs on Linux/Mac with Wine) and a free screenscraper.fr account.
2. In Skraper choose the "EmulationStation / Batocera" style output, gamelist.xml in each ROM folder,
   images in a `media` folder beside it (Skraper's default for that frontend).
3. Add each BlinkUI Roms folder you use as a system (pick the matching system in Skraper), scrape.
4. `python3 blinkui-gameinfo.py gamelist /path/to/GAMES --apply`
Already have ES-DE on your PC with scraped games? Use `--esde ~/ES-DE` instead of steps 1-3.

## Own RomM server (optional)
`ROMM_PASSWORD=... python3 blinkui-gameinfo.py romm /path/to/GAMES --romm http://SERVER:PORT --user NAME --apply`

## By hand
For a game `Roms/<system>/<name>.zip`, add two files in `Roms/<system>/.media/` (a hidden folder):
- `<name>.png`: any picture, best 280x400 or smaller (bigger ones load slowly).
- `<name>.txt`: UTF-8 text, one `key=value` per line, all optional:
  `title=`, `year=`, `maker=`, `genre=`, `players=`, `about=` (the description, one line).
For a multi-disc game in a folder, use the folder's name.
