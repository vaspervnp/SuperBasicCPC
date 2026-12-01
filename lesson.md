# Pip and the Star: a game made on the CPC, from nothing to the end

A lesson, written to be filmed. It makes one whole game on an Amstrad CPC
6128 with SuperBasic and nothing else: the pictures in the sprite editor,
the world in the map editor, the tune in the tracker, and the program in
the SuperBasic editor, in nine steps that each run. Every step is there to
show a few things of the language.

The game is **Pip and the Star**. Pip is a small elf. The star has fallen
off the Christmas tree and lies at the far end of the caves under the
snow; he has to find it and bring it home. It is a small *metroidvania*:
six rooms that join up, and two things to find that open the ways that
were shut. The boots let him jump nearly twice as high. The candle melts ice.

![The end of the game](docs/img/lesson-end.png)

## How to read this

Each part has what to **do** on the machine, what to **say** (in a few
plain sentences, to say in your own words), and for the program the
**code** that the step adds. Nothing in the code blocks is abridged: they
are taken from the programs that were run.

| Part | | Minutes, about |
|---|---|---|
| 0 | The game, played | 1 |
| 1 | The plan | 3 |
| 2 | Pictures: the sprite editor | 10 |
| 3 | The world: the map editor | 6 |
| 4 | The tune: the tracker | 6 |
| 5 | The program, steps 1 to 9 | 35 |
| 6 | Building it, and playing it through | 4 |

## What you need

`make lesson` builds two disc images (`make` alone builds them with the
rest):

| | |
|---|---|
| `build/sbwork.dsk` | The disc to work on: `RUN"DISC` asks which of the three programs to start (the SuperBasic editor, the tracker, the sprite editor), and there is 102K free. Parts 2, 3 and 4 are filmed on this one. |
| `build/sblesson.dsk` | The same with everything finished: `LAND.TIL`, `PIP.SPR`, `WORLD.MAP`, `SONG.MUS`, the game as `PIP.SB` and `PIP.BIN` (`RUN"PIP`), and `STEP1.SB` to `STEP8.SB`, the program as it stands after each step. Part 5 is filmed on this one, and it is the disc to give to the people who watch. |

A CPC 6128 or an emulator set up as one. In the SuperBasic editor: `f3`
loads a text, `f2` saves it, `f5` runs it, `f9` builds it to the disc as a
program of its own; `ESC` stops a program that runs.

The pictures, the map and the tune are also in the repository as text
([lesson/land.txt](lesson/land.txt), [lesson/pip.txt](lesson/pip.txt),
[lesson/world.txt](lesson/world.txt), [lesson/song.txt](lesson/song.txt))
and as images to put in the video: [lesson/land.png](lesson/land.png),
[lesson/pip.png](lesson/pip.png) and [lesson/world.png](lesson/world.png).

---

## Part 0. The game, played

**Do.** `RUN"PIP` on the lesson disc. Let the title stand for a moment (it
snows, the tune plays), press `SPACE`, walk right, take the present on the
ledge, go into the next room and fall down the hole.

**Say.**

- This is a whole game for a computer of 1984: a title, six rooms, a
  tune, things to find, things that hurt.
- Everything you see and hear was made on this machine, with three
  programs that are themselves written in SuperBasic.
- In the next forty minutes we make all of it, from an empty disc.

![The title](docs/img/lesson-title.png)

## Part 1. The plan

**Show** [lesson/world.png](lesson/world.png): the whole world in one
picture.

![The world](lesson/world.png)

**Say.**

- The world is six rooms, three across and two down. A room is one
  screen.
- Pip starts at the tree, top left. The star is bottom right.
- He cannot simply walk there. The way down is a hole in the field, and
  the way back up out of the cave is a stair of ledges, each too high to
  jump onto. The way on from the cave is a wall of ice.
- So the game has an order. Down the hole, left to the **boots**. With
  the boots he can jump out of the cave and climb to the top of the wall
  in the field, where the **candle** is. With the candle the ice melts,
  and the last room has the **star**.
- That is all a metroidvania is: a world you cross more than once, and
  each new thing you carry makes the old rooms larger.

| | left | middle | right |
|---|---|---|---|
| **above** | Home: the tree | The field: a hole, a wall with ice at its foot | The tower: the candle |
| **below** | The deep: the boots | The cave: ledges up to the hole, ice on the right | The grotto: the star |

What we will make, and with what:

| | With | File |
|---|---|---|
| 16 tiles of 8 by 16 pixels | the sprite editor | `LAND.TIL` |
| 11 sprites of the same size | the sprite editor | `PIP.SPR` |
| a map of 60 by 22 tiles | the map editor (`TAB` in the sprite editor) | `WORLD.MAP` |
| a tune of 8 bars | the tracker | `SONG.MUS` |
| a program of 360 lines | the SuperBasic editor | `PIP.SB`, built as `PIP.BIN` |

---

## Part 2. Pictures: the sprite editor

**Do.** `RUN"DISC` on the work disc, `3`.

Full instructions for the editor are in
[docs/SPRITES.md](docs/SPRITES.md); here is what the lesson uses.

### 2.1 A sheet of tiles

**Do.**

1. The editor starts with a picture of 16 by 16 pixels. `ESC`, `N` (a
   new sheet). Mode: `0` `RETURN`. Pixels wide: `8` `RETURN`. Lines high:
   `16` `RETURN`.
2. Three pens get another colour. `5`, then `I` seven times: the line
   under the grid says `ink 9`, a dark green. `7`, then `I` three times:
   `ink 11`, a blue for the ice. `X` four times, until the line says
   `Pen 11`, then `I` three times: `ink 12`, a dull yellow for the wood.

**Say.**

- Mode 0 is the CPC's mode of sixteen colours. Its pixels are twice as
  wide as they are high, so a picture of 8 by 16 is a square on the
  screen.
- A pen is a number from 0 to 15; which colour each pen has is ours to
  choose, from the CPC's 27. The file remembers the colours, and the game
  will take them from the file.
- Pen 0 is the background, and in a sprite it is the hole you see
  through.

### 2.2 The first tile: snow

The first picture stays empty: tile 0 is "nothing". Press `N` for the
second and draw the snow. (The editor counts pictures from 1, and says
`Pic 2/2`; a program counts them from 0, and so does this lesson: this is
tile 1.) In the grids here a digit is the pen, `A` to `F` are pens 10 to
15, and `.` is pen 0:

```
11111111
11111111
1F1111F1
F1F11F1F
CFCFFCFC
CCCCCCCC
C7CCCCCC
CCCCC7CC
CCCCCCCC
CC7CCCCC
CCCCCCC7
CCCCCCCC
C7CCC7CC
CCCCCCCC
CCC7CCCC
CCCCCCCC
```

**Do.** Choose pen 12 (pens 10 to 15 have no key of their own: `X` and
`Z` step through the pens, and go round at the ends) and press `F`: it
**fills**, here the whole empty picture, with dark blue. Pen `1`: the
white of the snow, two rows and the dots under them, with `SPACE` and the
cursor keys. Pen 15: the shadow where the snow ends. Pen `7`: the lighter
dots in the blue. `U` takes back the last thing done.

**Say.**

- The large grid is the picture with every pixel drawn big; the small
  one at the top right is the picture as it will be in the game.
- `F` fills, `U` undoes, `C` and `P` copy a picture into another, `M`
  mirrors it. That is most of what drawing sixteen tiles needs.

The other fourteen tiles are drawn the same way. All sixteen are in
[lesson/land.txt](lesson/land.txt), as grids like the one above, and here
they are side by side:

![The sixteen tiles](lesson/land.png)

| Tile | | Tile | |
|---|---|---|---|
| 0 | nothing | 8 | the star |
| 1 | snow | 9, 10 | the tree, top left and top right |
| 2 | ice bricks | 11, 12 | the tree, bottom left and bottom right |
| 3 | a block of ice | 13 | where a snowman starts (never drawn in the game) |
| 4 | wood | 14 | spikes of ice |
| 5 | a present | 15 | snowflakes, for the sky |
| 6 | the boots | | |
| 7 | the candle | | |

**The order matters**, and it is the one decision to explain: tiles 1 to
4 are the solid ones. The program will ask "is this tile from 1 to 4?"
and nothing more.

**Do.** `ESC`, `T` (save as tiles), `DEL` five times to rub out `SHEET`,
`LAND`, `RETURN`. The file is `LAND.TIL`.

### 2.3 A sheet of sprites: Pip

**Do.** `ESC`, `N`, and `RETURN` three times: a new sheet of the same
mode and size. The colours stay as they were set.

Pip, standing and looking to the right:

```
..1.....
...22...
..2222..
.222222.
.111111.
..EEEE..
..ECEC..
..EEEEE.
.444444.
E444444E
.BB33BB.
.444444.
..4444..
..2..2..
..2..2..
.AA.AA..
```

**Do.**

1. Draw him. Pen 2 is the red of his hat and his legs, 1 the white of
   its fur and its bobble, 14 (`E`) his face and hands, 12 (`C`) his
   eyes, 4 the green of his coat, 11 (`B`) his belt and 3 its buckle, 10
   (`A`) his shoes.
2. `N`: a second picture. `C` on the first and `P` on the second copies
   him; change the legs so that he strides. The same again for a third.
3. `RETURN`: the pictures are shown one after the other where the small
   one is. He walks. Any key stops it.
4. For the pictures that look left: copy each of the four into a new
   picture and press `M`, mirror.

The sheet when it is finished, eleven pictures:

![The eleven sprites](lesson/pip.png)

| Picture | | Picture | |
|---|---|---|---|
| 0 | Pip stands | 4 to 7 | the same four, looking left |
| 1, 2 | Pip walks | 8, 9 | a snowman, and the snowman leaning |
| 3 | Pip jumps | 10 | the star, for the top of the tree |

**Say.**

- Four pictures looking right, then the same four looking left: the
  program will add 4 to the number of the picture when Pip turns round.
  Putting the pictures in an order that the program can count in is half
  of making sprites.
- `RETURN` shows the animation before a line of the game is written.

**Do.** `ESC`, `S` (save as sprites), `DEL` five times, `PIP`, `RETURN`.
The file is `PIP.SPR`: the same pictures with a mask, so that the snow
shows round him.

![Pip in the sprite editor](docs/img/lesson-sprites.png)

**Here is one I made earlier.** Drawing all twenty-seven pictures takes an
evening. From here on the lesson uses the lesson disc, which has
`LAND.TIL` and `PIP.SPR` finished: `ESC` `L` `LAND` loads the one, `ESC`
`L` `PIP` the other.

---

## Part 3. The world: the map editor

**Do.** In the sprite editor, with the tiles loaded (`ESC` `L` `LAND`):
`TAB`. This is the map. `ESC`, `N`: columns `60` `RETURN`, rows `22`
`RETURN`.

**Say.**

- A map is a grid of cells, and in each cell the number of a tile. That
  is all: one byte for each cell.
- A tile is 8 pixels by 16 lines, so a screen holds 20 across and 11
  down. That is one room. Our world is three rooms across and two down:
  60 by 22.
- The editor shows one room's worth, and the map moves when the cursor
  leaves the screen.

**Do.** Lay out the first room, home:

1. `X` chooses the next tile, `Z` the one before; the tile that `SPACE`
   will put is shown at the bottom right. Choose tile 1, the snow, go to
   the bottom row (row 10) and put it along all twenty cells.
2. Tile 2, the bricks: down the left edge.
3. The tree is four tiles: 9 and 10 side by side in row 8, 11 and 12
   under them in row 9, at columns 4 and 5.
4. Wood (tile 4): one at column 12 of row 9, one at column 14 of row 8,
   three at columns 15 to 17 of row 7. A present (tile 5) above them.
5. A few snowflakes (tile 15) in the sky.
6. Walk the cursor off the right edge: the map moves along by half a
   screen, and there is the next room to fill. The line at the bottom
   says where the cursor is, `at 20,0` for the first cell of the field.

![Home, in the map editor](docs/img/lesson-map.png)

**Say**, while the rest of the world is shown ([lesson/world.png](lesson/world.png)):

- The rules of this world are few. Pip jumps a tile and a half high: a
  step of one tile he can climb, a ledge of two he cannot. With the boots
  he jumps nearly three tiles, and a ledge of two is a step.
- So everything he must not reach yet is two tiles up, or behind ice.
- The hole in the field's floor is two tiles wide and goes through the
  roof of the cave. Under it is a stair of ledges, each two tiles above
  the last: easy to fall down, impossible to climb without the boots.
- Tile 13, the snowman, is not scenery. It marks where the room's snowman
  starts; the program will take it out of the room and put a sprite
  there. The map is where the game's things are kept, not only its walls.

**Do.** `ESC`, `S`, `DEL` three times to rub out `MAP`, `WORLD`, `RETURN`:
the file is `WORLD.MAP`. On the lesson disc it is there finished: `ESC`
`L` `WORLD` in the map, after `ESC` `L` `LAND` in the pictures.

---

## Part 4. The tune: the tracker

**Do.** `RUN"DISC`, `2`. Full instructions are in
[docs/TRACKER.md](docs/TRACKER.md).

**Say.**

- Three voices, sixteen steps to a bar. A step is a note, or nothing, in
  which case the note before goes on sounding.
- The letter keys are notes, and only the notes of one scale, so nothing
  that is typed can sound wrong.

### 4.1 Eight bars, and the drums

**Do.**

1. `ESC`, `C`: the scale is now *Happy*, the major scale.
2. `ESC`, `B`, `8`, `RETURN`: the tune has eight bars.
3. `TAB`, `TAB`: the cursor is on voice 3. `ESC`, `R`: a drum beat.
4. `ESC`, `Y` copies the bar. Then seven times: `SHIFT` and cursor down
   (the next bar), `ESC`, `P` (paste). Every bar has the beat.
5. `CTRL` and cursor up: back at the first step. `TAB`: voice 1.

### 4.2 The melody

The sound is `2 Piano`, as the tracker starts. For each step of each bar:
the letter, or `·` for cursor down (an empty step), or `_` for `SPACE` (a
stop). After a note the cursor goes down by itself, and after the last
step of a bar to the next bar. (The dot here is not the `.` key: that one
changes the octave.)

```
Bar 1   D · D · G · D · A · S · D · · ·
Bar 2   F · F · H · F · S · D · F · · ·
Bar 3   G · G · K · G · D · G · H · G ·
Bar 4   D · S · A · S · D · · · · · _ ·
Bar 5   K · J · H · G · H · G · D · · ·
Bar 6   F · D · S · A · S · D · G · · ·
Bar 7   H · G · D · G · K · · · L · K ·
Bar 8   G · D · S · D · A · · · · · _ ·
```

**Do.** `COPY` plays it from the start; any key stops it.

### 4.3 The bass

**Do.** `CTRL` and cursor up, `TAB` (voice 2), `5` (the sound `5 Bass`),
`,` (the keys an octave lower). Then:

```
Bar 1   Z · · · B · · · Z · · · B · · ·
Bar 2   V · · · N · · · V · · · N · · ·
Bar 3   Z · · · B · · · Z · · · B · · ·
Bar 4   B · · · X · · · B · · · B · · ·
Bar 5   N · · · C · · · N · · · C · · ·
Bar 6   X · · · N · · · X · · · N · · ·
Bar 7   V · · · Z · · · B · · · B · · ·
Bar 8   Z · · · B · · · Z · · · _ · · ·
```

**Do.** `COPY` to hear all three. `ESC`, `S`, `DEL` four times to rub out
`TUNE`, `SONG`, `RETURN`: the file is `SONG.MUS`.

![The tune in the tracker](docs/img/lesson-tracker.png)

**Say.**

- The melody is on the beats and between them; the bass plays the first
  note of each half bar; the drums were one key.
- The file is 567 bytes. The game will load it and say `music`, and from
  then on it plays by itself, fifty times a second, whatever the game is
  doing.

---

## Part 5. The program

**Do.** `RUN"DISC`, `1`: the SuperBasic editor, on the lesson disc (the
four files must be on the disc the program runs from).

Each step below is a program that runs. Type what the step adds and press
`f5`; or `f3` and `STEP1.SB`, `STEP2.SB`, ... loads the program as it
stands after that step. `f2` saves under a name of your own.

What each step shows:

| Step | The game gets | The language shows |
|---|---|---|
| 1 | a title | comments, statements on a line, `mode` `ink` `border` `pen` `locate` `print`, a label, `gosub` and `return`, `while` |
| 2 | its pictures | `const`, arrays of bytes, `load`, `@` for an address, `for`, `tileset` `tile` `blitm` |
| 3 | its rooms | a procedure with variables of its own, loops inside loops, `drawmap`, `inkey$`, `if` on a line |
| 4 | Pip | the loop of a game: `frame` and `sprites`; `key` and `joy`; `sprite`; `time` |
| 5 | gravity | fixed-point numbers, a procedure with parameters, `mapget`, `if` over several lines, `and` `or` and the shifts |
| 6 | a world | rooms joined at their edges: nothing new in the language, only arithmetic |
| 7 | things to find | `on ... gosub`, strings, `after` (a timer), `sfx` and bytes of data, a `goto` that ends a subroutine |
| 8 | snowmen, and hearts | byte variables, `collide`, `spriteoff`, `chr$`, work spread over two turns |
| 9 | a beginning and an end | `music`, `rnd`, `plot`, `repeat`, arrays of numbers |

### Step 1. A title

```basic
' PIP AND THE STAR
' A Christmas game for the Amstrad CPC, written in SuperBasic.
' lesson.md tells how it is made, a step at a time.

mode 0 : border 0
ink 0, 0 : ink 1, 26 : ink 2, 6 : ink 3, 24 : ink 6, 20
gosub title
end

' --- the title

:title
  cls
  pen 3 : locate 3, 9 : print "PIP AND THE STAR";
  pen 1 : locate 3, 12 : print "A CHRISTMAS GAME";
  pen 6 : locate 4, 14 : print "IN SUPERBASIC";
  pen 2 : locate 5, 20 : print "PRESS SPACE";
  while inkey$ = "" : wend
  return
```

**Say.**

- A line that starts with `'` is a comment. `:` puts two statements on
  one line.
- There are no line numbers. A place in the program has a name: `:title`
  is a **label**, `gosub title` goes there and `return` comes back.
- `mode 0` is the screen mode; `ink 1, 26` says pen 1 is colour 26,
  white; `locate` moves the text cursor and `pen` chooses the pen that
  `print` writes in.
- `while inkey$ = "" : wend` waits for a key: `inkey$` is the key that
  was pressed, or nothing.

**Do.** `f5`. The compiler takes a second, and the title is there. A key
ends it.

### Step 2. The pictures come in

Under the comments at the top:

```basic
const TILE_COUNT = 16           ' the pictures in LAND.TIL
const TILE_SIZE = 64            ' each 4 screen bytes by 16 lines
const SPRITE_SIZE = 130         ' a masked picture of that size: 2 + 2 * 64
dim byte tiles(1048)            ' LAND.TIL: 16 * 64 bytes, and 25 that say what they are
dim byte pics(1454)             ' PIP.SPR: 11 * 130, and 25
```

The `ink` line goes, and the top of the program becomes:

```basic
mode 0 : border 0
gosub fetch
gosub title
gosub parade
end
```

And two subroutines more, after `title`:

```basic
' --- what is on the disc

:fetch
  pen 1 : locate 4, 12 : print "ONE MOMENT...";
  load "LAND.TIL", @tiles(0)
  load "PIP.SPR", @pics(0)
  ' The colours the pictures were drawn in are the last sixteen bytes of
  ' their file.
  for p = 0 to 15 : ink p, tiles(TILE_COUNT * TILE_SIZE + 9 + p) : next
  tileset @tiles(0), 4, 16
  return

' Step 2 only: every tile and every sprite, to look at.
:parade
  cls
  for i = 0 to TILE_COUNT - 1 : tile i, 2, i : next
  for i = 0 to 10
    blitm @pics(0) + i * SPRITE_SIZE, 8 + i * 12, 96
  next
  while inkey$ = "" : wend
  return
```

**Say.**

- `const` gives a number a name. The compiler puts the number wherever
  the name stands: it costs nothing when the program runs.
- `dim byte tiles(1048)` is an array of 1,049 bytes. A byte is a number
  from 0 to 255 and takes one byte of memory; a plain variable takes two.
- `load "LAND.TIL", @tiles(0)` reads a file into memory. `@tiles(0)` is
  the **address** of the array's first byte: where it is in memory.
- The colours: the sprite editor wrote the sixteen `ink` numbers at the
  end of its file, and the `for` loop takes them from there. The game now
  has the colours the pictures were drawn in, with no numbers typed.
- `tileset` says where the tiles are and how large: 4 screen bytes (8
  pixels of mode 0) by 16 lines. `tile i, 2, i` draws tile `i` in column
  `i` of row 2. `blitm` draws a masked picture at a pixel.
- `parade` is scaffolding. It is there to see that the files are right,
  and the next step takes it out.

**Do.** `f5`: after the title and a key, the sixteen tiles in a row and
the eleven sprites under them.

### Step 3. A room of the world

Four constants more, and two arrays:

```basic
const ROOM_W = 20               ' a room is 20 tiles across
const ROOM_H = 11               ' and 11 down
const WORLD_W = 60              ' the world is three rooms across
const WORLD_H = 22              ' and two down
```
```basic
dim byte world(1325)            ' WORLD.MAP: 60 * 22 cells, and 6
dim byte room(219)              ' the room that is on the screen: 20 * 11
```

In `fetch`, after the two files, a third:

```basic
  load "WORLD.MAP", @world(0)
```

`parade` goes, with its `gosub` and the `end` after it. In its place, a
procedure:

```basic
' --- the rooms

' The room rx, ry of the world goes to the screen. The world is one long
' row of cells; corner is where this room's first cell is in it.
proc show_room
  local c, r, t
  corner = ry * ROOM_H * WORLD_W + rx * ROOM_W
  for r = 0 to ROOM_H - 1
    for c = 0 to ROOM_W - 1
      t = world(corner + r * WORLD_W + c)
      ' Tile 13 is not drawn: it says where the room's snowman starts.
      if t = 13 then t = 0
      room(r * ROOM_W + c) = t
    next
  next
  drawmap @room(0), ROOM_W, ROOM_H
endproc
```

And, for this step only, a way to look at the six rooms, in place of
`gosub parade` and `end`:

```basic
' Step 3 only: the cursor keys go from room to room.
rx = 0 : ry = 0
:look
  show_room
  :look_key
  k$ = inkey$
  if k$ = "" then goto look_key
  k = asc(k$)
  if k = 242 and rx > 0 then rx = rx - 1
  if k = 243 and rx < 2 then rx = rx + 1
  if k = 240 and ry > 0 then ry = ry - 1
  if k = 241 and ry < 1 then ry = ry + 1
  goto look
```

**Say.**

- A **procedure** is a subroutine with a name that is called by writing
  the name, `show_room`, and with variables of its own: `local c, r, t`
  are this procedure's, and no `c` anywhere else in the program is
  touched.
- The world is 60 by 22 cells in one long row, 1,320 bytes. The cell at
  column `c` of row `r` is number `r * 60 + c`. A room is a window of 20
  by 11 on it, and `corner` is the number of the room's first cell.
- Two loops, one inside the other, copy the room's 220 cells into `room`,
  and `drawmap` draws them all and keeps the array as *the map*: from now
  on the program can ask what is in a cell.
- `if k = 242 and rx > 0 then rx = rx - 1`: an `if` on one line. 240 to
  243 are the cursor keys, as `inkey$` gives them.

**Do.** `f5`, a key, and then the cursor keys walk through the world, a
room at a time. `ESC` stops the program.

### Step 4. Pip

The room viewer goes. In its place, the loop of the game:

```basic
gosub new_game

' A turn of the game: fifty of them a second.
:turn
  frame : sprites
  gosub controls
  gosub walk
  gosub draw_pip
  goto turn
```

And after `show_room`, four subroutines:

```basic
' --- a new game

:new_game
  rx = 0 : ry = 0
  x = 64 : face = 0
  y = 144
  cls
  show_room
  return

' --- Pip

' What the player wants: dx is -1 for left and 1 for right, jmp is 1 to
' jump. O, P and SPACE, or a joystick. face says which way Pip looks: his
' pictures looking left are four after those looking right.
:controls
  dx = 0
  j = joy(0)
  if key(KEY_O) or (j and JOY_LEFT) then dx = -1 : face = 4
  if key(KEY_P) or (j and JOY_RIGHT) then dx = 1 : face = 0
  return

' A step to the side, if nothing is in the way.
:walk
  if dx = 0 then return
  nx = x + dx
  if nx < 0 or nx > 152 then return
  x = nx
  return

' Which picture of Pip: 0 standing, 1 and 2 walking, 3 in the air.
:draw_pip
  f = 0
  if dx then f = 1 + ((time >> 3) and 1)
  sprite 0, @pics(0) + (face + f) * SPRITE_SIZE, x, y
  return
```

**Say.**

- This is the shape of every game: a loop that goes round fifty times a
  second. `frame` waits for the screen to start a new picture; `sprites`
  draws the sprites, putting back what was behind each of them first.
- `key(KEY_O)` is true while the key O is down, and `joy(0)` is the
  joystick, as bits: `j and JOY_LEFT` is the bit for left. Not "was a
  key pressed", as `inkey$` says, but "is it down now": what a game
  wants.
- `sprite 0, picture, x, y`: sprite number 0 is this picture at this
  place. Nothing is drawn until `sprites`.
- Which picture? Pip's pictures lie one after the other in the array,
  each `SPRITE_SIZE` bytes. Picture number `face + f` is at
  `@pics(0) + (face + f) * SPRITE_SIZE`. `face` is 0 or 4: that is why
  the pictures looking left were put four after those looking right.
- `time` counts frames since the program started. `(time >> 3) and 1` is
  0 for eight frames and 1 for eight: his picture changes six times a
  second.

**Do.** `f5`: Pip walks left and right with `O` and `P` or the joystick,
through the tree and through the walls. Nothing stops him yet.

![Pip at home](docs/img/lesson-home.png)

### Step 5. Gravity

The loop gets one line more, after `gosub walk`:

```basic
  gosub fall
```

In `new_game`, the line `y = 144` becomes:

```basic
  y! = 144 : vy! = 0 : yi = 144
```

`controls` reads one key more:

```basic
:controls
  dx = 0
  jmp = 0
  j = joy(0)
  if key(KEY_O) or (j and JOY_LEFT) then dx = -1 : face = 4
  if key(KEY_P) or (j and JOY_RIGHT) then dx = 1 : face = 0
  if key(KEY_SPACE) or (j and JOY_FIRE) then jmp = 1
  return
```

`walk` now asks whether anything is in the way:

```basic
' A step to the side, if nothing is in the way.
:walk
  if dx = 0 then return
  nx = x + dx
  if nx < 0 or nx > 152 then return
  ' Pip is 8 pixels wide and 16 lines high: the side he walks towards must
  ' be free at his head and at his feet.
  edge = nx
  if dx > 0 then edge = nx + 7
  wall edge, yi : h = hit
  wall edge, yi + 15
  if h or hit then return
  x = nx
  return
```

New, after it, a procedure and a subroutine:

```basic
' Is the pixel px, py inside something solid? hit says. Tiles 1 to 4 are
' solid: snow, bricks, ice and wood.
proc wall(px, py)
  local c, r, t
  c = px >> 3 : r = py >> 4
  t = mapget(c, r)
  hit = t >= 1 and t <= 4
endproc

' Up and down. y! and vy! count sixteenths: where Pip is, and how fast he
' falls. Every turn he falls a quarter of a line faster.
:fall
  vy! = vy! + 0.25
  if vy! > 4 then vy! = 4
  if jmp and ground then vy! = -3.5
  y! = y! + vy!
  yi = y!
  if vy! < 0 then
    ' Going up: his head stops at a ceiling.
    wall x, yi : h = hit
    wall x + 7, yi
    if h or hit then y! = (yi and &FFF0) + 16 : vy! = 0
    ground = 0
  else
    ' Going down: his feet stop on the ground.
    wall x, yi + 16 : h = hit
    wall x + 7, yi + 16
    ground = h or hit
    if ground then y! = yi and &FFF0 : vy! = 0
  endif
  yi = y!
  return
```

And `draw_pip` knows a fourth picture, and draws at `yi`:

```basic
' Which picture of Pip: 0 standing, 1 and 2 walking, 3 in the air.
:draw_pip
  f = 0
  if dx then f = 1 + ((time >> 3) and 1)
  if ground = 0 then f = 3
  sprite 0, @pics(0) + (face + f) * SPRITE_SIZE, x, yi
  return
```

**Say.**

- `y!` is a **fixed-point** number: it counts sixteenths. `vy!` is how
  fast Pip falls, and every turn it grows by a quarter: 0.25, 0.5, 0.75
  of a line a frame. That is gravity, and it is why a jump is a curve.
  With whole numbers he would fall at one speed or not at all.
- `yi = y!` takes the whole part, for drawing and for asking the map.
- `wall` is a procedure with **parameters**: `wall edge, yi` asks about
  one pixel. `px >> 3` is `px` divided by 8, the column of the tile;
  `py >> 4` divided by 16, the row. `mapget` gives the tile there, and
  the solid ones are 1 to 4: this is where the order of the tiles pays.
- Pip is as large as a tile, so two questions are enough for each side
  of him: at his head and at his feet for a step to the side, at his
  left and his right for his feet and for his head.
- `yi and &FFF0` is `yi` with its last four bits gone: the nearest
  multiple of 16 below. Landing puts him exactly on top of the tile.
- An `if` with nothing after `then` goes over several lines, to `else`
  and `endif`.

**Do.** `f5`: Pip stands on the snow, is stopped by the wall, jumps with
`SPACE` (a tile and a half high), climbs the wooden steps to the present,
and cannot yet take it.

### Step 6. From room to room

In `walk`, the line `if nx < 0 or nx > 152 then return` goes, and in its
place:

```basic
  ' Off the edge of the screen is the room next door.
  if nx < 0 then
    if rx = 0 then return
    rx = rx - 1 : x = 152
    show_room
    return
  endif
  if nx > 152 then
    if rx = 2 then return
    rx = rx + 1 : x = 0
    show_room
    return
  endif
```

At the end of `fall`, before its `return`:

```basic
  ' Out of the top of the screen is the room above, out of the bottom the
  ' room below.
  if yi < -8 and ry > 0 then
    ry = ry - 1 : y! = y! + 176 : yi = y!
    show_room
  endif
  if yi > 168 and ry < 1 then
    ry = ry + 1 : y! = y! - 176 : yi = y!
    show_room
  endif
  return
```

And in `show_room`, before `drawmap`:

```basic
  ' The sprites come off the old room before the new one is drawn: SPRITES
  ' would put back what was under them there.
  spriteoff 0 : spriteoff 1 : sprites
```

**Say.**

- This step has hardly anything new of the language in it. It is twenty
  lines of arithmetic, and it turns six pictures into a world.
- `sprites` takes each sprite off the screen by putting back what was
  under it, and then draws it again. When the room changes, what was
  under Pip is a piece of the old room: so before the new room is drawn,
  `spriteoff` and `sprites` take the sprites off the old one. Sprite 1 is
  the snowman of step 8; turning off a sprite that is not on does
  nothing.
- Off the right edge: the room number goes up by one, Pip is put at the
  left edge, and the room is drawn. A room is 176 lines high, so falling
  out of the bottom takes 176 from `y!` and adds one to `ry`.
- He still has the speed he fell with. Falling down the hole in the
  field, he comes into the cave falling.

**Do.** `f5`: go right, over the wooden steps, into the field; fall down
the hole, land on the stair of ledges in the cave, walk off it to the
floor. Try to jump back up: the ledges are too high. Walk left into the deep.

![The field](docs/img/lesson-field.png)

### Step 7. Things to find

One string, with the other arrays:

```basic
dim blank$ * 19                 ' spaces, to wipe a line with
```

In the loop, after `gosub fall`:

```basic
  gosub things
```

`fetch` counts the presents before it returns:

```basic
  blank$ = "                   "
  ' How many presents are there to find? Tile 5 is a present.
  total = 0
  for i = 0 to WORLD_W * WORLD_H - 1
    if world(i) = 5 then total = total + 1
  next
```

`new_game` starts with nothing, and draws the line under the room:

```basic
:new_game
  gifts = 0 : boots = 0 : candle = 0
  rx = 0 : ry = 0
  x = 64 : face = 0
  y! = 144 : vy! = 0 : yi = 144
  cls
  show_room
  gosub status
  return
```

`wall` melts ice:

```basic
' Is the pixel px, py inside something solid? hit says. Tiles 1 to 4 are
' solid: snow, bricks, ice and wood.
proc wall(px, py)
  local c, r, t
  c = px >> 3 : r = py >> 4
  t = mapget(c, r)
  hit = t >= 1 and t <= 4
  ' With the candle, ice melts at a touch.
  if t = 3 and candle then
    tile c, r, 0
    world(corner + r * WORLD_W + c) = 0
    sfx 2, @melt_sound
    hit = 0
  endif
endproc
```

In `fall`, the line `if jmp and ground then vy! = -3.5` becomes:

```basic
  if jmp and ground then
    vy! = -3.5
    if boots then vy! = -4.75
    sfx 2, @jump_sound
  endif
```

And all of this is new, after `draw_pip`:

```basic
' --- things to find

' What is in the cell Pip's middle is in?
:things
  c = (x + 4) >> 3 : r = (yi + 8) >> 4
  t = mapget(c, r)
  if t >= 5 and t <= 7 then on t - 4 gosub gift, new_boots, new_candle
  return

' What was in the cell c, r is gone: from the screen and the room (TILE
' does both), and from the world, so that it is still gone when Pip comes
' back.
:take
  ' Pip comes off the screen first: what SPRITES keeps of what is under him
  ' has the thing he takes in it, and would put it back.
  spriteoff 0 : sprites
  tile c, r, 0
  world(corner + r * WORLD_W + c) = 0
  return

:gift
  gosub take
  gifts = gifts + 1
  sfx 2, @gift_sound
  goto status

:new_boots
  gosub take
  boots = 1
  say "BOOTS: JUMP HIGHER"
  goto status

:new_candle
  gosub take
  candle = 1
  say "A CANDLE MELTS ICE"
  goto status

' The line under the room: hearts, presents, and what Pip carries.
:status
  pen 1 : locate 5, 23 : print "GIFTS "; gifts; "/"; total;
  if boots then tile 16, 11, 6
  if candle then tile 17, 11, 7
  return

' A message on the bottom line. It is wiped three seconds later.
proc say(t$)
  pen 3 : locate 1, 25 : print t$; left$(blank$, 19 - len(t$));
  after 150 gosub hush
endproc

:hush
  locate 1, 25 : print blank$;
  return

' --- sounds: a stream of bytes each, as docs/SOUND.md has them

:jump_sound
  bytes &A3, 1, &8C, &A2, &F4, &FF, 49, 5, &FF
:gift_sound
  bytes &A3, 2, &8E, 61, 1, 68, 2, &FF
:melt_sound
  bytes &A3, 1, &8D, &A0, &84, 73, 4, &FF
```

**Say.**

- `on t - 4 gosub gift, new_boots, new_candle`: a `gosub` that chooses.
  If `t - 4` is 1 it goes to the first label, 2 the second, 3 the third.
  Tile 5 is a present, 6 the boots, 7 the candle.
- `spriteoff 0 : sprites` takes Pip off the screen for a moment: what
  `sprites` keeps of what is under him has the present in it, and would
  put it back when he moves. `draw_pip` puts him on again in the same
  turn.
- `tile c, r, 0` draws tile 0 in the cell, and puts 0 in the map as
  well. The line after it puts 0 in the *world*: that is what makes a
  present stay taken when Pip leaves the room and comes back.
- The boots are one line: `if boots then vy! = -4.75`. The candle is one
  `if` in `wall`. The whole of the game's design, the order the rooms
  can be done in, comes down to these two lines and to where the ledges
  and the ice were put in the map.
- `goto status` at the end of a subroutine: `status` ends with `return`,
  and that `return` does for both.
- `say "BOOTS: JUMP HIGHER"`: a procedure that takes a **string**.
  `left$(blank$, 19 - len(t$))` is as many spaces as fill the line.
  `dim blank$ * 19` gives the string room for 19 characters, and that
  is all the memory it will ever take.
- `after 150 gosub hush` is a **timer**: in 150 frames, three seconds,
  `hush` is called once, and wipes the message. The program does not
  wait; the game goes on.
- A sound effect is a few **bytes** after a label, and `sfx 2, @jump_sound`
  plays them on channel 2. The bytes say: one frame to a step, a volume,
  a slide upwards, a note, how long, the end.
- The line under the room shows what Pip carries with `tile`, in the row
  below the map: the same pictures, used as a display.

**Do.** `f5`: the present at home is taken, and the count goes up. Down
the hole, left into the deep, over the spikes (they do nothing yet), up
the steps to the boots: the message, the boot under the room, and a jump
of nearly three tiles. Back in the cave, climb the stair: `SPACE` beside
a ledge, and steer onto it once he is above it.

![The cave](docs/img/lesson-cave.png)

### Step 8. The snowmen, and three hearts

With the arrays:

```basic
byte hearts, hurt, over, foe, safe
```

The top of the program, as it now is:

```basic
mode 0 : border 0
gosub fetch
:again
gosub title
gosub new_game

' A turn of the game: fifty of them a second.
:turn
  frame : sprites
  gosub controls
  gosub walk
  gosub fall
  ' A turn must fit in a frame: the snowman takes his step in one turn,
  ' and what Pip touches is looked at in the next.
  if turns and 1 then gosub snowman else gosub things
  gosub draw_pip
  turns = turns + 1
  if hurt then hurt = hurt - 1
  if over = 0 then goto turn
  gosub the_end
  goto again
```

`show_room` finds the room's snowman:

```basic
proc show_room
  local c, r, t
  corner = ry * ROOM_H * WORLD_W + rx * ROOM_W
  foe = 0
  for r = 0 to ROOM_H - 1
    for c = 0 to ROOM_W - 1
      t = world(corner + r * WORLD_W + c)
      ' Tile 13 is not drawn: it says where the room's snowman starts.
      if t = 13 then foe = 1 : fx = c * 8 : fy = r * 16 : fd = 1 : t = 0
      room(r * ROOM_W + c) = t
    next
  next
  ' The sprites come off the old room before the new one is drawn: SPRITES
  ' would put back what was under them there.
  spriteoff 0 : spriteoff 1 : sprites
  drawmap @room(0), ROOM_W, ROOM_H
  safe = 0
  if foe then sprite 1, @pics(0) + 8 * SPRITE_SIZE, fx, fy else spriteoff 1
endproc
```

`new_game` has one line more, at its start:

```basic
  hearts = 3 : hurt = 0 : over = 0
```

`fall`, before its `return`:

```basic
  ' The first ground he stands on in a room is where he comes back to.
  if ground and safe = 0 then homex = x : homey = yi : safe = 1
```

`draw_pip`:

```basic
:draw_pip
  f = 0
  if dx then f = 1 + ((time >> 3) and 1)
  if ground = 0 then f = 3
  ' For two seconds after he is hurt he flickers.
  if hurt and (turns and 2) then spriteoff 0 : return
  sprite 0, @pics(0) + (face + f) * SPRITE_SIZE, x, yi
  return
```

`things` has two lines more:

```basic
:things
  c = (x + 4) >> 3 : r = (yi + 8) >> 4
  t = mapget(c, r)
  if t >= 5 and t <= 7 then on t - 4 gosub gift, new_boots, new_candle
  if t = 14 then gosub ouch
  if foe and hurt = 0 then if collide(0, 1) then gosub ouch
  return
```

`status` draws the hearts first:

```basic
:status
  pen 2 : locate 1, 23
  for i = 1 to 3
    if i <= hearts then print chr$(228); else print " ";
  next
  pen 1 : locate 5, 23 : print "GIFTS "; gifts; "/"; total;
  if boots then tile 16, 11, 6
  if candle then tile 17, 11, 7
  return
```

And new, before the sounds (with one sound more at the very end):

```basic
' --- the snowmen

' A room has one snowman or none. He takes a step every other turn, until
' something is in his way or the ground ends, and then turns round.
:snowman
  if foe = 0 then return
  t = mapget((fx + 4 + fd * 5) >> 3, fy >> 4)
  u = mapget((fx + 4 + fd * 5) >> 3, (fy >> 4) + 1)
  if (t >= 1 and t <= 4) or u < 1 or u > 4 then fd = -fd else fx = fx + fd
  sprite 1, @pics(0) + (8 + ((turns >> 4) and 1)) * SPRITE_SIZE, fx, fy
  return
```
```basic
' A snowman or the spikes: a heart is lost, and Pip is back where he came
' into the room.
:ouch
  if hurt then return
  hearts = hearts - 1
  hurt = 100
  sfx 2, @ouch_sound
  x = homex : y! = homey : yi = homey : vy! = 0
  if hearts = 0 then over = 1 : say "NO HEARTS LEFT"
  goto status
```
```basic
' The game is over, one way or the other. A key, and it starts again.
:the_end
  frame : sprites
  after 0 gosub hush
  pause 100
  while inkey$ <> "" : wend
  while inkey$ = "" : wend
  spriteoff 0 : spriteoff 1
  sprites
  return
```
```basic
:ouch_sound
  bytes &A3, 2, &8F, &A2, 24, 0, 37, 6, &FF
```

**Say.**

- `byte hearts, hurt, over, foe, safe`: variables of one byte. They are
  small numbers, and a Z80 works twice as fast with bytes.
- The snowman is in the map: tile 13. `show_room` takes it out of the
  room as it copies it, and remembers where it was. The map editor is
  the level editor: to move a snowman, move a tile.
- He walks until something is in front of him or the ground ends:
  two questions to the map, with `mapget` inside the arithmetic.
- `collide(0, 1)` is true when sprites 0 and 1 touch.
- `hurt` is 100 after a blow and counts down by one a turn: two seconds
  in which nothing can hurt Pip again, and in which he flickers:
  `spriteoff 0` on two turns of every four.
- `chr$(228)` is the heart: a character of the CPC's own.
- **The line to dwell on** is `if turns and 1 then gosub snowman else
  gosub things`. A turn has to fit in a frame, a fiftieth of a second,
  or the game slows down. So the work is shared out: on odd turns the
  snowman takes his step, on even turns the game looks at what Pip
  touches. Nobody can see it, and every turn is shorter.
- `over` is 0 while the game goes on. When it is not, the loop ends, and
  `goto again` starts from the title.

**Do.** `f5`: the field has a snowman, beyond the hole. Jump the hole and
walk into him: a heart goes, Pip is back where he came in and flickers.
The next time, jump over him. Lose three hearts:
`NO HEARTS LEFT`, a key, the title.

### Step 9. A beginning and an end

Three arrays more:

```basic
dim byte first(1319)            ' the world as it was, for the next game
dim byte song(1023)             ' SONG.MUS
dim flx(19), fly(19)            ' twenty flakes of snow
```

The title, with snow and the tune:

```basic
' --- the title

:title
  cls
  music @song(0)
  pen 3 : locate 3, 9 : print "PIP AND THE STAR";
  pen 1 : locate 3, 12 : print "A CHRISTMAS GAME";
  pen 6 : locate 4, 14 : print "IN SUPERBASIC";
  pen 2 : locate 5, 20 : print "PRESS SPACE";
  blitm @pics(0), 76, 124
  ' Snow: twenty flakes fall down the top of the screen, for as long as
  ' nobody presses SPACE or fire.
  for i = 0 to 19 : flx(i) = rnd(160) : fly(i) = rnd(56) : next
  repeat
    frame
    for i = 0 to 19
      plot flx(i), fly(i), 0
      fly(i) = fly(i) + 1
      if fly(i) > 55 then fly(i) = 0 : flx(i) = rnd(160)
      plot flx(i), fly(i), 1
    next
  until key(KEY_SPACE) or (joy(0) and JOY_FIRE)
  return
```

`fetch` loads the tune, and keeps a copy of the world:

```basic
:fetch
  pen 1 : locate 4, 12 : print "ONE MOMENT...";
  load "LAND.TIL", @tiles(0)
  load "PIP.SPR", @pics(0)
  load "WORLD.MAP", @world(0)
  load "SONG.MUS", @song(0)
  ' The colours the pictures were drawn in are the last sixteen bytes of
  ' their file.
  for p = 0 to 15 : ink p, tiles(TILE_COUNT * TILE_SIZE + 9 + p) : next
  tileset @tiles(0), 4, 16
  blank$ = "                   "
  ' How many presents are there to find? Tile 5 is a present.
  total = 0
  for i = 0 to WORLD_W * WORLD_H - 1
    first(i) = world(i)
    if world(i) = 5 then total = total + 1
  next
  return
```

`new_game` puts the world back:

```basic
:new_game
  for i = 0 to WORLD_W * WORLD_H - 1 : world(i) = first(i) : next
  star = 0
  spriteoff 2
  hearts = 3 : hurt = 0 : over = 0
  gifts = 0 : boots = 0 : candle = 0
  rx = 0 : ry = 0
  x = 64 : face = 0
  y! = 144 : vy! = 0 : yi = 144
  cls
  show_room
  gosub status
  return
```

`things` knows the star and the tree:

```basic
:things
  c = (x + 4) >> 3 : r = (yi + 8) >> 4
  t = mapget(c, r)
  if t >= 5 and t <= 7 then on t - 4 gosub gift, new_boots, new_candle
  if t = 8 then gosub new_star
  if t >= 9 and t <= 12 then gosub tree
  if t = 14 then gosub ouch
  if foe and hurt = 0 then if collide(0, 1) then gosub ouch
  return
```
```basic
:new_star
  gosub take
  star = 1
  say "THE STAR! NOW HOME"
  goto status
```
```basic
' Home, with the star: it goes on top of the tree, and that is the end.
:tree
  if star = 0 then return
  sprite 2, @pics(0) + 10 * SPRITE_SIZE, 36, 119
  say "MERRY CHRISTMAS!"
  sfx 2, @win_sound
  over = 2
  return
```

`status` shows the star, in one line more before its `return`:

```basic
  if star then tile 18, 11, 8
```

`the_end` turns off the star's sprite and stops the tune:

```basic
:the_end
  frame : sprites
  after 0 gosub hush
  pause 100
  while inkey$ <> "" : wend
  while inkey$ = "" : wend
  spriteoff 0 : spriteoff 1
  spriteoff 2
  sprites
  music 0
  return
```

And the fanfare is the last thing in the program:

```basic
:win_sound
  bytes &A3, 4, &8F, 49, 1, 53, 1, 56, 1, 61, 3, &FF
```

**Say.**

- `music @song(0)`: the tune the tracker saved, loaded like any other
  file. It plays from then on by itself, round and round, and the sound
  effects play over it.
- `dim flx(19), fly(19)` are two arrays of twenty numbers: where each
  flake of snow is. `rnd(160)` is a random number from 0 to 159. Every
  frame each flake is rubbed out with `plot x, y, 0`, moved down a line
  and drawn again in pen 1.
- `repeat ... until`: a loop that asks at its end. It snows until
  `SPACE` or fire.
- The collected presents were written into the world, so a new game
  needs the world as it was: `fetch` keeps a copy, and `new_game` copies
  it back. 1,320 bytes, twice.
- The end is a sprite: the star, picture 10, on top of the tree. Then
  the loop ends as it does when the hearts run out, with `over` at 2
  instead of 1.

**Do.** `f5`: it snows on the title and the tune plays. This is the game.

---

## Part 6. Building it, and playing it through

**Do.** `f2` and the name `PIP.SB` saves the text. `f9`, and the name
`PIP`: the compiler writes `PIP.BIN`, 10K, a program that starts from
BASIC with no editor in sight. Reset the machine (`CTRL`, `SHIFT` and
`ESC` together) and type:

```
RUN"PIP
```

**Say.**

- `f5` compiles with checks in the program: an array used past its end
  stops with a message and the line. `f9` leaves them out, and the file
  has only the parts of SuperBasic's library that this program uses.
- The whole game is 11K on the disc, and 7K of files beside it: the
  pictures, the map and the tune.

**The way through the game**, to play on camera. A program plays exactly
this in the tests, and ends with all seven presents and three hearts.

1. **Home.** Right, up the three wooden steps for the present, on to the
   right.
2. **The field.** Take the present, walk into the hole.
3. **The cave.** Walk right off each ledge, down the stair. Wait on the
   last ledge until the snowman has passed under it to the right, then
   drop off its left end, take the present, and go left.
4. **The deep.** Jump the spikes (a present hangs over them), up the six
   steps to the **boots**. Back down, over the spikes, right.
5. **The cave again.** Jump over the snowman as he comes. Stand right of
   the lowest ledge, jump straight up, and steer left onto it once Pip's
   feet are above it; the same for each ledge, up to the roof and out.
6. **The field.** Jump the hole, jump over the snowman, up the three
   ledges at the right to the top of the wall, and walk off it to the
   right.
7. **The tower.** Jump to the ledge on the right, walk off it onto the
   ledge with the **candle**. Wait until the snowman is to the right,
   drop down, take the present, and walk left: the ice melts.
8. **The field.** Jump over the snowman, take the present, down the hole.
9. **The cave.** Down the stair, and right: the ice melts.
10. **The grotto.** Over the spikes, up three ledges to the **star**. Drop
    down at the right for the last present. Jump over the snowman, over
    the spikes, left.
11. **The cave**, up the stair. **The field**, left. **Home**: over the
    wooden step, and to the tree.

**Say**, to close.

- 360 lines of program. Sixteen tiles, eleven sprites, 1,320 cells of
  map, 53 notes of melody.
- Change the map and it is another game: the program does not know where
  the ledges are. Draw other tiles, and it is another season.
- All of it is on the disc, and all of it was made on the machine it
  runs on.

---

## Changing the game

Things to try, in the order of how much they ask:

- **Another world.** Load `LAND` and then `WORLD` in the sprite editor,
  move ledges, add presents (the program counts them), add a snowman to a
  room that has none. One snowman to a room: the program looks for one.
- **Other pictures.** As long as tiles 1 to 4 are the solid ones and the
  pictures keep their numbers, anything can be drawn.
- **Another tune.** Any tune of the tracker's, saved as `SONG`.
- **A harder game.** `hurt = 100` is how long Pip is safe after a blow;
  `-3.5` and `-4.75` are his two jumps; the snowman steps on odd turns
  and could step on every one.
- **A larger world.** `WORLD_W`, `WORLD_H`, the sizes of `world` and
  `first`, and the two places that say which rooms are the last (`rx = 2`,
  `ry < 1`).

## What was tested, and what was not

- **In the Z80 emulator of the tests** (`make test`): each of the nine
  steps compiles, runs and does what its part of this lesson says. A
  player written in the tests plays the finished game from the title to
  the star on the tree: every present, the boots, the candle, the star,
  three hearts left, in 3,618 frames (72 seconds). The same tests show
  that the cave cannot be climbed without the boots and that the ice does
  not melt without the candle. The code blocks of this file are checked
  against the step programs, line for line; the keys of Part 4, typed into
  the tracker, save `SONG.MUS` byte for byte; and the ink changes of Part
  2 give the colours of the files.
- **In Caprice32**: the game starts from the disc and the screenshots of
  this file were taken there; the sprite editor, the map editor and the
  tracker open the lesson's files. A build of the game that plays by
  itself beside the field's snowman took 1,531 frames for 1,500 turns,
  with one room drawn and two presents taken on the way: a turn fits in a
  frame, and drawing a room or printing the line under it takes a few.
- **Not tested.** Nobody has played the game with their own hands, so
  how it *feels* (the jump, the speed of the snowmen, whether the stair in
  the cave is fair) is not known. Nobody has followed the lesson on a
  machine from its first line to its last. The sounds were not listened
  to. Nothing ran on a real CPC.
