# Tested games (RG28XX)

The RG28XX has a small chip (Allwinner H700). 8-bit, 16-bit, GBA, PlayStation, PC Engine and 2D arcade games
run at full speed. N64, Dreamcast, NAOMI, Atomiswave and PSP depend on the game: light games are fine, heavy 3D
games are too slow. This list only holds games we played on BlinkUI ourselves. A game that is missing here has
simply not been tried.

- **Good**: full speed with sound.
- **Playable**: runs, with some slowdown or dropped frames.
- **Too slow**: starts, but is not fun to play.

## Nintendo 64 (parallel_n64)
| Game | Result | Notes |
|---|---|---|
| Mario Kart 64 | Good | steady 60 fps |

## Dreamcast (Flycast)
| Game | Result | Notes |
|---|---|---|
| Virtua Tennis | Good | right speed with sound |
| Cannon Spike | Good | needs the TV cable setting, which BlinkUI sets by default |

## NAOMI and Atomiswave (Flycast)
| Game | Result | Notes |
|---|---|---|
| NAOMI games we tried | Good | |
| 18 Atomiswave games, incl. The King of Fighters XI, Metal Slug 6 | Good | big sets: loading takes a while |
| Samurai Spirits Tenkaichi Kenkakuden (Atomiswave) | Playable | character select stutters, the fights run fine |

## PSP (PPSSPP)
| Game | Result | Notes |
|---|---|---|
| Lumines | Good | steady 60 fps; keep frame skipping off (the default) |
| Ridge Racer | Too slow | about 34 fps in races |
| Burnout Legends | Too slow | about 20 fps in races |

## Not supported
- Heavy 3D arcade boards (Sega Model 2 and 3, NAOMI 2, Hikaru and similar): too heavy for this chip.
- Nintendo DS.

## Tell us
Played something that is not on this list? Open an issue with the game, the system folder and how it ran.
Results are best effort and may change with a new release.
