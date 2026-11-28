# The SuperBasic language

The specification of the language for version 1.0. It is what the two
compilers are written from. With the first game written (M3,
[examples/starcatch.sb](../examples/starcatch.sb)) sections 1 to 6 are
frozen; section 7 has everything the plan gave it.

Every statement and function carries the milestone that implements it: **M2**
is the core language, **M3** the game library, **M7** the later additions.

Both compilers, `tools/sbc.py` on a PC and the one behind `f5` on the CPC,
compile all of it, to the same bytes.

## 1. Programs and lines

A program is lines of text. It runs from the first line; running off the end
is the same as `end`.

- A line has at most 255 characters.
- A line holds no statements, one, or several separated by `:`.
- A line may begin with a **label**: `:` and a name. Statements may follow it
  on the same line.
- `'` starts a comment that runs to the end of the line. So does the
  statement `rem`.
- Upper and lower case are the same everywhere except inside strings.
- Spaces separate names and keywords and are otherwise free.

```basic
:mainloop
  frame : x = x + 1        ' two statements and a comment
:skip print x              ' a label with a statement after it
```

### Names

A name is a letter followed by letters, digits and `_`, at most 31 characters,
and may end in a type mark: `%`, `!` or `$`. A name may not be a keyword
([TOKENS.md](TOKENS.md) lists them), nor a keyword with `%` added: `line`,
`time`, `step` and `after` are taken. A keyword is recognised only as a whole
name: `fork` and `total` are ordinary names.

Labels are a set of their own: `ship` may be a label and a variable at once.
Variables, arrays and constants share one set, so a name is one of the three.

### Numbers

| Written | Meaning |
|---|---|
| `123` | Decimal |
| `&FF`, `&HFF` | Hexadecimal |
| `&X1010` | Binary |
| `1.5`, `.25` | Fixed point (section 2) |

A whole number is from −32768 to 65535; those above 32767 stand for the same
16 bits read as a negative number, so `&FFFF` is −1 and `&C000` can be used as
an address.

### Strings

`"text"`, on one line. There is no way to write `"` inside one; use `chr$(34)`.
A string with no closing `"` ends with the line.

## 2. Types

| Type | Written | Values | Size |
|---|---|---|---|
| Integer | `x`, `x%` | −32768…32767 | 2 bytes |
| Byte | declared with `byte` | 0…255 | 1 byte |
| Fixed point | `x!` | −2048…2047.9375 in steps of 1/16 | 2 bytes |
| String | `x$` | 0 to *capacity* characters | capacity + 1 bytes |

`x` and `x%` are the same variable. `x`, `x!` and `x$` are three different ones.

All variables are static: each has one fixed place in memory for the whole run.
They need not be declared, except bytes and arrays, and all are zero (strings
empty) when the program starts.

### Integers and bytes

Arithmetic is done in 16 bits and wraps on overflow, with no error. A byte
gives its value, 0 to 255, when read; storing an integer in a byte keeps the
low 8 bits. Where the outcome is the same, the compiler does the work in 8
bits, which is considerably faster on a Z80: bytes are worth using for
counters and for map cells.

There are no unsigned 16-bit comparisons: an address above `&7FFF` compares as
negative.

### Fixed point

A fixed-point number is a 16-bit integer counting sixteenths (the 12.4
format). It exists for movement by fractions of a pixel: add a small speed to
a position every frame and take the whole part to draw.

- Adding, subtracting and comparing cost what they cost for integers.
- An integer used with a fixed-point number is converted (times 16).
- Storing a fixed-point value in an integer or a byte, or `int(x!)`, takes the
  whole part, **rounded down**: 1.9 gives 1 and −0.1 gives −1. Rounding down
  rather than towards zero keeps movement even across zero.
- `*` and `/` between two fixed-point numbers are cut towards zero to the
  nearest sixteenth. Multiplying or dividing a fixed-point number by an
  integer is an integer operation and is exact.
- A fixed-point constant is rounded to the nearest sixteenth: `0.3` is 5/16.
- `and`, `or`, `xor`, `not`, `mod`, `<<` and `>>` do not take fixed-point
  operands.

Why 12.4 and not 8.8: the whole part must hold any screen coordinate, and
some way off the screen on either side. Mode 2 is 640 pixels wide, so 8 bits
(−128…127) are far too few and 12 (−2048…2047) are enough. The price was
measured (`make costs`): taking the whole part is 64 T-states written in line
against 20 for 8.8, and a multiplication about 1380 against an estimated 1230. Forty
sprites drawn from fixed-point positions cost about 3500 T-states a frame
more, some 4% of a 50 Hz frame. Sixteenths are coarse for sines, which is why
`sin` and `cos` take an amplitude (section 6).

`int(x!)` is the whole part, rounded down. `sgn(x!)` is an integer; `abs`,
`min` and `max` of fixed-point numbers are fixed point.

### Strings

A string variable has a **capacity**, fixed when the program is compiled, and
holds a length byte and up to that many characters. There is no heap and no
garbage collection: nothing a program does with strings can pause it.

- `dim name$ * 20` declares capacity 20 (1 to 255).
- A string variable used without a declaration has capacity 40.
- Storing a longer string cuts it to the capacity, with no error.
- Strings joined with `+` are put together in one buffer of 255 characters
  belonging to the runtime; a longer result is cut. Because there is only the
  one, a comparison needs a variable or a literal on at least one side, and
  brackets cannot put one joined string inside another: `a$ + (b$ + c$)` is
  the error *String expression too complex*, `a$ + b$ + c$` is fine.

### Arrays

`dim a(99)` declares 100 integers, `a(0)` to `a(99)`. Two dimensions:
`dim m(39,24)`. The bounds are constants. An array of bytes: `dim byte m(39,24)`.
An array of fixed-point numbers: `dim v!(15)`. An array of strings: `dim n$(9)`
(section 7).

Subscripts are checked only in debug mode (section 9).

### Constants

`const NAME = expression` names a value known when compiling. The expression
may use numbers and earlier constants. A constant costs nothing at run time
and cannot be assigned to.

The language provides `true` (−1) and `false` (0), and the `JOY_` and `KEY_`
constants of section 6. Like any constant, they cannot be defined again.

## 3. Expressions

From the tightest binding to the loosest:

| Level | Operators | |
|---|---|---|
| 1 | `( )`, functions, `@label`, array elements | |
| 2 | `-` (one operand) | minus |
| 3 | `*` `/` | multiply, divide |
| 4 | `mod` | remainder |
| 5 | `+` `-` | add, subtract; `+` also joins strings |
| 6 | `<<` `>>` | shift left, shift right |
| 7 | `=` `<>` `<` `>` `<=` `>=` | comparisons |
| 8 | `not` | |
| 9 | `and` | |
| 10 | `or` | |
| 11 | `xor` | |

Operators of one level are worked from left to right.

- `/` between integers cuts towards zero: `7 / 2` is 3, `-7 / 2` is −3.
- `mod` takes the sign of its left operand: `-7 mod 2` is −1. So
  `(a / b) * b + (a mod b)` is always `a`.
- Dividing by zero is an error in debug mode; otherwise the result is not defined.
- `>>` keeps the sign. A shift count is taken from 0 to 15.
- A comparison gives −1 for true and 0 for false. Comparisons of integers are
  signed. Strings compare character by character.
- `and`, `or`, `xor`, `not` work on all 16 bits. Used on the results of
  comparisons they act as the logical operations.
- In a condition, when both sides of an `and` or an `or` are comparisons (or
  `and`, `or`, `not` of comparisons), the right side is not worked out if the
  left side decides. Only `rnd` can show the difference.
- `@label` is the address of the code or data that follows the label, as a number.

Where a condition is asked for (`if`, `while`, `until`), any value other than
zero counts as true.

## 4. Statements of the core language (M2)

`[ ]` marks what may be left out, `...` what may repeat.

### Assignment

| Statement | |
|---|---|
| `[let] variable = expression` | |
| `[let] array(i[,j]) = expression` | |

### Labels and jumps

| Statement | |
|---|---|
| `:name` | Defines a label. First on its line. |
| `goto name` | Go on from the label. |
| `gosub name` | Go on from the label; `return` comes back to the statement after the `gosub`. |
| `return` | |
| `on e goto n1, n2, ...` | To the first label if `e` is 1, the second if 2, and so on; otherwise on to the next statement. |
| `on e gosub n1, n2, ...` | The same, as a `gosub`. |
| `end` | Stop the program. |

A label may be used before the line that defines it. Jumping into or out of a
loop or an `if` block is allowed: no loop keeps anything on the stack. A
`gosub` does, so a subroutine must end with `return`. How deep `gosub`s may
nest depends only on the memory left for the stack. A `gosub` or a call of a
procedure that is the last thing before a `return` or an `endproc` keeps
nothing there: it is compiled as a jump ([CODEGEN.md](CODEGEN.md), section
9). Run from the editor, that is so only when both are on one line.

### Decisions

On one line:

```basic
if condition then statements [else statements]
```

Everything up to the end of the line belongs to the `if`. An `else` belongs
to the nearest `if` before it on the line.

Over several lines, when nothing follows `then`:

```basic
if condition then
  ...
elseif condition then
  ...
else
  ...
endif
```

`then` is always followed by statements, never by a bare label: write
`if x then goto away`.

### Loops

```basic
while condition                 repeat
  ...                             ...
wend                            until condition

for variable = first to last [step constant]
  ...
next [variable]
```

- `while` tests before each turn, `repeat` after it.
- `for`: the variable is an integer, a byte or a fixed-point variable (not an
  array element). `last` is worked out once, before the first turn. The step
  is a constant, 1 if left out, and never zero. With a positive step the loop
  goes on while the variable is not above `last`; with a negative one, while
  it is not below. If `first` is already beyond `last`, the body is not run at all.
- An integer `for` whose `last` is 32767, or −32768 going down, never ends,
  because the variable wraps. A byte loop does end at 255 and at 0.
- `exit for`, `exit while`, `exit repeat` leave the innermost loop of that kind.
- Blocks may be nested 16 deep.

### Declarations

| Statement | |
|---|---|
| `const NAME = expression` | A named constant. |
| `byte a, b, ...` | Byte variables. |
| `dim a(n[,m]), ...` | Arrays of integers or, with `!`, of fixed-point numbers. |
| `dim byte a(n[,m]), ...` | Arrays of bytes. |
| `dim a$ * n` | A string of capacity `n`. |

A declaration applies to the whole program and may stand anywhere before the
first use of what it declares.

### Data

| Statement | |
|---|---|
| `data item, ...` | Values for `read`: constant numbers and strings. A number with a decimal point is for a fixed-point variable, one without for an integer or a byte. |
| `read variable, ...` | Take the next items. |
| `restore [name]` | The next `read` takes the first item after the label, or the first of the program. |
| `bytes b, ...` | Those bytes, in place. |
| `words w, ...` | Those 16-bit values, in place, low byte first. |
| `incbin "FILE.EXT"` | The contents of a file, in place. |
| `pixels mode, "row", ...` | Rows of a picture, in place: section 6. |
| `pixelsm mode, "row", ...` | Rows of a masked picture. |

`data` items take no room among the statements and may stand anywhere.
`bytes`, `words`, `incbin`, `pixels` and `pixelsm` put raw data in the
program exactly where they stand, to be reached through a label: `@shape` after `:shape`. The program
must not run into them: keep them after an `end`, a `goto` or a `return`. A
value in `words` may be the address of a label, for tables of addresses.

`read` gives an error in debug mode when no items are left. A number read
where a string lies, or the other way round, gives nonsense.

### Text

| Statement | |
|---|---|
| `print [item] [; item] ... [;]` | Print numbers and strings, one after the other with nothing between. A `;` at the end keeps the cursor on the line. |
| `locate column, row` | Move the text cursor; both count from 1. |
| `cls` | Clear the screen to the paper colour. |
| `pen n` | Colour of the text that follows. |
| `paper n` | Colour behind the text that follows. |

A number is printed with a `-` if negative and no spaces. A fixed-point
number is printed with up to four decimals, without trailing zeros.

The characters are drawn by the runtime, in the shapes of the machine's
own, two to four times as fast as the firmware draws them (section 6,
*Speed*). A character past the end of a line goes to the start of the next,
and one past the last row rolls the screen up, as the firmware does it: it
is the firmware that does those two, and the control characters
(`chr$(7)`, `chr$(8)`, `chr$(10)`, `chr$(13)` and the rest below 32).

### Screen and time

| Statement | |
|---|---|
| `mode n` | Screen mode 0, 1 or 2; clears the screen. |
| `ink pen, colour [, colour2]` | The colour (0 to 26) of a pen; two colours flash. |
| `border colour [, colour2]` | The same for the border. |
| `frame` | Wait for the next frame flyback. A loop with one `frame` in it runs 50 times a second, if its work fits in a frame. |
| `pause n` | Wait `n` frames. |
| `randomize [seed]` | Start the random numbers from `seed`; from the frame counter if left out. |

### Memory and machine code

| Statement | |
|---|---|
| `poke address, value` | Store a byte. |
| `dpoke address, value` | Store 16 bits, low byte first. |
| `call address` | Call machine code; it comes back with `RET`. |
| `inline b, ...` | Those bytes, as machine code run where they stand. The same as `bytes`, said for code. |

Machine code may use `AF`, `BC`, `DE`, `HL`, `IX` and `IY` freely and must
leave the alternate registers and the stack as it found them
([CODEGEN.md](CODEGEN.md)).

## 5. Functions of the core language (M2)

| Function | Gives |
|---|---|
| `abs(x)` | `x` without its sign |
| `sgn(x)` | −1, 0 or 1 |
| `min(a, b)`, `max(a, b)` | The smaller, the larger |
| `rnd(n)` | A random integer from 0 to `n`−1, for `n` from 1 to 32767 |
| `time` | Frames since the program started, as an integer; wraps |
| `peek(address)` | The byte there, 0 to 255 |
| `dpeek(address)` | The 16 bits there |
| `len(s$)` | Number of characters |
| `asc(s$)` | Code of the first character; 0 if empty |
| `chr$(n)` | The one character with code `n` |
| `str$(x)` | The number as `print` writes it |
| `hex$(n [, digits])` | `n` in hexadecimal, with at least `digits` digits |

The random numbers start the same way on every run until `randomize` is used.

## 6. The game library (M3)

These write straight to the screen and read the keyboard through the
firmware. Coordinates are in pixels of the current mode, `x` from the left
and `y` from the top; what falls off the screen is left out, never an error.
A pen above the mode's highest counts round again from 0.

[CODEGEN.md](CODEGEN.md), section 10, has what each of these costs, and how
many sprites fit in a frame.

### Drawing

| Statement | |
|---|---|
| `plot x, y, pen` | One pixel. |
| `line x1, y1, x2, y2, pen` | A line, both ends drawn. One with both ends on the screen is drawn nearly four times as fast as one that leaves it. |
| `fill x, y, w, h, pen` | A filled rectangle `w` pixels across and `h` lines down. |

### Pictures

A picture is data in the program, reached through a label: `@ship` after
`:ship`. It is two bytes, its width in **screen bytes** and its height in
lines, and then its rows. A screen byte is 2 pixels in mode 0, 4 in mode 1
and 8 in mode 2.

```
:ship bytes 4, 3
pixels 0, "..1111.."
pixels 0, ".166661."
pixels 0, "11111111"
```

`pixels mode, "row", ...` writes rows for a mode: one character for each
pixel, the pen as a hexadecimal digit (`0` to `F`), and `.` or a space for
pen 0. A row is a whole number of screen bytes. `pixelsm` writes the rows
of a **masked** picture, in which `.` and space are holes that the screen
shows through; a masked picture is twice the size in memory.
[tools/sbpic.py](../tools/sbpic.py) writes these lines from an image file,
and the sprite editor of the third disc draws pictures on the CPC and
saves them as files for `load` or `incbin` ([SPRITES.md](SPRITES.md)).

| Statement | |
|---|---|
| `blit picture, x, y` | Draw a picture, covering what is there. |
| `blitx picture, x, y` | Draw it with XOR: drawn twice in the same place, it is gone. |
| `blitm picture, x, y` | Draw a masked picture. |

A picture is placed with its left edge on a screen byte: `x` goes down to
the byte it falls in. So a picture moves across in steps of 2 pixels in mode
0, 4 in mode 1 and 8 in mode 2. `preshift` (section 7) makes of a masked
picture a set that `blitm` and `sprite` place at the pixel.

### Sprites

There are sixteen sprites, numbered 0 to 15. A sprite is a masked picture
at a place, and it is **on** or **off**.

| Statement or function | |
|---|---|
| `sprite n, picture, x, y` | Sprite `n` is this picture at this place, and on. Nothing is drawn yet. |
| `spriteoff n` | Sprite `n` is off. |
| `sprites` | Draw the sprites: put back what was behind each one drawn last time, then draw each one that is on, 0 first and 15 on top. |
| `collide(a, b)` | True if sprites `a` and `b` are both on and the rectangles of their pictures overlap. |

The loop of a game is `frame`, `sprites`, and then the turn's work: moving
things with `sprite`, and the rest.

- What `sprites` puts back is what was on the screen when it drew the
  sprite. Something drawn over a sprite by the program is lost at the next
  `sprites`; to change the screen under one, turn it off, call `sprites`,
  draw, and turn it on again.
- `cls`, `mode` and `drawmap` make a new screen: after them nothing is put
  back, and the next `sprites` draws on what is there.
- What a sprite covers is kept in the free memory above the variables: as
  many bytes as its picture has screen bytes, taken the first time it is
  drawn. If there is none left, the sprite is not drawn.

### Tiles and the map

| Statement or function | |
|---|---|
| `tileset pictures, w, h` | The tile pictures, each `w` screen bytes across and `h` lines down. |
| `tile column, row, n` | Draw tile `n` in a cell. |
| `drawmap map, columns, rows` | Draw a whole map, and keep it as the map. |
| `mapget(column, row)` | The tile in a cell of the map; 0 outside it. |

Tile pictures are plain rows with no sizes in front, one tile after the
other; tile `n` is `n` × `w` × `h` bytes after the label. The screen is
cells the size of a tile, cell (0, 0) at the top left. A cell that is not
wholly on the screen is not drawn.

A map is one byte for each cell, row after row: `bytes` after a label, an
`incbin`, or a file of the map editor's ([SPRITES.md](SPRITES.md)). After `drawmap`, `tile` also writes the tile into the map when
the cell is in it, so that `mapget` tells what is on the screen.

### Keyboard and joysticks

| Function | |
|---|---|
| `key(n)` | True if key `n` is down. |
| `joy(n)` | Joystick 0 or 1, as bits. |
| `inkey$` | The character of a key that was pressed, or the empty string. |

`key` and `joy` read the keyboard as it is at that moment, a line of it,
through the sound chip; `inkey$` asks the firmware, which scans the
keyboard fifty times a second and keeps what was typed.

Keys have the numbers of the CPC firmware, 0 to 79. These are named:
`KEY_UP` (0), `KEY_RIGHT` (1), `KEY_DOWN` (2), `KEY_LEFT` (8), `KEY_COPY`
(9), `KEY_RETURN` (18), `KEY_SHIFT` (21), `KEY_CTRL` (23), `KEY_SPACE`
(47), `KEY_ESC` (66), `KEY_Q` (67), `KEY_A` (69), `KEY_O` (34), `KEY_P`
(27), `KEY_Z` (71), `KEY_X` (63).

The bits of a joystick: `JOY_UP` (1), `JOY_DOWN` (2), `JOY_LEFT` (4),
`JOY_RIGHT` (8), `JOY_FIRE2` (16), `JOY_FIRE` (32). So
`if joy(0) and JOY_FIRE then ...`.

### Sound

| Statement | |
|---|---|
| `sound channel, period, volume [, frames]` | A tone on channel 1, 2 or 3. |

The pitch is 62500 / `period` Hz, `period` from 1 to 4095; the volume is
from 0 to 15. With `frames` (1 to 255) the tone stops by itself after so
many frames; without, it sounds until the channel is given another. A
period or a volume of 0 is silence.

The frames are real ones: the interrupt counts them, so a tone with a
length ends on time whatever the program is doing. (Before M7 they were
counted by `frame` and `pause`.) Envelopes, effects and music are in
section 7.

### Fixed point and angles

| Function | |
|---|---|
| `int(x!)` | The whole part of a fixed-point number, rounded down. |
| `sin(a)`, `cos(a)` | Sine and cosine of an angle, as fixed point. A full turn is 256; only the low 8 bits of `a` count. |
| `sin(a, r)`, `cos(a, r)` | `r` times the sine or cosine, cut towards zero: an integer if `r` is one, fixed point if `r` is. Worked out from a table 256 times finer than sixteenths. |

### Speed

A turn of the game loop that takes longer than a frame takes two, and
everything moves at half speed for that turn. Three things to know:

- Text is not free. `print` draws twelve characters in a frame in mode 0,
  twenty-three in mode 1 and twenty-eight in mode 2, when it does nothing
  else (800 characters in Caprice32: 65, 34 and 28 frames; the firmware
  took 193, 132 and 64, and before the end of M7 it was the firmware that
  printed). A score of five figures is still most of half a frame in mode
  0: print the figure that changed, not the score, or draw it with `tile`.
- Spread rare work over turns: draw one digit now and the next one a turn
  later, start a new enemy the turn after the old one died.
- `collide` is not free: ask only when the answer can matter. `key` and
  `joy` read a line of the keyboard themselves (they asked the firmware at
  first, which took twice as long): 500 T-states of the CPC each, 160 of
  them to a frame.

[examples/starcatch.sb](../examples/starcatch.sb) does all three; it was
written when a character took a seventh of a frame, and draws its score
with tiles.

None of this was known before the first game was timed in an emulator of
the CPC, and it is the same with every game: count its turns and compare
with `time`. A turn that is a little too long takes two frames, and
nothing on the screen says so.

## 7. Later additions (M7)

### Procedures

[examples/procs.sb](../examples/procs.sb) uses what this section describes;
it is on the editor's disc as `PROCS.SB`.

![examples/procs.sb, compiled and run from the editor](img/procs.png)

```basic
explode x, y - 4              ' a call: the name, then the arguments

proc explode(px, py)
  local i
  for i = 0 to 3 : plot px + i, py, 3 : next
endproc
```

| Statement | |
|---|---|
| `proc name[(parameters)]` | Begins a procedure. First on its line, and not inside a block or another procedure. |
| `endproc` | Ends it: the program goes on after the call. |
| `return` | Leaves it at once. |
| `local name, ...` | Variables of the procedure's own, of the type their names say. |
| `local byte name, ...` | Bytes of its own. |
| `local dim ...` | Arrays and strings with a capacity of its own, written as after `dim`. |
| `name [argument, ...]` | Calls the procedure: a statement that begins with its name. |

- A **parameter** is a name with its type mark, or `byte` and a name:
  `proc tell(n, speed!, text$, byte pen)`. A call gives as many arguments as
  there are parameters, each of a kind its parameter can be assigned.
- A procedure may be called before the line it is on. A program that comes
  down to a `proc` line goes on after its `endproc`: procedures can stand
  anywhere, with no `end` before them.
- Inside a procedure, a parameter or a `local` name is the procedure's own:
  the program may have a variable of the same name, and so may every other
  procedure. Any other name is the program's, as everywhere else. A `local`
  counts from its line on.
- Parameters and locals are **static**, like every variable: each has one
  place in memory. A procedure that calls itself, straight or through
  another, writes over its own parameters; and a local keeps what it held
  from one call to the next (zero at the start of the program).
- The arguments are stored one by one in the order written, each as soon as
  it is worked out.
- The name of a procedure is a label too: `gosub name` calls it without
  storing arguments. It cannot be the name of a variable, an array or a
  constant.
- A procedure gives no value back: it leaves what it found in a variable of
  the program.

### Labels of a procedure's own

A label written with a dot, `:.again`, belongs to the procedure its line is
in, and `goto .again`, `gosub .again`, `restore .again` and `@.again` mean
that one. Each procedure may have its own `.again`; the lines outside all
procedures share one more set of them.

### Parts of strings, and numbers in them

| Function | Gives |
|---|---|
| `left$(s$, n)` | The first `n` characters |
| `right$(s$, n)` | The last `n` |
| `mid$(s$, p)` | From character `p` on; the first is 1 |
| `mid$(s$, p, n)` | `n` characters from character `p` on |
| `val(s$)` | The whole number `s$` begins with: spaces, a `-`, decimal digits. 0 if there are no digits |

Asking for more than there is gives what there is; a count below 1 gives the
empty string, and a place below 1 is the first. These three put their string
in a buffer of the runtime's own, another than the one strings are joined
in, so they can be parts of a joined string and can take one apart:
`"<" + mid$(a$ + b$, 2, 3) + ">"`. What says *how much* (`n`, `p`) may not
itself join strings or take a part of one: `left$(a$, len(b$ + c$))` is the
error *String expression too complex*. Like any string that is not a
variable or a literal, they can be compared only with one that is.

### Arrays of strings

`dim n$(9)` declares ten strings of capacity 40, `n$(0)` to `n$(9)`;
`dim n$(9) * 12` ten of capacity 12. An array of strings has one dimension.
Each string takes its capacity and one byte, so the first is 410 bytes and
the second 130. An element is used like any string variable: assigned,
read with `read`, compared, joined, given to a procedure.

### Timers

| Statement | |
|---|---|
| `every n gosub name` | From `n` frames from now on, every `n` frames, the subroutine `name` is called. |
| `after n gosub name` | It is called once, `n` frames from now. |
| `every 0 gosub name`, `after 0 gosub name` | It is no longer called. |

```basic
every 100 gosub new_enemy     ' one more every two seconds
:mainloop
  frame : sprites
  ...
  goto mainloop
:new_enemy
  ...
  return
```

- The subroutine is called **from `frame`** (and from `pause`, which waits
  with it) when its time has come: between two statements of the program,
  never in the middle of one. A program that does not come to a `frame`
  does not have its timers served. The interrupt only counts the frames:
  neither the runtime nor the firmware can be entered a second time from
  an interrupt, so it cannot call a subroutine of the program itself.
- There are eight timers. A subroutine has one: `every` or `after` with a
  subroutine that has a timer already sets that timer anew. With all eight
  in use, one more is not started.
- `name` is any label: one of a procedure's own (`.name`), or the name of a
  procedure that takes no parameters.
- A periodic timer keeps its beat: called late, it is next due a period
  after it *was* due. If the program was away for longer than a period,
  what was missed is not made up: the next call is a period from now.
- While the subroutines of the timers run, the timers are not looked at
  again: a subroutine may itself use `frame`.
- `n` is a number of frames, 1 to 32767; 50 are a second.

### Sound

| Statement | |
|---|---|
| `env n, attack, decay, sustain, release` | Sets envelope `n` (1 to 7): frames up to the full volume, frames down to the level `sustain` (0 to 15), and frames from that to silence when the note ends. |
| `sfx channel, address` | Channel 1, 2 or 3 plays the sound effect at `address`, over the music. `sfx channel, 0` stops it. |
| `music address` | Plays the tune at `address`, round and round, while the program runs. `music 0` stops it. The tune can be a file of the tracker's, put somewhere with `load`: [TRACKER.md](TRACKER.md). |

A tune and an effect are bytes in the program, written with
`tools/sbmusic.py` from a text of notes. A note may have an arpeggio or a
vibrato, or take its volume from the chip's own envelope.
[SOUND.md](SOUND.md) has the whole of it: the voices, the envelopes, the
bytes, the tool, the cost, and `tools/sbmod.py`, which takes the notes of
a tracker's module.

### Files, and where an array is

| Statement | |
|---|---|
| `load name$, address` | The file of that name goes into memory from `address` on: all of it. |
| `save name$, address, length` | `length` bytes of memory from `address` on become a file of that name. |

`@name(i)` is the address of the element `i` of the array `name` (of any
kind; `@m(i, j)` for two dimensions), as `@name` is the address of a label:

```basic
dim byte level(799)
load "LEVEL" + str$(n) + ".BIN", @level(0)
save "SCORES.DAT", @best(0), 20       ' ten integers
load "TITLE.SCR", &C000               ' a whole screen: 16K
```

- The name is any string, as AMSDOS takes it: `"A:NAME.EXT"`.
- `save` writes a binary file (with an AMSDOS header). `load` reads such a
  file as it is, and any other byte by byte to its end; where the file was
  saved from does not matter, only where `load` says.
- Nothing checks that what is loaded fits where it goes.
- AMSDOS needs 2K of memory while a file is open. They are taken just
  below the stack: a program must leave 2.5K free there, above its
  variables and what its sprites cover.
- A file that is not there, a disc that is full or cannot be read, no room
  for the 2K: a program run from the editor stops with error 55; a
  program on its own goes on, with nothing saved, and with nothing loaded
  or only what was read before the disc failed. AMSDOS writes its own message on
  the screen.

### Scrolling

| Statement | |
|---|---|
| `scroll across, down` | Moves the screen over its picture: `across` characters to the right and `down` rows down, so that the picture goes left and up. Negative numbers go the other way. The step shows from the next frame on. |

```basic
scroll 1, 0                   ' the picture will go one step to the left
frame                         ' ...now: the display chip is told at the flyback
sprites                       ' the sprites are put where they were on the screen
column 39, next_column        ' and the program draws what came in at the right
```

![examples/scroll.sb](img/scroll.png)

- It is the display chip that moves the screen, so a step costs nothing
  to speak of whatever is on the screen; but the steps are coarse. A
  **character** is two bytes of screen: 4 pixels in mode 0, 8 in mode 1, 16
  in mode 2. A **row** is 8 lines.
- **`scroll`, then `frame`, then draw.** From `scroll` on, everything is
  drawn where the screen *will* be; the chip is told at the next frame
  flyback, by the interrupt, and shows the step from the frame that
  follows. So say `scroll` last in a turn, just before its `frame`, and
  draw what the step brings straight after the `frame`: nothing drawn
  between the two, and the picture on the screen is never half of one
  step and half of the next. (The chip takes a new start of the screen
  only at the top of a frame. Told by the statement itself, it took the
  step a frame early when the turn was short and a frame late when the
  music was long; the interrupt always tells it at the same place.)
- Nothing is drawn by `scroll`. The whole picture moves, sprites and text
  included, and at the edge that comes in there is whatever the screen's
  memory holds there. After a step across it is the column that left at
  the other edge, **one row higher** (its top row is gone, and its bottom
  row is what the screen's memory has past its last row). After a step
  down it is a row made of the 24 characters that memory has past the
  last row and the start of the row that left at the top. The program
  draws over it, all of it or only where it is not what should be there.
- Coordinates stay those of the screen: `0, 0` is the top left of what is
  seen, before and after. So a sprite that is given the same place stays
  where it is on the screen while the land goes by under it; `sprites`
  puts back what it covered, wherever that has gone.
- There is no part of the screen that stays: a score goes with the rest,
  and is drawn again after every step.
- After `frame` the beam is above the screen, and takes a frame to come
  down it. What is drawn ahead of the beam shows whole in this frame;
  what the beam has passed shows for a frame as it was. Draw from the
  top down, and what is highest first.
- `print`, `locate` and `cls` follow the screen, once the chip has been
  told: do not print between a `scroll` and its `frame`. `mode` puts the
  screen back where it started.
- Drawing on a screen that has been scrolled is a little slower
  ([CODEGEN.md](CODEGEN.md), section 10).

A step with what it brings must fit in a frame with everything else, the
music too, and a column of 200 lines is a lot to draw. Three things help:

- A column as **pictures**, not tiles: `blit` draws 25 rows of a column in
  two calls where `tile` takes 25. A picture can be an array of bytes,
  made when the program starts, with its height set before each `blit`:
  `sky(1) = top * 8 : blit @sky(0), x, 0`.
- Drawing **only what differs**: what comes in is known (the column that
  left, a row higher), and it is often nearly what is wanted.
- A step every second frame, with the turn between them doing what takes
  time: the keyboard, what touches what, the next column of the world.

[examples/scroll.sb](../examples/scroll.sb) is a landscape going by under
a ship, and does the first. The second game does all three:

### The second game

![examples/glimmer.sb](img/glimmer.png)

[examples/glimmer.sb](../examples/glimmer.sb), *Glimmer*, is a cave that
goes by, with crystals to take and mines to keep away from; it is on the
editor's disc as `GLIMMER.SB`, and plays by itself until fire or the space
bar is pressed. It uses what this section describes: `scroll`, a tune of
three channels and two effects ([examples/glimmer.txt](../examples/glimmer.txt)),
envelopes, procedures with parameters and variables of their own, a label
of a procedure's own, a timer, `@name(i)`, a string given to a procedure.

- The cave is three arrays of bytes, a column each, that go round after
  256: the first open row, the first row of the floor, and what is in the
  way. A column is made a step before it is seen.
- The rock and the empty air are two pictures of a column, made in arrays
  at the start. The column that comes in is the one that left, a row
  higher: the program draws rock or air only over the rows where the new
  roof and the new floor differ from that, two or three cells for most
  steps and not 25.
- The score is one picture, drawn in the last row after every step; a
  figure that changes is copied into that picture, one figure in a turn.
- A crystal is a tile, so it goes by with the cave and costs nothing; the
  only sprite is the ship. When the ship takes a crystal, the cell is
  cleared at the start of the next turn, when the ship is put back and
  drawn again anyway.
- The top seven rows are rock, 56 lines. The ship is drawn in the first
  part of a frame: in eight frames with a step that were looked at in
  Caprice32 it was done when the beam was 27 to 59 lines down the screen,
  past the rock in one of the eight. There the ship can show for a frame
  as it was, if it is right under the roof.

In Caprice32 the game takes 3,000 frames for 3,000 turns, with its music
playing and the keyboard read, built to disc and run from the editor
alike; [CODEGEN.md](CODEGEN.md), section 10, has where the time goes.
[tests/test_glimmer.py](../tests/test_glimmer.py) plays it in the Z80
emulator and compares the whole screen with the cave at every third turn.

### The third game

![examples/stype.sb](img/stype.png)

[examples/stype.sb](../examples/stype.sb), *S-Type*, is a shooter that goes
from left to right, of the kind that was played in arcades in the late
eighties: its ship, its foes, its two ways and its music
([examples/stype.txt](../examples/stype.txt)) were made for it. It is on
the disc as `STYPE.SB`, and plays by itself until fire or the space bar is
pressed. It has what such a game is known by:

- **Two ways, and a warden at the end of each.** Over a moon, under the
  stars; then through a hollow in it, with a roof, in other colours. The
  eye goes up and down and shoots from above and below itself; the jaw
  comes forward as well, and shoots at where the ship is. Each takes
  twelve bolts. After the second the round begins again, faster.
- **A shot that is charged.** A tap of fire is a bolt. Fire held down
  gathers a charge, which the board shows growing; letting go of a full
  one sends a beam that goes through every foe in its way and hits a
  warden three times as hard.
- **An orb.** Every sixth foe leaves a crate, and a crate is an orb on the
  nose of the ship. It takes the next blow in place of a life. `X`, or the
  second fire button, throws it ahead, through whatever is there and
  twice as hard as a bolt at a warden; it turns at the edge and comes
  back. While it is away the ship cannot shoot and has nothing to take
  a blow for it.
- **Three kinds of foes**: drifters that swing as they come, darts that
  wait at the edge and then fly straight, hunters that keep level with
  the ship and shoot.

The score is the five figures on the board and nothing else: a point adds
one to a figure and carries (`bump`), it stops at 99999, and the best is
kept the same way and compared from the left. An integer would have
turned negative past 32767; and the board had four figures until a long
game went past 9999 and it began again.

When it plays by itself it has to deal with the drifters, which swing
faster than the ship climbs: following one is always late. So `pilot`
takes the ship to an end of the swing, where a drifter is slowest; works
out where the drifter will be when a bolt sent now gets to it, a `peek`
into the same table the drifter moves by, and sends the bolt only then;
and takes the ship out of the swing altogether while the drifter is still
56 pixels away. Over 20 minutes of the emulator it comes to the end of
every game it begins, 13 of them; before, it followed, and came to the end
of 6 games of 23.

![The hollow](img/stype-hollow.png)

It scrolls as the second game does, and has more that moves. What it
costs decided what it is, and each of these was measured before it was
settled ([CODEGEN.md](CODEGEN.md), section 10):

- **A turn is a frame, and four turns are a step of the land.** Every turn
  draws the sprites and moves the ship and what it has sent. The rest is
  shared out: the turn of the step draws the rock that comes and the
  board, and the foes stand still for it; the next reads the keyboard;
  the third asks what the ship touches and brings the board up to date;
  the fourth reads fire again, sends the next foe and asks again. What
  the shot hits is asked in all three, with a reach wide enough for the
  turn in which nobody asks.
- **Four sprites at most**: the ship, what it has sent, and two of the
  others. With three foes and two shots a twentieth of the turns took
  two frames in Caprice32. A foe shoots only when it is alone, and none
  comes while a shot of theirs flies. The orb, a bolt and a beam are one
  sprite: that is why the ship cannot shoot while the orb is away.
- **Two channels of music**, the third left to the effects, which are the
  drums of this game. A tune of three channels takes up to a sixth of a
  frame when three notes start together ([SOUND.md](SOUND.md)).
- **Tables, not `sin`**, for the swing of a drifter and the way of a
  warden: a `peek` is a tenth of the time.
- **The sprites are drawn from the top of the screen down.** `sprites`
  starts some 33 lines before the beam reaches the screen and takes up to
  a hundred lines of its time: it puts back what all the sprites covered,
  then draws them in the order of their numbers. With a number of its own
  for each thing, a foe or a warden high on the screen was drawn after
  the beam had passed, frame after frame, and was not seen at all, or cut
  in two. So at the end of every turn each thing is given its number by
  where it stands, the highest the lowest number (`arrange`): ten
  comparisons, and `collide` asked with the numbers of the turn. Two
  things close together near the top can still lose a frame.
- **The board is in the last row, and the land comes down to it.** It is
  drawn last in the turn of a step, when the beam is still far above it.
  What was in the top left corner comes back at the bottom right 25 steps
  later, so over the moon one cell of rock is drawn there at each step,
  and in the hollow one cell of the roof instead. A star is plotted once
  and goes round with the screen, a row higher each time, until it leaves
  at the top; a new one is plotted now and then at the right.

![A warden](img/stype-warden.png)

In Caprice32 the game takes 6,000 frames for 6,000 turns built to disc:
both ways, both wardens, and most of the second lap. Compiled in the
editor with its checks, one turn of the 6,000 took two frames.
[tests/test_stype.py](../tests/test_stype.py) plays it in the Z80 emulator,
compares the screen with the rock at every third turn, fights both wardens
with a joystick, charges a beam and throws the orb. It cannot see the
beam of the screen: that the foes are whole high on the screen was seen in
Caprice32, in a copy of the game that keeps them there. Nobody has played
it with their hands, or heard it.

### A picture at any pixel

| Statement | |
|---|---|
| `preshift picture, room` | Make at the address `room` a **set** of the masked picture: the picture once for each pixel of a screen byte, each time a pixel further right. |

`sprite` and `blitm` given the address of a set draw the picture of it
that stands at the pixel `x`, where they would draw a picture at the byte
`x` falls in. Nothing else changes: a sprite of a set is put back,
collides and is cut at the edges like any other.

```
dim byte set(166)               ' 3 + 2 * (2 + 2 * 5 * 8)
mode 0
preshift @ship, @set(0)
sprite 0, @set(0), x, y
```

- The room: 3 bytes, and for each pixel of a byte (2 in mode 0, 4 in mode
  1, 8 in mode 2) 2 bytes and twice (bytes across + 1) × lines. An array
  of bytes does, or any memory the program does not use.
- The set is made for the mode the screen is in when `preshift` runs, and
  is good for that mode only.
- Masked pictures only. `blit` and `blitx` know nothing of sets.
- Each picture of the set is a byte wider than the one it was made from,
  so a sprite of a set costs what a sprite a byte wider costs
  ([CODEGEN.md](CODEGEN.md), section 10), and its box for `collide` is that
  byte wider on the right.
- Making a set takes time: a picture of 16 by 16 pixels in mode 0 a
  frame, one of 16 by 8 in mode 1 nearly as long. Do it before the game
  starts.

### Two screens

| Statement | |
|---|---|
| `flip` | Show what was drawn, and draw from now on on the other screen. |

With `flip` a program has two screens and draws on the one that is not
shown, so that nothing is seen half drawn. The first `flip` after a `mode`
shows what is there already and gives a second screen that is a copy of
it; every later one swaps the two. `mode` and the end of the program go
back to one screen.

```
:turn
  fill 0, 56, 160, 8, 0         ' on the screen that is not shown:
  blitm @set(0), x, 58          ' rub out what moves, draw it again
  frame
  flip                          ' and show it
  x = x + 1
  goto turn
```

What it costs, and what it does not do:

- The second screen is the memory from `&4000` to `&7FFF`. A program with
  a `flip` anywhere in it must end below `&4000`: its code, `DATA` and
  strings have 7K, and past that it is *Program too large*. Its variables
  and arrays are put above the second screen, from `&8000`, where they
  and the stack have 10K.
- The first `flip` copies the screen to the second one, which takes
  between five and six frames: draw what stays (a background, a score
  board) before it, once, and both screens have it.
- Each screen has what was drawn on it, a turn older than the other: a
  program draws the whole of what changes at every turn, on a screen that
  shows the turn before last. `sprites` does not put back what the sprites
  covered after a `flip`, because what it kept is of the other screen.
- `cls` clears the screen that is drawn on, to the paper. What the
  firmware prints (a character past the end of a line, the roll of the
  screen at the last row) goes to the screen that is shown: keep text
  within its lines.
- Not with `scroll`: the second screen does not follow the display chip.
- `bank` puts a bank in the place of the second screen for the moment of
  each piece it copies; if that screen is the one shown, the picture
  flickers. Copy when the screen at `&C000` is shown, or between scenes.
- [examples/drift.sb](../examples/drift.sb) is all of this, with the two
  sections that follow, in eighty lines: five lights a pixel at a time,
  1,500 turns in 1,500 frames in Caprice32.

### The memory beyond 64K

| Statement | |
|---|---|
| `bank from, address, to, address2, length` | Copy `length` bytes from `address` of bank `from` to `address2` of bank `to`. |

Bank 0 is the 64K the program lives in, and an address in it is an address
as everywhere else. Banks 1 to 4 are the second 64K of a CPC 6128, 16K
each; 5 and up are those of a memory expansion, four for every 64K. An
address in a bank counts from 0 to 16383 (`&4000` to `&7FFF`, where a
bank is seen, means the same).

```
bank 0, @level(0), 1, 0, 2000   ' put the level away
bank 1, 0, 0, @level(0), 2000   ' and get it back
```

- A game keeps there what it does not need all at once: the maps of other
  levels, pictures, tunes. It is copied to the program's memory to be
  used: nothing in a bank can be drawn, played or read where it is.
- **A program run from the editor may not touch banks 1 to 4**: the
  editor, the compiler and the text are in them. It stops with *Banks 1 to
  4 hold the editor*. Build the program with `f9` and run it from BASIC,
  or use banks 5 and up of a machine that has them. On a machine that has
  not, bank 5 is bank 1 again, so the editor's program stops there with
  the same words.
- A copy stays in its bank: no more is copied than is left of a bank from
  the address given.
- Built to disc, a bank that the machine does not have is not an error:
  what is written lands in one of the four it has.
- A copy takes a frame for every 1,400 bytes, a whole bank twelve frames.
  The music and `time` go on through it: in Caprice32 forty copies of 4K
  took the 115 frames their length comes to, to a bank and between two.

### A program in several files

```
include "SHAPES.SB"
```

The lines of that file of the disc are compiled as if they stood there.
A line with `include` has nothing else on it; a file that is included has
no `include` of its own (*Not in this version yet*).

- Every line of the file counts as the line of the `include`: a mistake in
  the file takes the cursor to that line, and the status line says which
  line of the file it is (*Syntax error: file line 12*). A fault while
  running names the `include` line only.
- The file is a text as the editor saves it, in either of its forms. A
  text of more than 26K is not taken. Labels, constants and procedures in
  it are those of the whole program: a name may not be in two files.
- On the CPC the disc is read once for each pass of the compiler, a
  character at a time: in Caprice32 a file of 5.2K of plain text added 13
  seconds to `f5` and 6 to `f6` (a tenth less in the editor's own form).
  AMSDOS takes 2K from the room of the names for it (4.6K of them are
  left).
- `sbc` on a PC looks for the file beside the program.

## 8. Grammar

In EBNF. `{ }` repeats, `[ ]` is optional, words in quotes are keywords.
A keyword and a name next to each other are separated by a space.

```ebnf
program     = { line } ;
line        = [ ":" label ] [ statements ] [ "'" text ]
            | "include" string ;
statements  = statement { ":" statement } ;
label       = [ "." ] name ;

statement   = [ "let" ] target "=" expr
            | "goto" label | "gosub" label | "return" | "end"
            | "on" expr ( "goto" | "gosub" ) label { "," label }
            | ( "every" | "after" ) expr "gosub" label
            | "load" expr "," expr | "save" expr "," expr "," expr
            | "proc" name [ "(" [ parameter { "," parameter } ] ")" ] | "endproc"
            | "local" ( name { "," name } | "byte" name { "," name }
                      | "dim" [ "byte" ] dimension { "," dimension } )
            | name [ expr { "," expr } ]            (* the name of a procedure *)
            | "if" expr "then" [ statements [ "else" statements ] ]
            | "elseif" expr "then" | "else" | "endif"
            | "while" expr | "wend"
            | "repeat" | "until" expr
            | "for" variable "=" expr "to" expr [ "step" constant ]
            | "next" [ variable ]
            | "exit" ( "for" | "while" | "repeat" )
            | "const" name "=" constant
            | "byte" name { "," name }
            | "dim" [ "byte" ] dimension { "," dimension }
            | "data" item { "," item }
            | "read" target { "," target }
            | "restore" [ label ]
            | "bytes" constant { "," constant }
            | "words" constant { "," constant }
            | "incbin" string | "inline" constant { "," constant }
            | "print" [ expr ] { ";" [ expr ] }
            | "rem" text
            | command [ expr { "," expr } ] ;

dimension   = name "(" constant [ "," constant ] ")"       (* numbers *)
            | name [ "(" constant ")" ] [ "*" constant ] ;  (* strings: one of the two at least *)
parameter   = [ "byte" ] name ;
item        = constant | string ;
target      = variable | name "(" expr [ "," expr ] ")" ;
variable    = name ;
constant    = expr ;                    (* worked out when compiling *)

expr        = xor-expr ;
xor-expr    = or-expr  { "xor" or-expr } ;
or-expr     = and-expr { "or" and-expr } ;
and-expr    = not-expr { "and" not-expr } ;
not-expr    = [ "not" ] relation ;
relation    = shift { ( "=" | "<>" | "<" | ">" | "<=" | ">=" ) shift } ;
shift       = sum { ( "<<" | ">>" ) sum } ;
sum         = modulo { ( "+" | "-" ) modulo } ;
modulo      = product { "mod" product } ;
product     = unary { ( "*" | "/" ) unary } ;
unary       = [ "-" ] primary ;
primary     = number | string | target | "@" label
            | "@" name "(" expr [ "," expr ] ")"
            | function [ "(" expr { "," expr } ")" ]
            | "(" expr ")" ;

name        = letter { letter | digit | "_" } [ "%" | "!" | "$" ] ;
number      = digit { digit } [ "." digit { digit } ] | "." digit { digit }
            | "&" [ "H" ] hexdigit { hexdigit } | "&X" bit { bit } ;
string      = '"' { character } '"' ;
```

`command` is any statement of sections 4 and 6 that is a keyword followed by
arguments (`mode`, `ink`, `locate`, `poke`, `sprite`, …); `function` is any
function of sections 5, 6 and 7. An `if` with nothing after `then` opens a
block closed by `endif`.

## 9. Errors

### When compiling

The compiler stops at the first error and names the line. The editor puts the
cursor there.

| # | Message | |
|---|---|---|
| 1 | Syntax error | The line cannot be read as statements |
| 2 | Bad character | A character that belongs only in strings and comments |
| 3 | Line too long | |
| 4 | Name too long | More than 31 characters |
| 5 | Unknown label | Used and never defined |
| 6 | Label defined twice | |
| 7 | Type mismatch | A string where a number is wanted, a fixed-point operand of `and`, … |
| 8 | Number too large | Outside −32768…65535, or a byte outside 0…255 in `bytes` |
| 9 | Not a constant | A value needed at compile time depends on a variable |
| 10 | Defined twice | A constant, array or byte declared again |
| 11 | Not an array | A subscript on something not declared with `dim` |
| 12 | Wrong number of subscripts | |
| 13 | Wrong number of arguments | |
| 14 | No block to end here | `next` without `for`, and likewise `wend`, `until`, `else`, `elseif`, `endif`; `next` naming another variable |
| 15 | Block not closed | A `for`, `while`, `repeat` or `if` still open at the end of the program; the line is where it began |
| 16 | Exit outside a loop | |
| 17 | Too many nested blocks | More than 16 |
| 18 | Cannot assign | To a constant, or to `time` |
| 19 | Division by zero | In a constant expression |
| 20 | Step is zero | |
| 21 | File not found | `incbin`, `include` |
| 22 | Program too large | No room left for code, variables and a stack; a program with `flip` that does not end below `&4000` |
| 23 | Too many names | The compiler's own table is full |
| 24 | String expression too complex | Two joined strings at once (section 2) |
| 25 | Not in this version yet | `include` after something else on its line, or in a file that is itself included |
| 26 | Bad picture row | In `pixels`: not a whole number of screen bytes, or a pen the mode does not have |
| 27 | Expression too complex | Brackets inside brackets more than 16 deep |
| 28 | Procedure in the wrong place | `proc` not first on its line, or inside a block or another procedure; `local` outside a procedure |
| 29 | Cannot read the file | `incbin`, `include`: the file is there, and the disc could not be read to its end |

With procedures, some of the others mean more: 10 is also a procedure, a
parameter or a `local` named twice; 13 a call with too few or too many
arguments; 14 an `endproc` with no procedure open, or with a block of the
procedure still open; 7 the name of a procedure where a value is wanted.
A compiler looks at all the `proc` lines before anything else, so an error
in one of them is reported before an error in a line above it.

### While running, in debug mode

A program run from the editor (`f5`) is checked for these; the editor then
shows the line. A program built to disc (`f9`) is not checked.

| # | Message |
|---|---|
| 50 | Subscript out of range |
| 51 | Division by zero |
| 52 | Out of data |
| 53 | Stack full |
| 54 | Stopped (`ESC`) |
| 55 | Cannot read or write the file |
| 56 | Banks 1 to 4 hold the editor |

`ESC` is looked at where a program can go round again: at a `goto`, a
`gosub`, the end of a loop, and at `frame` and `pause`. A subscript that is a
constant is not checked.

## 10. Limits

| | |
|---|---|
| Characters in a line | 255 |
| Characters in a name | 31 |
| Characters in a string | 255 |
| Dimensions of an array | 2 |
| Nested blocks | 16 |
| Brackets inside brackets | 16 |
| Labels in one `on … goto` | 127 |
| Procedures | 127 |
| Timers (`every`, `after`) | 8 |
| Integer | −32768…32767 |
| Fixed point | −2048…2047.9375 |
| Sprites | 16 |
| A picture | 80 screen bytes by 200 lines: the screen |
| Tiles in a set | 256 |
| Program, variables and stack together | about 34K on a 6128 with AMSDOS alone |
| A program compiled on the CPC | 29K with its names and labels, which have 6.6K at most ([COMPILER.md](COMPILER.md)) |
| A program with `flip` | 7K of code, data and strings; 10K of variables |
