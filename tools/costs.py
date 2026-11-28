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

The fourth part is the game library in mode 0: drawing, tiles, and what
SPRITES costs for sprites of several sizes, with how many of each fit in
a frame. A frame is 79,872 T-states of a CPC; the benchmark loops of
docs/BENCHMARKS.md take 1.28 times as long in Caprice32 as their T-states
here come to (the stretched instructions and the firmware's interrupts),
so a frame holds about 62,400 of these.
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


FRAME = 79872 / 1.28            # T-states as counted here that fit in a frame

PICTURES = [('tiny', 2, 8), ('small', 4, 8), ('big', 8, 16), ('wide', 16, 16), ('huge', 20, 32)]

GRAPHICS = [
    ('plot x, y, 1', 'x = 77 : y = 99', 'plot x, y, 1'),
    ('line 0, 0, 159, 99, 1', '', 'line 0, 0, 159, 99, 1'),
    ('line 0, 0, 160, 99, 1  (an end off)', '', 'line 0, 0, 160, 99, 1'),
    ('fill 40, 50, 16, 16, 1', '', 'fill 40, 50, 16, 16, 1'),
    ('blit @small, x, y  (4 by 8 bytes)', 'x = 40 : y = 50', 'blit @small + 0, x, y'),
    ('blitm @small, x, y', 'x = 40 : y = 50', 'blitm @small, x, y'),
    ('tile 6, 9, 1  (4 by 8 bytes)', 'tileset @big, 4, 8', 'tile 6, 9, 1'),
    ('sprite 1, @small, x, y', 'x = 40 : y = 50', 'sprite 1, @small, x, y'),
    ('c = collide(0, 1)', 'sprite 0, @big, 40, 50 : sprite 1, @small, 44, 52', 'c = collide(0, 1)'),
    ('c = key(KEY_Z)', '', 'c = key(KEY_Z)'),
    ('c = joy(0)', '', 'c = joy(0)'),
]


def graphics():
    """T-states of the game library's statements, and of SPRITES."""
    from common import Computer, runtime_entries
    from sbcompiler import compile_source
    entries = runtime_entries()
    pictures = ''.join(':%s bytes %d, %d\n' % (name, across, down) +
                       ('pixelsm 0, "%s"\n' % ('12' * across)) * down
                       for name, across, down in PICTURES)

    def ticks(setup, statement, turns):
        source = 'mode 0\n%s\nfor n = 1 to %d\n%s\nnext\nend\n%s' % (setup, turns, statement, pictures)
        computer = Computer()
        computer.run(compile_source(source, entries).code, max_ticks=400_000_000)
        return computer.ticks

    def cost(setup, statement):
        loop = (ticks(setup, 'c = 0', 110) - ticks(setup, 'c = 0', 10)) / 100
        return (ticks(setup, statement, 110) - ticks(setup, statement, 10)) / 100 - loop + 26

    print()
    print('%-38s %s' % ('game library, mode 0', 'T-states'))
    for name, setup, statement in GRAPHICS:
        print('%-38s %6.0f' % (name, cost(setup, statement)))

    print()
    print('%-38s %s' % ('print, a character', 'T-states'))
    for mode in range(3):
        setup = 'mode %d' % mode
        ten = cost(setup, 'locate 1, 1 : print "ABCDEFGHIJ";')
        print('%-38s %6.0f' % ('mode %d' % mode, (ten - cost(setup, 'locate 1, 1 : print "A";')) / 9))

    print()
    print('%-30s %8s %10s %12s' % ('SPRITES, each sprite', 'T-states', 'in a frame', 'in half one'))
    for name, across, down in PICTURES:
        many = 16 if across * down <= 128 else 4
        setup = '\n'.join('sprite %d, @%s, %d, %d' % (i, name, (i % 4) * 40, 10 + (i // 4) * 40)
                          for i in range(many))
        each = cost(setup, 'sprites') / many
        print('%-30s %8.0f %10d %12d' % ('%d by %d bytes' % (across, down), each,
                                         min(16, FRAME // each), min(16, FRAME / 2 // each)))


if __name__ == '__main__':
    main()
    statements()
    graphics()
