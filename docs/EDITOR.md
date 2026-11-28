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
| `CTRL-Z` | Take a step back: what was typed on the cursor's line since the cursor came to it; if nothing was, the last thing that changed the text, and at the next press the one before it (below) |
| `CTRL-O` | Type over what is there, or insert (the status line says `OVER`) |
| `COPY` | Start marking a block at this line; with a block marked, copy it |
| `CTRL-X` | Cut the marked lines, or the cursor's line if none are |
| `CTRL-V` | Paste what was copied or cut, before the cursor's line |
| `ESC` | Stop marking |
| `f0` | 80 columns (mode 2), or 40 columns with colours (mode 1) |
| `f1` | Help: these keys, then the language (below). With the cursor in a word of the language, or just after one, the card that tells of it comes first |
| `f2`, `f3` | Save, load. The name is asked for; `ESC` leaves the question. A name that ends in `.TXT` is saved as plain text |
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
| `f9` | Build: the name is asked for (`.BIN` is added to one with no ending), and the program is written to the disc with the parts of the runtime it uses, as one file that `RUN"NAME` starts. It has none of the checks |
| `CTRL-W` | After a run: what a variable of the program holds. The name is asked for; an element of an array is `t(3)`, `m(1,2)` or `n$(2)`, with numbers; a parameter or a `local` of a procedure is `proc.name`. Not after *Stack full*, nor if the program took so much memory as it ran that the compiler's list of names was written over |

A block is whole lines. What is copied or cut stays in the clipboard until
the next copy or cut; it holds 12K.

## Taking steps back

Whatever changes the stored text leaves a note of how to put it back: *this
line was that*, *this line was taken out*, *so many lines were put in
here*. The notes a key leaves are a step, and `CTRL-Z` takes back one step
at a press, the last first, and puts the cursor where it was made.

| What was done | What `CTRL-Z` gives back |
|---|---|
| Typing on a line, `DEL`, `CLR`, a replace on it | The line as it was when the cursor came to it. Until the cursor leaves the line this is no note at all: the editor still has that line as it was stored |
| A line changed and then left | The line as it was |
| `RETURN` | One line again. If the line was typed on before the `RETURN`, that is a step of its own: the first press gives the whole line as it was typed, the second as it was before |
| `DEL` at the start of a line, `CLR` at the end of one | Two lines again |
| `CTRL-D` | The line, where it was |
| `CTRL-X`, `CTRL-V` | The block back in the text; the pasted lines gone |
| `CTRL-A` | Every line it changed, in one step |

The notes have 4K: a line that was changed or taken out costs its stored
length and five bytes, lines put in cost six bytes however many they are.
When the 4K are full, the steps that start in the older half are
forgotten. A single step too large for the 4K (a block of more than that,
cut) leaves no notes at all, so that it is not taken back by halves: it
is in the clipboard. `f5` and `f9` forget every step, because the
program is written where the notes are (`f6` writes none, and forgets
none); a load and `CTRL-N` do too. A save does not. There is no step
forward again.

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

A file of plain text is another matter: it is read whole. A character of it that cannot be
stored becomes `?`, a line too long loses its end, and the status line says
that the text is not all as it was in the file. Such a text does not take
the file's name: a save asks for one, and so cannot put what is left over
the file itself without being told to.

## Files

A text on disc is its stored lines, exactly as they are in memory (the
table under *How the text is kept*), in a file with a header: AMSDOS reads
and writes such a file with one call, `CAS IN DIRECT` and `CAS OUT DIRECT`,
straight from and to the memory it is given. Until the three loose ends
after M8 were tied a program on disc was plain text, read and written a
character at a time through `CAS IN CHAR`, which costs some 2,800 T-states
for each character whatever is done with it.

| In Caprice32, frames | Plain text | As it is stored |
|---|---|---|
| Star Catcher, 209 lines: load | 353 | 105 |
| S-Type, 1042 lines, 31.5K stored: load | 1809 | 273 |
| S-Type: save | 1642 | 369 |

**Plain text is still there**, for whatever else reads text: `f2` with a
name that ends in `.TXT` writes lines ending in CR and LF. `f3` reads
either, whatever the name: when a file is opened AMSDOS says whether it
has a header, and a text of the editor is a file with one, of type 2, that
loads at `&4000` or a little below. Reading plain text, CR, LF and CR LF
all end a line, a tab becomes two spaces, and `&1A` or the end of the file
ends the text. (A CPC text file has no length of its own, only a number of
128-byte records, so one written on a PC needs the `&1A`.)
`tools/sbtext.py` writes both forms on a PC, and reads them.

### A whole text in one piece of memory

AMSDOS wants one run of addresses, the text is up to 32K, and the window
shows 16K of it. So for the one call the first page of the text is in the
window, and what is more than that lies in base memory around the window:

```
&2600 ... &3FFF | &4000 ... &7FFF          | &8000 ... &A5FF
 the last bytes |  the first 16K of the    |  what follows them:
 of the text,   |  text: its own page,     |  up to 9.5K, copied from
 if any         |  in the window           |  or to the second page
```

A text of up to 26,112 bytes is in order in its file, which loads at
`&4000`. A longer one (S-Type, with 31,538) has no more room above the
window, so its last bytes go below it and are the first of the file, which
then loads that much lower: where a file says it loads tells how it is to
be read. The two pieces outside the window are copied to and from the
second page of the text, 21 T-states a byte. For a text that reaches below
`&2C00` AMSDOS is given its 2K at `&1E00`, where the runtime of a running
program has its work areas, in place of `&2400`; on loading that means
opening the file a second time.

Before a save the lines after the cursor's are moved before the gap, so
that the text is one run from place 0, and moved back after it: the save
of S-Type above was made from its third line, with all of it to move twice.
After a load the lines are walked once, to see that each has its length
again after it and that they end where the file does: a file that is not
such lines gives *Not a text, or it cannot be read*, and an empty text.
What is *in* a line is not looked at.

On a machine whose expansion ROMs leave the top of memory below `&A800`
(more than 1K taken between them) the stack is where such a file may
reach: there a text is saved as plain text whatever its name, and one that
needs the room above the window is not read. That was tried in the tests
only.

### When the disc says no

If the disc cannot be read to the end of a file of plain text (AMSDOS says `read fail`
and is told to cancel), the lines read so far are the text, the status line
says *Read error: only a part of it is in memory*, and that text has no
name either. A text in the editor's form is read whole or not at all:
*Not a text, or it cannot be read*. A save that the disc refuses (no room, no disc) leaves the
text as it was and marked as not saved; AMSDOS writes to a file of another
name and gives it the right one only when all is on the disc, so the file
that was there is not harmed. [MANUAL.md](MANUAL.md), section 10, has each
case and what was tried.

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
| Extra page 0, `&4000` | 13.9K | The editor's code and tables; 3.3K of it is the help |
| after it | 0.8K | Its variables: the open line, a line on its way to the screen |
| the last 1K of the page | 1K | The shapes of the characters 32 to 127, copied from the ROM, and how each character of a line is to be drawn |
| Extra pages 2, 3 | 32K | The text |
| Extra page 1, `&4000` | 14.3K | The compiler and its variables ([COMPILER.md](COMPILER.md)) |
| `&0080`–`&00DF` | 96 | The routines of the system page |
| `&00E0`–`&00F0` | 17 | What the editor tells the compiler, and is told |
| `&00F1`–`&00F5` | 5 | The start of a note for `CTRL-Z`, on its way to or from under the window |
| `&2000`–`&21FF` | 512 | The list of labels, while `f7` shows it |
| `&2200`–`&22FF` | 256 | The stored form of the open line |
| `&2300`–`&23FF` | 256 | A stored line on its way to or from the text |
| `&2400`–`&2BFF` | 2K | AMSDOS's buffer while a file is open (`&1E00`–`&25FF` for a text that reaches below `&2C00`) |
| `&2600`–`&3FFF` | 6.5K | The last bytes of a text of more than 26K, while it is read or written |
| `&4000`–`&4FFF`, in base memory | 4K | The notes for `CTRL-Z` |
| `&5000`–`&7FFF`, in base memory | 12K | The clipboard |
| `&8000`–`&A5FF` | 9.5K | What the first page of a text does not hold, while it is read or written |
| the 4.6K below the top of free memory | | The stack; while the compiler runs, its tokens and trees below it |

The notes and the clipboard are under the window, where the editor itself
is seen: every byte of them goes through `x_ldir`, `x_peek` and `x_poke`
with base memory selected. (The clipboard was first at `&2C00`–`&96FF` and
written to as if all of that could be seen. From `&4000` on it could not: a
block of more than 5K went over the editor's own code. Nothing in the
tests was that long.)

The editor's page has 197 bytes left. The list of labels was 512 bytes of
it and is in base memory now, in what a running program has for the lines
of the screen. `&1DFC`–`&23FF` belongs to the runtime of a running
program, which sets it up again each time it starts.
The notes and the clipboard lie where a compiled program does: `f5` and
`f9` empty both (`f6` does not).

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
`&8800`: a text of more than 16K that is read or written whole, or a
program that is run and reaches that far, writes over it. Assembled with
`-DKS_HIGH=1` it lies at `&A800`, under the stack, for a short list of keys.

## Not done

- The find looks through the text a line at a time as text; in a long
  program it takes seconds.
- A text of more than 26K has its last bytes first in its file, and so
  cannot be an `include`.
- What is in the lines of a file is not looked at when it is loaded, only
  that they are lines: a file made to look like a text could hold
  anything.
- The firmware's own messages about a disc ("Retry, Ignore or Cancel?") are
  written over the screen; the editor draws everything again afterwards.
- A step forward again after `CTRL-Z`. And the steps are 4K, forgotten
  whenever a program is compiled to run or to be built.
