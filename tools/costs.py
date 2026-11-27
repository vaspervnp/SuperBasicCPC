#!/usr/bin/env python3
"""T-states of the runtime's routines, measured in a Z80 emulator.

usage: costs.py            (after make test, which builds the runtime)

Prints the fewest, the average and the most T-states over random operands,
the CALL and the jump table entry included, as compiled code pays them.
On a CPC every instruction is stretched to a multiple of four T-states, so
real times are somewhat longer; the comparison between routines holds.

The second part compares two fixed-point formats, 12.4 (the one chosen) and
8.8, on the two operations where they differ: taking the whole part, and
multiplying. docs/LANGUAGE.md quotes these figures.

The third part is the cost of compiled statements, measured by running a
program with the statement many times over. docs/CODEGEN.md quotes these.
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


STATEMENTS = [
    # what is shown, set-up, the statement, what follows the program
    ('x = y', '', 'x = y', ''),
    ('x = x + 1', '', 'x = x + 1', ''),
    ('b = b + 1  (b a byte)', '', 'b = b + 1', ''),
    ('x = y + z', '', 'x = y + z', ''),
    ('if x = y then  (false)', 'y = 5', 'if x = y then z = 1', ''),
    ('if x < 10 then  (false)', 'x = 50', 'if x < 10 then z = 1', ''),
    ('if x < y then  (false)', 'x = 50 : y = 7', 'if x < y then z = 1', ''),
    ('if b < 10 then  (false, b a byte)', 'b = 50', 'if b < 10 then z = 1', ''),
    ('if x < y and y < z then  (false)', 'x = 50 : y = 7', 'if x < y and y < z then z = 1', ''),
    ('gosub and return', '', 'gosub s', 'end\n:s return'),
    ('x = a(i)', 'i = 7', 'x = a(i)', ''),
    ('a(i) = x', 'i = 7', 'a(i) = x', ''),
    ('b = m(i)  (bytes)', 'i = 7', 'b = m(i)', ''),
    ('x = g(i, j)  (two dimensions)', 'i = 7 : j = 3', 'x = g(i, j)', ''),
    ('x = y * 10', 'y = 123', 'x = y * 10', ''),
    ('x = y * z  (z = 37)', 'y = 123 : z = 37', 'x = y * z', ''),
    ('x = y / 8', 'y = 1234', 'x = y / 8', ''),
    ('x = y / z  (z = 7)', 'y = 1234 : z = 7', 'x = y / z', ''),
    ('x = y and 15', 'y = 1234', 'x = y and 15', ''),
    ('poke &C000, b', '', 'poke &C000, b', ''),
]
HEAD = 'byte b\ndim a(9), g(9,9)\ndim byte m(9)\n'


def statements():
    """T-states of one compiled statement: a program with it 201 times
    against the same with it once."""
    from common import Computer, runtime_entries
    from sbcompiler import compile_source
    entries = runtime_entries()

    def ticks(source):
        computer = Computer()
        computer.run(compile_source(source, entries).code)
        return computer.ticks

    def repeated(setup, statement, tail, times):
        return ticks(HEAD + setup + '\n' + (statement + '\n') * times + tail)

    print()
    print('%-38s %s' % ('compiled statement', 'T-states'))
    for name, setup, statement, tail in STATEMENTS:
        cost = (repeated(setup, statement, tail, 201) - repeated(setup, statement, tail, 1)) / 200
        print('%-38s %6.0f' % (name, cost))
    for name, loop in (('for i = 1 to n : next, a turn', 'for i = 1 to %d : next'),
                       ('the same, i a byte', 'for b = 1 to %d : next'),
                       ('while x < n : x = x + 1 : wend, a turn', 'while x < %d : x = x + 1 : wend')):
        cost = (ticks(HEAD + loop % 250) - ticks(HEAD + loop % 50)) / 200
        print('%-38s %6.0f' % (name, cost))


if __name__ == '__main__':
    main()
    statements()
