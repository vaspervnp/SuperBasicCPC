# The editor

What the editor of SuperBasic CPC does, how it keeps the text, and how it
draws. The sources are in [src/ide/](../src/ide/); `make ide` builds
`build/sbide.dsk`, and `RUN"SB` on it starts the editor.

Everything here was measured in **Caprice32 4.6.0** as a CPC 6128, and
tested in a Z80 emulator with a model of the memory pages and of the
firmware calls the editor makes (`tests/ide.py`). Nothing was run on a real
machine.

![The editor in mode 2](img/editor.png)

![The editor in mode 1, with colours](img/editor40.png)

## Keys

| Key | |
|---|---|
| Cursor keys | Move. Left at the start of a line goes to the end of the one before; right at the end, to the start of the next |
| `SHIFT` + left, right | The start, the end of the line |
| `SHIFT` + up, down | A screen up, down |
| `CTRL` + up, down | The first, the last line of the text |
| `RETURN` | Split the line at the cursor. The new line starts under the first character of the old one |
| `DEL` | Delete the character before the cursor; at the start of a line, join it to the one before |
| `CLR` | Delete the character under the cursor; at the end of a line, join the next one to it |
| `TAB` | Spaces to the next even column |
| `CTRL-D` | Delete the line |
| `CTRL-Z` | The cursor's line as it was when the cursor came to it, if it was changed since; else the line `CTRL-D` took last, back where it was. No more than that |
| `CTRL-O` | Type over what is there, or insert (the status line says `OVER`) |
| `COPY` | Start marking a block at this line; with a block marked, copy it |
| `CTRL-X` | Cut the marked lines, or the cursor's line if none are |
| `CTRL-V` | Paste what was copied or cut, before the cursor's line |
| `ESC` | Stop marking |
| `f0` | 80 columns (mode 2), or 40 columns with colours (mode 1) |
| `f1` | Help: these keys, then the language (below). With the cursor in a word of the language, or just after one, the card that tells of it comes first |
| `f2`, `f3` | Save, load. The name is asked for; `ESC` leaves the question |
| `f4` | The disc's catalogue |
| `CTRL-N` | A new, empty text |
| `f7` | The list of labels: up and down choose, `RETURN` goes there, `ESC` stays |
| `f8` | Find: from the cursor on, capitals and small letters the same |
| `CTRL-L` | Find the next one |
| `CTRL-R` | Replace the one at the cursor (the new text is asked for) and find the next |
| `CTRL-A` | Replace every one from the cursor to the end of the text |
| `CTRL-G` | Go to a line by its number |
| `f5` | Compile the program and run it, with its checks. When it ends its screen stays until a key is pressed. `ESC` stops it, and so does a fault (a subscript out of range, a division by zero, no `DATA` left, a full stack): the cursor is then on the line it was at, and the status line says why |
| `f6` | Look for errors only: the status line says how long the program is |
| `f9` | Build: the name is asked for (`.BIN` is added to one with no ending), and the program is written to the disc with the runtime, as one file that `RUN"NAME` starts. It has none of the checks |
| `CTRL-W` | After a run: what a variable of the program holds. The name is asked for; an element of an array is `t(3)`, `m(1,2)` or `n$(2)`, with numbers; a parameter or a `local` of a procedure is `proc.name`. Not after *Stack full*, nor if the program took so much memory as it ran that the compiler's list of names was written over |

A block is whole lines. What is copied or cut stays in the clipboard until
the next copy or cut.

Before a text with changes is replaced (`f3`, `CTRL-N`) the editor asks, and
only `Y` goes on.

At an error of the compiler ([COMPILER.md](COMPILER.md)) the cursor goes to
the line and the column where it is, and the status line says what it is.

## Help

`f1` shows cards of 24 lines of 40 columns: two side by side in 80
columns, one in 40. The first two are the editor's keys; the other eight
are the language, each statement and function with what it takes, the
names the language has and the 27 colours:

![Help: pictures and sprites, keys and sound](img/help.png)

Any key goes on to the next cards, cursor up or left goes back, and `ESC`,
or a key at the last cards, comes back to the text, which is as it was.

The cards are [src/ide/help.txt](../src/ide/help.txt), with a line of
`----` between two. `tools/sbhelp.py` stores them for the editor with their
pairs replaced: the two bytes met most often next to each other become one
new byte, again and again, until all 256 are in use. A byte of the stored
help is then the end of a card (0), the end of a line (1), a character (2
to 96) or a pair (97 to 255), each half of which may be a pair again; the
deepest goes six down. The 5.9K of the ten cards take 3.2K that way, table
and all, and the routine that unfolds them is 48 bytes.

The tests go through every card in both widths and compare the screen
with the file; they also look for every keyword of the language, and every
name it has, on the cards.

## A line is stored as the cursor leaves it

The line the cursor is on is plain text, up to 255 characters. When the
cursor leaves it, it is turned into its stored form
([TOKENS.md](TOKENS.md)), and what the screen then shows is that form turned
back: keywords in small letters, no spaces at the end.

A line that cannot be stored is not left. That is a line with a character
outside `&20`–`&7E` that is not in a string or a comment, or one whose
stored form would be longer than 255 bytes. The cursor goes to the fault,
the status line says which it is, and the line can be corrected.

A file is another matter: it is read whole. A character of it that cannot be
stored becomes `?`, a line too long loses its end, and the status line says
that the text is not all as it was in the file. Such a text does not take
the file's name: a save asks for one, and so cannot put what is left over
the file itself without being told to.

## Files

A program on disc is plain text: lines ending in CR and LF, and the byte
`&1A` after the last. On reading, CR, LF and CR LF all end a line, a tab
becomes two spaces, and `&1A` or the end of the file ends the text. A CPC
text file has no length of its own, only a number of 128-byte records, so a
file written on a PC needs the `&1A`: `tools/sbtext.py` copies a file that
way.

If the disc cannot be read to the end of the file (AMSDOS says `read fail`
and is told to cancel), the lines read so far are the text, the status line
says *Read error: only a part of it is in memory*, and that text has no
name either. A save that the disc refuses (no room, no disc) leaves the
text as it was and marked as not saved; AMSDOS writes to a file of another
name and gives it the right one only when all is on the disc, so the file
that was there is not harmed. [MANUAL.md](MANUAL.md), section 10, has each
case and what was tried.

Files are read and written a character at a time through AMSDOS, which is
slow: the 6.6K of Star Catcher loads in 7.5 seconds and saves in 6.7; a text
that fills the memory loads in 36.

## The status line

The bottom row: the file's name, `*` if the text has changes that are not on
disc, the cursor's line and column, and the free bytes of the text. A message
takes its place until the next key.

## How the text is kept

The text has the 32K of extra pages 2 and 3 (`&C6`, `&C7`): place 0 to 16383
in the first, the rest in the second. It is stored lines, each followed by
one more byte with its length again, so that the lines can be walked
backwards as well as forwards:

| Bytes | |
|---|---|
| *n* | A stored line: its length *n*, its indent, its body, `&00` |
| 1 | *n* again |

The lines lie in two runs, with all the free room between them:

```
place 0                    t_gap           t_tail                    32768
  | lines before the cursor's |   free room   | the cursor's line, and after |
```

Moving the cursor a line takes one line across the gap. A new line, or a
deleted one, moves nothing else. Going far takes each line between across:
from the first line to the last of a full text, 508 lines, in 0.9 seconds.

While the editor has the cursor's line open as text it is in neither run. Its
stored form is kept aside, and goes back as it is if the line was not
changed.

The editor refuses a new line when fewer than 520 bytes are free, and
refuses to leave a line that has grown past what is free.

### Reaching the text

The editor's code runs in extra page 0, in the same window at `&4000` where
the pages of the text appear. Two routines in the system page do the copying,
and every access to the text goes through them:

| Address | | |
|---|---|---|
| `&0080` | `x_ldir` | `A` = a page: select it, `LDIR`, select the page of the running code again |
| `&008E` | `x_peek` | `A` = a page: `A` = the byte at `HL` in it |

The compiler uses the same two, and the system page has more for it and for
running the program: [COMPILER.md](COMPILER.md) lists them all, 96 bytes.

A run that crosses from one page to the next is copied in two parts. What is
copied to or from is always in base memory outside the window.

## The screen

25 rows of 80 columns in mode 2, or of 40 in mode 1, written straight to
screen memory with the firmware's characters, which are copied from the
lower ROM once.

**Scrolling is by hardware.** The firmware is given a new screen offset
(`SCR SET OFFSET`) and every row moves at once. A cell's place in memory is
therefore counted from the offset: `(offset + row × 80 + column) and 2047`,
its eight lines at `&C000 + line × &800 + place`.

The rows take 2000 of those 2048 places. The 48 left over are just behind
the bottom row, and a roll brings them, or part of the row that leaves the
screen, into view. So:

- the 48 places not on the screen are kept blank;
- the status line uses only its first 48 columns (24 in mode 1): the rest of
  the bottom row is what a roll down brings to the top row;
- after a roll the editor draws the line that came in and the status line
  again, and blanks what went off the screen.

For each row the editor remembers how many cells it has drawn on, and clears
only those.

**Mode 1** has four pens: the background, plain text, keywords, and strings
with comments. The cursor's own line is plain while it is open; it gets its
colours when the cursor leaves it.

### What things take

In Caprice32, with Star Catcher loaded (209 lines), in fiftieths of a second:

| | Frames |
|---|---|
| 100 times cursor down, 77 of them scrolling | 111 |
| 100 times cursor up | 115 |
| 16 times a screen up or down | 153 |
| The list of labels | 16 |
| A find through all of it | 48 |
| Go to a line (in the full text of 508 lines, half way) | 36 |

A line scrolled takes a little over a frame, so holding a cursor key, which
repeats 25 times a second, is kept up with.

## Memory

| Where | Size | |
|---|---|---|
| Extra page 0, `&4000` | 13.0K | The editor's code and tables; 3.3K of it is the help |
| after it | 1.3K | Its variables: the open line, a line on its way to the screen, the labels |
| the last 1K of the page | 1K | The shapes of the characters 32 to 127, copied from the ROM, and how each character of a line is to be drawn |
| Extra pages 2, 3 | 32K | The text |
| Extra page 1, `&4000` | 14.3K | The compiler and its variables ([COMPILER.md](COMPILER.md)) |
| `&0080`–`&00DF` | 96 | The routines of the system page |
| `&00E0`–`&00EE` | 15 | What the editor tells the compiler, and is told |
| `&2200`–`&22FF` | 256 | The stored form of the open line |
| `&2300`–`&23FF` | 256 | A stored line on its way to or from the text |
| `&2400`–`&2BFF` | 2K | AMSDOS's buffer while a file is open |
| `&2C00`–`&96FF` | 26.7K | The clipboard |
| `&9700`–`&97FF` | 256 | The line `CTRL-D` took last, for `CTRL-Z` |
| the 4.6K below the top of free memory | | The stack; while the compiler runs, its tokens and trees below it |

The editor's page has 703 bytes left. It had 191 until the shapes of the
characters above 127 were no longer kept in it: such a character is rare
in a program, and its shape is fetched from the ROM when it is drawn.
`&1DFC`–`&23FF` belongs to the
runtime of a running program, which sets it up again each time it starts.
The clipboard lies where a compiled program does: `f5` and `f9` empty it
(`f6` does not).

## Trying it in an emulator

```
make run-ide                 # boot the editor in Caprice32
make shot-ide KEYS='F3 "starcat.sb" RETURN DOWN*30 F7'
make shot-ide KEYS='F3 "starcat.sb" RETURN F5'      # the game, compiled there
```

Caprice32 cannot be told to press the function or cursor keys. `make
shot-ide` therefore boots `SBT.BIN`, the loader with a list of keys in it:
it puts a routine of its own in the place of the firmware's `KM WAIT KEY`,
which gives the editor those keys and then holds. `tools/idekeys.py` has the
words of `KEYS`; `START` and `TIME` type the frames that the keys between
them took, which is where the table above comes from. The routine lies at
`&8800`: a long clipboard, or a program that is run and reaches that far,
writes over it.

## Not done

- The find looks through the text a line at a time as text; in a long
  program it takes seconds.
- Files are read and written a character at a time.
- The firmware's own messages about a disc ("Retry, Ignore or Cancel?") are
  written over the screen; the editor draws everything again afterwards.
- Undo is the one line of `CTRL-Z`: the cursor's line as it was, or the
  last line that `CTRL-D` took. A split, a join, a paste and a replace
  are not undone, and what `CTRL-Z` did is not either. An undo of every
  step would have each change of the text written down as it is made; the
  editor changes the text in a dozen places, and that was not rewritten.
  Compiling, loading and a new text forget the line that was deleted.
