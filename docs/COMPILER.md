# The compiler on the CPC

`f5` in the editor compiles the program and runs it; `f6` only looks for
errors; `f9` writes it to the disc as a file of its own. This is the
compiler that does it: where it lives, what it keeps, how
long it takes, and how it is known to be right. Its sources are in
[src/compiler/](../src/compiler/); `make ide` puts it on `build/sbide.dsk` as
`SBCP.BIN`.

What it compiles is in [LANGUAGE.md](LANGUAGE.md), and what comes out in
[CODEGEN.md](CODEGEN.md): it is the reference compiler,
[tools/sbcompiler.py](../tools/sbcompiler.py), written again in Z80, routine
for routine, and the two give the same bytes.

Everything here was measured in **Caprice32 4.6.0** as a CPC 6128, and
tested in a Z80 emulator with a model of the memory pages. Nothing was run
on a real machine.

![Star Catcher, compiled on the CPC](img/native.png)

## What it is given, and what it gives

The editor closes the line the cursor is on, writes where the text is and
how much memory there is into a block of the system page, and calls the
compiler through `x_compile`:

| Address | | |
|---|---|---|
| `&00E0` | `CP_GAP` | The text is the places before this one, |
| `&00E2` | `CP_TAIL` | and those from this one on ([EDITOR.md](EDITOR.md)) |
| `&00E4` | `CP_TOP` | The last free byte of base memory |
| `&00E6` | `CP_MODE` | 0 compile; 1 only look for errors; 2 compile with the checks of a program the editor runs ([CODEGEN.md](CODEGEN.md), section 12); 4 no compiling: where is the variable named at `&2300`? |
| `&00E7` | `CP_ERROR` | 0, or the number of the error. The editor has the words |
| `&00E8` | `CP_POS` | Where in the body of the stored line the error is; `&FF` for the whole line |
| `&00E9` | `CP_LINE` | The line of the error |
| `&00EB` | `CP_END` | The first byte after the program |
| `&00ED` | `CP_VARS` | The bytes of its variables |

The compiled program lies in base memory from `&2400` up: code, then the
`DATA` items, then the string literals, as `sbc` writes them to a file.

`f5` asks for 2, `f6` for 1 and `f9` for 0. With 4 the compiler looks a name
up in the table the last compiling left, and gives its kind, its address and
its dimensions in the same block: that is how `CTRL-W` shows what a variable
holds after a run.

An error is a place in the *stored* line. The editor has the tokenizer, so it
is the editor that turns that into a column: it puts the cursor there and the
words on the status line.

## Two passes, and a look before them

Before anything else the compiler goes through the text for the lines that
begin with `proc`, and notes each procedure and its parameters: a call can
then stand above the procedure and still store every argument as what its
parameter is. Only those lines are turned into tokens, so this takes a
small part of the time of a pass.

The text is then read twice, a stored line at a time, straight from its two pages.
A line is turned into tokens (a number is worked out once, a name is found
once), a statement into a small tree for each expression, and the tree into
code. The first pass only counts the code: it finds where every label and
every variable lies. The second writes the same code with the addresses in.
Nothing is patched afterwards, and `f6` is the first pass alone.

Constants are worked out by the runtime's own routines (`SB_MUL16`,
`SB_FIXDIV` and the rest), so what the compiler folds is what the program
would have got.

The border changes every sixteen lines: a sign of life while a long program
compiles.

## Memory

| Where | Size | |
|---|---|---|
| Extra page 1, `&4000` | 14.0K | The compiler's code and tables |
| after it | 1.0K | What makes the file of a program built to disc (below) |
| after it | 0.7K | Its variables |
| after them, to `&7FFF` | 0.3K | Free |
| `&2300`–`&23FF` | 256 | The stored line being compiled |
| `&2200`–`&22FF` | 256 | A line of a file that is included, as its characters come from the disc |
| below the stack, 1.5K down | 2K | The trees of one statement: 256 nodes of 8 bytes. AMSDOS's buffer while `incbin` reads a file |
| below that | 1K | The tokens of one line |
| below that, down to `&8000` at most | up to 6.6K | The names and labels of the program, as they are met; and among them the addresses of the labels the compiler makes for itself, in blocks of 256 bytes for 128 of them |

The page is the 16K the plan gave the compiler, and it is nearly full: the
risk [MILESTONES.md](../MILESTONES.md) named. What a 255-byte line can need
was moved out of it in M5, to the top of base memory, where nothing else is
while the compiler runs. In M7 the names and labels followed, with the
compiler's own labels, when procedures (three entries each, and one more
for every parameter) made the 3K they had in the page too little; and the
words of the errors went to the editor, which shows them. The names must stay where the compiler can read
them while its own page is in the window, so they do not go below `&8000`;
the program is written under them, and may not reach them.

### Reaching what is not in the page

The compiler runs in the window at `&4000`, where the pages of the text
appear, and the program it writes goes to base memory under that window. The
routines of the system page do what must be done with another page there
(they are the editor's, with more of them now):

| Address | | |
|---|---|---|
| `&0080` | `x_ldir` | `A` = a page: `LDIR` with it in the window |
| `&0089` | `x_home` | A byte: the page of the code that is running. The routines put it back in the window before they return |
| `&008E` | `x_peek` | `A` = a page: `A` = the byte at `HL` in it |
| `&0095` | `x_poke` | Write `A` to `HL` in base memory |
| `&009D` | `x_switch` | `A` = a page: its code runs from here on |
| `&00A2` | `x_compile` | From the editor: call the compiler |
| `&00AE` | `x_run` | From the editor: run the program; its `END` comes back to the editor |
| `&00C1` | `x_keyword` | From the compiler: is a name a keyword? (The editor has the list.) With `E` = 0: store the `D` characters at `HL` as a line of the text, as the editor does a line that was typed |
| `&00D2` | `x_save` | From the editor: `CAS OUT DIRECT` with base memory in the window: `f9`. The editor changes two bytes of it, the page and the address called, to read and write a text whole with the first page of the text in the window, and changes them back |

Every byte of the program is written through `x_poke`, and every line of the
text is read through `x_ldir`.

### A file that is included

A line that is `include "FILE"` and nothing else is not compiled: the
routine that hands the compiler its next line opens the file and hands it
the lines of the file instead, one for each call, until the file ends. It
does so in each of the three scans of the text, so the disc is read three
times.

- The characters come from `CAS IN CHAR`, into the 256 bytes at `&2200`,
  up to a carriage return; `&1A` ends the file, and so does AMSDOS saying
  so. The editor's tokenizer then stores the line at `&2300`, where a line
  of the text would have been copied.
- AMSDOS needs 2K while a file is open. The first `include` takes them
  from below the names, for the rest of the compiling: the names then have
  4.6K, and must still stay above `&8000`.
- The line counter does not move while the file is read, so an error in
  the file has the number of the `include` line; its place in the line is
  given as the start, because the line the editor would show is not the
  one that is wrong. The lines of the file are counted by themselves, and
  that count goes to the editor at `&00EF` with the error: the status line
  says *Syntax error: file line 3*. (`sbc` says the same with the file's
  name.) An error that is only known when the file has ended, a block left
  open or a label that is nowhere, has no such line.
- An `include` in the file is error 25, a line of more than 255
  characters error 3, a file that cannot be read to its end error 29, and
  no such file error 21. An error anywhere closes the file.

The reference compiler does the same with the files beside the program
(`Compiler.with_files`), so that both give the same bytes and the same
error at the same line.

## Limits of its own

The reference compiler has none of these; a program that meets one compiles
with `sbc` and not on the CPC.

| | |
|---|---|
| Names and labels | 6.6K at most, in base memory above `&8000`: a variable, a constant or a procedure takes its name and 12 bytes, a label its name and 11, a parameter or a `local` one byte more. Past that: *Too many names*. 127 procedures with a parameter each take 6.1K |
| The compiler's own labels | Each `IF`, loop, procedure or comparison that needs a place to jump to takes one; every 128 of them take 256 bytes of the same 6.6K, and there may be 2,048. Past that: *Too many names* as well |
| The program | It must end below its own names, which lie 4.6K below the top of memory (the compiler's tokens, trees and stack are above them): 29K for the program and its names together (27K with an `include`, which costs AMSDOS's 2K) on a 6128 with AMSDOS alone. Past that: *Program too large* |
| `incbin` | A file with an AMSDOS header (a binary file) gives the bytes its header says; a file without one gives every byte of its records. If the disc cannot be read to the end of the file, or the file is shorter than its header says: *Cannot read the file* (29). `f6` only asks a file with a header how long it is, so it is `f5` or `f9` that finds this |

And one that both compilers have, new with this one: brackets (of an
expression, a subscript or a function's arguments) nested more than 16 deep
are the error *Expression too complex* (27).

## What it takes

In Caprice32, with Star Catcher (209 lines, 6.6K of text, 2,462 bytes
compiled):

| | Frames | Seconds |
|---|---|---|
| `f6`: looking for errors | 91 | 1.8 |
| `f5`: compiling, starting the program (which ends at once) and coming back | 189 | 3.8 |
| `f9`: typing a name of four letters, compiling, and writing 11K to the disc | 302 | 6.0 |

(The first two were taken before the checks of M6 were there: `f5` now writes
a third more code.)

That is 115 lines a second for each pass. In the Z80 emulator of the tests a
pass over the game is 5.6 million T-states, which the 1.28 of
[BENCHMARKS.md](BENCHMARKS.md) makes 90 frames: the two agree.

Since then expressions are read another way. Every operand used to go
down through the nine levels of operators, and at each the token after it
was looked for in that level's list: a seventh of the compiler's time,
when the time was sampled. Now the level of a token is looked up once and
kept with it, and an operator takes as its right side whatever binds
tighter than itself. The code and the errors are the same, byte for byte
and place for place: the tests' programs, and 2,000 more random programs,
4,000 constant expressions and 200 programs of random expressions, went
through both compilers again. `f6` on Star Catcher takes 86 frames in
Caprice32 where it took 91; on the second game, which has more
arithmetic, both passes take 26.0 million T-states in the emulator where
they took 31.6, and `f6` 221 frames in Caprice32. A text that
fills the 32K (1,043 lines, 32.9K compiled) would take 39 seconds by the same
count; it was not run in Caprice32.

The second game, [examples/glimmer.sb](../examples/glimmer.sb), is 455
lines, a third of them pictures and music: 4,700 bytes compiled (6,752 with
the checks) and 1,621 of variables. Both passes take 32.0 million T-states
in the emulator, about ten seconds on a CPC by the same count. In
Caprice32 it was loaded, compiled with `f5` and run; the time was not
taken there.

## How it is known to be right

`make test` compiles with both compilers, twice (as a program on its own,
and with the checks of one the editor runs), and compares the bytes, or the
number, line and column of the error ([tests/test_native.py](../tests/test_native.py)):

- every program of `tests/programs`, the examples and the benchmark;
- 130 lines that are wrong, each in its own way;
- 155 small programs with procedures, labels of their own, the string
  functions, the arrays of strings, the timers, the sound, the files and
  the scrolling of M7, most of them wrong, and one with 127 procedures;
- 40 programs of random expressions, those of `test_expressions.py`;
- 800 random expressions of constants, with numbers written in every way;
- 300 random programs out of a grammar of the whole language, procedures
  included, of which a third are whole programs and the rest have an error
  somewhere;
- a program of 1,043 lines, which fills both pages of the text.

While it was written, 3,000 more random programs and 4,000 more constant
expressions went through both, with no difference; and 1,500 more random
programs when procedures were added in M7.

[tests/test_ide_build.py](../tests/test_ide_build.py) goes through the
editor: `f6`, `f5`, an error and where the cursor is after it, a program run
and the editor after it, `ESC`, a fault while running and the line it leaves
the cursor on, the values of variables after it, and `f9`: the file it
writes is the runtime and what `sbc` compiles. [tests/test_debug.py](../tests/test_debug.py)
runs programs with each of the faults.

What the tests found, in the order they found it:

- **In the reference compiler:** `x<=y` with no spaces was not compiled at
  all. Its lexer took the token of `<=` for a letter (Python calls the byte
  `&F5` one), and stopped with an error of Python's own. No program of the
  suite had a comparison without spaces. The lexer now knows letters and
  digits as the bytes they are.
- **In the plan:** the trees of a statement were first given 96 nodes. Lines
  of 200 characters out of the random grammar need twice that, so they have
  256, and no longer a place in the compiler's page.
- **In the emulator runs:** the routine that feeds keys to the editor
  (`make shot-ide`) was at `&A000`, which is now where the compiler keeps its
  trees. It moved to `&8800`; the first timings, taken before that, were
  nonsense. The clipboard, which went up to `&A000`, then ended at `&9800`
  (it is under the window now, `&5000`–`&7FFF`).
- **In the new compiler:** nothing that got as far as a wrong byte. The
  programs of the suite, Star Catcher among them, came out the same the first
  time it assembled.

## The file of a program built to disc

`f9` writes the program with the parts of the runtime it uses, in a file
laid out as [CODEGEN.md](CODEGEN.md), section 1, says.
[tools/sbpack.py](../tools/sbpack.py) makes that file on a PC from pieces
in any order it likes. On the CPC AMSDOS writes a file from one run of
memory, the program may fill memory up to the compiler's own stack, and
the runtime that is cut up must be whole again for the next `f5`. So
[src/compiler/pack.asm](../src/compiler/pack.asm) makes the file where the
runtime and the program lie, and puts them back:

| `CP_MODE` | |
|---|---|
| 5 | Find the parts the program reaches (it is looked at 256 bytes at a time, in base memory outside the window). Make the three jumps `RET` where their part is not kept. Move the program down over the 1.7K below it: that leaves a hole of 128 bytes after it and 1.5K free behind that. Then each run of parts that are not kept, from the last down, changes places with all that follows it up to the hole, 1.5K at a time through the free room. Write the start, the mover and the pieces into the hole. `CP_LINE` = where the file is entered, `CP_FILE` = its length |
| 6 | Take every step back, the last first, and make the jumps `JP` again |

Between the two the editor calls `CAS OUT DIRECT`. Nothing is lost at any
moment, only out of place: a disc that refuses the file leaves the memory
as a good one does. Every move goes through `x_ldir` with base memory in
the window; to move a run upwards the second byte of its `LDIR` is made
that of `LDDR` for the call.

The steps cost time: each moves all of the program once. The third game
(10.6K of program, two runs to move) is built in the time it was; a
program of 20K that uses none of the nine parts moves six times, a second
or so before the disc starts, which was counted and not timed.

The tests build programs with `f9` in the editor's model and compare the
file with `sbpack.py`'s, and the memory after with the memory before:
three small programs with none, some and all of the parts, the second and
third games, and a program of 20K with none. In Caprice32 the first game
was built with `f9` (the catalogue shows its 10K) and run with `f5`
straight after; the files `sbpack.py` made of the three games start
there from BASIC and keep their time.

## Not done

- Nothing was run on a real CPC.
- `incbin` from a disc was tried in Caprice32 with one small file, and with one of 3K that has a sector that cannot be read.
- The compiler's page has 324 bytes left.
- `include` reads its file three times, a character at a time. In
  Caprice32 a file of 5.2K (140 lines) added 6.3 seconds to `f6` and 12.8
  to `f5`: 2.5 seconds for each K at every `f5`. Nearly all of it is
  AMSDOS handing over characters one by one. The editor now reads a text
  whole, in a file with a header; the compiler has nowhere to put a whole
  file while it compiles, and still asks for it byte by byte. A file in
  the editor's form is shorter and needs no storing, which gains a tenth:
  2.2K with 24 procedures, `f6` in 399 frames against 446 as plain text.
- A text of more than 26K, whose file has its last bytes first, is refused
  as an `include`: *Cannot read the file*.
- With the keys of `make shot-ide` in memory at `&8800`, a program whose
  names reach down that far takes the emulator run with it: an include of
  40 procedures did (their names start 2K lower, below AMSDOS's buffer),
  one of 24 did not. Nothing is at `&8800` when a person types.
- RASM 3.2.5 would not assemble `cp '='` at one place of
  `src/compiler/nodes.asm` once the file had grown (*invalid expression*,
  with a different stray character each run); the character is written as
  the number 61 there. The cause was not found.
- The compiler is not fast: some 120 lines a second. Its time is spread
  thin, with no one place that takes a tenth of it any more: reading the
  line, finding names, writing the code a byte at a time.
- Only the bytes of the runtime a program uses were to be written by `f9`
  (M6). They are all written: the runtime is at a fixed place below the
  program, so leaving parts of it out would not make the file shorter.
