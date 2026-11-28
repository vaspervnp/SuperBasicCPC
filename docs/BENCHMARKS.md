# Benchmarks

How fast compiled SuperBasic is, against Locomotive BASIC 1.1 on the same
machine. Claims about speed anywhere in this project rest on this page.

## Result

Times in frames (fiftieths of a second); smaller is better.

| Part | What it does | Locomotive BASIC | SuperBasic | Times faster |
|---|---|---|---|---|
| LOOP | An empty `for` loop, 30,000 turns | 659 | 37 | 18 |
| ARITH | `a = i * 3 - i / 4 + (i and 15)`, 10,000 times | 2360 | 51 | 46 |
| MULVAR | Two variables multiplied, 5,000 times | 669 | 44 | 15 |
| DIVVAR | `c = i / d + i mod d`, 5,000 times | 954 | 160 | 6 |
| GOSUB | A subroutine that adds one, 10,000 calls | 1053 | 24 | 44 |
| ARRAY | Fill and add up 1,000 integers, 5 times | 1307 | 31 | 42 |
| SIEVE | The sieve of Eratosthenes on 8,191 flags | 5194 | 87 | 60 |
| POKE | The whole screen memory, a byte at a time | 1044 | 22 | 47 |
| BOUNCE | A point moved and turned at four edges, 5,000 steps | 2088 | 35 | 60 |
| | **All nine** | **15328** | **491** | **31** |

All nine parts take 5 minutes 7 seconds in Locomotive BASIC and 9.8 seconds
in SuperBasic.

## What was measured

[bench/bench.sb](../bench/bench.sb) and [bench/bench.bas](../bench/bench.bas)
are the same program, statement for statement. Each part reads the clock
before and after: SuperBasic's `time` counts frames, and Locomotive's `TIME`,
in three-hundredths of a second, is divided by six. Both programs print five
values they worked out along the way (1899 primes among them), and these agree.

`make bench` builds a disc with both, runs each in Caprice32 4.6.0 as a CPC
6128, and leaves a screenshot of each result in `build/shots/`. The figures
above were read from those screenshots.

Both programs are on the disc that is given out, as `BENCH.SB` and
`BENCH.BAS`. The figures are of the program built without the checks, as
`f9` and `tools/sbc.py` build it. Run from the editor with `f5`, which
looks at `ESC` at every turn of a loop and checks every subscript, the
nine parts took 112, 75, 57, 191, 77, 69, 214, 63 and 56 frames in
Caprice32: 914 in all, which is still 17 times faster than Locomotive BASIC.

To be fair to Locomotive BASIC:

- its program starts with `DEFINT A-Z`, so every variable is a 16-bit integer,
  as in SuperBasic. With its default floating-point variables it is slower;
- it uses `\`, its integer division, where SuperBasic has `/`;
- both versions use the same array sizes, loop bounds and order of operations.

And where SuperBasic has an advantage that is part of its design:

- the sieve's flags are bytes (`dim byte`), where Locomotive BASIC has only
  integers to offer;
- everything is compiled: no line is looked for, no variable is searched by name.

## Reading the figures

- **Each figure is one run** in an emulator, and a frame is the unit: a part
  that takes 25 frames is known to about 4%.
- **DIVVAR is the weak one.** A division of two variables runs through a
  routine of some 650 to 1,200 T-states: there the dividing itself takes the
  time, not the reading of the program, and compiling gains less. (It was
  700 to 1,500, and DIVVAR 178 frames, until the routine learned to take
  eight steps where the quotient is below 256: a divisor over 255, or one
  that does not go into the high byte of what it divides. The benchmark
  divides numbers up to 5,000 by a small one, which is the case that still
  takes sixteen.) Dividing by
  a constant power of two is compiled as shifts and does not go there; nor
  does multiplying by any constant up to 255.
- **LOOP shows the overhead of `for`** on an integer variable: about 25
  microseconds a turn. By the T-state counts of `make costs`, a byte variable
  takes four fifths of that.
- The nine parts are small loops. A game spends much of its frame in the
  sprite and tile routines of the runtime, which are not measured here:
  [CODEGEN.md](CODEGEN.md), section 10, has their costs, and
  [MILESTONES.md](../MILESTONES.md), under M3, how the first game's frame is
  spent.
- The SuperBasic figures are of after M8, the Locomotive ones of M2: its
  program and its machine have not changed. At the end of M2 SuperBasic took
  526 frames (42, 52, 45, 176, 25, 33, 91, 23, 39), and at the end of M8 509
  (37, 51, 44, 178, 24, 31, 86, 23, 35). What changed in M8 is how an
  integer is compared with a constant, which every `for` with a constant
  limit does at each turn ([CODEGEN.md](CODEGEN.md), section 8): 17 frames
  less over the nine parts, 3%, and most where the loop is most of the work.
  DIVVAR is two frames slower than it was: the division has asked since M6
  whether it divides by zero.
- A pass that remembers what the registers hold, and leaves out a load of
  what is there already, was tried on paper before any of this: over the
  code of both games it would take away about 1% of the bytes. It was not
  written.
- Nothing here was run on a real CPC.

## Size

The benchmark program compiles to 1,106 bytes of code and data, to which
every SuperBasic program adds the runtime: 1,054 bytes at the end of M2 and
3,912 with the game library of M3 and the checks of M6, 6,793 with all of
M7, and 7,249 now, in the 7.2K kept for it below the program. A program
built to disc has only the parts of it that it uses: the benchmark's file
is 4,501 bytes, 3.3K of them runtime.
