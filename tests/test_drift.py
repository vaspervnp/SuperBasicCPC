"""examples/drift.sb: PRESHIFT, FLIP and BANK in one program, run on a
computer that has the second 64K."""
import os
import statistics
import unittest

from common import ROOT, Computer, runtime_entries
from sbcompiler import compile_source
from screen import Screen, decode
from test_m7 import Banked

SOURCE = os.path.join(ROOT, 'examples', 'drift.sb')
ROOM = 167
LONG = 47000                    # T-states here that fill a frame of the machine (docs/CODEGEN.md)


class Six(Computer):
    """A CPC 6128: four banks of 16K beyond its own memory."""

    def __init__(self):
        super().__init__()
        self.expansion = False
        self.window = 0xC0
        self.banks = {}
        self.outs = []
        self.cpu.set_output_callback(self.out)

    out = Banked.out
    bank = Banked.bank


def lit(name):
    """The pixels of a shape that are not holes."""
    with open(SOURCE) as f:
        rows = f.read().split(':%s bytes 4, 8\n' % name)[1].split('\n')[:8]
    return sum(len(row.split('"')[1].replace('.', '')) for row in rows)


def pens(computer, base):
    """The screen at that address, in mode 0: 200 rows of 160 pens."""
    screen = Screen.of(computer, 0, base=base)
    return [[pen for x in range(80) for pen in decode(0, screen.rows[y][x])] for y in range(200)]


def played(turns, ending='end'):
    """The program, left after that many turns."""
    with open(SOURCE) as f:
        source = f.read()
    start = source.index('  if (turns and 7) <> 4 then goto turn')
    loop = '  if inkey$ = "" then goto turn\n'
    end = source.index(loop) + len(loop)
    source = source[:start] + '  if turns < %d then goto turn\n%s\n' % (turns, ending) + source[end:]
    computer = Six()
    computer.typed = list(b' ')                 # for the key it waits for at its end
    marks = []
    computer.on_frame = lambda number: marks.append(computer.elapsed)
    lines = computer.run(compile_source(source, runtime_entries()).code, max_ticks=400_000_000)
    return computer, lines, [later - sooner for sooner, later in zip(marks, marks[1:])]


class Drift(unittest.TestCase):
    def test_a_turn_fits_in_a_frame(self):
        """In Caprice32: 1,500 turns in 1,500 frames. Here: the T-states of
        each turn. The turn that brings a shape back from its bank is the
        long one."""
        computer, lines, turns = played(600, '')
        self.assertIn('600 turns in 600 frames', lines[0])
        self.assertLess(statistics.median(turns), 40000)
        long = [turn for turn in turns if turn > 40000]
        self.assertEqual(len(long), 2)                          # turns 256 and 512
        self.assertLess(max(long), LONG + 500)

    def test_the_sets_wait_in_bank_1(self):
        computer, _, _ = played(300)
        bank = computer.bank(0xC4)
        for shape in range(3):
            at = shape * ROOM
            self.assertEqual(bank[at], 0, shape)                # a set
            self.assertEqual(bank[at + 1] | bank[at + 2] << 8, 82, shape)
            self.assertEqual(bank[at + 3:at + 5], bytes([5, 8]), shape)
        self.assertEqual({computer.window} | set(computer.outs), {0xC0, 0xC4})

    def test_five_lights_on_each_screen_and_nothing_left_behind(self):
        """After turn 256 the lights are stars: pens 3 and 1. An orb or a
        piece of one still there would show as pen 2, a star not rubbed out
        as more than five stars."""
        computer, _, _ = played(300)
        star = lit('star')
        for base in (0xC000, 0x4000):
            rows = pens(computer, base)
            below = [pen for row in rows[8:] for pen in row]
            self.assertEqual({pen for pen in below if pen}, {1, 3}, hex(base))
            count = sum(1 for pen in below if pen)
            self.assertLessEqual(count, 5 * star, hex(base))
            self.assertGreater(count, 3 * star, hex(base))      # two may overlap
            self.assertGreater(sum(1 for row in rows[:8] for pen in row if pen), 50, hex(base))     # DRIFT, on both

    def test_a_light_stands_at_odd_pixels_too(self):
        """Leftmost pixels of the lights over many turns: both kinds of x."""
        seen = set()
        for turns in (40, 41, 42, 43):
            computer, _, _ = played(turns)
            for base in (0xC000, 0x4000):
                for row in pens(computer, base)[8:]:
                    on = [x for x in range(160) if row[x]]
                    if len(on) == 4 and on[3] - on[0] == 3:     # the top of an orb, by itself on its line
                        seen.add(on[0] % 2)
        self.assertEqual(seen, {0, 1})


if __name__ == '__main__':
    unittest.main()
