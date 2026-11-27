#!/usr/bin/env python3
"""T-states of the runtime's routines, measured in a Z80 emulator.

usage: costs.py            (after make test, which builds the runtime)

Prints the fewest, the average and the most T-states over random operands,
the CALL and the jump table entry included, as compiled code pays them.
On a CPC every instruction is stretched to a multiple of four T-states, so
real times are somewhat longer; the comparison between routines holds.

The last part compares two fixed-point formats, 12.4 (the one chosen) and
8.8, on the two operations where they differ: taking the whole part, and
multiplying. docs/LANGUAGE.md quotes these figures.
"""
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
from common import Runtime  # noqa: E402

CALL = 17                       # the CALL that compiled code spends
SCRATCH = 0x8000


def measure(m, target, operands):
    ticks = [m.call(target, **regs).ticks + CALL for regs in operands]
    return min(ticks), sum(ticks) / len(ticks), max(ticks)


def show(name, figures):
    print('%-34s %6d %8.0f %6d' % ((name,) + figures))


def main():
    m = Runtime()
    rng = random.Random(1)
    any16 = [dict(hl=rng.randrange(65536), de=rng.randrange(65536)) for _ in range(2000)]
    small = [dict(hl=rng.randrange(1, 320), de=rng.randrange(1, 200)) for _ in range(2000)]
    one = [dict(hl=rng.randrange(65536)) for _ in range(2000)]

    print('%-34s %6s %8s %6s' % ('routine', 'min', 'average', 'max'))
    show('SB_MUL16, any operands', measure(m, 'SB_MUL16', any16))
    show('SB_MUL16, screen-sized operands', measure(m, 'SB_MUL16', small))
    show('SB_DIV16, any operands', measure(m, 'SB_DIV16', any16))
    show('SB_DIV16, screen-sized operands', measure(m, 'SB_DIV16', small))
    show('SB_MOD16, any operands', measure(m, 'SB_MOD16', any16))
    show('SB_CMP16', measure(m, 'SB_CMP16', any16))
    show('SB_NEG', measure(m, 'SB_NEG', one))
    show('SB_ABS', measure(m, 'SB_ABS', one))
    show('SB_SGN', measure(m, 'SB_SGN', one))
    show('SB_MIN', measure(m, 'SB_MIN', any16))
    show('SB_RND', measure(m, 'SB_RND', [dict(hl=rng.randrange(1, 320)) for _ in range(2000)]))

    print()
    print('fixed point: 12.4 against 8.8')
    fixed = [dict(hl=rng.randrange(65536), de=rng.randrange(65536)) for _ in range(2000)]
    show('12.4 whole part, SB_FIXINT', measure(m, 'SB_FIXINT', one))
    # 12.4 whole part written in line: SRA H / RR L, four times
    m.poke(SCRATCH, bytes([0xCB, 0x2C, 0xCB, 0x1D] * 4 + [0xC9]))
    inline = measure(m, SCRATCH, one)
    show('12.4 whole part, in line', tuple(t - CALL - 10 for t in inline))
    # 8.8 whole part in line: LD L,H / LD A,H / RLA / SBC A,A / LD H,A
    m.poke(SCRATCH, bytes([0x6C, 0x7C, 0x17, 0x9F, 0x67, 0xC9]))
    inline = measure(m, SCRATCH, one)
    show('8.8 whole part, in line', tuple(t - CALL - 10 for t in inline))
    show('12.4 multiply, SB_FIXMUL', measure(m, 'SB_FIXMUL', fixed))
    # 8.8 multiply: SB_FIXMUL without its four shifts, the result in E:H.
    shifts = 4 * (8 + 8 + 8 + 13) - 5 + 7       # the DJNZ loop and its LD B,4
    low, average, high = measure(m, 'SB_FIXMUL', fixed)
    show('8.8 multiply (12.4 less the shifts)', (low - shifts + 8, average - shifts + 8, high - shifts + 8))


if __name__ == '__main__':
    main()
