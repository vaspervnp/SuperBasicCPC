# Milestones

The plan for building SuperBasic CPC. The design is described in
[README.md](README.md).

## Why this order

1. **The runtime and the language first, the IDE after.** Speed in games is
   decided by the generated code and the sprite routines, not by the editor.
   These are tried first, through a compiler on the PC.
2. **The language is frozen before a compiler is written in assembly.** The
   reference compiler in Python changes in minutes; the native one in Z80 does
   not. A real demo game (M3) is the test of the language before the freeze.
3. **The reference compiler judges the native one.** Both must produce the same
   bytes from the same source, so checking the native compiler is automatic.

Every milestone ends with something that runs and can be shown.

| # | Milestone | Size | Depends on | State |
|---|---|---|---|---|
| M0 | Infrastructure and toolchain | Small | — | Done |
| M1 | Language specification and runtime core | Medium | M0 | Done |
| M2 | Reference compiler on the PC | Large | M1 | Done |
| M3 | Game library and first game | Large | M2 | Done; `env`, `sfx` moved to M7 |
| M4 | Editor on the CPC | Large | M0 (alongside M2–M3) | Done |
| M5 | Native compiler | Very large | M3, M4 | Done |
| M6 | Build to disc and debugging | Medium | M5 | Done |
| M7 | Advanced features | Large | M6 | |
| M8 | Finishing and version 1.0 | Medium | M7 | |

Sizes are relative to each other, not estimates of time.

---

## M0 — Infrastructure and toolchain

**Goal:** from `make` to a binary that runs in an emulator, and the assumptions
of the memory map checked.

- [x] Folder layout, `.gitignore`
- [x] Choice of licence: MIT ([LICENSE](LICENSE)), chosen when M7 was finished
- [x] Assembler: RASM
- [x] `Makefile`: assemble → binary with an AMSDOS header → Extended DSK image
      (iDSK, completed by `tools/dsk_ext.py`)
- [x] Emulator: Caprice32, for running by hand (`make run`) and headless with
      screenshots (`make shot`)
- [x] Test harness in Python on a Z80 emulator: load a binary, call a routine,
      check registers, memory and T-states (`tools/z80test.py`, `make test`)
- [x] A "hello" in assembly that loads with `RUN"SB"` and prints through the
      firmware (its place on the disc is taken in M1 by `src/demo`)
- [x] Experiments: `HIMEM`, loading at low addresses, banks `&C4–&C7`, code
      running inside a bank with the firmware and AMSDOS active (`make probe`)
- [x] `docs/MEMORY.md` with the memory map and the findings

**Done when:** one `make run` builds the disc and opens the emulator with the
program running; one `make test` passes at least one test of a Z80 routine; the
bank experiments are recorded with their results.

**Outcome:** every assumption held in Caprice32. One gain: offering AMSDOS the
memory up to `&B0FF` leaves the program 1280 bytes more than the first plan,
with free memory ending at `&ABFB`. Nothing has been run on a real 6128.

---

## M1 — Language specification and runtime core

**Goal:** a written specification of the language, and the routines every
program needs.

Specification:

- [x] `docs/LANGUAGE.md`: grammar (EBNF), types, label rules, operator
      precedence, list of errors
- [x] `docs/TOKENS.md`: the token table, shared by the editor and both
      compilers, written from `src/tokens.def`; a reference tokenizer in
      Python (`tools/sbtokens.py`)
- [x] `docs/CODEGEN.md`: register conventions, calling the runtime, the code
      pattern for each statement the runtime supports so far
- [x] The fixed-point format decided, with its cost measured: 12.4 (`make costs`)

Runtime:

- [x] Start-up (`KL ROM WALK`, top of memory, stack), exit, jump table at fixed
      positions
- [x] 16-bit arithmetic: multiplication, division, remainder, signed comparisons
- [x] Printing a number and a string, `locate`, `cls`
- [x] `mode`, `ink`, `border`, `pen`, `paper`, `frame`, `pause`, `time`
- [x] `rnd`, `randomize`, `abs`, `sgn`, `min`, `max`
- [x] Fixed point: multiplication, whole part
- [x] Unit tests for every routine, with boundary values. `frame` and `pause`
      need interrupts and are tried only in Caprice32

**Done when:** a program written by hand in assembly, following `CODEGEN.md`
and calling only the runtime, runs correctly in the emulator.

**Outcome:** `examples/m1demo.sb`, compiled by hand as `src/demo/demo.asm`,
prints what it should in Caprice32 (`make shot`), fifty frames counted as
fifty. The runtime is 664 bytes. Three names of the first design changed so
that `draw`, `off` and `map` stay free for programs: `sprites`, `spriteoff`,
`drawmap`. One thing seen: in Mode 1, placing the cursor and printing 27
characters through the firmware took four frames. A game cannot print much
that way while it moves, which the editor's own text renderer (M4) will also
serve.

---

## M2 — Reference compiler on the PC (`sbc`)

**Goal:** `sbc game.sb -o game.dsk` produces a program for the CPC.

- [x] Tokenizer according to `TOKENS.md` (done in M1)
- [x] Lexer over stored lines
- [x] Parser with error messages that give line and column
- [x] First pass: labels, variables, constants, code sizes
- [x] Second pass: code generation
- [x] Labels: `:name`, `goto`, `gosub`/`return`, `on … goto/gosub`, `@name`
- [x] Integer expressions, with constants computed at compile time
- [x] `if/else/endif`, `while/wend`, `repeat/until`, `for/next`, `exit`
- [x] `const`, `byte`, `dim` (1 and 2 dimensions), 8-bit operations for bytes
- [x] `print`, `peek`/`poke`/`dpeek`/`dpoke`, `call`, `inline`
- [x] `data`/`read`/`restore label`, `bytes`, `words`, `incbin`
- [x] Basic strings of fixed capacity: assignment, joining, comparison, `len`,
      `asc`, `chr$`, `str$`, `hex$`
- [x] A listing with addresses and the code generated for each line (`--listing`)
- [x] Test suite: every program has an expected output and is checked in the
      Z80 emulator (`tests/programs`); random expressions against a model of
      the language; every compile error with its line and column
- [x] Benchmarks against Locomotive BASIC (loops, arithmetic, arrays, calls)

**Done when:** the whole suite passes and the benchmark figures are recorded in
`docs/BENCHMARKS.md`. From then on, claims about speed rest on those figures.

**Risk:** if the figures disappoint, the code generation model is revised here,
while the compiler is still in Python.

**Outcome:** `tools/sbc.py` compiles the core language. Nine benchmarks run 29
times faster than Locomotive BASIC with integer variables: between 40 and 57
times for arithmetic, arrays, calls and decisions, 16 for an empty loop, 15
for multiplying two variables and 5 for dividing them. The plain patterns of
M1 were revised on the way: comparisons, constant multiplications and
divisions by powers of two are written in line, bytes are worked in 8 bits,
`and`/`or` between comparisons stop early, and the multiply and divide
routines take a shorter way when an operand fits a byte. `docs/CODEGEN.md`
now says exactly what the compiler writes, for the native compiler to match.
Fixed point was left for M3, with the game library that needs it.

---

## M3 — Game library and first game

**Goal:** a complete, playable game written entirely in SuperBasic.

- [x] Table of screen line addresses (one table: the three modes share it)
- [x] `blit`, `blitm`, `blitx`, clipped at the edges of the screen
- [x] Sprite manager: `sprite`, `spriteoff`, `sprites`, saving and
      restoring the background
- [x] `collide(a,b)`
- [x] Tiles: `tileset`, `tile`, `drawmap`, `mapget`
- [x] `key(n)`, `joy(n)`, `inkey$`, through the firmware's own scan
- [x] `sound channel, period, volume [, frames]`
- [x] Fixed point, and `sin`/`cos` from a table
- [x] `plot`, `line`, `fill`
- [x] `pixels` and `pixelsm`: pictures written in the source as rows of pens
- [x] A tool that turns an image into sprite and tile data (`tools/sbpic.py`)
- [x] Demo game 1 (original, one screen): `examples/starcatch.sb`
- [x] Measured: how many sprites of a given size fit in one 50 Hz frame
      (`make costs`, `docs/CODEGEN.md` section 10)
- [x] `LANGUAGE.md` revised with what writing the game showed

**Done when:** the game runs steadily at 50 Hz in the emulator and the language
is declared frozen for 1.0 (except the features of M7).

**Outcome:** Star Catcher is 209 lines of SuperBasic and compiles to 2.5K. In
Caprice32, playing by itself, 20 of 14,000 turns of its loop took two frames
and the rest one. It got there in three steps, each of which went into
`LANGUAGE.md` as advice: the sprites were made a third faster (one pass over
the screen for a sprite up to 16 bytes wide, about 75 T-states a byte); the
score is drawn with tiles, because the firmware takes a seventh of a frame to
print one character; and a catch spreads its work over two turns. A turn is
about 66,000 of a frame's 79,872 T-states, 48,000 of them the five sprites.

What is not as the plan had it:

- `env`, `sfx`, `load` and `save` are moved to M7. `sound` plays a tone for a
  number of frames, which the game found enough.
- `key` asks the firmware (about 800 T-states) and not the hardware. A scan
  of its own would be faster, and would have to be kept from disturbing the
  firmware's.
- `line` is correct and slow, about 1,000 T-states a pixel: it sets one
  pixel at a time. `fill` was like it and now works in bytes (a 16 by 16
  rectangle in mode 0: 7,600 against 39,800).
- A picture starts on a screen byte, so it moves 2 pixels at a time in mode
  0. Pixel accuracy is the pre-shifted sprites of M7.
- `drawmap` draws a 20 by 25 map in about a third of a second.

Sections 1 to 6 of `LANGUAGE.md` are frozen.

---

## M4 — Editor on the CPC

**Goal:** a program is written, saved and loaded again on the CPC itself. It
does not depend on the compiler and can go on alongside M2–M3.

- [x] Loader that puts the runtime in base memory and the IDE in the banks
- [x] System page routines for reaching the source from code inside a bank
- [x] Fast text renderer for Mode 2, scrolling through the CRTC
- [x] Text buffer in banks 6–7, inserting and deleting lines
- [x] Tokenizer and detokenizer in Z80 (the same token table as `sbc`)
- [x] Cursor movement, insert and overwrite, splitting and joining lines,
      automatic indentation
- [x] Status line: file name, line and column, free memory
- [x] Saving and loading ASCII through AMSDOS, disc catalogue
- [x] Label navigator (`f7`)
- [x] Blocks: mark, cut, copy, paste
- [x] Search and replace
- [x] Switch to Mode 1 with syntax colouring
- [x] Tests: the Z80 tokenizer gives the same bytes as `sbc`'s for the whole suite

**Done when:** the source of the M3 game is loaded, changed and saved in the
editor with nothing lost, and scrolling stays smooth in a file that fills the
room available.

**Risk:** the editor not fitting in 16K. Measured early, as soon as the
renderer, the buffer and the tokenizer exist.

**Outcome:** the editor is 8.3K of code and takes 11.5K of its page with its
variables. Star Catcher is loaded, changed, saved and loaded again, in the
tests and in Caprice32. A scrolled line takes a little over a frame (100
lines in 111 frames), whatever the size of the text, because the text is two
runs of lines with the free room between them: moving the cursor moves one
line. In a text that fills the 32K, the way from the first line to the last
takes 0.9 seconds. [docs/EDITOR.md](docs/EDITOR.md) has the rest.

What is not as the plan had it, or was learned on the way:

- A block is whole lines.
- The line the cursor is on has no colours in Mode 1 until the cursor leaves
  it, and the status line is 48 columns wide (24 in Mode 1), not the whole
  row: the cost of scrolling by hardware.
- Files go through AMSDOS a character at a time: 7.5 seconds to load the
  6.6K of the game, 36 for a text that fills the memory. (No longer: see
  *the three that were left*, at the end.)
- A text file on a CPC disc must end with `&1A`.
- Caprice32 cannot be made to press function keys, so the emulator runs of
  the editor go through a loader that feeds it keys (`make shot-ide`).
- The editor's tests found nothing in the tokenizer, and several things in
  the tests themselves. The model of an editor they compare with is 100 lines
  of Python.

---

## M5 — Native compiler

**Goal:** `f5` in the editor compiles and runs the program; `ESC` returns.

- [x] Parser and code generation in Z80, built on `CODEGEN.md`
- [x] Symbol table in bank 5
- [x] Writing the code to base memory from inside a bank
- [x] Two passes, with a sign of progress
- [x] Error report: the cursor on the line, the message on the status line
- [x] Running: entering the program and a clean return (screen, colours,
      interrupts, banks)
- [x] Stopping with `ESC`: where the program waits for a frame. At every
      line, with the other checks of debug mode: M6
- [x] `incbin` from disc while compiling
- [x] Differential tests: for every program of the suite, the native compiler
      and `sbc` produce identical bytes
- [x] Compile time measured for the M3 game

**Done when:** the M3 game is written, compiled and run entirely on the CPC,
and the differential tests pass.

**Risk:** the largest piece of assembly in the project. If the compiler with
its symbol table does not fit in one bank, the choices are: less room for
source, a compiler in two phases loaded one after the other, or requiring a
memory expansion.

**Outcome:** Star Catcher is loaded in the editor, compiled and run with
`f5`, in Caprice32: 3.8 seconds from the key to the game (1.8 for `f6`, which
only looks for errors). The compiler is 12.2K of Z80, `tools/sbcompiler.py`
written again routine for routine, and the two give the same bytes: for every
program of the suite and the examples, for 1,100 random expressions, for 300
random programs out of a grammar of the whole language (and the same error at
the same column for those that are wrong), and for a program of 1,043 lines
that fills the text. [docs/COMPILER.md](docs/COMPILER.md) has the rest.

What is not as the plan had it, or was learned on the way:

- The compiler fits its page, with 3.3K left for names and labels: enough for
  the game five times over, not for any program that fits the 32K of text.
  What one line needs while it is compiled (its tokens, the trees of a
  statement) is at the top of base memory instead, so a program compiled on
  the CPC can be 30K long, not 35K.
- `ESC` is looked at by the runtime's `frame`, not by code at every line: the
  compiled code is still the same wherever it runs, and a loop without a
  `frame` cannot be stopped until M6.
- The address → line table of M6 has no room in the compiler's page.
- A new error for both compilers: brackets more than 16 deep (27).
- The differential tests found a fault in the *reference* compiler (a
  comparison written without spaces, `x<=y`, was not compiled at all) and
  none in the new one that reached a wrong byte: every program of the suite
  came out the same the first time the compiler assembled. Writing it from a
  compiler that already worked, routine for routine, is why.
- 115 lines a second for a pass. A text that fills the memory would take
  some 40 seconds.

---

## M6 — Build to disc and debugging

**Goal:** giving out a finished game, and finding errors without guessing.

- [x] `f9`: a stand-alone binary (runtime and program) that runs with `RUN"NAME"`
- [x] Release mode: no checks for `ESC` or bounds
- [x] Run-time errors in debug mode (array bounds, division by zero, stack
      overflow, no `DATA` left), returning to the source line
- [x] Address → line table: not a table; every line of a program the editor
      runs says which it is
- [x] Showing the values of variables after a stop (`CTRL-W`)
- [ ] Only the parts of the runtime a program uses are written out: not done
- [ ] Optional: an immediate window that runs one statement: not done

**Done when:** a disc holding only the built game starts on a clean 6128, and a
deliberate bounds error takes the cursor to the right line.

**Outcome:** in Caprice32, Star Catcher is built with `f9` (11K, six seconds
with the typing of its name), the machine is reset, and `RUN"GAME` starts it;
and a `FOR` that runs past the end of an array stops with *Subscript out of
range* and the cursor on its line, after which `CTRL-W` shows `t(3) = 6`.
The disc that was started from had the other files of the IDE on it as well:
Caprice32 does not write a changed disc back, so the file could not be taken
out to a disc of its own.

What is not as the plan had it, or was learned on the way:

- There is no table from addresses to lines. A program compiled for the
  editor notes the number of each line as it starts it (six bytes, 26
  T-states), and the runtime's own checks look there. The compiler's page
  had no room for a table, and nothing needs one.
- The first version called the runtime at every line, to look at `ESC` and
  the stack as well. Star Catcher took 57% longer for a turn, and missed its
  frame half the time. Now those two are looked at only where a program can
  go round again (a `goto`, a `gosub`, the end of a loop): 15% longer, and
  the game keeps its 50 turns a second from the editor too.
- Division by zero and `read` past the `DATA` are found by the runtime, which
  the editor tells that it is running the program: no code for them in the
  program.
- The parts of the runtime a program does not use are still written by `f9`.
  The runtime lies at a fixed place below the program, so the file would be
  no shorter without them; it would take a compiler that can put the program
  lower. Not done, like the immediate window.
- `f5` and `sbc --debug`, `f9` and `sbc`: the same bytes each way, for every
  program of the differential tests.

---

## M7 — Advanced features

**Goal:** what a larger game needs. Each item stands alone; the order will
follow what the demo games ask for.

- [x] `proc`/`endproc` with parameters and local variables
- [x] Local labels `:.name`
- [x] The full set of string functions: `left$`, `right$`, `mid$`, `val`,
      arrays of strings
- [x] `env` and `sfx`: envelopes and sound effects, played by the frame
      interrupt ([docs/SOUND.md](docs/SOUND.md)). Not listened to yet
- [x] `load` and `save` of memory to disc, and `@name(i)` for the address
      of an element of an array, so that a file has somewhere to go
- [x] A text printer of the runtime's own, several times faster than the
      firmware's. `print` draws its characters itself, with a cursor, a pen
      and a paper of its own; the shape of a character is read from the
      ROM by eleven bytes at the top of memory, because the runtime lies
      under that ROM. 800 characters in Caprice32: 65 frames in mode 0, 34
      in mode 1, 28 in mode 2, where the firmware took 193, 132 and 64. A
      control character, a character past the end of a line and one below
      the last row still go to the firmware, which rolls the screen as it
      always did. It took the runtime past its room: a program now starts
      at `&2400`, 1K higher, and has 34K
- [x] `line` that steps along the screen instead of setting pixels: one
      with both ends on the screen goes from byte to byte, 280 T-states a
      pixel where it took 1,050; one with an end off the screen is still
      drawn a pixel at a time, which is what leaves out the part that is
      not there. Both set the same pixels. 264 bytes of the runtime
- [x] `every n gosub label` and `after n gosub label`. The interrupt counts
      the frames; the subroutine is called from `frame`, between two
      statements, because the runtime and the firmware cannot be entered
      again from an interrupt
- [x] Data in the extra banks, with memory expansions supported:
      `bank from, address, to, address, length` copies between two banks,
      256 bytes at a time through base memory.
      Bank 0 is the program's own memory, 1 to 4 the second 64K of a 6128,
      5 and up an expansion. A program the editor runs may not touch 1 to
      4, which hold the editor and its text: *Banks 1 to 4 hold the
      editor*. Banks 1 to 4 were written and read back in Caprice32, with
      no byte wrong; an expansion was then tried only in the tests (and
      in Caprice32 later: the end of this file)
- [x] Sprites with pixel accuracy: `preshift picture, room` makes a set of
      a masked picture, one copy for each pixel of a byte, each a byte
      wider; `sprite` and `blitm` given the set draw the copy `x` asks
      for, at no cost in time but the choosing. Masked pictures only. The
      tests compare every `x` with a model, pixel by pixel; in Caprice32
      a set was at first only seen drawn at even places (odd ones later:
      the end of this file)
- [x] Double buffering with screen swapping: `flip` shows what was drawn
      and draws on the other of two screens, the second at `&4000`. Seen
      in Caprice32: a screen filled while hidden appears whole. The
      program must then end below `&4000` (7K of code and data: *Program
      too large* otherwise), its variables go above `&8000`, and it
      cannot `scroll`. Characters the firmware prints go to the
      screen that is shown
- [x] Scrolling the screen through the CRTC: `scroll across, down`, in
      steps of a character and of a row; every drawing routine follows a
      scrolled screen. No part of the screen stays still, and the steps are
      not finer than the chip gives. The display chip is told of a step by
      the interrupt of the next frame flyback, so that it shows in the
      frame after `frame`, whatever the program was doing
- [x] Music from a tracker. `music` plays tunes of three channels in the
      project's own format, written as text and converted by
      `tools/sbmusic.py`; `tools/sbmod.py` writes that text from a module
      (a `.MOD` of four channels and 31 samples): three of its channels,
      the notes and when they start, speed and tempo, the order of the
      patterns, the volume. The chip cannot play samples: each sample is
      given an envelope or a drum by hand, and the effects of the tracker
      are left out. Tried on modules the tests build, not yet on one a
      musician saved
- [x] `include "FILE"` for programs in several files: the lines of the
      file are compiled where the line stands, by both compilers with the
      same bytes. The CPC reads the file once in each of its passes, a
      character at a time. A mistake in the file is reported at the line
      of the `include`, and a file may not include another. Tried from the
      editor in Caprice32 with one file
- [x] Demo game 2 (with scrolling and music): `examples/glimmer.sb`, a
      cave that goes by. Scrolling, three tunes and two effects, envelopes,
      eighteen procedures, a timer. 3,000 turns in 3,000 frames in
      Caprice32, with the music playing and the keyboard read, built to
      disc and run from the editor. Nobody has played it with a keyboard
      or heard it: it was run by itself, and by a test that holds keys
      down in the Z80 emulator

**Done when:** the second demo game is playable and uses at least scrolling,
music and procedures.

That is met, as far as an emulator without a player and without sound can
say. Writing the game showed three things, all put right:

- A turn of `examples/scroll.sb` with a step in it did **not** fit in a
  frame, though [docs/CODEGEN.md](docs/CODEGEN.md) said so: the T-states
  of the Z80 emulator had been compared with a frame of the CPC, where the
  same code takes 1.28 times as long. In Caprice32 400 turns took 554
  frames. The example now draws its column as two pictures: 400 turns, 400
  frames.
- The runtime drew a tall, narrow picture the slow way on a scrolled
  screen nearly always, because it only asked whether the place where
  screen memory goes round lay between the picture's first byte and its
  last. It now asks row by row.
- `scroll` told the display chip at once, and the step showed a frame
  early or a frame late as the turn happened to be short or the music
  long. The frame flyback tells it now.

The items that neither game needed were written after M8, in the order
the list has them. None of the three games uses them, so each was tried
with a small program of its own: in the Z80 emulator of the tests, and
once in Caprice32, as each item says. With the text printer in, all three
games were run again in Caprice32: S-Type 6,000 turns in 6,000 frames,
Glimmer 3,000 in 3,000.

---

## M8 — Finishing and version 1.0

- [x] Peephole optimisation, and the benchmarks run again. What a peephole
      pass usually does, remembering what the registers hold and leaving
      out a load of what is there already, was measured first on the code
      of both games: about 1% of the bytes, because each statement loads
      its own operands and stores its result. It was not written. Two
      things the measuring showed were worth more, and both compilers have
      them, byte for byte the same:
  - an integer compared with a constant, as every `for` with a constant
    limit does at each turn, is `ld de` / `or a` / `adc hl,de` and a jump
    on the overflow flag: 6 bytes and 29 T-states where it was 9 and 40.
    A turn of an empty `for` went from 88 T-states to 77;
  - a `gosub`, a procedure call or a call of the runtime that is the last
    thing before a `return` or an `endproc` is a jump: a byte and 17
    T-states less, and nothing on the stack. In the code the editor runs
    this happens only when both are on one line, because each line stores
    its number first; a routine that ends by calling itself on the line
    before its `return` is still *Stack full* under `f5` and goes round
    for ever built with `f9`.

  The nine benchmarks in Caprice32: 509 frames, from 526; against
  Locomotive BASIC 30 times faster, from 29 ([docs/BENCHMARKS.md](docs/BENCHMARKS.md)).
  Star Catcher compiles to 2,462 bytes from 2,492, Glimmer to 4,700 from
  4,742. Glimmer was compiled again on the CPC in Caprice32 and ran; the
  frames of neither game were counted again, the code being the same but
  shorter.
- [x] User manual, command reference, a "your first game" guide:
      [docs/MANUAL.md](docs/MANUAL.md), [docs/REFERENCE.md](docs/REFERENCE.md),
      [docs/GUIDE.md](docs/GUIDE.md). The guide's programs were typed into
      the editor key by key in Caprice32 and run there; the tests compile
      them and every example of the reference with both compilers, and fly
      the guide's ship with a joystick. Nobody but their author has read
      them yet
- [x] Help inside the editor (`f1`): ten cards of 40 columns, two of the
      editor's keys and eight of the language (every statement and
      function with what it takes, the names of keys and joystick, the 27
      colours), two side by side in 80 columns and one in 40
      ([docs/EDITOR.md](docs/EDITOR.md)). Their 5.5K are stored in 3.0K,
      pairs of bytes replaced by one, and the editor's page then had 412
      bytes left (191 now). Seen in Caprice32 in both widths; the tests compare
      every card on the screen with the text it was made from. It does not
      start at the word under the cursor. Found on the way: the message
      for a text read in part was a character short, its full stop.
- [ ] A real CPC 6128
- [x] Behaviour with a full disc, full memory, read errors. Eleven cases
      in Caprice32 on discs made for them (`make trouble`), and the same in
      the tests with a disc that fails on purpose;
      [docs/MANUAL.md](docs/MANUAL.md), section 10, has what happens in
      each. Five things were wrong and are put right:
      - a sector that could not be read was taken for the end of the file:
        the editor said *Loaded* with a part of the text, kept the file's
        name, and the next save would have put the part over the file.
        The same in `load` of the runtime and in `incbin` of the compiler
        (now error 29, *Cannot read the file*);
      - a text that was cut as it was read kept the file's name too;
      - AMSDOS's words stayed on the screen after an `incbin` it could not
        read;
      - *Cannot read or write the file* had a stray character after it;
      - the loader's message about a missing file was gone at once: it
        went back to a BASIC that was no longer there, and the machine
        reset.

      Not tried: a write-protected disc, a disc taken out in the middle of
      a save, a full directory, and any real drive
- [x] Release disc image with examples: `make release` writes
      `build/superbasic.dsk`, the editor's disc with every example as
      text, the three games built (`RUN"STARCAT`, `RUN"GLIMMER`,
      `RUN"STYPE`) and the benchmark both ways (`BENCH.SB`, `BENCH.BAS`).
      20 files, 17K free, within the 40 tracks of a real disc. In
      Caprice32 the catalogue was read, the three games were started from
      BASIC, Glimmer, S-Type and the benchmark were loaded in the editor
      and run with `f5`, and `RUN"BENCH` started in Locomotive BASIC. The
      tests read the image and compare every file with what the sources
      make. The image is built, not kept in the
      repository, and no version number is on it yet: that waits for a
      real CPC
- [x] A third game, asked for when the rest of M8 was done:
      [examples/stype.sb](examples/stype.sb), *S-Type*, a shooter that
      goes from left to right. It has what the kind is known by, made
      anew: two ways (a moon, and a hollow with a roof), a warden at the
      end of each, a shot that is charged into a beam, an orb that takes a
      blow and can be thrown, crates, three kinds of foes; music of two
      channels. 1,042 lines, 10,593 bytes compiled (15,154 with the checks).
      In Caprice32 6,000 turns take 6,000 frames built to disc, through
      both ways, both wardens and most of a second lap; compiled in the
      editor, 6,001. To get there it went from three foes and two shots
      to two foes and one shot, from three channels of music to two, and
      its foes stand still on the turn of a step; its first version was
      late in 140 turns of 3,000 ([docs/LANGUAGE.md](docs/LANGUAGE.md),
      section 7). Four things were found that no test saw:
  - the test computer did not clear the screen at `mode`, as the firmware
    does; a second game in one run showed it, and it does now;
  - a screenshot showed a warden with one line of itself. A sprite with a
    high number that stands high on the screen is drawn after the beam
    has passed it, in every frame: foes in the top third were not seen
    at all. The game now numbers its sprites from the top of the screen
    down at every turn, and draws its board last, in the last row
    ([docs/CODEGEN.md](docs/CODEGEN.md), section 10). In a copy of the game
    that keeps its foes high they were whole in six screenshots of six;
    two things close together near the top can still lose a frame.

  - a video was made of it with a script at the joystick
    (`tools/stypeplay.py`), five minutes without a blow, and the score went
    past 9999: the board had four figures and began again. It has five now,
    and the game holds the score as those figures and nothing else, so it
    stops at 99999 and the best is kept the same way;
  - the same video was first tried with the game playing by itself, and
    its pilot lost all three lives in the first wave. Counted over 20
    minutes of the emulator, it began 23 games and came to the end of 6;
    100 of its 116 blows were drifters, which swing faster than the ship
    climbs. It now waits at an end of a drifter's swing, shoots when the
    drifter will be there as the bolt is, and leaves the swing before the
    drifter comes: 13 games of 13 in the same time, and 8 blows. It costs
    more: 2,500 T-states became 6,500 with two drifters there, in the turn
    that had most to spare.

      Its text takes 31.5K of the editor's 32K when it is loaded, and the
      editor adds no line with less than 520 bytes free: there are 750 to
      work on it with, and a test says so. Nobody has played it with a
      joystick in their hand, or heard it
- [ ] Optional: a ROM version for ROM boards
- [ ] Optional: stand-alone binaries checked on a 464/664

**Done when:** someone who has not seen the project follows the guide and gets
a sprite moving with the joystick, without help.

---

## After M8 — seven loose ends

Asked for as a list when M7 was finished, and done in its order. Nothing
here was run on a real CPC either.

- [x] **What M7 left unseen, seen in Caprice32.**
  - `bank` with the machine set to 576K: each of 32 banks kept what it was
    given. Run from the editor, banks 1 to 4 give *Banks 1 to 4 hold the
    editor* and the cursor's line.
  - That check found a fault: on a 6128 by itself bank 5 is bank 1 again,
    and a program run from the editor that wrote to bank 5 wrote over the
    editor, which did not come back. The runtime now looks, for such a
    program, whether the bank is one of the first four under another
    number, and refuses it.
  - A long copy had the interrupts off for 6,900 T-states at a time, which
    is longer than the firmware can be late for a frame flyback. They stay
    on now; the frame's work puts the program's memory back in the window
    while it plays the music. Forty copies of 4K take 114 to 116 frames,
    which is what their length comes to.
  - `preshift`: eight pictures and four sprites at even and odd places in
    mode 0, and at each of the four pixels of a byte in mode 1, read back
    from the screenshots: all where they were asked for.
  - `include` with a file of 5.2K: 6.3 seconds more for `f6`, 12.8 for
    `f5`. A file with 40 procedures took the emulator run down, one with
    24 did not: the routine that types keys for these runs lies at
    `&8800`, where the names reach when AMSDOS has taken 2K above them.
- [x] **A program that uses them:** [examples/drift.sb](examples/drift.sb).
      It showed that `fill` is a dear way to rub out a small picture (a
      blank picture drawn with `blit` takes half the time), and that a
      count of turns against `time` must start on a frame, not in the
      middle of one. 2,996 turns in 2,996 frames, eleven shapes fetched
      from their bank on the way.
- [x] **Limits of the new statements.** The first `flip` copies the screen
      to the second one; `cls` with two screens clears the one drawn on; a
      `bank` copy ends where its bank ends; a mistake in an included file
      is reported with its line in the file. A file still cannot include
      another: AMSDOS reads one file at a time.
- [x] **Speed.**
  - Division: eight steps where the quotient is below 256. 800 T-states on
    average over all operands, from 1,450; DIVVAR 160 frames from 178; the
    nine benchmarks 491 from 509, 31 times Locomotive BASIC.
  - `key` and `joy` read a line of the keyboard themselves: the whole
    statement 386 and 363 T-states in the emulator, where the firmware's
    part alone was 625 and 440. In Caprice32 they see the keys it types,
    and the firmware still gets its characters.
  - The compiler reads expressions without going down nine levels for
    every operand: 18% less time on the second game, 5% on the first. Both
    compilers still give the same bytes for everything the tests have, and
    for 6,200 more random programs and expressions.
  - Loading a text was looked at and left: four fifths of its time is
    AMSDOS handing over one character at a time, and reading a file whole
    needs a file with a header, which is no longer a text any editor can
    write.
- [x] **Room.** The editor's page had 191 bytes left and has 703, with
      what follows in it: it no longer keeps the shapes of the characters
      above 127, and fetches one from the ROM when it draws it. The
      compiler's page has 1.6K left. The runtime has 170 bytes left of
      its 7.2K. A built program still carries the whole runtime: leaving
      out what it does not use needs a runtime that can be put together
      at other addresses, which this one cannot.
- [x] **The editor.** `f1` opens at the card of the keyword under the
      cursor. `CTRL-W` shows a parameter or a `local` (`proc.name`) and an
      element of an array of strings. `CTRL-Z` puts the cursor's line back
      as it was, or brings back the line `CTRL-D` took. That is not an
      undo of every step, which was not written.
- [x] **Sound.** A note may have an arpeggio or a vibrato, or take its
      volume from the chip's own envelope; `tools/sbmusic.py` writes them
      (`p47`, `w42`, `h10,400`) and `tools/sbmod.py` takes the first two
      from a module where they stand on the row of a note. 224 bytes of
      the runtime, and 7% more time for a tune that uses none of them.
      Nobody has heard them.

With all of it in, the games were run again in Caprice32: S-Type 6,000
turns in 6,000 frames built to disc and 6,001 from the editor, Glimmer
3,000 turns with none late.

## After that — the three that were left

Three of the seven were done by halves, and said so: an undo of one line,
a loading time looked at and left, a built program with the whole runtime.
They were asked for next. Nothing here was run on a real CPC either.

- [x] **`CTRL-Z` takes back every step.** Whatever changes the stored
      text leaves a note of how to put it back (*this line was that*,
      *this line was taken out*, *so many lines were put in here*), the
      notes of one key are a step, and each press takes the last step
      back: typing on a line, `RETURN`, a join, `CTRL-D`, a cut, a paste,
      a replace. 4K of notes in base memory under the window; when they
      are full the older half goes. `f5`, `f9`, a load and a new text
      forget them. There is no step forward.
      In the tests: every kind of step, a text taken back to nothing, a
      history longer than the notes, a step too large for them. In
      Caprice32: a line split, deleted and brought back by three presses
      in the first game, which then compiled and ran.
- [x] **A text is read and written whole.** A text on disc is its stored
      lines in a file with a header, which AMSDOS reads and writes with
      one call. In Caprice32 the first game loads in 105 frames where it
      took 353, the third (31.5K, the memory nearly full) in 273 where it
      took 1,809, and saves in 369 where it took 1,642. A name that ends in
      `.TXT` is still plain text, and `f3` reads either.
      The window shows 16K and AMSDOS wants one piece, so the rest of a
      long text lies around the window for the call: up to 9.5K above it,
      and what is more than that below it, as the first bytes of the file
      ([docs/EDITOR.md](docs/EDITOR.md)). `include` takes a text in either
      form, still a byte at a time: a tenth faster, no more.
      `tools/sbtext.py` writes and reads both forms on a PC.
- [x] **A built program has the parts of the runtime it uses.** The
      runtime is seventeen files; `tools/sbparts.py` finds from the
      sources which of them each entry of the jump table reaches. Eight
      are always needed, 3.3K; random numbers, fixed point, pictures and
      sprites, tiles, the keyboard, sound, files and `bank` are left out
      of the file of a program that does not call them, and so is the
      1.7K between the runtime and the program. The file has its pieces
      one after the other and is entered at 38 bytes that move them into
      place ([docs/CODEGEN.md](docs/CODEGEN.md), section 1).
      The three games on the disc are 9,431, 11,669 and 17,301 bytes,
      each 2K shorter; the benchmark is 4,501 from 10,066. They start
      from BASIC in Caprice32 and keep their time: S-Type 6,000 turns in
      6,000 frames, Glimmer 3,000 with none late. The disc has 26K free
      where it had 17K.
      `f9` makes the same file where the runtime and the program lie, and
      puts them back ([docs/COMPILER.md](docs/COMPILER.md)). Every test
      that runs a program runs it from such a file too, with the parts
      that were left out filled with `HALT` (`make test-packed`): none
      stops.
- [x] **Found on the way.**
  - The clipboard was written to as if all of it could be seen from the
    editor's page. From `&4000` on it could not: copying a block of more
    than 5K wrote over the editor. It is 12K under the window now, and
    goes through the system page.
  - The first `f9` that packed a file did it from the 1.5K below the
    program, which is where a long program then moved to; and it lost the
    parts it left out, which the next `f5` needed. The tests found both
    before Caprice32 did.
  - A program on its own used to find zeros in the runtime's work areas,
    from its file. The runtime clears what it reads there itself now.
- [ ] **Still not.** A step forward after `CTRL-Z`. An `include` read
      whole. A text of more than 26K as an `include`. Leaving out half of
      a part: a program that plays one note carries all of the sound.

## After that — a tracker on a second disc

Music made on the CPC itself, by people who do not write music, for
SuperBasic programs to play ([docs/TRACKER.md](docs/TRACKER.md)).

- [x] **A tune can be a file.** A word of a tune that is below `&2400` is
      a distance from the tune's first byte, so a tune can lie anywhere:
      `load "TUNE.MUS", @room(0) : music @room(0)`. And a stream can set
      an envelope (`&A7`), so a tune brings its sounds with it. The
      runtime is 71 bytes longer for the two: 7,320, and the three games
      on the disc 9,502, 11,740 and 17,372.
- [x] **The tracker.** `RUN"TRACKER` on `build/sbtrack.dsk`
      (`make tracker`). Three voices, sixteen steps to a bar, up to 32
      bars, eight sounds of which two are drums. The letter keys are the
      notes of one of six scales and no others; `ESC` `M` makes a melody
      for a bar, a bass line or a drum beat; the tune is drawn as dots
      beside its notes. It is 716 lines of SuperBasic
      ([tracker/tracker.sb](tracker/tracker.sb)) and 222 bytes of Z80 for
      the disc, since `load` and `save` cannot say that the disc refused.
- [x] **The file, both ways.** `tools/sbmus.py` writes and reads the same
      file on a PC, to the same bytes, and a tune as text. The tests hold
      the tracker to it: what it saves, what it loads, and that what it
      plays is what `music` plays of the file, frame for frame.
- [x] **Somebody can hear it.** `tools/sbhear.py` (`make hear`) has
      Caprice32's sound written to a file while a program plays the
      disc's tune: a WAV to listen to, and the pitch of every note of two
      voices measured against the tune's text, 43 of 43. Until now the
      sound had only been numbers going to the chip.
- [ ] **Still not.** It ran in the Z80 emulator of the tests and in
      Caprice32, where `ESC` and the cursor keys cannot be typed from
      outside: the menu was opened there by a build with one line
      changed. Nobody has yet sat at it and made a tune, or said whether
      the eight sounds are good ones. Nothing ran on a real CPC.

## After that — a sprite and map editor on a third disc

The pictures of a game drawn on the CPC itself, and its map laid out of
them, as files that `sprite`, `blit`, `tileset` and `drawmap` take as
they are ([docs/SPRITES.md](docs/SPRITES.md)). Nothing in the runtime or
the compilers changed for it.

- [x] **The editor.** `RUN"SPRITES` on `build/sbsprite.dsk`
      (`make sprites`). A sheet of up to 64 pictures of one size, in mode
      0 or mode 1: dots on a large grid, sixteen pens and their colours,
      fill, mirror, upside down, roll, copy and paste, one step of undo,
      and the pictures shown one after the other. It is 831 lines of
      SuperBasic ([sprites/sprites.sb](sprites/sprites.sb)), with the
      tracker's three routines for the disc.
- [x] **Three files of a sheet.** `.SPR` masked pictures, `.PIC` plain
      ones, `.TIL` the rows alone: what `pixelsm` and `pixels` write in a
      program, one picture after the other, and after them the mode, the
      sizes and the colour of every pen.
- [x] **The map.** `TAB`: cells the size of a picture, each with the
      number of one; up to 2,000 cells, and a map wider than the screen
      moves under the cursor. `.MAP` is a byte for each cell.
- [x] **On a PC, and in a program.** `tools/sbspr.py` writes and reads
      the four files to the same bytes, and the tests hold the editor to
      it. `RUN"SHOW` on the disc loads a sheet both ways and a map, sets
      the colours from the file, draws the map and walks a sprite.
- [ ] **Still not.** It ran in the Z80 emulator of the tests and in
      Caprice32, where the cursor keys, `ESC` and `TAB` cannot be typed
      from outside: there, letters stood for them in a build with a few
      lines more. Nobody has drawn a picture in it by hand, nothing was
      timed, and nothing ran on a real CPC.

## After that — the three discs on one

- [x] **`build/sbone.dsk`** (`make one`): `RUN"SB`, `RUN"TRACKER` and
      `RUN"SPRITES` from one disc, and `RUN"DISC` to choose among them
      with a key ([disc/disc.bas](disc/disc.bas), in Locomotive BASIC);
      with the texts of the examples and of
      the two small programs, the tune, the pictures and the map, and 24K
      free. All that the three discs have is 249K and a disc is 178K: the
      texts of the tracker and of the sprite editor (42K) and what `f9`
      builds of a text stay where they were. A test holds every file to
      the one on its own disc, and the sums to what is written here.

Room after it: the editor's page has 197 bytes left, the compiler's 324,
the runtime 100.

## After that — a lesson that makes a game

- [x] **[lesson.md](lesson.md)**: a script for a video, from an empty disc
      to a finished game. *Pip and the Star* is a small Christmas
      metroidvania: six rooms of 20 by 11 tiles, boots that open the way
      up and a candle that opens the way through the ice, seven presents,
      three hearts, a snowman to a room, a tune of eight bars. The
      pictures are drawn in the sprite editor, the world in its map
      editor, the tune typed into the tracker, and the program written in
      nine steps that each run.
- [x] **The game in steps.** [lesson/pip.steps](lesson/pip.steps) is the
      program with a note on its lines of the step each belongs to;
      [tools/sblesson.py](tools/sblesson.py) writes the program as it
      stands after each step, and the last is
      [lesson/pip.sb](lesson/pip.sb), 10,538 bytes built.
- [x] **Two discs** (`make lesson`): `build/sbwork.dsk`, the three programs
      and 102K free, to film the lesson on; `build/sblesson.dsk`, with the
      game, its files and `STEP1.SB` to `STEP8.SB`, 39K free.
- [x] **The lesson is held to what runs** (`tests/test_lesson.py`): its
      code blocks to the step programs, both ways; the keys of its tune,
      typed into the tracker, to `SONG.MUS` byte for byte; its ink changes
      and its first room, typed into the sprite editor, to the files. Each
      step does what the lesson says to see, and a player written in the
      tests plays the game from the title to the star on the tree with
      every present and no heart lost.
- [x] **In Caprice32**: the game from its disc, the screenshots of the
      lesson, and 1,500 turns in 1,531 frames beside a snowman. A turn
      looks at the snowman on odd turns and at what Pip touches on even
      ones, to fit a frame.
- [x] **The tracker**: `CTRL` and cursor up now goes to the first step of
      the first bar, not only to the bar. Six bytes of text, and the built
      tracker came out 264 bytes smaller: the packer no longer takes a
      number in the program for the address of a part of the runtime.
- [x] **The lesson filmed** (`make lesson-video`,
      [tools/lessonvideo.py](tools/lessonvideo.py)): a CPC 6128 emulated by
      `~/cpcemu` (floooh/chips), given every key of the lesson. The pictures
      are drawn and saved, the home room laid out, the tune typed and saved,
      the program typed a step at a time and run with `f5`, built with `f9`,
      and played to the end. What is saved is held to the lesson's files and
      the text in the editor to each step, from the machine's memory. The
      play-through is the tests' game again, the keys of each turn put down
      when the turn before it ends. `build/film/lesson.mp4` has English
      subtitles and the machine's sound; `lesson.srt` and that sound,
      `machine.wav`, are beside it. `tools/cpcfilm.c` gives `~/cpcemu`'s
      library the keys it lacks (TAB, COPY, SHIFT and CTRL as keys of their
      own) and puts f4 to f9 where the CPC has them.
- [x] **Filming found two faults of the game**, both of one kind:
      `sprites` puts back what was under each sprite. After a room change
      pieces of the old room came back on the new one (Pip falling through
      the hole left part of himself in the line under the room): from step
      6, `show_room` takes the sprites off before it draws. And a present
      taken while Pip stood on it came back in pieces when he walked on:
      from step 7, `take` takes Pip off the screen before the tile goes.
- [x] **Pip flickered near the top of the screen**, seen in the film:
      the sound was played at the frame flyback, before the program could
      go on from `frame`, and took most of the time before the beam
      reaches the top. In a program with sprites, `sprites` now plays the
      frame's sound when it has drawn them, and the next flyback if it has
      not come to that ([CODEGEN.md](docs/CODEGEN.md), section 10). In the
      headless CPC the whole game lost Pip from part of the screen in 39
      frames of 3,505 before, all with him in the top 40 lines, and in
      none of them after; the turns took as many frames as before. The
      runtime is 7,355 bytes, 65 free. The tune of the tracker's disc,
      played in Caprice32, has all 43 notes at their pitch.
- [ ] Not done: nobody has played the game by hand or listened to its
      sounds; nothing ran on a real CPC.

---

## Outside 1.0

Floating point, compatibility with Locomotive BASIC programs, Plus/GX4000
graphics (hardware sprites), networking, a built-in sprite designer.
