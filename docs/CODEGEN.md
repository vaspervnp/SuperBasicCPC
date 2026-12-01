# Code generation

What a SuperBasic compiler writes: where a program lies in memory, how it
uses the registers, how it calls the runtime, and the code for every
expression and statement.

The reference compiler ([tools/sbcompiler.py](../tools/sbcompiler.py)) does
exactly what is written here, and the native compiler (M5) must give the same
bytes. Where this document and the reference compiler differ, the document has
the bug. `sbc --listing` shows the code made for any program.

The rules are written so that they can be followed on the CPC itself: one
expression at a time is held as a small tree, and every choice between two
pieces of code depends on the source text alone, never on an address. That
last point is what lets two passes over the source give code of the same
length.

Addresses are written `&XXXX`. T-state figures come from `make costs`: a
plain Z80, CALL and jump table entry included.

## 1. A program in memory

| Addresses | Contents |
|---|---|
| `&0100` | The jump table of the runtime, then the runtime |
| `&1DFC` | 196 bytes for the sound: six voices, eight envelopes, what the chip was last given |
| `&1EC0` | 64 bytes for the eight timers of `every` and `after` |
| `&1F00` | 256 bytes where the runtime puts what `left$`, `right$` and `mid$` give, and through which `bank` copies |
| `&2000` | The screen address of each of the 200 lines, two bytes each |
| `&2190` | 112 bytes the drawing routines, the text printer and `bank` work in |
| `&2200` | The sprites: sixteen of sixteen bytes |
| `&2300` | 256 bytes where the runtime puts joined strings together |
| `&2400` | The program's code |
| after the code | The DATA items, in the order of the source |
| after them | The string literals |
| after them | The variables. Not in the file: the program clears them as it starts |
| after them | What the sprites cover, kept while they are on the screen: room is taken as sprites are first drawn, and never given back |
| below the top of free memory | The stack, growing down |

### The file of a program built to disc

A stand-alone program is one file, loaded at `&0100`. It is not the table
above byte for byte: the 1.7K between the runtime and the program hold
nothing a file need carry, and a program that draws no sprite need not
carry the sprites. So the file has the pieces one after the other, lower
than they belong, and is entered at a few bytes that put them right:

| In the file, from `&0100` | |
|---|---|
| The parts of the runtime the program can reach | The jump table and what every program needs are always there, 3.3K; nine parts may be missing |
| The program | Its code, DATA items and string literals |
| The start, 15 bytes | Where the file is entered: `DI`, copy the 120 bytes that follow to `&0080`, and go on there |
| The mover, 23 bytes | For each piece, from the last to the first: where its last byte belongs, and its length; `LDDR`. Then the stack to `&C000`, `EI`, and `JP &0100` |
| The pieces, 4 bytes each | The program first, then the runs of the runtime from the highest down; four zeros end them |

Every piece moves up or stays, and the last moves first, so none is
written over before it has moved. A program is 2K to 5.5K shorter on the
disc for it: the benchmark 4,662 bytes from 10,066, the first game 9,665
from 11,422, the third 17,535 from 19,553.

**The parts.** The runtime is its jump table and seventeen source files,
one after the other in memory. `tools/sbparts.py` reads the sources: a
file that names a label of another needs that other, and what the first
file needs, and all that those need, is always kept.

| Always kept | May be missing |
|---|---|
| start (with the jump table), math, screen, strings, flow, gfx, print, timers: 3,333 bytes | random 41, fixed 274, blit 829 and sprites 869 (together), tiles 265, input 110, sound 1,198, files 117, bank 213 |

Three places in what is always kept jump into what may be missing: every
frame the sound is played, at the start and the end of a program it is
silenced, and when the screen is cleared the sprites are forgotten. Those
three are `JP`s of their own in the runtime (`rt_opt_sound`, `rt_opt_quiet`,
`rt_opt_sprites`), and in a file without the part the `JP` is made a `RET`.

**Which parts a program needs.** Each entry of the jump table has the
parts it reaches. A program needs an entry if a word of it, at any byte,
is the address of that entry: every `CALL` and `JP` of the compiler is
found so. Now and then a number in the program is such an address by
chance, and a part is kept that is not needed; nothing is ever left out
that is.

`tools/sbpack.py` makes the file for `sbc`, and
`src/compiler/pack.asm` for the editor's `f9`, to the same bytes
([COMPILER.md](COMPILER.md)). `sbc --whole` still writes the memory of
the table above, runtime, zeros and program, which starts if it is loaded
and entered at `&0100`.

A program on its own does not find zeros in the runtime's work areas, as
it did when they came from its file: the runtime clears what it reads
before it writes (the 112 bytes of the drawing routines and the sprites)
each time a program starts, and sets up the rest.

Every program starts with the same fifteen bytes and ends with the same three:

```
        ld hl,variables         ; the address after the string literals
        ld bc,size              ; the size of all variables
        call SB_CLEAR
        ld hl,data              ; the first DATA item
        ld (&0049),hl           ; rt_data_ptr
        ...
        jp SB_END
```

A compiler refuses a program whose variables would end less than 256 bytes
below `&ABD1`, the top of memory on a 6128 with AMSDOS alone.

### Variables

The parameters of the procedures come first, in the order of the `proc`
lines. Then each variable gets the next free place, in the order the names first appear
in the source: 2 bytes for an integer, 1 for a byte, capacity + 1 for a
string, and for an array the size of an element times the number of
elements. A `for` whose limit is not a constant takes a hidden variable of
the loop variable's type at that point.

The element `a(i)` of a one-dimensional array is at `a + i × size`; `a(i, j)`
of an array dimensioned `(n, m)` is at `a + (j × (n + 1) + i) × size`.

### Labels made by the compiler

Jumps inside the code of one statement or block go to places with no name in
the source. They are written `L0`, `L1`, … here and in listings.

## 2. Registers

| Register | Use |
|---|---|
| `HL` | The value of an expression; the address of a string |
| `DE` | The second operand of an operation |
| `BC` | The third argument of a runtime call; scratch |
| `A` | The low byte of an expression worked out in 8 bits; scratch |
| `SP` | Return addresses of `gosub`, and values put aside inside one expression |
| `IX`, `IY` | Not used by compiled code |
| `AF'`, `BC'`, `DE'`, `HL'` | **Never touched.** The firmware keeps its own state in them |

Nothing is kept in a register from one statement to the next, and the stack
holds nothing between statements but return addresses. A `goto` may therefore
land anywhere.

Interrupts stay on. The lower ROM is off while a program runs and the base
memory is selected at `&4000`.

## 3. The jump table

Compiled code calls the runtime only through these entries, three bytes each.
Their addresses are fixed for good; new ones are added at the end.
`tests/test_abi.py` checks this table against the assembled runtime.

After a call the compiler takes `AF`, `BC`, `DE` and `HL` as lost, except the
registers the table names as results.

| Address | Entry | In | Out | T-states |
|---|---|---|---|---|
| `&0100` | `SB_START` | | does not return | |
| `&0103` | `SB_RUN` | `HL` last free byte, `DE` where `end` goes | does not return | |
| `&0106` | `SB_END` | | does not return | |
| `&0109` | `SB_CLEAR` | `HL` address, `BC` length | | |
| `&010C` | `SB_MUL16` | `HL`, `DE` | `HL` = `HL` × `DE` | 390–470 if either is below 256, else to 840 |
| `&010F` | `SB_DIV16` | `HL`, `DE` | `HL` = `HL` / `DE`, `DE` = remainder | 610–1030 if `DE` is below 256, else to 1490 |
| `&0112` | `SB_MOD16` | `HL`, `DE` | `HL` = `HL` mod `DE` | as `SB_DIV16`, and 31 |
| `&0115` | `SB_CMP16` | `HL`, `DE` | carry if `HL` < `DE` (signed), Z if equal | 82 |
| `&0118` | `SB_NEG` | `HL` | `HL` = −`HL` | 61 |
| `&011B` | `SB_ABS` | `HL` | `HL` | 46–84 |
| `&011E` | `SB_SGN` | `HL` | `HL` = −1, 0 or 1 | 69–85 |
| `&0121` | `SB_MIN` | `HL`, `DE` | `HL` | 152–160 |
| `&0124` | `SB_MAX` | `HL`, `DE` | `HL` | 152–160 |
| `&0127` | `SB_FIXMUL` | `HL`, `DE` fixed point | `HL` | 1220–1520 |
| `&012A` | `SB_FIXINT` | `HL` fixed point | `HL` whole part, rounded down | 101 |
| `&012D` | `SB_RND` | `HL` = n | `HL` from 0 to n−1 | 1100–1230 |
| `&0130` | `SB_RANDOMIZE` | `HL` seed | | |
| `&0133` | `SB_PRINT_CHR` | `A` character | | |
| `&0136` | `SB_PRINT_INT` | `HL` | | |
| `&0139` | `SB_PRINT_STR` | `HL` string | | |
| `&013C` | `SB_PRINT_LIT` | the string after the `CALL` | goes on after the string | |
| `&013F` | `SB_NEWLINE` | | | |
| `&0142` | `SB_MODE` | `HL` | | |
| `&0145` | `SB_CLS` | | | |
| `&0148` | `SB_LOCATE` | `HL` column, `DE` row | | |
| `&014B` | `SB_PEN` | `HL` | | |
| `&014E` | `SB_PAPER` | `HL` | | |
| `&0151` | `SB_INK` | `HL` pen, `DE` colour, `BC` second colour | | |
| `&0154` | `SB_BORDER` | `HL` colour, `DE` second colour | | |
| `&0157` | `SB_FRAME` | | | |
| `&015A` | `SB_PAUSE` | `HL` frames | | |
| `&015D` | `SB_TIME` | | `HL` frames since the start | |
| `&0160` | `SB_SHL` | `HL`, `DE` count | `HL` = `HL` << `DE` | |
| `&0163` | `SB_SHR` | `HL`, `DE` count | `HL` = `HL` >> `DE`, signed | |
| `&0166` | `SB_ON_GOTO` | `HL` selector; a count byte and addresses after the `CALL` | goes to an address or on after them | |
| `&0169` | `SB_ON_GOSUB` | the same | the same; the subroutine returns to after the addresses | |
| `&016C` | `SB_JPHL` | `HL` address | calls it | |
| `&016F` | `SB_READ_INT` | | `HL` the next DATA item | |
| `&0172` | `SB_READ_STR` | | `HL` the next DATA item, a string | |
| `&0175` | `SB_STR_COPY` | `HL` string, `DE` variable, `A` its capacity | | |
| `&0178` | `SB_STR_START` | `HL` string | `HL` the accumulator, holding a copy | |
| `&017B` | `SB_STR_ADD` | `HL` string | `HL` the accumulator, with the string joined on | |
| `&017E` | `SB_STR_CMP` | `HL`, `DE` strings | carry if `HL` comes first, Z if equal | |
| `&0181` | `SB_STR_CHR` | `HL` code | `HL` a one-character string | |
| `&0184` | `SB_STR_INT` | `HL` | `HL` the number as a string | |
| `&0187` | `SB_STR_HEX` | `HL`, `DE` least digits | `HL` the number in hexadecimal | |
| `&018A` | `SB_ASC` | `HL` string | `HL` code of its first character, or 0 | |
| `&018D` | `SB_PLOT` | `HL` x, `DE` y, `BC` pen | | 700 |
| `&0190` | `SB_LINE` | `arg0` x, `arg1` y of one end; `HL` x, `DE` y of the other; `BC` pen | | about 1000 a pixel |
| `&0193` | `SB_FILL` | `arg0` x, `arg1` y; `HL` width, `DE` height; `BC` pen | | section 10 |
| `&0196` | `SB_BLIT` | `HL` picture, `DE` x, `BC` y | | section 10 |
| `&0199` | `SB_BLITM` | `HL` masked picture, `DE` x, `BC` y | | section 10 |
| `&019C` | `SB_BLITX` | `HL` picture, `DE` x, `BC` y | | |
| `&019F` | `SB_SPRITE` | `arg0` sprite; `HL` masked picture, `DE` x, `BC` y | | about 400 |
| `&01A2` | `SB_SPRITEOFF` | `HL` sprite | | |
| `&01A5` | `SB_SPRITES` | | | section 10 |
| `&01A8` | `SB_COLLIDE` | `HL`, `DE` sprites | `HL` = −1 if they overlap, else 0 | about 900 |
| `&01AB` | `SB_TILESET` | `HL` pictures, `DE` bytes across a tile, `BC` lines | | |
| `&01AE` | `SB_TILE` | `HL` column, `DE` row, `BC` tile | | section 10 |
| `&01B1` | `SB_DRAWMAP` | `HL` map, `DE` cells across, `BC` down | | |
| `&01B4` | `SB_MAPGET` | `HL` column, `DE` row | `HL` the tile there, 0 outside the map | |
| `&01B7` | `SB_KEY` | `HL` key number | `HL` = −1 if it is down, else 0 | |
| `&01BA` | `SB_JOY` | `HL` joystick, 0 or 1 | `HL` its bits, 0 to 63 | |
| `&01BD` | `SB_INKEY` | | `HL` a string: the key pressed, or empty | |
| `&01C0` | `SB_SOUND` | `arg0` channel; `HL` period, `DE` volume, `BC` frames | | |
| `&01C3` | `SB_FIXDIV` | `HL`, `DE` fixed point | `HL` = `HL` / `DE` | |
| `&01C6` | `SB_STR_FIX` | `HL` fixed point | `HL` the number as a string | |
| `&01C9` | `SB_PRINT_FIX` | `HL` fixed point | | |
| `&01CC` | `SB_SIN` | `HL` angle, 256 to the turn | `HL` = 256 × the sine | |
| `&01CF` | `SB_COS` | `HL` angle | `HL` = 256 × the cosine | |
| `&01D2` | `SB_SCALE` | `HL`, `DE` | `HL` = `HL` × `DE` / 256, cut towards zero | |
| `&01D5` | `SB_DEBUG` | | Looks at the stack and, once a frame, at `ESC` (section 12) | `AF`, `B`, `HL` |
| `&01D8` | `SB_BOUND` | `HL`, `DE` | `HL` kept if it is below `DE`, unsigned; else error 50 | |
| `&01DB` | `SB_STR_LEFT` | `HL` string, `DE` count | `HL` a string: its first `DE` characters | |
| `&01DE` | `SB_STR_RIGHT` | `HL` string, `DE` count | `HL` a string: its last `DE` characters | |
| `&01E1` | `SB_STR_MID` | `HL` string, `DE` place, from 1 | `HL` a string: from that character on | |
| `&01E4` | `SB_VAL` | `HL` string | `HL` the number it begins with | |
| `&01E7` | `SB_EVERY` | `HL` frames, `DE` subroutine | | |
| `&01EA` | `SB_AFTER` | `HL` frames, `DE` subroutine | | |
| `&01ED` | `SB_ENV` | `arg0` envelope, `arg1` attack; `HL` decay, `DE` sustain, `BC` release | | |
| `&01F0` | `SB_SFX` | `HL` channel, `DE` stream | | |
| `&01F3` | `SB_MUSIC` | `HL` tune | | |
| `&01F6` | `SB_LOAD` | `HL` name, a string; `DE` address | | |
| `&01F9` | `SB_SAVE` | `HL` name; `DE` length, `BC` address | | |
| `&01FC` | `SB_SCROLL` | `HL` characters across, `DE` rows down | | 236; the firmware's `SCR SET OFFSET` is called at the next frame flyback |
| `&01FF` | `SB_PRESHIFT` | `HL` a masked picture, `DE` where its set goes | | |
| `&0202` | `SB_FLIP` | | | the firmware's `SCR SET BASE` |
| `&0205` | `SB_BANK` | `arg0` the bank read, `arg1` its address; `HL` the bank written, `DE` its address, `BC` bytes | | 44 a byte, 256 bytes at a time through the runtime's own memory |

Three addresses in the system page are also used by compiled code: `&0049`,
`rt_data_ptr`, the next DATA item; and `&0055` and `&0057`, `arg0` and `arg1`
in the table, where the first arguments of an entry that takes more than
three go (section 9, "commands with arguments").

A picture is a byte with its width in screen bytes, a byte with its height
in lines, then its lines from the top down. A masked picture has two bytes
for each screen byte: the bits of the screen to keep, then the bits to put
in. Tile pictures have no sizes in front and lie one after the other.

A string in memory is a length byte followed by that many characters. The
strings `SB_STR_CHR`, `SB_INKEY`, `SB_STR_INT`, `SB_STR_FIX` and `SB_STR_HEX`
give lie in small buffers of the runtime's and last until the next call of
the same entry (`SB_STR_CHR` and `SB_INKEY` share one; so do `SB_STR_INT`,
`SB_STR_FIX` and `SB_STR_HEX`).

## 4. Expressions as trees

An expression is parsed into a tree before any code is written for it. The
nodes are:

| Node | Stands for |
|---|---|
| constant | A number known now |
| address | A number known only in the second pass: of a label, a variable, a string literal, a DATA item, with a constant added. Never looked into |
| memory | An integer or a byte at an address, which is itself a tree. **Direct** if that tree is an address: a variable, or an array element with constant subscripts |
| operation | One or two operands and `+ - * / mod and or xor << >>`, minus, `not` |
| comparison | Two operands and `= <> < > <= >=` |
| function | `abs sgn min max rnd time peek dpeek len asc sin cos key joy collide mapget` |
| string | A literal, a string variable, `chr$`, `str$`, `hex$`, `inkey$`, or several of these joined |

While the tree is built:

- An operation or comparison of two constants becomes a constant. So does
  minus or `not` of a constant, and `abs`, `sgn`, `min`, `max` of constants.
- An address plus or minus a constant becomes an address.
- An array element becomes a memory node whose address is the tree
  `index × size + array`, built with the same rules: with constant subscripts
  it folds to an address.

Four properties of a node choose the code:

- **simple**: a constant, an address, or a direct memory node. A register can
  be loaded with it in one step.
- **byte**: the value is known to be from 0 to 255. A constant in that range;
  a memory node of a byte; `peek`, `len`, `asc`, `joy`, `mapget`; `and` if
  either operand is a byte; `or` and `xor` if both are; a byte divided by a constant power of two
  or shifted right by a constant.
- **truth**: a comparison, or `and`, `or`, `not` of truths.
- **fixed**: the value counts sixteenths. Below.

### Fixed point

A fixed-point value is a 16-bit integer holding sixteen times the number. A
literal with a decimal point is a fixed constant (`0.75` is 12; the nearest
sixteenth is taken, a half going up, and 2047.9375 is the most), a variable or array whose name ends in `!` is a fixed
memory node, and a `const` takes the kind of its value. No node is both
fixed and a byte.

Two changes of kind are made while the tree is built, and both are ordinary
nodes:

- **to fixed**: a constant from −2048 to 2047 becomes sixteen times itself
  (any other is the error *Number too large*); any other node *n* becomes
  the operation *n* `*` 16, marked fixed.
- **to integer**: a fixed constant is shifted right four places; any other
  fixed node *n* becomes the operation *n* `>>` 4. This rounds down: the whole
  part of −0.5 is −1.

| Where | What is done |
|---|---|
| `+`, `-`, a comparison, with one operand fixed | the other is made fixed; the result of `+` and `-` is fixed, and the comparison is that of the two integers |
| fixed `*` fixed | the operation **fmul**, fixed |
| fixed `*` integer, either way | the plain `*`, marked fixed |
| fixed `/` fixed, integer `/` fixed | the left operand is made fixed; the operation **fdiv**, fixed |
| fixed `/` integer | the plain `/`, marked fixed |
| `mod and or xor << >>` with a fixed operand, `not` of one | the error *Type mismatch* |
| minus | fixed if its operand is |
| `abs`, `min`, `max` with a fixed argument | the others are made fixed; the result is fixed |
| `sgn` of a fixed value | taken of the sixteenths as they are; the result is an integer |
| `int(e)` | *e* made an integer; no code of its own |
| `sin(a)`, `cos(a)` | fixed |
| `sin(a, r)`, `cos(a, r)` | fixed if *r* is |
| a value assigned, and the start, limit and step of a `for` | made the kind of the variable; a fixed step for an integer variable is the error *Type mismatch* |
| anything else that wants a number: a subscript, an argument of a command or of another function, `poke`, `on` | made an integer |

A fixed constant folds as an integer does; **fmul** and **fdiv** of two
constants give what `SB_FIXMUL` and `SB_FIXDIV` would.

## 5. Sixteen-bit values: the result in `HL`

The first rule that fits:

| Node | Code |
|---|---|
| constant *k* | `ld hl,k` |
| address | `ld hl,address` |
| direct memory, integer | `ld hl,(v)` |
| direct memory, byte | `ld hl,(v)` `ld h,0` |
| comparison, or `not` of a truth | section 8, "a truth as a value" |
| `joy`, `mapget` | as functions, below: bytes, but they come in `HL` |
| any other byte node | the 8-bit code of section 6, then `ld l,a` `ld h,0` |
| memory, integer | the address tree, then `ld a,(hl)` `inc hl` `ld h,(hl)` `ld l,a` |
| minus | the operand, then `xor a` `sub l` `ld l,a` `sbc a,a` `sub h` `ld h,a` |
| `not` | the operand, then `ld a,h` `cpl` `ld h,a` `ld a,l` `cpl` `ld l,a` |
| operation | below |
| `time` | `call SB_TIME` |
| `abs`, `sgn`, `rnd`, `key`, `joy` | the argument, then `call` the entry |
| `min`, `max`, `collide` | the two arguments as a pair that may be exchanged, then `call` the entry |
| `mapget` | the two arguments as a pair, then `call SB_MAPGET` |
| `sin(a)`, `cos(a)` | *a*, `call SB_SIN` or `SB_COS`, then `sra h` `rr l` four times: 256 times the sine becomes 16 times |
| `sin(a, r)`, `cos(a, r)` | *a*, the `call`; then, *r* simple: `ex de,hl`, load `HL` with *r*; otherwise `push hl`, *r*, `pop de`; then `call SB_SCALE` |
| `dpeek` | the argument, then `ld a,(hl)` `inc hl` `ld h,(hl)` `ld l,a` |

Loading `DE` or `BC` with a simple operand is the same as for `HL`:
`ld de,k`, `ld de,(v)` and, for a byte, `ld de,(v)` `ld d,0`.

### A pair of operands

Two operands *L* and *R* are worked out so that `HL` = *L* and `DE` = *R*.
If the operation gives the same result either way round, they **may be
exchanged**, which saves an instruction.

| | Code | Ends with |
|---|---|---|
| *R* simple | *L*, load `DE` with *R* | `HL` = *L*, `DE` = *R* |
| *L* simple, may be exchanged | *R*, load `DE` with *L* | `HL` = *R*, `DE` = *L* |
| *L* simple | *R*, `ex de,hl`, load `HL` with *L* | `HL` = *L*, `DE` = *R* |
| neither, may be exchanged | *L*, `push hl`, *R*, `pop de` | `HL` = *R*, `DE` = *L* |
| neither | *L*, `push hl`, *R*, `ex de,hl`, `pop hl` | `HL` = *L*, `DE` = *R* |

### Operations

*k* is a constant operand. Where a row says "either side", the constant may be
the left operand too.

| Operation | Code |
|---|---|
| *L* `+` *k*, either side | *L*, then **add** *k* |
| *L* `+` *R* | pair (may be exchanged), `add hl,de` |
| *L* `-` *k* | *L*, then **add** −*k* |
| *L* `-` *R* | pair, `or a` `sbc hl,de` |
| *L* `*` *k*, either side | *L*, then **multiply by** *k* |
| *L* `*` *R* | pair (may be exchanged), `call SB_MUL16` |
| *L* `/` 2ⁿ, n from 1 to 14 | *L*, then **divide by** 2ⁿ |
| *L* `/` *R* | pair, `call SB_DIV16` |
| *L* `mod` *R* | pair, `call SB_MOD16` |
| *L* **fmul** *R* | pair (may be exchanged), `call SB_FIXMUL` |
| *L* **fdiv** *R* | pair, `call SB_FIXDIV` |
| *L* `and`/`or`/`xor` *k*, either side | *L*, then the operation **with a constant** |
| *L* `and`/`or`/`xor` *R* | pair (may be exchanged), `ld a,h` *op* `d` `ld h,a` `ld a,l` *op* `e` `ld l,a` |
| *L* `<<` *k* | *L*, then `add hl,hl` *k* and 15 times |
| *L* `<<` *R* | pair, `call SB_SHL` |
| *L* `>>` *k* | *L*, then `sra h` `rr l` *k* and 15 times |
| *L* `>>` *R* | pair, `call SB_SHR` |

**Add** *k*: nothing for 0; `inc hl` once, twice or three times for 1 to 3;
`dec hl` likewise for −1 to −3; otherwise `ld de,k` `add hl,de`.

**Multiply by** *k*: `ld hl,0` for 0. If the size of *k* is above 255,
`ld de,k` `call SB_MUL16`. Otherwise, with *s* the size of *k*: if *s* is not a
power of two, `ld d,h` `ld e,l` first; then for every bit of *s* below its top
one, from the highest down, `add hl,hl` and, if the bit is set, `add hl,de`.
If *k* is negative, the code of minus follows. (So ×1 is no code, ×2 is
`add hl,hl`, ×10 is `ld d,h` `ld e,l` `add hl,hl` `add hl,hl` `add hl,de`
`add hl,hl`.)

**Divide by** 2ⁿ: `/` cuts towards zero and a shift rounds down, so a
negative number has 2ⁿ − 1 added first:

```
        bit 7,h
        jr z,$+6                ; n = 1: jr z,$+3 / inc hl
        ld de,2^n - 1
        add hl,de
        sra h : rr l            ; n times
```

**With a constant**, a byte at a time, `l` with the low byte of *k* and then
`h` with the high byte:

| | `and` | `or` | `xor` |
|---|---|---|---|
| byte 0 | `ld r,0` | nothing | nothing |
| byte 255 | nothing | `ld r,255` | `ld a,r` `cpl` `ld r,a` |
| other *n* | `ld a,r` `and n` `ld r,a` | `ld a,r` `or n` `ld r,a` | `ld a,r` `xor n` `ld r,a` |

## 6. Eight-bit values: the low byte in `A`

Used where only the low eight bits matter (a value stored in a byte or
poked) and for byte nodes. The first rule that fits:

| Node | Code |
|---|---|
| constant | `xor a` for 0, else `ld a,n` |
| direct memory, integer or byte | `ld a,(v)` |
| memory | the address tree, then `ld a,(hl)` |
| minus | the operand in 8 bits, `neg` |
| `not`, unless its operand is a truth | the operand in 8 bits, `cpl` |
| `+ - and or xor` | below |
| *L* `<<` *k*; *L* `*` 2ⁿ | *L* in 8 bits, then `add a,a` that many times (`xor a` if 8 or more) |
| *L* `/` 2ⁿ, *L* `>>` *k*, with *L* a byte | *L* in 8 bits, then `srl a` that many times (`xor a` if 8 or more) |
| `peek` | the argument in 16 bits, `ld a,(hl)` |
| `len` | the string, `ld a,(hl)` |
| `asc` | the string, `call SB_ASC`, `ld a,l` |
| `joy`, `mapget` | the 16-bit code, `ld a,l` |
| anything else | the 16-bit code, `ld a,l` |

An 8-bit operand is **simple** if it is a constant or a direct memory node.
Operating on `A` with one is `add a,n` (and `sub`, `and`, `or`, `xor`, `cp`),
or `ld hl,v` `add a,(hl)`. Adding or subtracting the constant 1 is `inc a` or
`dec a`; 255 is the other of the two.

| *L* op *R* | Code |
|---|---|
| *R* simple | *L*, operate with *R* |
| *L* simple, op not `-` | *R*, operate with *L* |
| *L* simple, op `-` | *R*, `ld b,a`, load `A` with *L*, `sub b` |
| neither | *R*, `push af`, *L*, `pop bc`, *op* `b` |

## 7. Strings: the address in `HL`

| Node | Code |
|---|---|
| literal | `ld hl,literal`; its length byte and characters go to the literals after the code, one copy for each use |
| variable | `ld hl,v` |
| element of an array | its address, as for an element of numbers (section 5), with the capacity and one as the size; `ld hl,v+n` if the subscript is a constant |
| `chr$(e)` | *e*, `call SB_STR_CHR` |
| `str$(e)` | *e*, `call SB_STR_INT`; if *e* is fixed, `call SB_STR_FIX` |
| `inkey$` | `call SB_INKEY` |
| `hex$(e [, d])` | *e* and *d* (1 if left out) as two arguments, `call SB_STR_HEX` |
| parts joined with `+` | the first part, `call SB_STR_START`; then each other part, `call SB_STR_ADD` |
| `left$(s, n)`, `right$(s, n)` | *s*; then `ld de,`*n* if *n* is simple, else `push hl`, *n*, `ex de,hl`, `pop hl`; `call SB_STR_LEFT` or `SB_STR_RIGHT` |
| `mid$(s, p)` | the same with *p* and `SB_STR_MID` |
| `mid$(s, p, n)` | as `left$(mid$(s, p), n)` |

`val(s)` is *s*, `call SB_VAL`.

Joined strings are built in the one accumulator, so a part after the first may
not itself contain a join, and a comparison must have a literal or a variable
on at least one side: otherwise the error *String expression too complex*.

Storing into an element whose subscript is not a constant: the address,
`push hl`, the string, `pop de`, `ld a,capacity`, `call SB_STR_COPY`. A
comparison with such an element on the right and anything but a literal or a
variable on the left: the element's address, `push hl`, the left string,
`pop de`; with it on the left, the address, `push hl`, the right string,
`ex de,hl`, `pop hl`. The address is worked out first, so nothing that
builds the other string can be in its way.

`left$`, `right$` and `mid$` give their string in a second buffer, at
`&1B00`. The string they take a part of may be in the accumulator, or in
that same buffer: what is taken never lies before the place it is copied to.
So they can take a joined string apart and be parts of one. Only the count
or the place may not use either buffer, because the string is already
worked out, and perhaps in one of them, when that is worked out.

## 8. Comparisons and conditions

A comparison is compiled to code that sets the flags, and gives the **flag
that holds when it is true**: `z`, `nz`, `c`, `nc`, `pe`, `po`, or the answer
itself, *always* or *never*, when no code is needed.

First, if the left operand is a constant and the right is not, the operands
change places and the comparison is mirrored (`<` with `>`, `<=` with `>=`).

### Strings

For `>` and `<=` the operands change places and the comparison is mirrored.
Then, if the right operand is a literal or a variable: the left string,
`ld de,right`. Otherwise the right string, `ex de,hl`, `ld hl,left`. Then
`call SB_STR_CMP`; true on `z` for `=`, `nz` for `<>`, `c` for `<`, `nc` for `>=`.

### Two bytes

When both operands are byte nodes, the flags of *x* − *y* come from:

| | Code |
|---|---|
| *y* simple | *x* in 8 bits, `cp` with *y* |
| *x* simple | *y* in 8 bits, `ld b,a`, load `A` with *x*, `cp b` |
| neither | *y*, `push af`, *x*, `pop bc`, `cp b` |

| Comparison | Code | True on |
|---|---|---|
| *L* `=` 0, *L* `<>` 0 | *L* in 8 bits, `or a` | `z`, `nz` |
| *L* `=` *k*, *L* `<>` *k* | flags of *L* − *k* | `z`, `nz` |
| *L* `>` *k*, *L* `<=` *k* | *never*, *always* if *k* is 255; else as *L* `>=` *k*+1, *L* `<` *k*+1 | |
| *L* `<` *k*, *L* `>=` *k* | *never*, *always* if *k* is 0; else flags of *L* − *k* | `c`, `nc` |
| *L* `>` *R*, *L* `<=` *R* | flags of *R* − *L* | `c`, `nc` |
| the others | flags of *L* − *R* | `z` `nz` `c` `nc` for `=` `<>` `<` `>=` |

### Integers

| Comparison | Code | True on |
|---|---|---|
| *L* `=` 0, *L* `<>` 0 | *L*, `ld a,h` `or l` | `z`, `nz` |
| *L* `=` *R*, *L* `<>` *R* | pair (may be exchanged), `or a` `sbc hl,de` | `z`, `nz` |
| *L* `>` *k*, *L* `<=` *k* | *never*, *always* if *k* is 32767; else as *L* `>=` *k*+1, *L* `<` *k*+1 | |
| *L* `<` *k*, *L* `>=` *k* | *L*, then **below** *k* | its flag, the opposite |
| *L* `>` *R*, *L* `<=` *R* | pair with *R* in `HL` and *L* in `DE`, then **signed compare** | `c`, `nc` |
| *L* `<` *R*, *L* `>=` *R* | pair, then **signed compare** | `c`, `nc` |

**Below** *k*, for `HL` < *k*: *never* if *k* is −32768; `bit 7,h`, true on
`nz`, if *k* is 0; otherwise

```
        ld de,&8000 - k
        or a
        adc hl,de
```

true on `pe` if *k* is below 0 and on `po` if it is above. The sum goes out
of the range of a signed number exactly when `HL` is on one side of *k*: for
a *k* above 0 what is added is 32768 − *k*, and the sum passes 32767 when
`HL` is *k* or more; for a *k* below 0 what is added is negative, and the sum
passes −32768 when `HL` is below *k*. `adc` is used because `add hl,de` does
not set the overflow flag. This is 6 bytes and 29 T-states.

Where the truth is wanted **as a value** (below), the flag must be one that
`jr` can test, and `jr` knows nothing of `pe` and `po`. There the older
sequence is written, 9 bytes and 40 T-states, true on `c`:

```
        ld a,h
        xor 128
        ld h,a
        ld de,k xor &8000
        sbc hl,de
```

**Signed compare**, carry if `HL` < `DE`. With the sign bits turned over, the
order of signed numbers is that of unsigned ones, and `xor` leaves the carry
clear for the `sbc`:

```
        ld a,h
        xor 128
        ld h,a
        ld a,d
        xor 128
        ld d,a
        sbc hl,de
```

### A truth as a value

A comparison whose value is wanted: its code, then `ld hl,0`, which leaves the
flags alone, then

```
        jr <false>,$+3
        dec hl
```

with only `dec hl` for *always* and nothing for *never*. `not` of a truth:

```
        (jump to L1 if false)
        ld hl,-1
        jp L2
L1:     ld hl,0
L2:
```

`and` and `or` of truths, as values, are the ordinary operations on −1 and 0.

### Jumping on a condition

A condition is compiled as "jump to a label if the condition is true" or "if
it is false". The first rule that fits:

| Condition | Code |
|---|---|
| constant | `jp label` if its truth is the one wanted, else nothing |
| `not` of a truth | the operand, jumping on the opposite |
| *A* `and` *B*, both truths, jump if false | *A* jumping to the label if false, then *B* the same |
| *A* `and` *B*, both truths, jump if true | *A* jumping to a new label `Ln` if false, *B* jumping to the label if true, `Ln:` |
| *A* `or` *B*, both truths | the mirror image: jump if true is two jumps to the label; jump if false goes round by `Ln` |
| comparison | its code, then `jp` on its flag or the opposite; `jp` or nothing for *always* and *never* |
| byte node | 8-bit code, `or a`, `jp nz` or `jp z` |
| anything else | 16-bit code, `ld a,h` `or l`, `jp nz` or `jp z` |

So the right side of `and` and `or` is skipped when the left side decides,
but only between truths: `flags and 4` is worked out in full.

## 9. Statements

A statement is compiled as it is read. *e* stands for the code of an
expression in 16 bits, *e₈* in 8 bits.

### Assignment

| Target | Code |
|---|---|
| integer, direct | *e*, `ld (v),hl` |
| integer, through an address | the address tree, then `ld de,…` if the value is simple, else `push hl`, *e*, `ex de,hl`, `pop hl`; then `ld (hl),e` `inc hl` `ld (hl),d` |
| byte, direct, `v = v + 1` or `v = v - 1` | `ld hl,v`, `inc (hl)` or `dec (hl)` |
| byte, direct | *e₈*, `ld (v),a` |
| byte, through an address, constant value | the address tree, `ld (hl),n` |
| the same, simple value | the address tree, `ld a,(w)`, `ld (hl),a` |
| the same, any other value | the address tree, `push hl`, *e₈*, `pop hl`, `ld (hl),a` |
| string | the string, `ld de,v`, `ld a,capacity`, `call SB_STR_COPY` |

### Jumps

| Statement | Code |
|---|---|
| `:name` | no code |
| `goto name` | `jp name` |
| `gosub name` | `call name` |
| `return` | `ret`; or see **A call that is the last thing done** |
| `end` | `jp SB_END` |
| `on e goto a, b, …` | *e*, `call SB_ON_GOTO`, a byte with the number of labels (at most 127), their addresses |
| `on e gosub a, b, …` | the same with `SB_ON_GOSUB` |

### Procedures

| Statement | Code |
|---|---|
| `proc name(…)` | `jp L`, to after its `endproc`; the label `name` is the byte after the jump |
| `endproc` | `ret`, then `L:`; or see below |
| `return` | `ret`; or see below |
| `local …` | no code |
| `name a, b, …` | for each argument in turn, what assigning it to its parameter would be; then `call name` |

A parameter is a variable with a place of its own, so passing a constant is
`ld hl,n` / `ld (parameter),hl` (26 T-states, 6 bytes), a variable
`ld hl,(v)` / `ld (parameter),hl` (32), a byte parameter `ld a,n` /
`ld (parameter),a` (20), and a string a call of `SB_STR_COPY`. The call and
the `ret` are 27 more, as for `gosub`. Nothing is put on the stack but the
return address, which is why a procedure cannot call itself and keep its
parameters.

A compiler reads the `proc` lines before its first pass, so that a call
above the procedure knows how many parameters there are and what each is.

### A call that is the last thing done

When the last thing written before a `return` or an `endproc` is a `call`,
of a label, of a procedure or of the runtime, and no label has been placed
since, the `call` is made a `jp` and no `ret` is written: what was called
returns for both.

```
:hit                            :hit
  lives = lives - 1               ...
  gosub show                      jp show
return
```

That is one byte and 17 T-states less (27 for a `call` and its `ret`, 10 for
a `jp`), and no return address on the stack, so a routine that ends by
calling itself goes round for ever without filling it.

A compiler keeps one address for this: where the code stood just after the
last `call` it wrote. Anything else written moves the code on, so the
address no longer matches; placing a label clears it, because a jump to
that label would arrive at a `return` that is no longer there. So

```
if a then gosub one else gosub two
return
```

keeps its `ret`: the `endif` of the line placed a label.

In the code the editor runs, each line begins by storing its number
(section 12), so the `call` is the last thing written only when the `return`
is on its own line: `gosub show : return`. A program compiled by `f9` has no
such lines and the rule holds across lines.

### Files

| Statement | Code |
|---|---|
| `load n$, a` | *a*, `push hl`, *n$*, `pop de`, `call SB_LOAD` |
| `save n$, a, l` | *a*, `push hl`, *l*, `push hl`, *n$*, `pop de`, `pop bc`, `call SB_SAVE` |

The name is worked out last, so that nothing that works out a number can
write over a name that was put together in one of the runtime's buffers.

`@name(i)` is the address of the element as section 5 works it out, with
no load from it: a constant when the subscripts are constants.

### Timers

| Statement | Code |
|---|---|
| `every n gosub name` | *n*, `ld de,name`, `call SB_EVERY` |
| `after n gosub name` | *n*, `ld de,name`, `call SB_AFTER` |

A timer is six bytes of the runtime's: the subroutine, the frame it is due
at, the frames between its calls. `SB_FRAME`, when its frame has come,
calls those that are due. With no timer ever started that costs it 18
T-states; once one has been, about 950 a frame for looking at the eight,
and 140 more for each that is in use (counted from the code, not measured):
a little over one hundredth of a frame.

### `if`

```
if c then A else B                 if c then
                                     A
        (jump to L1 if c false)    elseif d then
        A                            B
        jp L2                      else
L1:     B                            C
L2:                                endif
```

With no `else`, there is no `jp L2` and no `L2`. The block form is the same
chain: each condition jumps to the next `elseif`, `else` or `endif` if false,
and each part followed by another ends with a `jp` to the `endif`. The label
of the `endif` is made when the first `elseif` or `else` is met.

`if c then goto name`, with nothing else on the line, is one jump: a
comparison's code and `jp` on its flag to the label; for any other condition,
a jump to a new label if false, `jp name`, the new label.

### `while`, `repeat`, `exit`

```
while c                            repeat
  A                                  A
wend                               until c

L1:     (jump to L2 if c false)    L1:     A
        A                                  (jump to L1 if c false)
        jp L1                      L2:
L2:
```

Both labels of a loop are made where the loop begins, the top one first.
`exit` is a `jp` to the label after the innermost loop of the kind named.

### `for` … `next`

At `for`, in this order: if the limit is not a constant, it is worked out and
stored in a hidden variable; the first value is worked out and stored in the
variable, staying in `HL` (or `A`); three labels are made, body, entry and
done; `jp entry` is written unless the first value and the limit are both
constants and the body runs at least once; the body label is placed.

At `next`, for an integer variable:

```
        ld hl,(v)
        (add the step, as in section 5)
        ld (v),hl
entry:  (the test)
        jp ...,body
done:
```

| Limit | Step | The test |
|---|---|---|
| constant *k* | up | `jp body` if *k* is 32767; else **below** *k*+1, `jp` on its flag |
| constant *k* | down | **below** *k*, `jp` on the opposite of its flag |
| variable | up | `ex de,hl`, `ld hl,(limit)`, **signed compare**, `jp nc,body` |
| variable | down | `ld de,(limit)`, **signed compare**, `jp nc,body` |

For a byte variable, where going past 255 or below 0 ends the loop:

```
        ld a,(v)
        add a,step              ; or: sub -step
        ld (v),a
        jp c,done
entry:  (the test)
done:
```

| Limit | Step | The test |
|---|---|---|
| constant *k* | up | `jp body` if *k* is 255; else `cp k+1`, `jp c,body` |
| constant *k* | down | `jp body` if *k* is 0; else `cp k`, `jp nc,body` |
| variable | up | `ld hl,limit`, `cp (hl)`, `jp c,body`, `jp z,body` |
| variable | down | `ld hl,limit`, `cp (hl)`, `jp nc,body` |

### Data

| Statement | Code |
|---|---|
| `data …` | none: each number goes to the DATA items as two bytes (a fixed constant as its sixteenths), each string as a length byte and its characters |
| `read v`, integer | `call SB_READ_INT`, `ld (v),hl` |
| `read v`, byte | `call SB_READ_INT`, `ld a,l`, `ld (v),a` |
| `read a(i)` | the address tree, `push hl`, `call SB_READ_INT`, `ex de,hl`, `pop hl`, `ld (hl),e`, and for an integer `inc hl` `ld (hl),d` |
| `read v$` | `call SB_READ_STR`, then as a string assignment |
| `read v!` | as an integer: the item is taken as it lies, so it must have been written with a decimal point |
| `restore [name]` | `ld hl,item` `ld (&0049),hl`: the first item after the label, or the first of all |
| `bytes`, `inline` | the bytes |
| `pixels m, "row", …` | for each row, a byte for every screen byte of mode *m*: the pens of its pixels, a hexadecimal digit each, `.` or a space being pen 0 |
| `pixelsm m, "row", …` | two bytes for every screen byte: the pixels written `.` or space, with every bit set; then the pens of the others |
| `words` | the 16-bit values, low byte first |
| `incbin` | the file |

### `print`

| Item | Code |
|---|---|
| a string literal | `call SB_PRINT_LIT`, then its length byte and characters |
| another string | the string, `call SB_PRINT_STR` |
| a number | *e*, `call SB_PRINT_INT`; if *e* is fixed, `call SB_PRINT_FIX` |
| the end of the statement, unless it ends in `;` | `call SB_NEWLINE` |

### Commands with arguments

The last three arguments go to `HL`, `DE` and `BC`, in that order. A command
with four or five has its first one or two worked out before them, each
followed by `ld (&0055),hl` for the first and `ld (&0057),hl` for the second.
Then:

1. every argument that is not simple, except the last such, is worked out and
   `push hl` follows it;
2. the last one that is not simple is worked out and moved to its register:
   `ex de,hl` for the second argument, `ld b,h` `ld c,l` for the third;
3. the pushed ones are popped into their registers, the latest first;
4. the simple arguments are loaded into their registers, in order.

| Statement | Code after the arguments |
|---|---|
| `mode n` | `call SB_MODE` |
| `cls` | `call SB_CLS` |
| `locate c, r` | `call SB_LOCATE` |
| `pen n`, `paper n` | `call SB_PEN`, `call SB_PAPER` |
| `ink p, c, c2` | `call SB_INK` |
| `ink p, c` | `ld b,d` `ld c,e` `call SB_INK` |
| `border c, c2` | `call SB_BORDER` |
| `border c` | `ld d,h` `ld e,l` `call SB_BORDER` |
| `frame` | `call SB_FRAME` |
| `pause n` | `call SB_PAUSE` |
| `randomize e` | `call SB_RANDOMIZE` |
| `randomize` | `call SB_TIME` `call SB_RANDOMIZE` |
| `plot x, y, p` | `call SB_PLOT` |
| `line x, y, x2, y2, p` | `call SB_LINE` |
| `fill x, y, w, h, p` | `call SB_FILL` |
| `blit a, x, y`, `blitm`, `blitx` | `call SB_BLIT`, `SB_BLITM`, `SB_BLITX` |
| `sprite n, a, x, y` | `call SB_SPRITE` |
| `spriteoff n` | `call SB_SPRITEOFF` |
| `sprites` | `call SB_SPRITES` |
| `tileset a, w, h` | `call SB_TILESET` |
| `tile c, r, t` | `call SB_TILE` |
| `drawmap a, c, r` | `call SB_DRAWMAP` |
| `sound c, p, v, f` | `call SB_SOUND` |
| `sound c, p, v` | the same, with the constant 0 as the fourth argument |

### Memory and machine code

| Statement | Code |
|---|---|
| `poke k, e` | *e₈*, `ld (k),a` |
| `poke a, e` | as a byte assigned through an address |
| `dpoke k, e` | *e*, `ld (k),hl` |
| `dpoke a, e` | as an integer assigned through an address |
| `call k`, `call @name` | `call` the address |
| `call e` | *e*, `call SB_JPHL` |

## 10. What things cost

Whole statements, measured by `make costs` in T-states of a plain Z80; a CPC
takes about a quarter more. `x`, `y`, `z`, `i`, `j` are integers, `b` a byte,
`a` and `g` integer arrays, `m` a byte array.

| Statement | T-states |
|---|---|
| `x = y` | 32 |
| `x = x + 1` | 38 |
| `b = b + 1` | 21 |
| `x = y + z` | 63 |
| `x = y and 15` | 47 |
| `poke &C000, b` | 26 |
| `if x = y then`, not taken | 65 |
| `if x < 10 then`, not taken | 55 |
| `if x < y then`, not taken | 91 |
| `if b < 10 then`, not taken | 30 |
| `if x < y and y < z then`, the first false | 91 |
| `gosub` and `return` | 27 |
| `gosub`, the last thing before a `return` | 10 |
| `for i = 1 to n` … `next`, a turn | 77 |
| `for b = 1 to n` … `next`, a turn | 60 |
| `while x < n` … `wend`, a turn, with its `x = x + 1` | 103 |
| `x = a(i)`, `a(i) = x` | 88 |
| `b = m(i)` | 57 |
| `x = g(i, j)` | 171 |
| `x = y * 10` | 84 |
| `x = y * z`, `z` being 37 | 476 |
| `x = y / 8` | 100 |
| `x = y / z`, `y` being 1234 and `z` 7 | 703 |

The game library in mode 0, the pictures being wholly on the screen:

| Statement | T-states |
|---|---|
| `plot x, y, 1` | 790 |
| `line 0, 0, 159, 99, 1` (160 pixels) | 45,883 |
| `line 0, 0, 160, 99, 1`: an end off the screen, so every pixel is asked for | 175,836 |
| `fill 40, 50, 16, 16, 1` (8 bytes by 16 lines) | 7,855 |
| `blit a, x, y`, 4 bytes by 8 lines | 2,114 |
| `blitm a, x, y`, the same size | 3,550 |
| `tile 6, 9, 1`, the same size | 2,627 |
| `sprite 1, a, x, y` | 489 |
| `c = collide(0, 1)` | 948 |
| `c = key(KEY_Z)` | 386 |
| `c = joy(0)` | 363 |
| `print`, each character, in mode 0 | 4,836 |
| the same in mode 1 | 2,589 |
| the same in mode 2 | 2,046 |
| `preshift`, a picture of 4 bytes by 8 lines; of 8 by 16 | 18,081; 61,745 |
| the same in mode 1, 4 by 8 | 57,167 |
| `bank`, each byte, from one bank to another | 44 |

`sprites` takes each sprite off the screen and draws it again, keeping what
it covers. For each sprite that is on:

| Picture, bytes by lines | Pixels in mode 0 | T-states | In a frame | In half a frame |
|---|---|---|---|---|
| 2 by 8 | 4 by 8 | 4,658 | 13 | 6 |
| 4 by 8 | 8 by 8 | 5,858 | 10 | 5 |
| 8 by 16 | 16 by 16 | 14,802 | 4 | 2 |
| 16 by 16 | 32 by 16 | 24,436 | 2 | 1 |
| 20 by 32 | 40 by 32 | 76,212 | 0 | 0 |

That is about 1,700 T-states for each sprite, 200 for each of its lines and
75 for each of its bytes, up to 16 bytes across; a wider sprite takes two
passes and about 100 for each byte. (These are the figures since M7:
drawing asks first whether the screen was scrolled, which added 3 to 6
hundredths to everything here, and then which of two screens it draws on
and whether the picture is a set, which added 2 to 9 more.) A sprite of a
set made by `preshift` costs what a sprite a byte wider costs: 600 more
for one of 8 lines.

A frame at 50 Hz is 79,872 T-states of a CPC. The loops of
[BENCHMARKS.md](BENCHMARKS.md) take 1.28 times as long in Caprice32 as the
T-states counted here come to, so a frame holds about 62,400 of these: the
last two columns. The firmware is outside these figures. `key` and `joy`
asked the firmware until after M8, and that took about 800 T-states of the
CPC for `key` and 560 for `joy`, measured in Caprice32; they now read a
line of the keyboard themselves, and the whole statement is in the table
above. The
firmware printed a character in mode 1 in about 12,000, which is why the
first game draws its score with tiles; the runtime's own printer (section
11) takes 3,300 of the CPC's T-states for one, and 800 characters fill a
screen in 65 frames in mode 0, 34 in mode 1 and 28 in mode 2, where the
firmware took 193, 132 and 64.

### A screen that was scrolled

Screen memory is eight blocks of 2K, one for each of the eight lines of a
row of characters; in a block the 25 rows follow each other, 80 bytes each,
and 48 bytes are left over. `scroll` moves where the screen starts in the
blocks, and a
block goes round: after its last byte comes its first. So on a screen that
has been scrolled one row of characters is in two pieces, and the runtime
must know where:

- every address worked out from a line and a column has the start added,
  round the block;
- going down a line stays in its block;
- a picture, a sprite or a tile with the place where the block goes
  round in one of its rows is drawn by loops that look at every step to
  the right; all the others by the same loops as on a screen never
  scrolled. Its lines are counted as rows of characters, as many as they
  can touch, and each row is asked: has it fewer bytes to the end of the
  block than it is wide?

T-states, mode 0, in the Z80 emulator: on a screen never scrolled, on one
that was, and there for a thing that lies over that place.

| | Never scrolled | Scrolled | Over the join |
|---|---|---|---|
| `plot` | 651 | 702 | 702 |
| `tile`, 2 bytes by 8 lines | 2,195 | 2,471 | 2,471 |
| `blit`, 8 bytes by 16 lines | 4,166 | 4,721 | 10,110 |
| `blitm`, 4 by 16 | 6,035 | 6,338 | 8,274 |
| `sprites`, one of 4 by 16 that has moved | 9,911 | 10,466 | 20,179 |
| `fill`, 20 bytes by 16 lines | 12,619 | 15,811 | 15,811 |
| `drawmap`, 40 by 25 tiles | 2,135,662 | 2,440,352 | |

A sprite costs 6% more, a tile 13%; `fill` a quarter more, because it
always goes the careful way on such a screen. The place where the block
goes round is one byte column of one row of characters: few things lie
over it.

Until the second game the question was only whether that place lay
between a picture's first byte and its last. For a column of the screen,
two bytes across and twenty rows down, it nearly always does, and columns
were drawn the slow way.

### When a step shows, and what fits in a frame

The display chip takes a new start of the screen at the top of a frame
and at no other time. `scroll` changes where everything is drawn from
then on, and leaves a mark; the interrupt of the next frame flyback has
the firmware's `SCR SET OFFSET` tell the chip (`rt_flyback`, before the
sound is played): by the chip's settings that is some 70 lines before
the top of the screen.
So the step shows from the frame after the `frame` that follows the
`scroll`, whatever the program was doing.

It was first done by the statement itself, and two programs showed why
not, each in screenshots of Caprice32. Said straight after `frame`, the
step was late whenever the music took long: the chip was told after the
top of the frame, and for that frame the screen showed the old place with
the new column and the new score drawn in it. Said before `frame`, it was
early whenever the turn was short: told before the top of the frame that
was still to come, a frame before anything was drawn for it.

What a turn takes, in T-states of the Z80 emulator, the sound it plays
included; 62,400 of these are a frame (above), less what the firmware
takes:

| | Median | Most |
|---|---|---|
| [examples/scroll.sb](../examples/scroll.sb): a turn with a step (a sprite, a whole column as two pictures and a tile) | 37,400 | 42,500 |
| [examples/glimmer.sb](../examples/glimmer.sb): a turn with a step (the ship, the rows of the column that differ, the score) | 23,300 | 36,500 |
| the turn after it (the keyboard, what the ship touches, the next column of the cave, a figure of the score) | 29,900 | 43,400 |
| [examples/stype.sb](../examples/stype.sb): a turn with a step (up to four sprites, the rock that differs, the board) | 38,200 | 50,000 |
| its other three turns (the keyboard, or the program's own flying; what the ship touches and a figure of the score; the next foe) | 36,500 | 48,600 |
| a turn with a warden there (four sprites, one of them 12 by 12) | 35,900 | 43,100 |

And in Caprice32, by the frame counter: 400 turns of the first in 400
frames; 3,000 turns of the second game in 3,000 frames, with its music and
the keyboard read, built to disc and also run from the editor with its
checks; 6,000 turns of the third in 6,000 frames built to disc, and in
6,001 from the editor.

The third game was made to these figures, and its first versions say
where the edge is. With three foes and two shots, 140 turns of 3,000 took
two frames in Caprice32; in the emulator 7% of those turns were over
46,000 T-states and 3% over 48,000. So a turn of about **47,000** of these
T-states, sound included, is what a frame holds once the firmware has had
its part: three quarters of the 62,400. (As the game is now, playing by itself, 41 turns of
7,800 are over 46,000 in the emulator and six over 48,000; in Caprice32
its 6,000 turns still take 6,000 frames.) Three more
things were learnt on the way:

- on a screen that has been scrolled, the same six sprites took 29,300
  T-states where they took 25,400 before any step: every row of a picture
  asks whether it goes round the end of screen memory;
- music is not a small thing in a turn: 4,200 to 10,300 T-states a frame
  for the three channels of the game's first tune, 4,600 to 7,800 for two
  ([SOUND.md](SOUND.md) has the routine alone);
- **the beam of the screen is the other clock.** Seen in Caprice32 with the
  border coloured while `sprites` runs: it starts 33 to 36 lines before
  the beam reaches the top of the screen, right after `frame`, and ends
  when the beam is 30 to 100 lines down it. It first puts back what every
  sprite covered and then draws the sprites in the order of their
  numbers, so a sprite with a high number that stands high on the screen
  is not there when the beam passes: not now and then, but in every
  frame. A sprite of 8 pixels by 7 lines takes about 26 lines of the
  beam's time to draw, one of 12 by 12 about 47. A game with several
  sprites gives the low numbers to those highest on the screen
  ([LANGUAGE.md](LANGUAGE.md), the third game), and draws what is in the
  last rows of the screen last. Nothing in the tests can see this.
- **so in a program with sprites, `sprites` plays the sound.** It was
  played by the frame flyback's routine, before the program could go on
  from `frame`, and it took most of the time there is between the
  flyback and the top of the screen. Now, once a sprite has been used
  (`s_count` is not 0), the flyback only sets `rt_sound_due` (`&0053`),
  and `sprites` plays the frame's sound when it has drawn them
  (`rt_sound_now`). If the program has not come to `sprites` by the next
  flyback (a turn of two frames, a wait for a key), that flyback plays
  it, so every frame's sound is played once. A program with no sprites
  has it at the flyback as before. Measured with the game of
  [lesson.md](../lesson.md) in the headless CPC of `make lesson-video`
  (floooh/chips, not Caprice32), the whole game played through:
  `sprites` began 19 lines before the top of the screen (the median) with
  the sound at the flyback, 49 with it after them; Pip, sprite 0, was
  missing from part of the screen in 39 frames of 3,505 before, all of
  them with him in the top 40 lines, and in none of them after. The
  turns took as many frames as before. The runtime is 35 bytes longer.
  (Playing it at a later fast tick of the firmware's instead cost a tenth
  of the time of a long piece of work such as drawing a room: six events
  a frame.)

The first version of `scroll.sb` drew its column as a `fill` and up to
thirteen tiles, 63,000 T-states for a turn with a step. This page said
that it fitted in a frame; it did not: in Caprice32 400 turns took 554
frames. Nothing on the screen shows a turn that takes two frames, only
the count.

Where the beam is when each part of a turn of the game is done, read off
the border in Caprice32 (the program changed its colour between the
parts) in eight frames with a step. Lines are counted from the top of the
screen, which has 200; a row of characters is 8.

| | Earliest | Latest |
|---|---|---|
| `frame` comes back | 27 lines before the top | 9 before |
| the roof of the new column is drawn | 24 before | line 8 |
| the ship is put back and drawn | line 27 | line 59 |
| the rest of the column | line 42 | line 99 |
| the score, in the last row | line 61 | line 117 |

The ship is never above line 56, and the floor never above line 88: in
one frame of the eight, the one in which the music took longest, the
ship was finished three lines and the rest of the column eleven lines
after the beam had come to where each could be. Something drawn behind
the beam shows for that one frame as it was before.
In a turn without a step `frame` came back 22 to 29 lines before the top
and the ship was done by line 22 to 29.

## 11. What M7 added last

`env`, `sfx`, `music`, `preshift`, `flip` and `bank` are commands like any
other (section 9): their arguments, then a call of `SB_ENV`, `SB_SFX`,
`SB_MUSIC`, `SB_PRESHIFT`, `SB_FLIP` or `SB_BANK`. `bank` has five
arguments: the first two go to `&0055` and `&0057`.

### Text

`SB_PRINT_CHR` draws a character itself. The runtime has a cursor, a pen
and a paper of its own, set by `locate`, `pen`, `paper`, `cls` and `mode`,
and read from the firmware as the program starts.

- The eight bytes of a character's shape are in the lower ROM at `&3800`,
  and the runtime lies under that ROM. Eleven bytes of the central area at
  the top of memory switch the ROM in, copy the eight and switch it out.
- In mode 2 a byte of the shape is a byte of the screen. In mode 1 each
  half of it is looked up in a table of sixteen screen bytes, in mode 0
  each quarter in one of four; the tables are made again when the pen,
  the paper or the mode changes, at the next character.
- The firmware's `TXT OUTPUT` still gets every character below 32, a
  character when the cursor is past the last column, and one when it is
  below the last row. The runtime tells the firmware where its cursor is
  first, and asks afterwards where the firmware's is and whether the
  screen was rolled.
- At `END` the firmware's cursor is put where the runtime's is.

### Two screens

A program with `flip` in it is laid out differently, by both compilers
alike. The second screen is `&4000`–`&7FFF`, so:

- the code, the `DATA` and the string literals must end at `&4000` or
  below: error 22 otherwise;
- the variables start at `&8000`, not after the string literals.

The runtime keeps one byte, 0 or `&80`, which goes into the high byte of
every screen address it takes from its table of lines: `&C000` or `&4000`.
`SB_FLIP` changes it and has the firmware's `SCR SET BASE` show the other.
The first `SB_FLIP` after a `mode` (or the start) copies the 16K of the
screen to the second one, 344,000 T-states once, so that both start the
same. With two screens `SB_CLS` fills the one that is drawn on itself,
with the byte the firmware's `SCR INK ENCODE` gives for the paper; the
firmware would clear the one it shows.
Going down a line, a screen address has left its block of 2K when the
three bits `&38` of its high byte are all 0, which is so for both screens.

### A picture at every pixel

A set, as `SB_PRESHIFT` makes it: a byte 0 (no picture is 0 bytes
across), the size of one of its pictures as a word, then as many masked
pictures as a byte has pixels, each a byte wider than the one it was made
from and holding it a pixel further right. `SB_SPRITE` and `SB_BLITM` look
at the first byte of what they are given, and for a set go on with the
picture at 3 + (`x` and 1, 3 or 7) × size.

### `include`

Not a statement: the line is replaced by the lines of the file before
anything is compiled, and each of them carries the number of the line it
replaced. On the CPC the file is read a character at a time in each of the
compiler's scans of the text. A file of plain text has each line stored by
the editor's own routine, as if it had been typed, before it is compiled; a
text as the editor saves it is stored lines already, and each is taken as
it is.

The compiler on the CPC ([COMPILER.md](COMPILER.md)) writes what this
document says, byte for byte: `make test` compares the two.

## 12. A program compiled for the editor

`f5` compiles the program with its checks (`sbc --debug` does the same); `f9`
and plain `sbc` compile it as the sections above say. With the checks:

| Where | What is added |
|---|---|
| The start of the program, after `ld (rt_data_ptr),hl` | `ld hl,` the end of the `DATA` items; `ld (rt_data_end),hl` |
| The start of every line that has a statement, unless the first is `data`, `bytes`, `inline`, `words`, `incbin`, `pixels` or `pixelsm` | `ld hl,` the line's number; `ld (rt_at_line),hl` |
| `goto`, `gosub` and `on` (before the jump, or before the selector is worked out); a call of a procedure (after its arguments are stored); `if` … `then goto` (before the condition); `wend`, `until` and `next` (before their code) | `call SB_DEBUG` |
| A subscript that is not a constant | the subscript, then `ld de,` its dimension and one; `call SB_BOUND` |

Six bytes a line and three a jump. `SB_DEBUG` ends the program with error 53
if less than half a kilobyte of stack is left, and with 54 if `ESC` is down,
which it looks at once a frame. `SB_BOUND` ends it with 50. The runtime's
division ends it with 51 and its `READ` with 52, when `rt_break` says that
the editor is running the program: a program on its own is never stopped.
An error leaves its number in `rt_err`, the line stays in `rt_at_line`, and
the program ends as with `END`.

A subscript with its check is no longer known to be a byte, so an element of
a byte array is reached with 16-bit code.

Star Catcher is 3,272 bytes that way instead of 2,462, and a turn of it takes
15% longer.
