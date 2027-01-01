# BlinkUI Companion

A small program for your PC that checks and sets up your BlinkUI card: folders, BIOS, game files, game info,
collections and updates. It runs on your own computer and shows itself in your web browser (Chrome, Edge,
Firefox or Safari). Nothing is installed on the card except the files you ask it to write.

## Start it
You need Python 3 (free) once:
- **Windows**: open the Microsoft Store, search "Python", install the newest Python 3. Then double-click
  `Start Companion (Windows).bat`. If Windows asks whether to run it, choose "More info" > "Run anyway".
- **Mac**: double-click `Start Companion (Mac).command`. The first time macOS may offer to install its
  "command line developer tools": say yes, then start it again. If it says the file is from an unidentified
  developer: right-click it > Open.
- **Linux**: run `./start-companion.sh` (Python 3 is usually there already).

Your browser opens the Companion. Keep the small black window open while you use it; close it to stop.
Put the card in your PC first (after its first start in the device, so the GAMES drive exists).

## What each screen does
- **Card**: finds the card, counts games per system, lists what is wrong with a plain "do this": files in the
  wrong folder (with a Move button), formats the emulator cannot run, BIOS files missing or wrong (checked
  by checksum), hidden Mac/Windows helper files that show up as broken games (Remove button).
- **Sets**: checks your files are the versions the emulators expect (see [romsets.md](romsets.md)): cartridge
  games against No-Intro, discs against Redump names, arcade zips file by file against the emulator's own
  list ("complete", "needs its parent zip", "files missing", "made for another version"), and the CPS2 trap.
- **Game info**: fills the info screen (SELECT on a game) for every game at once. Sources: ScreenScraper
  (free account, best), libretro (no account), gamelist.xml files from Skraper/ES-DE, or your own RomM.
  See [game-info.md](game-info.md).
- **Collections**: curated best-of, genre and series lists, made only from games you have. You can add your
  own list sources. See [collections.md](collections.md).
- **Update**: backs up your saves to the PC, then puts a new BlinkUI version on the card without touching
  your games (your computer asks for an admin password for this one step). It only writes the card's
  system part, checks the card's layout first, and refuses any disk that is not the SD card.
- **Guide**: these help pages.

## What it sends where
Only what you start: game lists from libretro's GitHub and box art from thumbnails.libretro.com (Game info,
Sets), ScreenScraper or your RomM server if you pick them (your login is kept on this PC only, in the
settings folder, if you tick "Remember"), GitHub to check for a new version. The page itself is served from
your own PC (127.0.0.1) and other websites cannot use it.

## Without a browser
Game info and collections also work from the command line: `blinkui-gameinfo.py` and
`blinkui-collections.py` in the same folder (run either with no options for help).
