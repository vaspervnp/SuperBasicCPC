# Code generation

What a SuperBasic compiler writes: where a program lies in memory, how it
uses the registers, how it calls the runtime, and the code for each statement.
The reference compiler (M2) and the native one (M5) both follow this
document, which is why they can be required to give the same bytes.

It covers what the runtime of M1 supports. [src/demo/demo.asm](../src/demo/demo.asm)
is a program compiled by hand to these rules, and runs (`make shot`). Section
7 lists what M2 has yet to add. The patterns here are the plain ones; M2
measures them against Locomotive BASIC and tightens those that matter.

Addresses are written `&XXXX`. T-state figures come from `make costs`: a
plain Z80, CALL and jump table entry included.

## 1. A program in memory

| Addresses | Contents |
|---|---|
| `&0100` | The jump table of the runtime, then the runtime |
| `&2000` | The program: its code, with literals and data where they stand |
| after the code | The variables. Not in the file: the program clears them as it starts |
| below the top of free memory | The stack, growing down |

A stand-alone program is one file, loaded at `&0100` and entered at `&0100`
(`SB_START`). It holds the runtime and the code, with zeros between the end
of the runtime and `&2000`.

A program begins by clearing its variables and ends, after its last
statement, with a jump to `SB_END`:

```
        ld hl,variables
        ld bc,length_of_variables
        call SB_CLEAR
        ...
        jp SB_END
```

## 2. Registers

| Register | Use |
|---|---|
| `HL` | The value of an integer or fixed-point expression; the address of a string |
| `DE` | The second operand of an operation |
| `BC` | The third argument of a runtime call; free otherwise |
| `A` | The value of a byte expression; scratch |
| `SP` | Return addresses of `gosub`, and values put aside while an expression is worked out |
| `IX`, `IY` | Not used by compiled code |
| `AF'`, `BC'`, `DE'`, `HL'` | **Never touched.** The firmware keeps its own state in them |

Nothing is kept in a register from one statement to the next: every statement
starts from memory and leaves its results there. A `goto` may therefore land
anywhere.

The stack holds nothing between statements except return addresses, so a
jump into or out of a loop is safe.

Interrupts stay on. The lower ROM is off while a program runs and the base
memory is selected at `&4000`.

## 3. The jump table

Compiled code calls the runtime only through these entries, three bytes each.
Their addresses are fixed for good; new ones are added at the end.
`tests/test_abi.py` checks this table against the assembled runtime.

After a call the compiler takes `AF`, `BC`, `DE` and `HL` as lost, except the
registers the table names as results. Routines keep more than that, as their
sources say, but compiled code does not count on it.

| Address | Entry | In | Out | T-states |
|---|---|---|---|---|
| `&0100` | `SB_START` | | does not return | |
| `&0103` | `SB_RUN` | `HL` last free byte, `DE` where `end` goes | does not return | |
| `&0106` | `SB_END` | | does not return | |
| `&0109` | `SB_CLEAR` | `HL` address, `BC` length | | |
| `&010C` | `SB_MUL16` | `HL`, `DE` | `HL` = `HL` × `DE` | 830–910 |
| `&010F` | `SB_DIV16` | `HL`, `DE` | `HL` = `HL` / `DE`, `DE` = remainder | 1320–1470 |
| `&0112` | `SB_MOD16` | `HL`, `DE` | `HL` = `HL` mod `DE` | 1360–1500 |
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

Arguments are whole 16-bit values even where only the low byte counts
(`SB_MODE`, `SB_INK`), so that every statement passes its arguments the same way.

A string in memory is a length byte followed by that many characters.

## 4. Expressions

An expression leaves its value in `HL`.

| Expression | Code |
|---|---|
| A constant | `ld hl,value` |
| An integer variable | `ld hl,(v)` |
| `@label` | `ld hl,label` |
| `time` | `call SB_TIME` |
| A function of one argument | the argument, then `call` its entry |
| `peek(e)` | *e*, then `ld l,(hl)` `ld h,0` |
| `dpeek(e)` | *e*, then `ld a,(hl)` `inc hl` `ld h,(hl)` `ld l,a` |

Constant expressions are worked out by the compiler and never reach the
program.

### Two operands

The left operand goes to `HL`, the right to `DE`, then the operation:

```
left operand -> HL
right operand a constant:       ld de,value
right operand a variable:       ld de,(v)
right operand anything else:    push hl
                                right operand -> HL
                                ex de,hl
                                pop hl
```

| Operation | Code |
|---|---|
| `+` | `add hl,de` |
| `-` | `or a` `sbc hl,de` |
| `*` | `call SB_MUL16` |
| `/` | `call SB_DIV16` |
| `mod` | `call SB_MOD16` |
| `and` | `ld a,h` `and d` `ld h,a` `ld a,l` `and e` `ld l,a` |
| `or`, `xor` | the same with `or`, `xor` |
| `min`, `max` | `call SB_MIN`, `call SB_MAX` |

### One operand

| Operation | Code |
|---|---|
| `-e` | `call SB_NEG` |
| `not e` | `ld a,h` `cpl` `ld h,a` `ld a,l` `cpl` `ld l,a` |
| `e + 1`, `e + 2` | `inc hl`, once or twice |
| `e - 1`, `e - 2` | `dec hl`, once or twice |

### Comparisons

A comparison sets the flags; section 5 shows how a condition jumps on them.
Where its value is wanted (`ok = a < b`), the flags become −1 or 0:

```
        (flags)
        ld hl,0
        jr <false>,skip
        dec hl
skip:
```

| Comparison | Operands | Code | False when |
|---|---|---|---|
| `a = b` | `HL` = a, `DE` = b | `or a` `sbc hl,de` | `nz` |
| `a <> b` | `HL` = a, `DE` = b | `or a` `sbc hl,de` | `z` |
| `a < b` | `HL` = a, `DE` = b | `call SB_CMP16` | `nc` |
| `a >= b` | `HL` = a, `DE` = b | `call SB_CMP16` | `c` |
| `a > b` | `HL` = b, `DE` = a | `call SB_CMP16` | `nc` |
| `a <= b` | `HL` = b, `DE` = a | `call SB_CMP16` | `c` |

For `>` and `<=` the operands are worked out in the order written and then
exchanged with `ex de,hl`.

## 5. Statements

*e* stands for the code of an expression.

### Assignment, jumps

| Statement | Code |
|---|---|
| `v = e` | *e*, `ld (v),hl` |
| `:name` | no code; the address is the label's |
| `goto name` | `jp name` |
| `gosub name` | `call name` |
| `return` | `ret` |
| `end` | `jp SB_END` |
| `poke a, e` with `a` constant | *e*, `ld a,l` `ld (a),a` |
| `poke a, e` | *a*, `push hl`, *e*, `ld a,l` `pop hl` `ld (hl),a` |
| `dpoke a, e` | *a*, `push hl`, *e*, `ex de,hl` `pop hl` `ld (hl),e` `inc hl` `ld (hl),d` |
| `call e` | *e*, `call` a `jp (hl)` kept in the program |

### Conditions

A condition is compiled as a jump taken when it is false. If it is a
comparison, the jump uses the flags of the table above: `jp nz`, `jp z`,
`jp nc` or `jp c`. Anything else is worked out as a value and tested:

```
        e
        ld a,h
        or l
        jp z,false
```

### `if`

```
if c then A else B                 if c then
                                     A
        c: jp <false>,else         elseif d then
        A                            B
        jp done                    else
else:   B                            C
done:                              endif
```

The block form is the same chain: each condition jumps to the next `elseif`
or `else`, and each part but the last ends with `jp done`. With no `else`,
the false jump goes to `done` and there is no `jp done`.

### `while`, `repeat`

```
while c                            repeat
  A                                  A
wend                               until c

top:    c: jp <false>,done         top:    A
        A                                  c: jp <false>,top
        jp top
done:
```

`exit` is a `jp` to the label after the loop.

### `for`

```
for v = first to last step s
  A
next

        first
        ld (v),hl
        jp test
body:   A
        ld hl,(v)
        (add s: inc hl for 1, dec hl for -1, else ld de,s / add hl,de)
        ld (v),hl
test:   (HL = last, DE = v for s > 0; HL = v, DE = last for s < 0)
        call SB_CMP16
        jp nc,body
```

For a positive step the test is `ld de,(v)` and then `last` into `HL`: the
loop goes on unless `last` < `v`. If `last` is not a constant, it is worked
out once before the loop and kept in a hidden variable of the program.

### `print`

| Item | Code |
|---|---|
| A string literal | `call SB_PRINT_LIT`, then the length byte and the characters |
| An integer expression | *e*, `call SB_PRINT_INT` |
| A string expression | *e*, `call SB_PRINT_STR` |
| The end of the statement, unless it ends in `;` | `call SB_NEWLINE` |

### Commands with arguments

The arguments are worked out from left to right and end in `HL`, `DE`, `BC`
in that order:

```
one argument:      e1                              -> HL
two:               e1, push hl, e2, ex de,hl, pop hl
three:             e1, push hl, e2, push hl, e3, ld b,h, ld c,l, pop de, pop hl
```

An argument that is a constant or a variable is loaded straight into its
register after the others, with no `push`. An argument left out takes its
default: the second colour of `ink` and `border` is the first one.

| Statement | Entry |
|---|---|
| `mode n` | `SB_MODE` |
| `cls` | `SB_CLS` |
| `locate c, r` | `SB_LOCATE` |
| `pen n`, `paper n` | `SB_PEN`, `SB_PAPER` |
| `ink p, c [, c2]` | `SB_INK` |
| `border c [, c2]` | `SB_BORDER` |
| `frame` | `SB_FRAME` |
| `pause n` | `SB_PAUSE` |
| `randomize e` | `SB_RANDOMIZE` |
| `randomize` | `call SB_TIME`, `call SB_RANDOMIZE` |

## 6. What is worth knowing about the costs

- Reading or writing a variable is 16 T-states (`ld hl,(v)`), or 20 into
  `DE`. Adding two variables and storing the result is about 63.
- A signed comparison through `SB_CMP16` is 82 T-states; equality in line is 19.
- `SB_MUL16` is about 850 T-states whatever the operands. Multiplying by a
  constant should not go through it: M2 writes shifts and additions instead.
- A frame at 50 Hz is about 79,800 T-states. Ninety multiplications fill it.
- `/` by a power of two is not a plain shift right: `/` cuts towards zero and
  a shift rounds down, so negative values need one added first.

## 7. Still to be written (M2)

Each of these gets its pattern here, and where needed its entry in the jump
table, when M2 implements it:

- byte variables and 8-bit arithmetic in `A`
- arrays: the address of an element, for one and two dimensions
- strings: assignment, joining, comparison, `len`, `asc`, `chr$`, `str$`, `hex$`
- `data`, `read`, `restore`; stepping over `bytes`, `words`, `incbin`
- `on … goto`, `on … gosub`
- `<<`, `>>`
- fixed point: conversions, constants, `SB_FIXMUL`, division, printing
- multiplication and division by constants
- the debug checks: `ESC`, subscripts, division by zero, the stack
