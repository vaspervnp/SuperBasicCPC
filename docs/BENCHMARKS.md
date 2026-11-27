# Benchmarks

How fast compiled SuperBasic is, against Locomotive BASIC 1.1 on the same
machine. Claims about speed anywhere in this project rest on this page.

## Result

Times in frames (fiftieths of a second); smaller is better.

| Part | What it does | Locomotive BASIC | SuperBasic | Times faster |
|---|---|---|---|---|
| LOOP | An empty `for` loop, 30,000 turns | 659 | 42 | 16 |
| ARITH | `a = i * 3 - i / 4 + (i and 15)`, 10,000 times | 2360 | 52 | 45 |
| MULVAR | Two variables multiplied, 5,000 times | 669 | 45 | 15 |
| DIVVAR | `c = i / d + i mod d`, 5,000 times | 954 | 176 | 5 |
| GOSUB | A subroutine that adds one, 10,000 calls | 1053 | 25 | 42 |
| ARRAY | Fill and add up 1,000 integers, 5 times | 1307 | 33 | 40 |
| SIEVE | The sieve of Eratosthenes on 8,191 flags | 5194 | 91 | 57 |
| POKE | The whole screen memory, a byte at a time | 1044 | 23 | 45 |
| BOUNCE | A point moved and turned at four edges, 5,000 steps | 2088 | 39 | 54 |
| | **All nine** | **15328** | **526** | **29** |

All nine parts take 5 minutes 7 seconds in Locomotive BASIC and 10.5 seconds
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
  routine of some 700 to 1,400 T-states: there the dividing itself takes the
  time, not the reading of the program, and compiling gains less. Dividing by
  a constant power of two is compiled as shifts and does not go there; nor
  does multiplying by any constant up to 255.
- **LOOP shows the overhead of `for`** on an integer variable: about 28
  microseconds a turn. By the T-state counts of `make costs`, a byte variable
  takes two thirds of that.
- The nine parts are small loops. A game spends much of its frame in the
  sprite and tile routines of the runtime, which are not measured here:
  [CODEGEN.md](CODEGEN.md), section 10, has their costs, and
  [MILESTONES.md](../MILESTONES.md), under M3, how the first game's frame is
  spent.
- The figures are of the end of M2. The routines they run through have not
  changed since.
- Nothing here was run on a real CPC.

## Size

The benchmark program compiles to 1,157 bytes of code and data, to which
every SuperBasic program adds the runtime: 1,054 bytes at the end of M2 and
3,912 with the game library of M3 and the checks of M6 (5,708 with what M7
has added so far), in the 6.3K kept for it below the program.
