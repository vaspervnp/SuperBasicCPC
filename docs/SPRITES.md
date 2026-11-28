# The sprite and map editor

SuperBasic's third disc, `build/sbsprite.dsk` (`make sprites`), has a
program on it for drawing the pictures of a game on the CPC itself, and
for laying out a map of them. What it saves are files that a SuperBasic
program gives straight to `sprite`, `blit`, `tileset` and `drawmap`:

```basic
load "HERO.SPR", @hero(0) : sprite 0, @hero(0), x, y
load "LAND.TIL", @tiles(0) : tileset @tiles(0), 8, 16
load "LEVEL1.MAP", @land(0) : drawmap @land(0), 10, 11
```

The editor is a SuperBasic program, 831 lines
([sprites/sprites.sb](../sprites/sprites.sb)), built with the same
compiler as any other. Its text is on the disc as well, for the editor of
the first disc.

![A picture in the editor](img/sprites.png)

## A sprite in two minutes

```
RUN"SPRITES
```

1. The large square is a picture of 16 by 16 pixels, each of them drawn
   big. The cursor keys move the box; `SPACE` puts a dot of the pen that
   has a box round it, on the right. `DEL` rubs a dot out.
2. `X` is the next pen and `Z` the one before; `0` to `9` choose a pen at
   once. Draw something. The small picture at the top right is what you
   have drawn, the size it will be in a game.
3. `F` fills: every dot that touches the cursor's and has its colour gets
   the pen's. `U` takes back the last thing done.
4. `N` is the next picture, and makes one when there is none. `C` in the
   first and `P` in the second copies the first into it: change the legs,
   and `RETURN` shows the two in turn, as a game would.
5. `ESC`, `S`, a name, `RETURN`: the pictures are on the disc as
   `NAME.SPR`, ready for `sprite`.

## The pictures

A **sheet** is up to 64 pictures of one size, in one screen mode: mode 0
(16 colours, pixels twice as wide as they are high) or mode 1 (4 colours).
A picture is 1 to 8 screen bytes across (2 to 16 pixels in mode 0, 4 to 32
in mode 1) and 1 to 24 lines down, and the sheet has 4,096 bytes for all
of them: 31 pictures of 16 by 16 in mode 0, 64 small ones. `ESC` `N`
starts a sheet and asks for the mode, the width in pixels (it is made a
whole number of screen bytes) and the height; `RETURN` alone leaves each
as it is.

| Key | |
|---|---|
| Cursor keys | Move over the picture. |
| `SPACE` | A dot of the pen. |
| `DEL`, `CLR` | A dot of pen 0: rubbed out. |
| `COPY` | Take the pen of the dot under the cursor. |
| `Z` `X` | The pen before, the next pen. |
| `0` to `9` | Pens 0 to 9. |
| `I` `O` | The colour of the pen: the next of the CPC's 27, the one before. |
| `N` `B` | The next picture (a new one after the last), the one before. |
| `F` | Fill from the cursor with the pen. |
| `M` | Mirror the picture, left for right. |
| `V` | Turn it upside down. |
| `CTRL` + cursor keys | The picture goes round by a pixel: what leaves one side comes in at the other. |
| `C` `P` | Copy this picture; paste the copied one here. |
| `E` | Empty the picture. |
| `U` | Undo: the picture as it was before the last thing done to it. `U` again does it again. Dots put one after the other count as one thing. |
| `RETURN` | The pictures one after the other where the small one is, six a second, until a key. |
| `H` | The keys, on a page. |
| `TAB` | The map. |
| `ESC` | The menu. |

The lines under the grid say which picture of how many is shown, the pen,
where the cursor is, the colour the pen has (the number that `ink` takes),
and the sheet's name, with a `*` when it has changes that are not saved.

**Pen 0 is the hole.** In a sprite the screen shows through wherever pen 0
is, so the first pen is the one to leave around a figure. A sprite cannot
have dots in the colour of pen 0 that hide what is behind them; give
another pen that colour with `I` and `O`.

## Three ways to save a sheet

`ESC`, then:

| | File | For | A picture is |
|---|---|---|---|
| `S` | `NAME.SPR` | `sprite`, `blitm`, `preshift` | masked: 2 + 2 × *w* × *h* bytes |
| `T` | `NAME.TIL` | `tileset`, `tile`, `drawmap` | its rows alone: *w* × *h* bytes |
| `P` | `NAME.PIC` | `blit`, `blitx` | plain: 2 + *w* × *h* bytes |

*w* is the width in screen bytes and *h* the height in lines. The pictures
lie one after the other, so picture `n` of a file loaded at `@room(0)` is
at `@room(0) + n * size`. The same sheet can be saved all three ways under
one name. `ESC` `L` loads a sheet by its name, from the first of
`NAME.SPR`, `NAME.PIC` and `NAME.TIL` that is on the disc; nothing is lost
in any of them.

The other letters of the menu: `D` is the catalogue of the disc, `N` a new
sheet, `X` drops the last picture of the sheet.

## The map

![The map of the disc in the editor](img/sprites-map.png)

`TAB` goes to the map and back. A map is cells, each the size of a
picture, and in each cell the number of a picture: the sheet's pictures
are its tiles. The screen shows as much of the map as fits above the three
lines of text, and a map larger than that moves by half a screen when the
cursor leaves what is shown.

| Key | |
|---|---|
| Cursor keys | Move from cell to cell. |
| `SPACE` | Put the tile that is shown at the bottom right. |
| `DEL`, `CLR` | Tile 0. |
| `COPY` | Take the tile of the cell under the cursor. |
| `Z` `X` | The tile before, the next tile. |
| `TAB` | Back to the pictures. |
| `ESC` | The menu: `S` saves the map as `NAME.MAP`, `L` loads one, `N` is a new map (it asks for the columns and the rows), `D` the catalogue. |

A map is 1 to 255 columns and rows, and 2,000 cells at most: 80 by 25, or
200 by 10 for a game that scrolls. Tile 0 is what a new map is full of, so
picture 0 of a sheet of tiles is best the empty one. A map and a sheet are
separate files with separate names: load the sheet first, then the map.

## In a program

[sprites/show.sb](../sprites/show.sb), `RUN"SHOW` on the disc, is all of
it:

```basic
const TILE_SIZE = 128           ' 8 screen bytes by 16 lines
const MASKED_SIZE = 258         ' 2 + 2 * 128
const PICTURES = 6

dim byte tiles(792)             ' DEMO.TIL: 6 * 128 + 25
dim byte hero(1572)             ' DEMO.SPR: 6 * 258 + 25
dim byte land(115)              ' DEMO.MAP: 10 * 11 + 6

mode 0 : border 0
load "DEMO.TIL", @tiles(0)
load "DEMO.SPR", @hero(0)
load "DEMO.MAP", @land(0)
for p = 0 to 15 : ink p, tiles(PICTURES * TILE_SIZE + 9 + p) : next

tileset @tiles(0), 8, 16
drawmap @land(0), 10, 11
...
  sprite 0, @hero(0) + (4 + (time / 8 and 1)) * MASKED_SIZE, x, 144
```

![What RUN"SHOW draws](img/sprites-show.png)

- An array is as long as its file: the catalogue shows the K, and the
  sizes above give the bytes. Every file of pictures ends in 25 bytes that
  are not pictures, a map in 6.
- **The colours are in the file.** Its last sixteen bytes are the `ink` of
  each pen as the editor had them, so the loop above gives the program the
  colours the pictures were drawn in.
- A program that has its pictures when it is written needs no `load`:
  `:hero` and `incbin "DEMO.SPR"` under it, and `@hero` where the array's
  address was.
- A file of sprites works with `preshift` as any masked picture does
  ([LANGUAGE.md](LANGUAGE.md), section 7).

## The files

| File | Bytes |
|---|---|
| `.SPR` | For each picture: *w*, *h*, then for each screen byte of its rows two bytes, the bits of the screen to keep (those of its pixels that have pen 0) and the bits to put in. |
| `.PIC` | For each picture: *w*, *h*, its rows. |
| `.TIL` | For each picture: its rows. |
| all three, after the pictures | `"SBP"`, 1, the kind (0 `.SPR`, 1 `.TIL`, 2 `.PIC`), the mode, *w*, *h*, how many pictures, and sixteen bytes: the colour of each pen. |
| `.MAP` | A byte for each cell, row after row; then `"SBA"`, 1, the columns, the rows. |

The first three are what `pixelsm`, `pixels` after `bytes w, h`, and
`pixels` alone write in a program ([LANGUAGE.md](LANGUAGE.md), section 6):
a test compiles the same rows both ways and finds the same bytes. No
statement reads the bytes after the pictures; the editor knows a file by
them, and refuses one that has not got them (`Not pictures`, `Not a map`).

### On a PC: tools/sbspr.py

[tools/sbspr.py](../tools/sbspr.py) is the same files in Python, to the
same bytes: the tests hold the editor to it. It writes a sheet or a map
from text, and text from a file:

```
mode 0
size 16 16
inks 0 26 6 24 18 2 20 8 15 13 3 9 1 25 16 23
picture
................
......8888......
....83333338....
```

```
python3 tools/sbspr.py hero.txt HERO.SPR        # or .TIL, or .PIC (iDSK -t 1 puts it on a disc)
python3 tools/sbspr.py level.txt LEVEL1.MAP     # "map 10 11", then the rows of numbers
python3 tools/sbspr.py --text HERO.SPR          # and back
```

A pen is a hexadecimal digit and `.` is pen 0. The pictures and the map on
the disc are [sprites/demo.txt](../sprites/demo.txt) and
[sprites/demomap.txt](../sprites/demomap.txt).
[tools/sbpic.py](../tools/sbpic.py) is the other way to a picture: from an
image file to the lines of a program.

## The disc

| File | |
|---|---|
| `SPRITES.BIN` | The editor: `RUN"SPRITES`. |
| `DEMO.SPR`, `DEMO.TIL` | Six pictures of 16 by 16 in mode 0, saved two ways: four tiles (the sky, bricks, grass, a gem) and two pictures of one who walks. |
| `DEMO.MAP` | A map of those tiles, 10 by 11. In the editor: `ESC` `L` `DEMO` `RETURN`, `TAB`, and `ESC` `L` `DEMO` `RETURN` again. |
| `SHOW.BIN` | `RUN"SHOW` draws the map and walks the sprite over it. |
| `SPRITES.SB`, `SHOW.SB` | The texts of the two, for the editor of the first disc. |

The disc has 125K free.

The editor reaches the disc through the three routines the tracker has
([tracker/disc.asm](../tracker/disc.asm)): they tell it when the disc
refuses and how long a file is before it is in memory.

## What was measured, and what was not

- **In the Z80 emulator of the tests** (`make test`, 41 tests of the
  editor): every key of the pictures and of the map, and what each leaves
  on the screen, read as the bytes of the screen; that each of the four
  files it saves is, byte for byte, what `tools/sbspr.py` makes; that
  sheets of every size in both modes come back as they were; that files
  that are not the editor's are refused and nothing is lost; and that
  `SHOW`, given the files, draws the map's tiles where they belong, sets
  the sixteen colours and moves the sprite.
- **In Caprice32**: the editor starts from the disc; dots, pens and fill in
  mode 0 and in mode 1; a sheet saved, a new one started and the first
  loaded back, with its mode; the pictures and the map of the disc loaded
  and tiles put; and `RUN"SHOW` (the screenshots here). Caprice32 can type
  letters into the machine by itself but not `ESC`, `TAB` or the cursor
  keys, so for these runs the editor was built with a few lines more that
  let `W` `A` `S` `D`, `;`, `T` and `Q` stand for the cursor keys, `ESC`,
  `TAB` and `COPY`. Those keys themselves were pressed only in the Z80
  emulator, as the codes the firmware gives.
- **Not timed.** How long the grid takes to draw (a picture of 32 by 24 is
  768 squares) and how fast the cursor follows a key held down were not
  measured, and nobody has drawn a picture in it with their own hands.
- **Nothing ran on a real CPC.**

## Not there

- Mode 2.
- Pictures of different sizes in one sheet, or larger than 8 screen bytes
  by 24 lines: a big picture is made of tiles.
- Dots in the colour of pen 0 that are not holes (see above).
- Lines, boxes and circles; a block of a picture copied to another place.
- More than one step of undo, and any undo in the map.
- The map does not remember which sheet its tiles are. A map whose cells
  name pictures the sheet has not got shows those cells empty and keeps
  their numbers.
- Flashing colours, and the border's colour: the border follows pen 0.
