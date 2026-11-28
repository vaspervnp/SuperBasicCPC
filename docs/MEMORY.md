# Memory map

How SuperBasic CPC uses the 128K of a CPC 6128, and the experiments that
support it. Addresses are written `&XXXX` as in CPC BASIC; the assembly
sources write the same numbers as `#XXXX`.

## What was measured, and where

Everything below was measured with `make probe` in **Caprice32 4.6.0**, set up
as a CPC 6128 with 128K and no expansion ROM other than AMSDOS. Nothing has
been run on a real machine yet; that is part of M8. The programs are
[src/probe/probe.asm](../src/probe/probe.asm), which starts at `&8000`, and
[src/probe/bank.asm](../src/probe/bank.asm), which it loads into a bank.

| # | Question | Result |
|---|---|---|
| 1 | Does a binary started with `RUN"` load and run below `&4000`? | Yes. `SB.BIN` loads at `&0100` and runs there (`make shot`). |
| 2 | What does BASIC report as `HIMEM`? | 42619 = `&A67B`. |
| 3 | What does the firmware pass to a program started with `RUN"`? | `BC=&B0FF`, `DE=&0040`, `HL=&ABFF`, `SP=&BFFA`. |
| 4 | Is AMSDOS usable after `RUN"`? | Yes, once `KL ROM WALK` has been called. The probe always calls it first; file access without it was not tried. |
| 5 | How much does AMSDOS take? | `&504` bytes (1284) below the top it is offered. |
| 6 | May AMSDOS be offered memory up to `&B0FF` rather than `&ABFF`? | Yes. Its area moves to `&AC00`, free memory then ends at `&ABFB`, and files still load and read. |
| 7 | Are the base page and the four extra pages separate memory? | Yes. A byte written at `&4000` under each of `&C0`, `&C4`–`&C7` reads back unchanged. |
| 8 | Can AMSDOS load a file straight into a bank? | Yes. `CAS IN DIRECT` to `&4000` with `&C4` selected. |
| 9 | Can code inside a bank call the firmware? | Yes. `TXT OUTPUT` prints a text that lies in the bank. |
| 10 | Do interrupts go on while a bank is selected? | Yes. 25 frames waited with `MC WAIT FLYBACK` and `HALT`. |
| 11 | Can AMSDOS read a file whose name and 2K buffer are in the bank? | Yes. `TEST.TXT` read with `CAS IN CHAR` and compared. |
| 12 | Does any of this write to the base page under the window? | No. `&4000`–`&7FFF` of the base memory kept its fill byte throughout. |
| 13 | Does the firmware call a frame flyback routine of a program that itself lies under the lower ROM? | Yes, if the routine and its event block are in the central 32K. The runtime copies them to the top of free memory; the M1 demo counts 50 frames as 50 (`make shot`). |

Rows 5 and 6 come from two runs of the probe:

| Top offered to `KL ROM WALK` | Free memory ends at | AMSDOS area starts at |
|---|---|---|
| `&ABFF` (what BASIC offers) | `&A6FB` | `&A700` |
| `&B0FF` (the firmware's `BC` at entry) | `&ABFB` | `&AC00` |

BASIC's own `HIMEM` of `&A67B` is lower still, because BASIC keeps `&80` bytes
more for itself and uses `&AC00`–`&B0FF` as its work area. SuperBasic does not
run under BASIC, so both are available to it.

## The base 64K

| Addresses | Size | Contents |
|---|---|---|
| `&0000–&003F` | 64 | RST vectors (firmware) |
| `&0040–&00FF` | 192 | System page: the runtime's variables (60 bytes); from `&0080` the routines through which the IDE reaches the pages of the text, writes a program, runs it and saves it (96 bytes); from `&00E0` what the editor tells the compiler (17 bytes) and five bytes of the editor's. A program built to disc has none of the IDE's there: what moves its pieces into place as it starts runs at `&0080` ([CODEGEN.md](CODEGEN.md), section 1) |
| `&0100–&1DFB` | 7.2K | Runtime library (7,249 bytes, 171 free) |
| `&1DFC–&1EBF` | 196 | The sound: voices, envelopes, what the chip was last given |
| `&1EC0–&1EFF` | 64 | The timers of `every` and `after` |
| `&1F00–&1FFF` | 256 | Where the runtime puts what `left$`, `right$` and `mid$` give; what `bank` copies passes through here |
| `&2000–&218F` | 400 | The screen address of each of the 200 lines |
| `&2190–&21FF` | 112 | Work area of the drawing routines, of the text printer and of `bank` |
| `&2200–&22FF` | 256 | The sixteen sprites |
| `&2300–&23FF` | 256 | Where the runtime puts joined strings together |
| `&2400–&ABD0` | 34K | The compiled program, its variables and arrays, then what the sprites cover; the stack at the top, growing down |
| `&ABD1–&ABFB` | 43 | The runtime's central area: frame flyback block, its routine (which counts the frame, and has the display chip told of a `scroll` and the sound played), the frame counter, and the eleven bytes that copy the shape of a character out of the lower ROM |
| `&ABFC–&B0FF` | 1.25K | AMSDOS |
| `&B100–&BFFF` | 3.75K | Firmware variables, jumpblocks, the firmware's own stack |
| `&C000–&FFFF` | 16K | Screen memory |

`&0100` is fixed. The program started at `&2000` until the text printer was
written at the end of M7, and at `&2400` since: every address in this table
below the program is `PROGRAM_START` less something in the sources, so the
move was one number. The runtime has 171 bytes to grow into before its
buffers. A program that uses `flip` has a second screen at `&4000–&7FFF`:
it must end below that, and its variables start at `&8000`
([CODEGEN.md](CODEGEN.md), section 11). The
split between `&ABFC` and `&B100` is measured (experiment 6), and the central
area lies wherever the top of free memory is.

## The extra 64K

Selected by writing `&C4`–`&C7` to port `&7Fxx`; the page chosen replaces
`&4000–&7FFF`. `&C0` gives the base memory back.

| Value | Contents while the IDE runs |
|---|---|
| `&C4` | Editor, tokenizer, files, menus |
| `&C5` | Compiler. The names and labels of the program are in base memory while it compiles ([COMPILER.md](COMPILER.md)) |
| `&C6`, `&C7` | Source text in tokens (32K) |

A program built to disc has the four pages to itself, and those of a memory
expansion: `bank` copies between any two of them, or between one and the
program's own memory. Bank 1 is `&C4`, 4 is `&C7`, 5 is `&CC`, 8 is `&CF`,
9 is `&D4`, as the expansions of the CPC number them: 64K for each step of
8 in the value. The copy goes through `&1F00` in pieces of 256 bytes, with
the interrupts on: the runtime's frame routine, which plays the music from
the program's own memory, puts that memory back in the window for as long
as it works and the bank after it. (At first the interrupts were off for
each piece, 6,900 T-states at a time: long enough for the firmware to miss
a frame flyback.) No more is copied than is left of a bank from the
address given: what would go past `&7FFF` would land in the program.

A program the editor runs is refused banks 1 to 4. It is also refused a
bank of an expansion the machine has not got: the hardware of a 6128 by
itself looks at three bits of the value, so bank 5 is bank 1 again, and
that is the editor. The runtime finds out by writing a byte to the bank
and looking for it in the one of the first four that has the same three
bits. In Caprice32 with 576K all 32 banks kept what they were given; with
128K a program run from the editor that asks for bank 5 stops with the
message, where before this check it wrote over the editor.

## Rules that follow

1. **Start-up.** A program started with `RUN"` must call `KL ROM WALK` with
   `DE=&0040` and `HL=&B0FF` before it touches a file, keeping the drive number
   (the first byte of the area `&BE7D` points to) across the call.
2. **The top of memory is read, not assumed.** `KL ROM WALK` returns it in
   `HL`. `&ABFB` holds for a 6128 with AMSDOS alone; every other expansion ROM
   lowers it. The stack starts just above that address.
3. **The stack is never inside `&4000–&7FFF`.** The firmware's own stack at
   `&BFFA` is not, but its depth is unmeasured; the runtime sets its own.
4. **What the firmware calls back must be in the central 32K**
   (`&4000–&BFFF`). The runtime lies under the lower ROM, where the firmware
   cannot be counted on to see it, so event routines and their blocks are
   copied to the top of free memory at start-up.
5. **Code that switches banks lives outside the window**, in the system page.
   Code inside a bank cannot see another bank or the base page under the window.
6. **`&C0` is selected whenever the user's program runs.** The IDE restores its
   own bank only after the program has stopped.
7. **Firmware and AMSDOS calls are allowed from inside a bank**, with texts,
   file names and buffers in that same bank (experiments 9 and 11).

## The IDE

While the editor runs it uses base memory too: `&2000`–`&21FF` for the
list of labels, `&2200`–`&23FF` for stored lines on their way,
`&2400`–`&2BFF` for AMSDOS's buffer, and the top of free memory for its
stack. Under the window, at `&4000`–`&7FFF` of base memory where only the
routines of the system page reach while the editor is seen there, are the
notes for `CTRL-Z` (4K) and the clipboard (12K). A text is read and
written in one piece with its first page in the window: what is more than
16K lies at `&8000`–`&A5FF` for that moment, and what is more than 25.5K
at `&2600`–`&3FFF` (experiment 8 is what makes it possible). The compiler
takes the 4.6K below the top for its tokens, its trees and its stack, and
writes the program from `&2400` up. [EDITOR.md](EDITOR.md) and
[COMPILER.md](COMPILER.md) have the whole of it. Three more things were
learned in Caprice32 while the editor was written:

| Question | Result |
|---|---|
| Does `SCR SET OFFSET` scroll a mode 2 or mode 1 screen a text row at a time? | Yes, with offsets 80 apart; the screen wraps within 2048 bytes for each of its eight pixel lines. |
| Can the characters be read from the lower ROM by code in a bank? | Yes: `KL L ROM ENABLE`, copy from `&3800`, `KL ROM RESTORE`. |
| How does AMSDOS know where a text file ends? | It does not: a file with no header is a number of 128-byte records, and what follows the text in the last one is given as characters. The text must end with `&1A`. |

## Not yet measured

- A real CPC 6128.
- A machine with more expansion ROMs. (A memory expansion was tried in
  Caprice32 set to 576K: `bank` 1 to 32. No real one.)
- How deep the firmware's own stack may go.
- The cost of switching banks for every line the compiler reads, on its own:
  the whole of a pass is 115 lines a second ([COMPILER.md](COMPILER.md)).

## Running the experiments again

```
make probe
```

It builds `build/probe.dsk` (top `&ABFF`) and `build/probe_b0ff.dsk` (top
`&B0FF`), runs each headless in Caprice32, and leaves one screenshot of each
under `build/shots/`, with a third of `PRINT HIMEM` in BASIC. Each line the
probe prints ends in `OK` or `FAIL`.
