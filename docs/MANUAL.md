# User manual

How to work with SuperBasic CPC: the disc, the editor, running and building
a program, files, working from a PC, and what to do when the machine says
no. [GUIDE.md](GUIDE.md) is the place to start; this is what to read after
it. [REFERENCE.md](REFERENCE.md) has every statement in the order of the
alphabet, and [LANGUAGE.md](LANGUAGE.md) the language exactly.

Everything here is as it was seen in **Caprice32 4.6.0** set up as a CPC
6128, and in the Z80 emulator of the tests. Nothing was run on a real CPC,
and where something was not tried even in an emulator, this page says so.

## 1. What it is

SuperBasic is a BASIC for writing games on an Amstrad CPC 6128, on the
machine itself. There is a full-screen editor in place of the `Ready`
prompt, labels in place of line numbers, and a compiler in place of an
interpreter: `f5` turns the program into Z80 machine code and runs it, and
`f9` writes it to the disc as a file that starts from BASIC with no
SuperBasic in sight.

A second disc has a tracker: a program for making tunes on the CPC, which
a SuperBasic program then plays ([TRACKER.md](TRACKER.md)). A third has an
editor for the pictures of a game and for its map
([SPRITES.md](SPRITES.md)).

It is not Locomotive BASIC, and does not run its programs. There is no
direct mode: nothing is typed and obeyed at once. Numbers are whole numbers,
or fixed-point ones in sixteenths: there is no floating point.

## 2. Starting

A CPC 6128, or an emulator set up as one: the editor and the compiler live
in the second 64K. A 464 or a 664 cannot run them.

```
RUN"SB
```

| On the disc | |
|---|---|
| `SB.BIN` | What `RUN"SB` starts: it loads the three below |
| `SBRT.BIN` | The runtime: what a compiled program calls for sprites, sound, numbers |
| `SBED.BIN` | The editor |
| `SBCP.BIN` | The compiler |
| `FIRST.SB` | The program of the guide |
| `STARCAT.SB`, `GLIMMER.SB`, `STYPE.SB` | Three whole games |
| `PROCS.SB`, `SOUND.SB`, `SCROLL.SB`, `M1DEMO.SB` | Small programs that show one thing each |
| `DRIFT.SB` | Lights that move a pixel at a time on two screens, their shapes kept in the second 64K (`preshift`, `flip`, `bank`). Build it with `f9` and `RUN"DRIFT`: run with `f5` it stops at its first `bank` |
| `INCBIN.SB`, `SHAPE.BIN` | A program that takes a file of the disc into itself, and that file |
| `STARCAT.BIN`, `GLIMMER.BIN`, `STYPE.BIN` | The three games as `f9` builds them: `RUN"STARCAT`, `RUN"GLIMMER` and `RUN"STYPE` start them from BASIC, with no editor |
| `BENCH.SB`, `BENCH.BAS` | The benchmark of [BENCHMARKS.md](BENCHMARKS.md) in SuperBasic, and the same in Locomotive BASIC: `RUN"BENCH` |

The disc has 26K free: a program can be worked on and built there. To
work on a disc of your own, copy `SB.BIN`, `SBRT.BIN`, `SBED.BIN` and
`SBCP.BIN` to it. They are read once, when the editor starts.

**All of it on one disc.** `make one` writes `build/sbone.dsk`, and

```
RUN"DISC
```

on it asks which of three programs to start: `1` the editor, `2` the
tracker, `3` the sprite editor. (`DISC.BAS` is twelve lines of Locomotive
BASIC that `RUN` the one chosen; each still starts by its own name.) The
disc has the four
files of the editor and the compiler, the tracker (`RUN"TRACKER`,
[TRACKER.md](TRACKER.md)) and the sprite and map editor (`RUN"SPRITES`,
[SPRITES.md](SPRITES.md)), with the texts of all the programs above and of
`PLAYMUS.SB` and `SHOW.SB`, the tune `DEMO.MUS`, and the pictures and the
map `DEMO.SPR`, `DEMO.TIL` and `DEMO.MAP`. It has 24K free. The three discs
together are 249K and a disc holds 178K, so some things stay on their own
discs: the texts of the tracker and of the sprite editor (42K: with them
the disc would be 18K too small), the three games as `f9` builds them,
`PLAYMUS.BIN`, `SHOW.BIN` and `BENCH.BAS`. `f9` makes any of those five
programs again from its text on this disc.

**A whole game, step by step.** [lesson.md](../lesson.md) makes one from
an empty disc with the three programs: its pictures, its map, its tune,
and its program in nine steps. `make lesson` writes the two discs it
uses.

`make release` writes this disc as `build/superbasic.dsk`: an Extended DSK
image that fits the 40 tracks of a real 3" disc. `make run-release` starts
Caprice32 with it. (`make ide` writes `build/sbide.dsk`, the same without
the last two rows; the tests and the screenshots use that one.)

`BENCH.SB` run with `f5` is three times slower in its first part than the
figures of [BENCHMARKS.md](BENCHMARKS.md): `f5` compiles with the checks,
which look at `ESC` at every turn of a loop. Build it with `f9` and start
it from BASIC to see those figures.

## 3. The editor

The text is the program. The cursor goes anywhere in it; what is typed is
put in, or typed over what is there after `CTRL-O`. The bottom row is the
status line: the file's name, a `*` if the text has changes that are not on
the disc, the line and column of the cursor, and the room left. A message
takes its place until the next key.

The keys used most:

| Key | |
|---|---|
| Cursor keys; with `SHIFT`; with `CTRL` up and down | Move; to the ends of the line and by screens; to the first and the last line |
| `RETURN` | A new line, starting under the first character of this one |
| `DEL`, `CLR` | Delete backwards, forwards |
| `CTRL-D` | Delete the line |
| `CTRL-Z` | Takes back what was typed on the line; pressed again, the step before that, and so on back |
| `COPY`, then `COPY` or `CTRL-X`; `CTRL-V` | Mark lines, and copy or cut them; paste |
| `f1` | Help: the keys, then the language. On a word of the language, the page that has it. A key goes on, cursor up goes back, `ESC` leaves |
| `f2`, `f3`, `f4` | Save, load, the disc's catalogue |
| `f5`, `f6`, `f9` | Compile and run; look for errors only; build to disc |
| `f7` | The list of labels: choose one and go there |
| `f8`, `CTRL-L` | Find; find the next |
| `f0` | 80 columns, or 40 columns with colours |

All of them are in [EDITOR.md](EDITOR.md).

- **A line is tidied when the cursor leaves it.** Keywords go to small
  letters and spaces at its end are dropped. A line with a character that
  belongs only in strings and comments is not left until it is put right:
  the status line says so.
- **There are no line numbers.** Places in a program have names: a line
  that begins `:name`. `f7` lists them, which is how to find one's way in a
  long program, and `CTRL-G` goes to a line by its number in the text when
  a message gave one.
- **A line holds up to 255 characters,** but one that is longer than the
  screen is wide is awkward to read: 80 columns in the mode the editor
  starts in, 40 after `f0`.
- **`CTRL-Z` takes steps back, one at a press.** First what was typed on
  the cursor's line since the cursor came to it; then, press after press,
  what was done before: a line that was changed and left, a `RETURN`, two
  lines joined, a line deleted, a block cut or pasted, a replace. The
  cursor goes where the step was. The editor keeps 4K of such steps (a
  hundred lines changed, more or less) and forgets the oldest when that is
  full; it forgets them all at `f5` and `f9`, at a load and at
  `CTRL-N`. There is no way forward again: what `CTRL-Z` took back is typed
  again.
- **The text has 32,000 bytes** in its stored form, in which a keyword is
  one byte: about a thousand lines.

## 4. Running a program

`f5` compiles the text and runs the program. The first game, 209 lines,
takes under four seconds to compile; the second, 455 lines, about ten (by
count: it was not timed).

- **If the compiler finds a mistake**, nothing runs: the cursor goes to the
  line and the column, and the status line says what is wrong
  ([LANGUAGE.md](LANGUAGE.md), section 9, has every message). The compiler
  stops at the first mistake. `f6` looks for mistakes without running.
- **When the program ends**, its screen stays until a key is pressed.
- **`ESC` stops a running program** and brings the editor back. It is
  looked at where a program goes round: at a `goto`, a `gosub`, the end of
  a loop, `frame` and `pause`.
- **A program run this way is checked as it runs.** When one of these
  happens it stops, the cursor goes to the line it was at, and the status
  line says which:

  | | |
  |---|---|
  | *Subscript out of range* | An element of an array that the array has not got |
  | *Division by zero* | |
  | *Out of data* | A `read` with no `data` left |
  | *Stack full* | `gosub` without `return`, over and over; or a program with no memory left |
  | *Cannot read or write the file* | `load` or `save`: no such file, the disc full, no room for the 2K a file needs while it is open |
  | *Banks 1 to 4 hold the editor* | `bank` with one of the four banks the editor, the compiler and the text live in. Built with `f9` the program has them |

- **`CTRL-W` after a run** asks for the name of a variable and shows what
  it held: `x`, `t(3)`, `m(1,2)`, `n$(2)`. A parameter or a `local` of a
  procedure is asked for with the procedure's name: `move.dx`.

The checks cost room and time: a checked program is a third to a half
longer, and somewhat slower. The second game still keeps its 50 turns a
second with them.

**Save before `f5`** when the program pokes memory, calls machine code, or
has pictures it might run into. Such a program can take the machine with
it, and the text is then gone.

## 5. Building a game

`f9` asks for a name, compiles the program without the checks, and writes
it to the disc as one file: the program, and the parts of the runtime it
uses. `.BIN` is added to a name with no ending. The status line then says
how long the file is. A program that only prints has 3.4K of runtime with
it; sprites and pictures add 1.7K, sound 1.2K, tiles, fixed-point numbers,
the keyboard, files and `bank` a few hundred bytes each. The first game is
9,665 bytes on the disc, the third 17,535: each 2K less than when the
whole runtime and the room it works in were written with every program.

```
RUN"NAME
```

starts it from BASIC on a CPC 6128. (A built program uses only the first
64K, and may well run on a 464 or a 664 with a disc drive: that was not
tried.)

- A built program is not checked: a subscript out of range writes
  somewhere, and nothing stops it. Get it right with `f5` first.
- `ESC` does not stop it. It runs until its `end`, which resets the
  machine.
- Files that the program reads as it runs (`load`) must be on the disc it
  is run from. A file taken in with `incbin` is part of the program
  already.
- A program, its variables and its stack have about 34K together.
- The second 64K of the machine is the program's own once it is built:
  `bank` copies to and from it. Run from the editor the same program
  stops with *Banks 1 to 4 hold the editor*, so a game that keeps its
  levels there is tried built.

## 6. Files

| Key | |
|---|---|
| `f2` | Saves the text. The name is asked for, with its ending: `game.sb` |
| `f3` | Loads a text, in place of the one in memory. If that has changes, the editor asks first, and only `Y` goes on |
| `f4` | The catalogue of the disc |
| `CTRL-N` | A new, empty text |

`ESC` leaves a question without doing anything.

A text on the disc is in the editor's own form: its lines as the editor
keeps them in memory, with a keyword as one byte, in a file that AMSDOS
reads and writes in one go. The first game loads in 2 seconds and the
third, which fills the memory, in 5.5; it saves in 7.5. (In Caprice32:
105, 273 and 369 frames.)

**A name that ends in `.TXT` is plain text instead**: lines that end in CR
and LF, for whatever else reads text. `f2` with such a name writes it, and
`f3` reads either form, whatever the name: it sees which it is. Plain text
goes through AMSDOS a character at a time, and that is slow: the third
game took 36 seconds to load so, and 33 to save.

On a PC a program is plain text, written with any editor.
`tools/sbtext.py` copies it into the form the CPC's editor has (or, to a
name ending in `.TXT`, into plain text for the CPC), and back; `iDSK` puts
the file on a disc image:

```
python3 tools/sbtext.py game.sb GAME.SB
iDSK disc.dsk -i GAME.SB -t 1
python3 tools/sbtext.py --text GAME.SB game.sb     # a file from a CPC disc, back to text
```

(`-t 0` in place of `-t 1` for a `.TXT`. A line that the editor would not
store, with a character that belongs only in strings outside one, stops
`sbtext.py`, which says which line.)

A program may be in several files: a line `include "PART.SB"` stands for
the lines of that file, which the compiler reads from the disc when it
comes to the line. The file is a text like any other, written and saved
in the editor; the text that has the `include` lines is the one to have
in the editor for `f5`. Three things to know: a mistake in a file takes
the cursor to the line of its `include`, and the status line says which
line of the file it is (*Syntax error: file line 12*); the disc is read
three times over at each `f5`, a character at a time whatever the file's
form, which is slow (a file of 2K with 24 procedures: 8 seconds at each
`f6`, 13 at each `f5`; as plain text a tenth more); and the disc with the
files must be in the drive. A text of more than 26K cannot be included:
its lines are not in order in its file.

## 7. Working on a PC

Everything the CPC does with a program, a PC does faster, and an emulator
runs the result. `tools/sbc.py` is the same compiler, in Python: the two
are tested to give the same bytes for every program of this project.

```
python3 tools/sbc.py game.sb -o build/game.dsk --listing build/game.lst
make run PROGRAM=game.sb
```

The first writes a disc with `GAME.BIN` on it, to start with `RUN"GAME`,
and a listing of the Z80 code made for every line. The second builds and
starts Caprice32 with it.

| Tool | |
|---|---|
| `tools/sbc.py` | The compiler: a `.sb` text to a `.bin` or a `.dsk` |
| `tools/sbpic.py` | An image file to the `pixels` or `pixelsm` lines of a picture, or of a set of tiles |
| `tools/sbmusic.py` | A text of notes to the `bytes` of a tune or a sound effect ([SOUND.md](SOUND.md)) |
| `tools/sbmod.py` | The notes of a tracker's module (`.MOD`) to that text of notes |
| `tools/sbtext.py` | A text file to the form the CPC's editor has on its disc, and back |
| `tools/sbhelp.py` | The cards of `f1`, `src/ide/help.txt`, to what the editor holds (`make` runs it) |
| `tools/sbvideo.py` | A video of a program in mode 0, with its sound, as it runs in the Z80 emulator of the tests: not a recording of a CPC, and its first lines say what differs |
| `tools/stypeplay.py` | The same of S-Type, with a script that holds the joystick and plays |

The README says what must be installed for them and for `make`.

## 8. Making it fast

A game's loop is `frame`, `sprites`, and then the turn's work. If the work
takes longer than a fiftieth of a second, that turn takes two, and nothing
on the screen says so: the game is only slower.

- **Count.** `time` counts frames. Let the program count its own turns and
  print both numbers when it ends: they should be the same.
- **Print little in the loop.** A frame is twelve characters in mode 0,
  twenty-three in mode 1, twenty-eight in mode 2, and nothing else. Print
  the figure that changed, or draw a score as tiles.
- **Use bytes** (`byte n`, `dim byte m(...)`) for counters and for maps:
  they are worked with in about half the time.
- **Spread the work.** What happens rarely need not happen in one turn: a
  figure of the score now and the next one a turn later.
- **Ask only when it can matter.** `collide` is not free. (`key` and `joy`
  read the keyboard themselves and take half what they did: under a
  hundredth of a frame.)
- **Small sprites.** A sprite of 16 by 16 pixels in mode 0 takes almost a
  quarter of a frame: with four of them there is no room left for the
  turn's work.

[CODEGEN.md](CODEGEN.md), section 10, has what everything costs, and
[LANGUAGE.md](LANGUAGE.md), section 7, how a game that scrolls keeps its
time.

## 9. How much room

| | |
|---|---|
| The text in the editor | 32,000 bytes in its stored form |
| A program compiled on the CPC | 29K with the list of its names, which has 6.6K at most; 2K less of both with an `include` |
| A program, its variables and its stack | About 34K |
| A program with `flip` | 7K of code and data below the second screen, 10K of variables above it |
| Memory for `bank` | 64K on a 6128, when the program is built; more with an expansion |
| A string | 255 characters; 40 unless `dim` says otherwise |
| An array | Two dimensions |
| Sprites | 16 |
| Timers | 8 |
| Procedures | 127 |

A program too large for the compiler on the CPC (*Program too large*, *Too
many names*) may still compile with `tools/sbc.py` on a PC, which has only
the 34K to keep to. The whole list is in [LANGUAGE.md](LANGUAGE.md),
section 10, and [COMPILER.md](COMPILER.md).

## 10. When the machine says no

| What happens | What to do |
|---|---|
| `SuperBasic cannot start: SBRT.BIN, SBED.BIN or SBCP.BIN is missing or cannot be read. Reset the machine.` | The disc `RUN"SB` was typed on has not got all four `.BIN` files, or one of them is damaged. The message stays until the machine is reset (`CTRL`, `SHIFT` and `ESC`) |
| A message on the status line and the cursor on a line, after `f5`, `f6` or `f9` | A mistake in the program: section 9 of [LANGUAGE.md](LANGUAGE.md) |
| *Program too large* | The code, the variables and a stack do not fit: smaller arrays, fewer pictures. On the CPC the list of names counts too: the same program may fit when compiled on a PC |
| *Too many names* | Shorter names help a little, fewer help more; or compile on a PC |
| *String expression too complex* | Two joined strings at once: put one in a variable first |
| The program stops with the cursor on a line | One of the checks of section 4: the status line says which, and `CTRL-W` shows the variables |
| The program is slow | Section 8 |
| The machine hangs or resets when the program runs | The program ran into its data, or poked where it should not. The text is lost unless it was saved |
| A message of the disc system in the middle of the screen (`Drive A: read fail`, `Retry, Ignore or Cancel?`) | It is AMSDOS that asks, and it is answered as in BASIC: `R`, `I` or `C`. The editor draws its screen again afterwards |

### The disc

What the editor does when the disc says no. Each of these was tried in
Caprice32 on discs made for it, one with a kilobyte free and two with a
sector that cannot be read (`make trouble` does it all again, with a
screenshot of each), and in the tests with a disc that fails on purpose.

| What was done | What happens |
|---|---|
| `f3` of a text in the editor's form, and a sector of the file cannot be read; `C` for Cancel | *Not a text, or it cannot be read*, and the editor has an empty text with no name: such a file is read whole or not at all |
| The same, and `I` for Ignore | AMSDOS hands over whatever the disc gave for the bad sector. If that is still lines one after the other, the text is loaded with it; if not, the message above |
| `f3` of a plain text (`.TXT`), and a sector cannot be read; `C` for Cancel | *Read error: only a part of it is in memory*. The lines before the bad sector are in the editor, **without the file's name**: `f2` asks for a name with none offered, so the part does not go over the whole file by a slip of the hand. (Seen in Caprice32 when every text was plain; since then in the tests only) |
| `f3` of a file that is not a text | A file with a header that loads at `&4000` and is not lines: *Not a text, or it cannot be read*. Any other file is read as plain text, for what that is worth |
| `f3`, and a file too long for the editor, or with lines it cannot store | *Loaded, but not all of it as it was*, and no name either |
| `f3` with a name that is not on the disc, or a drive with no disc in it | *No such file, or no disc*. The text that was in the editor is still there |
| `f2` to a disc with no room for the text | *Not saved: the disc refused*. The text is in memory as it was, still marked `*`. A file of that name on the disc is as it was, and nothing is left behind: the disc had as many free kilobytes after as before. Put in a disc with room and press `f2` again |
| `f9` to a disc with no room | The same: *Not saved: the disc refused*, and nothing on the disc |
| `f5`, and the program's own `save` finds the disc full, or its `load` a sector that cannot be read | The program stops at that line: *Cannot read or write the file*. Built with `f9`, it goes on with nothing saved or loaded: a program cannot ask whether it worked |
| `f5`, and a file of an `incbin` cannot be read | *Cannot read the file*, with the cursor on the line |
| `RUN"SB` on a disc without one of the four files | The message at the top of this section |

Not tried: a disc that is write-protected, a disc taken out in the middle
of a save, a directory with all its 64 names in use (in the tests the
editor answers a file that cannot be closed as it answers a full disc),
and all of it on a real drive.

### Memory

| What was done | What happens |
|---|---|
| Typing with the text full | *Memory full*: no new line is taken. Delete something, or save and split the program |
| Copying more than the clipboard holds (12K) | *The clipboard is full: not all was taken*. With `CTRL-X` the lines that were not taken stay in the text |
| `CTRL-Z` after cutting a block of more than 4K | *Nothing to undo*: such a step does not fit the notes. The block is in the clipboard: `CTRL-V` |
| A program too large, or with too many names | *Program too large*, *Too many names*: section 9 |
| A program that calls itself for ever, or has no memory left as it runs | With `f5`: *Stack full*, and the cursor on the line. Built with `f9` nothing looks, and the machine hangs or resets |
| More sprites than there is room to keep what they cover | The sprite that has no room is not drawn. Nothing says so |

## 11. What is not there

- A way forward again after `CTRL-Z`; a direct mode; floating point.
- A file that is included including another (AMSDOS reads one file at a
  time); the cursor inside an included file.
- `flip` together with `scroll`, and `flip` in a program of more than 7K.
- Pictures without a mask placed to the pixel: `preshift` is for masked
  ones.
- A tracker's samples: `tools/sbmod.py` takes the notes of a module, an
  arpeggio and a vibrato on the row of a note, and the sounds are
  envelopes ([SOUND.md](SOUND.md)).
- A real CPC. Everything was done in emulators, without sound: nobody has
  heard the music.
