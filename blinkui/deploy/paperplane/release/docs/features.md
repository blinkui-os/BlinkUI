# BlinkUI features

BlinkUI is an unofficial fork of MinUI by Shaun Inman, running on a PaperPlaneOS base, for the Anbernic RG28XX.
It keeps everything that makes MinUI good and adds to it. It is not made or endorsed by either project.

## What BlinkUI keeps from MinUI

- Simple launcher, simple SD card: drop games into system folders and play
- No settings to learn: the menu works the same everywhere
- Clean names: hidden files, file extensions and region/version tags are left out of the menu
- The same in-game menu for every system: save states, disc changing, emulator options
- Sleep: after 30 seconds, or press POWER to sleep and wake
- Powers off by itself after two minutes asleep, or hold POWER for one second
- Resumes right where you left off after a power off, in-game or asleep
- Press X in the menu to resume from your last save state instead of starting fresh
- Streamlined emulator frontend (minarch + libretro cores)
- HDMI output, switching over when the cable is plugged in or out
- Recently Played, Collections and Tools on the home screen
- Every MinUI system: Game Boy, Game Boy Color, Game Boy Advance, NES, SNES, Mega Drive, PlayStation,
  Neo Geo Pocket (and Color), Pico-8, Pokemon mini, Game Gear, Master System, Super Game Boy,
  PC Engine (and PC Engine CD), Virtual Boy

## What BlinkUI adds

### A new base system
- Runs on PaperPlaneOS: a modern Linux kernel and GPU drivers instead of the stock Anbernic system
- One image to flash: the first start sets the card up by itself in about 7 seconds
- System files and emulators live on their own protected partition, not on the games card: more room for
  games, and nothing important can be deleted by accident
- Empty system folders are made for you and stay hidden until you put games in them

### More systems
- 3D systems, GPU-rendered: Dreamcast, Sega NAOMI, Sammy Atomiswave, PSP, Nintendo 64
- Arcade: one "Arcade" list for MAME 2003-Plus, FinalBurn Neo, Sega NAOMI and Sammy Atomiswave, plus Capcom
  CPS1, CPS2, CPS3 and SNK Neo Geo
- Commodore Amiga
- Mega-CD and 32X
- MAME starts without its warning screens

### A richer menu
- Favourites: press Y on a game to add or remove it; the Favourites list keeps the order you added them
- Game info: press SELECT for box art, year, maker, genre, players and a scrolling description.
  The main menu stays as clean as MinUI's: pictures only appear on this screen
- Long game names scroll so you can read them
- Folders named the way other firmwares name them (genesis, megadrive, snes, tg16, ...) just work, and each
  shows its own regional name: games in a Mega Drive folder show as Mega Drive, games in a Genesis folder as
  Genesis
- Recently Played stays in the order you played, and your home screen order stays put

### Better play
- Smooth audio on this device (a new resampler that follows the emulator's speed)
- TATE mode for vertical arcade games: turns the picture to fill the screen, with Auto and a choice of
  d-pad at the top or bottom
- Games that ask to be rotated are shown the right way round
- Light-gun games: the d-pad can steer the crosshair
- Second SD card: games on the second slot appear in the same menu, and Tools > Set up card 2 prepares it
- Optional deep sleep
- HDMI: also follows the cable during a game, and a Tools > HDMI test checks picture and sound

### Help for building your card
- Guides: setting up, which romset to use for each system, BIOS files with checksums, game info, collections
- Game info tool for your PC: fills in box art and details for your whole card with no account needed
  (free libretro database); Skraper or RomM can be used instead
- Collections tool for your PC: builds curated lists (series, best-of lists) from SMDB databases

## Differences to know about

- v0.1 is made for and tested on the RG28XX; other H700 handhelds will get their own images later. MinUI's single card for many devices is not part of it
- Updating means flashing a new image, which starts the games card again: copy your games and Saves off first
  (an on-device updater that keeps everything is planned)
- BIOS files and games are not included: the guides say which files each system needs
