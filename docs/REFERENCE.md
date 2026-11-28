# Command reference

Every statement, function and operator of SuperBasic, in the order of the
alphabet, with the names and numbers a program needs beside it. It is for
looking things up: [GUIDE.md](GUIDE.md) is where to start, and
[LANGUAGE.md](LANGUAGE.md) says everything exactly.

`[ ]` marks what may be left out, `...` what may repeat. Coordinates are in
pixels of the screen mode, `x` from the left and `y` from the top. A
*picture*, a *map*, a *stream* or a *tune* is given as `@label`, the place
in the program where its data is.

`make test` looks for every keyword of the language on this page and
compiles every example of it with both compilers
([tests/test_reference.py](../tests/test_reference.py)).

## The screen

| `mode` | Pixels | Pens | Characters | A byte of screen is |
|---|---|---|---|---|
| 0 | 160 × 200 | 16 | 20 × 25 | 2 pixels |
| 1 | 320 × 200 | 4 | 40 × 25 | 4 pixels |
| 2 | 640 × 200 | 2 | 80 × 25 | 8 pixels |

A *pen* is a number in a picture or a statement; `ink` says which of the
27 colours a pen shows.

| | | | | | |
|---|---|---|---|---|---|
| 0 Black | 1 Blue | 2 Bright blue | 3 Red | 4 Magenta | 5 Mauve |
| 6 Bright red | 7 Purple | 8 Bright magenta | 9 Green | 10 Cyan | 11 Sky blue |
| 12 Yellow | 13 White | 14 Pastel blue | 15 Orange | 16 Pink | 17 Pastel magenta |
| 18 Bright green | 19 Sea green | 20 Bright cyan | 21 Lime | 22 Pastel green | 23 Pastel cyan |
| 24 Bright yellow | 25 Pastel yellow | 26 Bright white | | | |

## Variables

| Written | Is | Holds |
|---|---|---|
| `x`, `x%` | A whole number | −32768 to 32767 |
| `x!` | A fixed-point number | −2048 to 2047.9375, in sixteenths |
| `x$` | A string | Up to 40 characters, or the capacity `dim` gave it |
| declared with `byte` | A byte | 0 to 255 |

A variable is zero (a string empty) when the program starts, and needs a
declaration only if it is a byte or an array. `x`, `x!` and `x$` are three
different variables. A number is written `123`, `&FF` (hexadecimal),
`&X1010` (binary) or `1.5`.

## Statements

| Statement | |
|---|---|
| `after n gosub name` | The subroutine `name` is called once, `n` frames from now. `after 0 gosub name` takes that back. See `every`. |
| `bank from, address, to, address2, length` | Copies `length` bytes from one bank of memory to another. Bank 0 is the memory of the program; 1 to 4 are the second 64K of a CPC 6128, 16K each, and more with a memory expansion. An address in a bank counts from 0 (or from `&4000`, where a bank is seen), and no more is copied than is left of the bank from there. Not banks 1 to 4 in a program run with `f5`, nor a bank the machine has not got: the editor lives there. |
| `blit picture, x, y` | Draws a picture, covering what is there. Its left edge goes on a whole byte of the screen. |
| `blitm picture, x, y` | Draws a masked picture (made with `pixelsm`): its holes show the screen. Given a set made by `preshift`, it draws at the pixel `x`, not at the byte `x` falls in. |
| `blitx picture, x, y` | Draws a picture with XOR: drawn twice in one place, it is gone. |
| `border colour [, colour2]` | The colour round the screen; two colours flash. |
| `byte a, b, ...` | Declares byte variables. Faster than whole numbers: use them for counters and for cells of a map. |
| `bytes b, ...` | Those bytes, in the program where the line stands. Reached through a label. |
| `call address` | Calls machine code, which comes back with `RET`. |
| `cls` | Clears the screen to the paper colour: with `flip`, the screen that is drawn on. |
| `const NAME = expression` | A name for a number known when compiling. Costs nothing when the program runs. |
| `data item, ...` | Numbers and strings for `read`. |
| `dim a(n), b(n, m)` | Arrays of whole numbers, `a(0)` to `a(n)`. With `!` at the name, of fixed-point numbers. |
| `dim byte a(n), b(n, m)` | Arrays of bytes. |
| `dim a$ * n` | A string that holds up to `n` characters (1 to 255). |
| `dim a$(n) [* c]` | An array of strings, each of up to `c` characters (40 without). One dimension. |
| `dpoke address, value` | Stores 16 bits, the low byte first. |
| `drawmap map, columns, rows` | Draws a whole map of tiles, one byte for each cell, and keeps it as the map. |
| `else` | See `if`. |
| `elseif condition then` | See `if`. |
| `end` | Stops the program. |
| `endif` | See `if`. |
| `endproc` | See `proc`. |
| `env n, attack, decay, sustain, release` | Sets envelope `n` (1 to 7): frames up to full volume, frames down to the level `sustain` (0 to 15), frames to silence at the end of a note. |
| `every n gosub name` | The subroutine `name` is called every `n` frames, from `frame`. `every 0 gosub name` stops it. Eight timers at most. |
| `exit for`, `exit while`, `exit repeat` | Leaves the innermost loop of that kind. |
| `fill x, y, w, h, pen` | A filled rectangle, `w` pixels across and `h` lines down. |
| `flip` | Shows what was drawn, and draws from now on on the other of two screens: nothing is seen half done. The first `flip` makes the second screen a copy of the first. A program with `flip` must end below `&4000`, where the second screen is: about 7K of code. Its variables are put above it. |
| `for v = first to last [step c]` | A loop that counts; ends with `next`. The step is a constant, 1 if left out. |
| `frame` | Waits for the next frame: with one `frame` in it, a loop goes round 50 times a second. |
| `gosub name` | Goes on from the label; `return` comes back. |
| `goto name` | Goes on from the label. |
| `if condition then statements [else statements]` | On one line. With nothing after `then`, a block: lines, then `elseif condition then`, `else`, and `endif` to close it. |
| `incbin "FILE.EXT"` | The contents of a file of the disc, in the program where the line stands. |
| `include "FILE.SB"` | The lines of that file of the disc are compiled here, as if they were in the text. Alone on its line; not in a file that is itself included. A mistake in the file is reported at this line. |
| `ink pen, colour [, colour2]` | The colour (0 to 26) of a pen; two colours flash. |
| `inline b, ...` | Machine code as bytes, run where it stands. |
| `[let] v = expression` | Puts a value in a variable or in an element of an array. `let` may be left out, and always is. |
| `line x1, y1, x2, y2, pen` | A line, both ends drawn. Slow: not for every frame. |
| `load name$, address` | Reads a whole file of the disc into memory from `address` on. |
| `local a, b$, ...` | In a procedure: variables of its own. Also `local byte ...` and `local dim ...`. |
| `locate column, row` | Moves the text cursor; both count from 1. |
| `mode n` | Screen mode 0, 1 or 2; clears the screen. |
| `music tune` | Plays a tune, round and round, while the program does other things. `music 0` stops it. |
| `next [v]` | Ends a `for` loop. |
| `on e goto n1, n2, ...` | To the first label if `e` is 1, the second if 2, and so on; otherwise to the next statement. Also `on e gosub ...`. |
| `paper n` | The pen behind the text that follows. |
| `pause n` | Waits `n` frames. |
| `pen n` | The pen of the text that follows. |
| `pixels mode, "row", ...` | Rows of a picture as text: a digit (`0` to `F`) is a pen, `.` is pen 0. |
| `pixelsm mode, "row", ...` | Rows of a masked picture: `.` is a hole. For sprites and `blitm`. |
| `plot x, y, pen` | One pixel. |
| `poke address, value` | Stores a byte. |
| `preshift picture, room` | Makes at `room` a set of the masked `picture`: the picture at every pixel of a byte, for `sprite` and `blitm` to draw at any `x`. `room` needs 3 bytes and, for each pixel of a byte in this mode, 2 + 2 × (bytes across + 1) × lines. |
| `print [item] [; item] ... [;]` | Prints numbers and strings one after the other. A `;` at the end keeps the cursor on the line. Slow: not for every frame. |
| `proc name[(parameters)]` | Begins a procedure, which ends at `endproc`. It is called by its name: `name a, b`. |
| `randomize [seed]` | Starts the random numbers from `seed`, or from the clock. |
| `read v, ...` | Takes the next items of the `data` lines. |
| `rem text` | A comment. So is everything after `'`. |
| `repeat` | A loop that ends with `until condition`, and goes round once at least. |
| `restore [name]` | The next `read` takes the first item after the label, or the first of all. |
| `return` | Back from a `gosub`, or out of a procedure. |
| `save name$, address, length` | Writes memory to the disc as a file. |
| `scroll across, down` | Moves the whole screen by characters and rows, from the next frame on. The program draws what comes in at the edge. |
| `sfx channel, stream` | A sound effect on channel 1, 2 or 3, over the music. `sfx channel, 0` stops it. |
| `sound channel, period, volume [, frames]` | A tone of 62500 / `period` Hz at volume 0 to 15, for so many frames or until the next. |
| `sprite n, picture, x, y` | Sprite `n` (0 to 15) is this masked picture at this place, or the one of a set made by `preshift` that stands at the pixel `x`. Drawn by `sprites`. |
| `spriteoff n` | Sprite `n` is no longer drawn. |
| `sprites` | Takes every sprite off the screen and draws it where it now is. Once a frame, straight after `frame`. |
| `step` | See `for`. |
| `then` | See `if`. |
| `tile column, row, n` | Draws tile `n` in a cell of the screen. |
| `tileset pictures, w, h` | Where the tile pictures are, and their size in bytes of screen and in lines. |
| `to` | See `for`. |
| `until condition` | See `repeat`. |
| `wend` | See `while`. |
| `while condition` | A loop that ends with `wend`, and may not go round at all. |
| `words w, ...` | 16-bit numbers, in the program where the line stands. One may be `@label`. |

A line may begin with a label, `:name`, and holds one statement or several
with `:` between them.

## Functions

| Function | Gives |
|---|---|
| `abs(x)` | `x` without its sign |
| `asc(s$)` | The code of the first character; 0 for an empty string |
| `chr$(n)` | The character with code `n` |
| `collide(a, b)` | True if sprites `a` and `b` are both on and their pictures overlap |
| `cos(a)`, `cos(a, r)` | The cosine of an angle, a full turn being 256; with `r`, `r` times it |
| `dpeek(address)` | The 16 bits stored there |
| `hex$(n [, digits])` | `n` in hexadecimal |
| `inkey$` | The character of a key that was pressed, or an empty string |
| `int(x!)` | The whole part of a fixed-point number, rounded down |
| `joy(n)` | Joystick 0 or 1, as bits: see the names below |
| `key(n)` | True while key `n` is down |
| `left$(s$, n)` | The first `n` characters |
| `len(s$)` | How many characters |
| `mapget(column, row)` | The tile in a cell of the map |
| `max(a, b)` | The larger |
| `mid$(s$, p [, n])` | From character `p` on (the first is 1), `n` characters or all |
| `min(a, b)` | The smaller |
| `peek(address)` | The byte stored there |
| `right$(s$, n)` | The last `n` characters |
| `rnd(n)` | A random whole number from 0 to `n` − 1 |
| `sgn(x)` | −1, 0 or 1 |
| `sin(a)`, `sin(a, r)` | The sine of an angle, a full turn being 256; with `r`, `r` times it |
| `str$(x)` | The number as `print` writes it |
| `time` | Frames since the program started |
| `val(s$)` | The whole number a string begins with |
| `@name` | The address of what follows the label `name` |
| `@name(i)` | The address of an element of an array |

## Operators

From the tightest binding to the loosest; those of one row are worked from
left to right.

| Operators | |
|---|---|
| `( )` | |
| `-` before a value | Minus |
| `*` `/` | Multiply; divide, cut towards zero |
| `mod` | The remainder, with the sign of the left side |
| `+` `-` | Add, subtract; `+` also joins strings |
| `<<` `>>` | Shift left, shift right |
| `=` `<>` `<` `>` `<=` `>=` | Compare: −1 if true, 0 if false |
| `not` | |
| `and` | |
| `or` | |
| `xor` | |

`and`, `or`, `xor` and `not` work on all 16 bits, so they serve both for
bits (`j and JOY_FIRE`) and for the results of comparisons
(`x < 0 or x > 159`).

## Names the language has

| Name | Value | |
|---|---|---|
| `true`, `false` | −1, 0 | |
| `JOY_UP`, `JOY_DOWN`, `JOY_LEFT`, `JOY_RIGHT` | 1, 2, 4, 8 | The bits of `joy(n)` |
| `JOY_FIRE2`, `JOY_FIRE` | 16, 32 | |
| `KEY_UP`, `KEY_RIGHT`, `KEY_DOWN`, `KEY_LEFT` | 0, 1, 2, 8 | The cursor keys, for `key(n)` |
| `KEY_COPY`, `KEY_RETURN`, `KEY_SPACE`, `KEY_ESC` | 9, 18, 47, 66 | |
| `KEY_SHIFT`, `KEY_CTRL` | 21, 23 | |
| `KEY_Q`, `KEY_A`, `KEY_O`, `KEY_P`, `KEY_Z`, `KEY_X` | 67, 69, 34, 27, 71, 63 | |

Any other key is its number in the CPC's own manual, 0 to 79.

## Examples

Each of these is a whole program.

### Loops and decisions

```basic
for i = 1 to 10 step 2 : print i; " "; : next
n = 0
while n < 3 : n = n + 1 : wend
repeat
  n = n - 1
  if n = 1 then exit repeat
until n = 0
if n > 5 then
  print "many"
elseif n > 0 then
  print "some"
else
  print "none"
endif
on n goto one, two
end
:one print "one" : end
:two print "two" : end
```

### Arrays, bytes and data

```basic
const LAST = 4
dim score(LAST), name$(LAST) * 8
byte i
for i = 0 to LAST : read name$(i), score(i) : next
restore first
read n$, best
print n$; " "; best; " "; hex$(best, 4)
end
:first
data "ANNA", 310, "BEN", 205, "CLEO", 120, "DAN", 80, "EVE", 15
```

### A picture, a sprite and what it touches

```basic
mode 0
ink 1, 26 : ink 2, 6
blit @wall, 40, 100
x = 0
:again
  frame
  sprites
  x = x + 2
  sprite 0, @ball, x, 60
  sprite 1, @ball, 100, 60
  if collide(0, 1) then sound 1, 200, 12, 3 : x = 0
  goto again
:ball bytes 2, 4
pixelsm 0, ".11.", "1221", "1221", ".11."
:wall bytes 2, 2
pixels 0, "1212", "2121"
```

### Tiles and a map

```basic
mode 1
tileset @tiles, 2, 8
drawmap @level, 4, 2
tile 5, 1, 1
print mapget(0, 0); " "; mapget(1, 0); " "; mapget(9, 9)
end
:tiles
pixels 1, "........", "........", "........", "........"
pixels 1, "........", "........", "........", "........"
pixels 1, "11111111", "12121212", "11111111", "21212121"
pixels 1, "11111111", "12121212", "11111111", "21212121"
:level
bytes 1, 0, 0, 1
bytes 1, 1, 1, 1
```

### Fixed point and angles

```basic
mode 1
x! = 10 : speed! = 0.75
for a = 0 to 255 step 8
  x! = x! + speed!
  plot 160 + cos(a, 60), 100 + sin(a, 60), 1
  plot x!, 190, 2
next
print int(x!); " "; abs(-3); " "; sgn(-3); " "; min(2, 7); " "; max(2, 7)
```

### Strings

```basic
a$ = "SuperBasic"
print left$(a$, 5); "/"; right$(a$, 5); "/"; mid$(a$, 6, 3)
print len(a$); " "; asc(a$); " "; chr$(65); " "; val("42 keys") + 1
b$ = a$ + " " + str$(time)
if b$ > "S" then print b$
:wait if inkey$ = "" then goto wait
```

### Procedures

```basic
mode 1
box 10, 10, 60, 30, 1
box 100, 50, 40, 40, 2
end

proc box(x, y, w, h, byte colour)
  local i
  fill x, y, w, h, colour
  for i = 0 to 1
    line x, y + i * (h - 1), x + w - 1, y + i * (h - 1), 3
  next
endproc
```

### Timers and sound

```basic
env 1, 1, 6, 9, 8
music @tune
every 50 gosub tick
after 300 gosub done
:again
  frame
  if key(KEY_SPACE) then sfx 3, @zap
  if not over then goto again
music 0
end
:tick seconds = seconds + 1 : return
:done over = true : return
:tune words @lead, 0, 0
:lead bytes &91, &25, 4, &29, 4, &2C, 8, &FE
:zap bytes &A3, 1, &8F, &3D, 3, &FF
```

The bytes of a tune are written by `tools/sbmusic.py` from a text of notes,
and `tools/sbmod.py` writes that text from a tracker's module:
[SOUND.md](SOUND.md). Or the tune is made on the CPC, with the tracker of
the second disc, and is a file ([TRACKER.md](TRACKER.md)):

```basic
dim byte tune(8191)
load "DEMO.MUS", @tune(0) : music @tune(0)
```

### Memory and files

```basic
dim byte level(799)
dim best(9)
load "LEVEL1.BIN", @level(0)
best(0) = 100
save "SCORES.DAT", @best(0), 20
poke &C000, 255 : dpoke &C002, &F0F0
print peek(&C000); " "; hex$(dpeek(&C002), 4)
```

### Scrolling

```basic
mode 0
dim byte strip(17)
strip(0) = 2 : strip(1) = 8
for i = 2 to 17 : strip(i) = 192 : next
for n = 1 to 40
  scroll 1, 0
  frame
  blit @strip(0), 156, (n mod 25) * 8
next
```

`scroll`, then `frame`, then what the step brings: [LANGUAGE.md](LANGUAGE.md),
section 7, says why.

### Two screens, a picture at any pixel, the other 64K

```basic
dim byte set(54)                ' 3 + 2 * (2 + 2 * 3 * 4)
dim byte level(99)
mode 0
ink 1, 26 : ink 2, 6
preshift @ball, @set(0)
for x = 0 to 150
  fill 0, 56, 160, 8, 0
  blitm @set(0), x, 58
  frame
  flip
next
for i = 0 to 99 : level(i) = i : next
bank 0, @level(0), 1, 0, 100
bank 1, 0, 0, @level(0), 100
end
:ball bytes 2, 4
pixelsm 0, ".11.", "1221", "1221", ".11."
```

The ball moves a pixel at a time and is never seen half drawn. Built with
`f9`, the hundred bytes go to the second 64K and come back; run with `f5`,
the program stops at the first `bank`: the editor is in that memory.
[LANGUAGE.md](LANGUAGE.md), section 7, has the limits of all three.

## Errors

When compiling, the cursor goes to the mistake and the status line names
it; when a program run with `f5` goes wrong, the cursor goes to its line.
The messages, with what each means, are in [LANGUAGE.md](LANGUAGE.md),
section 9.
