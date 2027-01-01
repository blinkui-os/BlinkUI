# Collections

A collection is a list of games from any systems, shown under Collections on the home screen.

## Curated lists: the Companion
Open the Companion's Collections screen, tick the sources you want and press "Find my games in these lists".
Each list gets only the games you have, whichever regional folder they are in. Lists with too few of your games
(usually under 5) are left out. Run it again after adding games: it replaces its own lists and never touches yours.
Arcade lists use small shortcut files (`Roms/<arcade folder>/.stubs/<Game name>.arc`) so games show with their
real names; the arcade zips keep their set names, and saves are the same as playing from the folder.

## How our lists were made
| Source | Systems | Lists | Matched by |
|---|---|---|---|
| Hardware Target Game Database SMDBs (the lists behind SmokeMonster's EverDrive packs), GPL-3.0 | Mega Drive, Master System, Game Gear, Game Boy, GBA, NES, SNES, PC Engine, Virtual Boy, Neo Geo Pocket | Best Of, Genre, Franchise | file checksum (SHA-1), then title |
| AmigaVision lists, MIT | Amiga | Charts, Hall of Fame, Curated, Decades, Focus, Gameographies, Multiplayer | WHDLoad name before the first `_` |
| Progetto Snaps bestgames.ini + series.ini (AntoPISA), catver.ini via mame2003-plus, zr00da's curated MAME set (Unlicense), our own genres for NAOMI/Atomiswave/CPS3 | Arcade (all arcade folders) | Best Of (score tiers, hand-picked), Genre, Franchise | zip set name; a clone stands in for its parent |

The SMDB Best Of lists each name the site they come from: RacketBoy, GameSack, Retro-Sanctuary, Sega-16,
GameFAQs, WatchMojo and others. We left out two that are not useful as play lists (an anonymous-board list and
an eBay price list). Names are cleaned for the menu: MinUI hides anything in brackets, so "Top 100 (1991)"
becomes "Top 100 - 1991". Games marked Mature in catver.ini are left out unless you tick the box.
The lists are rebuilt from the originals with `tools/collections_sources.py` in the BlinkUI source.

## Add your own source
A source is one JSON file. Put it in the folder the Collections screen shows (button "Open folder") and it
appears next to the built-in ones. Format `blinkui-collections-source/1`:
```
{"format": "blinkui-collections-source/1", "id": "my-lists", "name": "My lists",
 "about": "what it is", "url": "https://...", "licence": "...", "credits": ["who made the lists"],
 "match": "checksum-or-title",
 "lists": [{"system": "Mega Drive", "tags": ["MD"], "path": "Best Of/My Top 10", "ranked": true, "min": 3,
            "games": ["Sonic the Hedgehog (USA, Europe).md", {"name": "Gunstar Heroes (USA).md", "sha1": "..."}]}]}
```
- `match`: `checksum-or-title` (No-Intro/Redump names, optional sha1), `set` (arcade zip names; add `titles`
  {set: name} for the shortcut names and optional `clones` {parent: [clones]}), or `prefix` (name before the first `_`).
- `tags`: the folder tags the list looks in (the letters in brackets at the end of each Roms folder, e.g. MD, SFC, FBN).
- `path`: where the list goes under Collections/<system>/ (folders allowed); `ranked`: keep the list's order,
  else A to Z; `min`: leave the list out when fewer of your games match.

## Your own lists by hand
Make a text file in `Collections` (subfolders allowed). One game per line, its path from the card's root:
```
/Roms/Sega Mega Drive (MD)/Sonic the Hedgehog (Europe).zip
/Roms/Nintendo SNES (SFC)/Super Mario World (USA).sfc
```
Lines for games that are not on the card are skipped. The list's file name is its name in the menu.
