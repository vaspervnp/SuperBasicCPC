# SuperBasic CPC

A BASIC for the **Amstrad CPC 6128** made for games: a built-in full-screen
editor, **labels instead of line numbers**, and a compiler that produces native
Z80 code.

> **Status:** M0 to M7 are done, and M8 but for a real CPC. A game is written, compiled and run on the
> CPC itself, in an emulator: the editor ([docs/EDITOR.md](docs/EDITOR.md)),
> and behind `f5` a compiler that gives, byte for byte, what the reference
> compiler on the PC gives ([docs/COMPILER.md](docs/COMPILER.md)). The
> language has its game library (sprites, tiles, drawing, keyboard and
> joystick, sound, fixed point). The first game,
> [examples/starcatch.sb](examples/starcatch.sb), keeps 50 turns a second in
> Caprice32, and compiles there in under four seconds. Over nine small
> benchmarks compiled code runs 31 times faster than Locomotive BASIC with
> integer variables, from 6 to 60 times
> ([docs/BENCHMARKS.md](docs/BENCHMARKS.md)). `f9` writes the game to the disc
> as one file that `RUN"NAME` starts, and a program run from the editor is
> checked: a subscript out of range takes the cursor to its line. The larger
> language of M7 is in: procedures with parameters and variables of
> their own, labels of their own, `left$`, `right$`, `mid$`, `val`, arrays
> of strings, the timers `every` and `after`, and sound with envelopes,
> effects and music are there (nobody has listened to the music yet: the
> emulator ran silent), and so is scrolling through the display chip. The
> second game, [examples/glimmer.sb](examples/glimmer.sb), uses them: a
> cave that scrolls by, with music, at 50 turns a second in Caprice32.
> The rest of M7 is in as well: the runtime prints its own text, two to
> four times as fast as the firmware; `preshift` gives sprites at any pixel,
> `flip` a second screen to draw on, `bank` the memory beyond 64K,
> `include` a program in several files, and `tools/sbmod.py` reads the
> notes of a tracker's module. [examples/drift.sb](examples/drift.sb) uses
> the first three together. After that came a round of loose ends: notes
> with an arpeggio, a vibrato or the chip's own envelope, a division and a
> `key` that take less time, a compiler a little faster, `CTRL-Z` and help
> at a word in the editor; and then the three things that round had left:
> `CTRL-Z` takes back every step, a text loads in a fifth of the time, and a
> built program carries only the parts of the runtime it uses
> ([MILESTONES.md](MILESTONES.md), at its end).
> Nothing has been run on a real CPC yet. The order of work is in
> [MILESTONES.md](MILESTONES.md).

## Where to read

| | |
|---|---|
| [docs/GUIDE.md](docs/GUIDE.md) | **Your first game**: from an empty editor to a ship the joystick moves, in half an hour |
| [docs/MANUAL.md](docs/MANUAL.md) | The user manual: the editor, running, building, files, a PC, speed, trouble |
| [docs/REFERENCE.md](docs/REFERENCE.md) | Every statement, function and operator, in the order of the alphabet, with examples |
| [docs/LANGUAGE.md](docs/LANGUAGE.md) | The language exactly, with its grammar and its errors |
| [docs/SOUND.md](docs/SOUND.md) | Envelopes, effects, music, and how a tune is written |
| [docs/TRACKER.md](docs/TRACKER.md) | The second disc: a tracker on the CPC itself, for tunes that programs play |
| [docs/SPRITES.md](docs/SPRITES.md) | The third disc: an editor for sprites, tiles and maps on the CPC itself |
| [docs/EDITOR.md](docs/EDITOR.md), [docs/COMPILER.md](docs/COMPILER.md), [docs/CODEGEN.md](docs/CODEGEN.md), [docs/MEMORY.md](docs/MEMORY.md), [docs/TOKENS.md](docs/TOKENS.md) | How it is made, and what things cost |
| [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | How fast it is, against Locomotive BASIC |

## A first taste

```basic
' Move a sprite with the joystick
const SPEED = 2

mode 0
border 0 : ink 0,0 : ink 1,26
x = 76 : y = 170

:mainloop
  frame                          ' wait for the frame flyback (50 Hz)
  j = joy(0)
  if j and JOY_LEFT  then x = x - SPEED
  if j and JOY_RIGHT then x = x + SPEED
  if j and JOY_FIRE  then gosub shoot
  sprite 0, @ship, x, y
  sprites
  goto mainloop

:shoot
  sound 1, 120, 12, 5
  return

:ship bytes 4, 4                 ' a picture: 4 screen bytes across, 4 lines
pixelsm 0, "...11..."
pixelsm 0, "..1111.."
pixelsm 0, ".111111."
pixelsm 0, "11.11.11"
```

A label is defined with `:name` at the start of a line and used with
`goto name`, `gosub name`, `restore name`, or as the address of data with `@name`.

## Trying it

```
make                                    # the runtime, and build/sb.dsk with the first game
make run                                # boot it in Caprice32
make run PROGRAM=examples/m1demo.sb     # the same with another program
make run-ide                            # the editor: build/sbide.dsk, RUN"SB
make release                            # build/superbasic.dsk: the editor, the examples, the three games built
make tracker                            # build/sbtrack.dsk, the second disc: RUN"TRACKER makes tunes
make sprites                            # build/sbsprite.dsk, the third: RUN"SPRITES draws sprites and maps
make one                                # build/sbone.dsk: the editor, the tracker and the sprite editor on one disc
make lesson                             # build/sblesson.dsk and build/sbwork.dsk: the game of lesson.md, and a disc to make it on
make lesson-video                       # build/film/lesson.mp4: lesson.md filmed, with subtitles (needs ~/cpcemu and ffmpeg)
python3 tools/sbc.py examples/starcatch.sb -o build/star.dsk --listing build/star.lst
python3 tools/sbpic.py ship.png --masked   # an image as a picture for the source
```

`sbc` writes a `.dsk` to run with `RUN"NAME"`, or a `.bin`; `--listing` shows
the Z80 code made for every line. A mistake is reported with its line and column.

Star Catcher plays by itself until fire or the space bar is pressed; then the
joystick, `O` and `P`, or the cursor keys move the ship.

![Star Catcher in Caprice32](docs/img/starcatch.png)

The second game is Glimmer, `make run PROGRAM=examples/glimmer.sb`, or
`GLIMMER.SB` on the editor's disc: a cave goes by, with crystals to take and
mines and rock to keep away from. It too plays by itself until fire or the
space bar; then the joystick, or `Q` and `A` to climb and dive, `O` and `P`
to fall back and to press on. How it scrolls and still keeps a frame for a
turn is in [docs/LANGUAGE.md](docs/LANGUAGE.md), section 7.

![Glimmer in Caprice32](docs/img/glimmer.png)

The third is S-Type, `make run PROGRAM=examples/stype.sb`, or `STYPE.SB` on
the disc: a shooter that goes from left to right, over a moon and through
a hollow in it, with a warden at the end of each way. A tap of fire is a
bolt; fire held down charges a beam; a crate is an orb that sits on the
nose of the ship, takes a blow for it and can be thrown ahead with `X`.
The joystick, or `Q`, `A`, `O` and `P`, fly the ship. What had to be given
up to keep a frame for a turn, and what the beam of the screen asked for,
is in [docs/LANGUAGE.md](docs/LANGUAGE.md), section 7.

![S-Type in Caprice32](docs/img/stype.png)

And one small program for what the games do not use,
[examples/drift.sb](examples/drift.sb), `DRIFT.SB` on the disc: five lights
that move a pixel at a time (`preshift`), drawn where nobody sees them and
then shown (`flip`), their three shapes kept in the second 64K (`bank`).
Built with `f9` it takes 1,500 frames for 1,500 turns in Caprice32; run
with `f5` it stops at its first `bank`, because that memory is the
editor's while the editor is there.

![Drift in Caprice32](docs/img/drift.png)

The second disc is for music. `RUN"TRACKER` on `build/sbtrack.dsk` is a
tracker written in SuperBasic ([tracker/tracker.sb](tracker/tracker.sb)),
made for people who have never written a note: the letter keys play one
scale and nothing else, `ESC` `M` makes up a melody, a bass line or a drum
beat, and what it saves a program plays with
`load "TUNE.MUS", @tune(0) : music @tune(0)`.
[docs/TRACKER.md](docs/TRACKER.md) has the two minutes it takes to make a
first tune. `make hear` records the disc's tune out of Caprice32 as
`build/demo_tune.wav`.

![The tracker in Caprice32](docs/img/tracker.png)

The third disc is for pictures. `RUN"SPRITES` on `build/sbsprite.dsk` is
an editor written in SuperBasic ([sprites/sprites.sb](sprites/sprites.sb)):
pictures are drawn a pixel at a time, in mode 0 or mode 1, and saved as
`sprite`, `blit` or `tileset` want them; `TAB` goes to a map of them,
saved as `drawmap` wants it. `RUN"SHOW` on the same disc is a program of
a page that loads the three files and walks a sprite over the map.
[docs/SPRITES.md](docs/SPRITES.md) has it all.

![The sprite editor in Caprice32](docs/img/sprites.png)

`build/sbone.dsk` (`make one`) is the three discs on one, as far as one
disc goes. `RUN"DISC` asks which to start: the editor (`RUN"SB`), the
tracker (`RUN"TRACKER`) or the sprite editor (`RUN"SPRITES`). Beside them
are the texts of every example, the tune, the pictures and the map, and
there is 24K free to work in.
The texts of the tracker and of the sprite editor, and the programs that
`f9` builds of the texts, stay on their own discs: with them it would be
249K on a disc of 178K ([docs/MANUAL.md](docs/MANUAL.md), section 2).

**[lesson.md](lesson.md)** makes a whole game with all of this, from an
empty disc: *Pip and the Star*, a small Christmas metroidvania of six
rooms. It is written to be filmed: the pictures in the sprite editor, the
world in the map editor, the tune in the tracker, and the program in nine
steps that each run and each show a few things of the language. `make
lesson` builds `build/sbwork.dsk`, the three programs and 102K free to
work in, and `build/sblesson.dsk`, the same with the finished game
(`RUN"PIP`), its pictures, map and tune, and the program as it stands
after each step; that one has 39K free. The game's files are in
[lesson/](lesson/), and a player in the tests plays it from the title to
the end. `make lesson-video` films the lesson on an emulated CPC 6128
(`~/cpcemu`, floooh/chips), every key pressed by
[tools/lessonvideo.py](tools/lessonvideo.py): `build/film/lesson.mp4`,
with English subtitles that say what is being done and the machine's own
sound, for a voice to be put over it.

![Pip and the Star](docs/img/lesson-cave.png)

## Goals

1. **Speed for games.** The program is compiled to Z80 machine code, not
   interpreted. 16-bit integer arithmetic, static variables, no garbage collector.
2. **Everything on the CPC.** Write, compile and run without leaving the machine:
   editor → `f5` → the game runs → `ESC` → back in the editor.
3. **Clean code without line numbers.** Labels, structured control flow, constants.
4. **Game commands in the language.** Sprites, tiles, keyboard and joystick, sound
   and frame timing are statements, not `CALL`s to machine code.
5. **Stand-alone programs.** The finished game is saved to disc as a binary that
   runs with `RUN"GAME"`, without SuperBasic.

## Main design decisions

| Subject | Decision | Why |
|---|---|---|
| Execution | Compiler to native Z80, not an interpreter | An interpreter pays for parsing every time a statement runs; too slow for games at 50 Hz |
| Environment | Editor and compiler in memory, in the manner of Turbo Pascal | A fast write-and-run cycle with no disc swapping |
| Numbers | 16-bit integers by default, `byte`, fixed point; **no floating point** | Floating point on a Z80 is tens of times slower |
| Variables | Static, at fixed addresses | One instruction to reach them (`ld hl,(addr)`), no lookup by name |
| Strings | Fixed maximum capacity, no heap | No garbage collection pauses in the middle of a game |
| Flow | `:label` with `goto`/`gosub`, plus `if/while/for/repeat` | Labels are resolved to addresses at compile time, so `goto` is a plain `jp` |
| The 128K | Editor, compiler and source live in the extra 64K | The whole base memory is left for the game |
| Firmware | Stays active (disc, interrupts, sound); graphics write straight to screen memory | AMSDOS keeps working, without the cost of the firmware's slow graphics |
| Source files | Plain ASCII on disc | A program can also be written on a PC and put on a `.dsk` |

## The language

A summary of what version 1.0 aims for. The specification, with the grammar
and the error messages, is [docs/LANGUAGE.md](docs/LANGUAGE.md).

### Labels

- `:name` as the first thing on a line defines a label. Names are letters, digits
  and `_`, start with a letter, and ignore case.
- `:` between statements is still the separator of classic BASIC
  (`a = 1 : b = 2`). There is no ambiguity: a line never starts with a separator.
- Uses: `goto n`, `gosub n`, `on x goto a,b,c`, `on x gosub a,b,c`, `restore n`,
  `@n` (the address of the label as a number, for data).
- Labels have a name space of their own; a variable may share a label's name.
- Later: local labels `:.name`, visible only up to the next ordinary label.

### Types

| Type | Written | Range | Use |
|---|---|---|---|
| 16-bit integer | `x` or `x%` | −32768…32767 | The default |
| Byte | `byte lives` | 0…255 | Counters, map cells; 8-bit operations are clearly faster on a Z80 |
| Fixed point | `vx!` | −2048…2047.9375 in sixteenths | Smooth movement in fractions of a pixel |
| String | `name$` | up to 255 characters, fixed capacity | Texts, scores |
| Arrays | `dim a(99)`, `dim byte map(39,24)` | 1 or 2 dimensions | Maps, lists of enemies |
| Constants | `const MAXEN = 8` | — | Replaced at compile time, at no cost |

Variables need no declaration, except `byte` variables and arrays.

### Control flow

`if … then … else …` on one line and `if … / else / endif` over several,
`while … wend`, `repeat … until`, `for … to … step … next`, `goto`,
`gosub`/`return`, `on … goto/gosub`, `end`. Procedures with parameters and
variables of their own: `proc name(a, b!, c$)` … `endproc`, called by their
name, `name 1, 2.5, "three"`; a label written `:.name` belongs to its
procedure.

### Expressions

`+ - * / mod`, `and or xor not`, `<< >>`, comparisons, hexadecimal `&FF`, binary
`&X1010` (as in Locomotive BASIC). Functions: `abs sgn min max rnd int sin cos
peek dpeek len asc chr$ str$ hex$`. `sin` and `cos` use a table and an angle of
0…255, not radians.

### Game commands

| Group | Commands |
|---|---|
| Screen | `mode`, `ink`, `border`, `pen`, `paper`, `cls`, `locate`, `print`, `plot`, `line`, `fill` (rectangle), `scroll across,down` (the display chip moves the screen), `flip` (two screens: draw on the one that is not shown) |
| Timing | `frame` (wait for flyback), `time` (frame counter), `pause n` |
| Sprites, low level | `blit img,x,y` (opaque), `blitm` (masked), `blitx` (XOR) |
| Sprites, manager | `sprite n,img,x,y`, `spriteoff n`, `sprites` (draws them all, saving and restoring the background), `collide(a,b)`, `preshift img,room` (a picture at every pixel of a byte) |
| Tiles | `tileset img,w,h`, `tile x,y,n`, `drawmap map,w,h`, `mapget(x,y)` |
| Input | `key(n)`, `joy(n)`, `inkey$` |
| Sound | `sound channel,period,volume,frames`; envelopes (`env`), effects over the music (`sfx`) and tunes of three channels (`music`), played by the interrupt ([docs/SOUND.md](docs/SOUND.md)) |
| Data | `data`/`read`/`restore label`, `incbin "file"`, `pixels` and `pixelsm` (pictures as rows of pens); `load name$, address` and `save name$, address, length` for files of the disc; `bank from,address,to,address,length` copies to and from the memory beyond 64K; `include "FILE"` |
| Machine | `poke`, `dpoke`, `call`, `inline` (machine code bytes in place) |

Sprite coordinates are in pixels. A picture is drawn at the byte its `x`
falls in (steps of 2 pixels in Mode 0, of 4 in Mode 1); a set made of it by
`preshift` is drawn at the pixel.

### What it is not

- Not compatible with Locomotive BASIC. It borrows command names where that
  helps, but old programs do not run unchanged.
- No floating point.
- No direct mode (a `Ready` prompt) in 1.0; an "immediate window" is considered
  for M6.

## The editor

What follows is there and works;
[docs/EDITOR.md](docs/EDITOR.md) has every key, how the text is kept and what
things take.

- **Full screen**, with free cursor movement, insert and overwrite, splitting and
  joining lines, automatic indentation.
- **Mode 2 (80 columns)** by default, with a switch to **Mode 1 (40 columns,
  syntax colouring)** for colour monitors where Mode 2 is tiring.
- Its own fast text renderer writing straight to screen memory, and scrolling
  through the CRTC, because the firmware's `TXT OUTPUT` is slow for an editor.
- **Label navigator:** a list of every label in the program, and a jump to the
  one chosen. It replaces the `LIST 1000` of classic BASIC.
- Marking whole lines as a block, cut, copy and paste (with the `COPY` key),
  find and replace.
- Every line is **turned into tokens** as the cursor leaves it: less memory,
  faster compilation, keywords shown uniformly
  ([docs/TOKENS.md](docs/TOKENS.md)).
- On a compile or run-time error the cursor goes to the place at fault, with
  the message on the status line. `CTRL-W` then shows what a variable holds,
  a procedure's own among them (`move.dx`).
- `CTRL-Z` takes back what was done, a step at a press: typing, a split, a
  join, a deleted line, a block, a replace. `f1` on a word of the language
  opens the help at it.
- A text is saved as the editor keeps it, in a file that is read and
  written in one go: the largest game loads in 5.5 seconds. A name ending
  in `.TXT` is plain text.

The function keys (numeric keypad `f0`–`f9`):

| Key | Action |
|---|---|
| `f0` | 80 columns, or 40 with colours |
| `f1` | Help |
| `f2` / `f3` | Save / Load |
| `f4` | The disc's catalogue |
| `f5` | Compile and run |
| `f6` | Check only: compile without running |
| `f7` | Label navigator |
| `f8` | Find |
| `f9` | Build a stand-alone binary on disc |
| `ESC` | Stop marking; while a program runs, stop it and return to the editor |

## Architecture

```
        ┌────────────┐  tokens   ┌─────────────────┐  Z80   ┌───────────────┐
  keys  │   Editor   ├──────────►│    Compiler     ├───────►│  Program in   │
 ──────►│  (bank 4)  │           │   two passes    │        │  base memory  │
        │            │◄──────────┤    (bank 5)     │        │               │
        └─────┬──────┘  error +  └─────────────────┘        └───────┬───────┘
              │         line                                        │ call
        ┌─────▼──────┐                                      ┌───────▼───────┐
        │   Source   │                                      │    Runtime    │
        │ (banks 6-7)│                                      │ sprites, sound│
        └────────────┘                                      │ input, maths  │
                                                            └───────────────┘
```

### Parts

- **Runtime library.** Z80 routines at a fixed address: arithmetic
  (multiplication, division), printing, sprites, tiles, keyboard scan, sound.
  It is the same whether the program runs from the editor or on its own.
- **Editor / IDE.** Text buffer, tokenizer, files, menus.
- **Compiler.** Two passes over the tokenized source. The first collects labels,
  variables and sizes; the second emits code. Forward `goto`s are resolved
  without patching afterwards, and the code can be written straight to a file.
- **Reference compiler on the PC (`sbc`, Python).** It implements the same
  language and emits the same code as the native compiler. It serves three
  purposes: trying out the language design before it is written in assembly,
  comparing its output byte for byte with the native compiler's, and developing
  from a PC for those who prefer that.

### Code generation

A simple accumulator model: the result of every expression in `HL` (or `A` for
bytes), the second operand in `DE`, temporaries on the stack. Simple operations
are written inline; complex ones call the runtime through a jump table at fixed
addresses. [docs/CODEGEN.md](docs/CODEGEN.md) has the conventions and the code
for each statement.

```
x = x + 1          →   ld hl,(x) : inc hl : ld (x),hl
goto mainloop      →   jp mainloop
gosub shoot        →   call shoot
sprite 0,@ship,x,y →   load the arguments, call rt_sprite
```

Optimisations from the start: constant expressions computed at compile time,
8-bit operations for `byte`, shifts instead of multiplying or dividing by powers
of 2, compare and branch in one step. Since M8 a comparison with a constant
is three instructions, and a `gosub` or a call that is the last thing before
a `return` is a jump ([docs/CODEGEN.md](docs/CODEGEN.md), sections 8 and 9).

**Debug and release.** Running from the editor (`f5`) checks for `ESC` at every
`frame` and wherever the program can go round again, and checks subscripts,
divisions, `read` and the stack; each line says which it is as it starts, so
a fault takes the cursor to its line. Building to disc (`f9`) leaves all of
it out ([docs/CODEGEN.md](docs/CODEGEN.md), section 12).

### Memory map

The findings behind this map, and what is still unmeasured, are in
[docs/MEMORY.md](docs/MEMORY.md). The runtime starts at `&0100` and the
program at `&2400`: the runtime is 7.1K, and its tables lie in the last
1.5K below the program. (Until the end of M7 the program started at `&2000`;
the text printer needed the room.)

The base 64K (the same layout from the editor and in a stand-alone binary):

| Addresses | Contents |
|---|---|
| `&0000–&003F` | RST vectors (firmware) |
| `&0040–&00FF` | System page: bank switching, system variables |
| `&0100–&23FF` | Runtime library (7.1K), its tables at the end |
| `&2400– →` | The compiled program, then its variables and arrays |
| `← –&ABD0` | Stack, growing down |
| `&ABD1–&ABFB` | The frame counter and what the firmware needs to keep it; the routine that reads the shape of a character from the ROM |
| `&ABFC–&BFFF` | AMSDOS and the firmware's areas |
| `&C000–&FFFF` | Screen memory |

That leaves about 34K for the program (code, data, stack) on a 6128 with no
ROMs other than AMSDOS. The top of free memory is not a constant: every extra
ROM takes some, so the runtime reads it from the firmware at start-up.

The extra 64K, seen through the window at `&4000–&7FFF` (port `&7Fxx`):

| Bank | Value | Contents while the IDE runs |
|---|---|---|
| 4 | `&C4` | Editor, tokenizer, files, menus |
| 5 | `&C5` | Compiler, symbol table, address → line table |
| 6–7 | `&C6`, `&C7` | Source text in tokens (32K) |

The IDE's code runs inside the window, so it cannot see the source, or the part
of the program that falls in `&4000–&7FFF`, at the same time. Access goes through
small routines in the system page that copy one line at a time to a buffer
outside the window.

**Known limit:** on a 128K machine the extra banks are taken by the IDE. A game
that keeps data of its own there with `bank` must be built to disc and tested
on its own (run from the editor it stops with *Banks 1 to 4 hold the editor*),
or use the banks from 5 up of a machine with a memory expansion.

## Building SuperBasic itself

SuperBasic is written on a PC and tested in an emulator.

| Tool | Used for |
|---|---|
| [RASM](https://github.com/EdouardBERGE/rasm) | Assembling the Z80 sources |
| [iDSK](https://github.com/cpcsdk/idsk) | Creating the disc image and putting files on it |
| `tools/dsk_ext.py` | Completing the image as an Extended DSK |
| Python 3 with the `z80` package | The reference compiler `tools/sbc.py`; tests of Z80 routines and of compiled programs |
| Pillow | `tools/sbpic.py`, which turns an image into a picture; its tests are skipped without it. Also `tools/sbvideo.py` |
| ffmpeg | `tools/sbvideo.py` only: a video of a program as it runs in the emulator of the tests |
| `tools/sbmusic.py`, `tools/sbmod.py` | A text of notes to the bytes of a tune; the notes of a tracker's module to that text ([docs/SOUND.md](docs/SOUND.md)) |
| `tools/sbspr.py` | The files of the sprite and map editor, written from text and read back ([docs/SPRITES.md](docs/SPRITES.md)) |
| `tools/sbmus.py`, `tools/sbhear.py` | A tune of the CPC tracker's as a file and as text; the sound of Caprice32 recorded and its notes measured ([docs/TRACKER.md](docs/TRACKER.md)) |
| Caprice32 (snap) | Running the disc; headless runs with screenshots |

```
make          build/sb.dsk
make run      boot it in Caprice32 with RUN"SB"
make shot     boot it headless, screenshot in build/shots
make ide      build/sbide.dsk: the editor and the compiler, with the
              examples as text files
make run-ide  boot it in Caprice32; make shot-ide KEYS='...' types keys
              into it and takes a screenshot
make release  build/superbasic.dsk, the disc that is given out: the
              editor's disc with the three games built (RUN"STARCAT,
              RUN"GLIMMER, RUN"STYPE) and the benchmark; make run-release
              boots it
make tracker  build/sbtrack.dsk, the second disc: the tracker, a tune
              and a program that plays it; make run-tracker boots it
make hear     that tune played in Caprice32, recorded as
              build/demo_tune.wav, and its notes measured
make sprites  build/sbsprite.dsk, the third disc: the sprite and map
              editor, pictures, a map and a program that shows them;
              make run-sprites boots it
make one      build/sbone.dsk: the editor, the tracker and the sprite
              editor on one disc, with the texts, the tune, the pictures
              and the map; make run-one boots it with RUN"DISC, which
              asks which of the three to start
make lesson   build/sblesson.dsk, the game of lesson.md with its files
              and the program after each step, and build/sbwork.dsk, the
              three programs alone, to make the game on; make run-lesson
              starts the game
make trouble  the editor on discs that are full or cannot be read, in
              Caprice32, a screenshot of each case
make test     the runtime, compiled programs, the editor and the compiler
              in a Z80 emulator; documents checked against code
make test-packed  the same, with every program started from the file f9
              would write of it
make costs    T-states of runtime routines, compiled statements and sprites
make bench    the benchmarks against Locomotive BASIC, in Caprice32
make tokens   write the keyword table of docs/TOKENS.md
make probe    the memory experiments of docs/MEMORY.md
```

Tests come at two levels. In a bare Z80 emulator from Python, fast and with
the firmware trapped: the runtime's routines, a suite of SuperBasic programs
with the output each must give, random expressions checked against a model
of the language, the drawing routines against a model of screen memory, and
the editor, with the CPC's memory pages, against a model of an editor; and
the compiler of the CPC against the reference compiler, byte for byte. In
Caprice32: whole programs on the emulated machine.
A real 6128 is tried before each release (M8).

```
SuperBasicCPC/
├── README.md
├── MILESTONES.md
├── Makefile
├── docs/          language, tokens, code generation, the editor, the compiler,
│                  memory map, benchmarks
├── src/
│   ├── firmware.inc   firmware entries and hardware ports
│   ├── tokens.def     the keyword tokens
│   ├── runtime/       run-time library (Z80)
│   ├── ide/           the editor, and the loader that starts it
│   ├── compiler/      the compiler on the CPC
│   └── probe/         the memory experiments
├── examples/      SuperBasic programs
├── bench/         the benchmark, in SuperBasic and in Locomotive BASIC
├── tools/         the compiler (sbc.py, sbcompiler.py, sbtokens.py), sbpic.py
│                  for pictures, disc and emulator scripts, the Z80 test harness
└── tests/         unit tests; programs/ holds the suite of SuperBasic programs
```

## Open questions

Decisions to be closed by measuring, not on paper:

1. **Division of two variables** is the one slow operation: 6 times
   Locomotive BASIC where the rest is 15 to 60. It takes eight steps where
   the quotient is below 256 and sixteen otherwise; dividing by more
   constants in line is worth trying when a game needs it.
2. **Does the IDE fit in two banks?** The editor takes 11.5K of its 16K. The
   other 16K is for the compiler together with its symbol table: if that does
   not fit, the room for source shrinks or a memory expansion is required.
3. **Avoiding flicker:** `sprites` takes every sprite off the screen and
   draws it again, and nothing yet keeps the raster from showing the moment
   between. Drawing in step with the raster, or a second screen (double
   buffering), which costs 16K of the game's memory. The second game does
   the first by hand: it draws its one sprite straight after `frame`, and
   keeps it out of the rows the beam has reached by then
   ([docs/CODEGEN.md](docs/CODEGEN.md), section 10).
4. **Real hardware:** everything measured so far was measured in Caprice32.
5. **464/664:** stand-alone binaries that use no banks may also run in 64K. Not
   a goal, but it will not be prevented without a reason.

## Licence

MIT: [LICENSE](LICENSE). It covers everything in this repository: the
editor, the compiler, the runtime, the tools, the documents and the three
games. A program built with `f9` or `tools/sbc.py` has the runtime in its
file: it may be given out or sold, and what the licence asks of a copy of
the runtime, that its notice goes along, it asks of such a file too.

Nothing of Amstrad's is in the repository or on the disc: the characters
`print` draws are read from the machine's own ROM as a program runs. RASM,
iDSK and Caprice32 are other people's programs under their own licences,
and are not included.
