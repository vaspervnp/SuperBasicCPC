"""docs/GUIDE.md, "Your first game": every program on the page compiles
with both compilers, the last one is examples/first.sb, and it does what
the page says when a joystick and keys are held."""
import os
import re
import unittest

from common import ROOT, Computer, runtime_entries
from sbcompiler import compile_source
from test_native import Differential

KEY_UP, KEY_RIGHT, KEY_DOWN, KEY_LEFT, KEY_SPACE = 0, 1, 2, 8, 47
JOY_UP, JOY_DOWN, JOY_LEFT, JOY_RIGHT, JOY_FIRE = 1, 2, 4, 8, 32


def programs():
    with open(os.path.join(ROOT, 'docs', 'GUIDE.md')) as f:
        return re.findall(r'<!-- program -->\n```basic\n(.*?)```', f.read(), re.S)


class Enough(Exception):
    pass


class Guide(Differential):
    def test_every_program_compiles_with_both_compilers(self):
        found = programs()
        self.assertEqual(len(found), 4)
        for text in found:
            self.same(text)

    def test_the_last_program_is_the_one_on_the_disc(self):
        with open(os.path.join(ROOT, 'examples', 'first.sb')) as f:
            self.assertEqual(programs()[-1], f.read())
        with open(os.path.join(ROOT, 'Makefile')) as f:
            self.assertIn('examples/first.sb $(IDE_DISC)/FIRST.SB', f.read())

    def fly(self, text, hold, frames):
        """Run a program; hold(computer, frame) says what is held at each
        frame. -> the places the ship had, frame by frame, and the computer."""
        program = compile_source(text, runtime_entries())
        computer = Computer()
        places = []

        def on_frame(number):
            if number > frames:
                raise Enough
            places.append(tuple(computer.word(program.variables[name][0]) for name in 'xy'))
            hold(computer, number)
        computer.on_frame = on_frame
        try:
            computer.run(program.code, max_ticks=200_000_000)
        except Enough:
            pass
        return places, computer

    def test_the_joystick_moves_the_ship(self):
        def hold(computer, frame):
            computer.joysticks = [JOY_RIGHT | JOY_UP if frame < 20 else 0, 0]
        for text in programs()[2:]:
            places, _ = self.fly(text, hold, 30)
            self.assertEqual(places[0], (72, 96))
            self.assertEqual(places[10], (72 + 20, 96 - 20))
            self.assertEqual(places[-1], places[21])            # let go: it stays

    def test_the_ship_stays_on_the_screen_and_the_keys_work(self):
        def hold(computer, frame):
            if frame < 120:
                computer.joysticks = [JOY_RIGHT | JOY_UP, 0]
            elif frame < 240:
                computer.joysticks = [0, 0]
                computer.keys = {KEY_LEFT, KEY_DOWN}
            else:
                computer.keys = {KEY_SPACE}
        places, computer = self.fly(programs()[-1], hold, 250)
        self.assertEqual(places[119], (144, 0))
        self.assertEqual(places[239], (0, 192))
        self.assertTrue(all(0 <= x <= 144 and 0 <= y <= 192 for x, y in places))
        # The space bar: a tone of period 120 on channel 1, at volume 12.
        self.assertIn((0, 120), computer.sound)
        self.assertIn((8, 12), computer.sound)

    def test_the_ship_is_drawn(self):
        """The second program draws it once and ends: 16 pixels by 8 at
        72, 96, which in mode 0 is 8 bytes from byte 36 of line 96."""
        program = compile_source(programs()[1], runtime_entries())
        computer = Computer()
        computer.run(program.code)
        rows = [computer.peek(0xC000 + (96 + line) // 8 * 80 + (96 + line) % 8 * 0x800 + 36, 8)
                for line in range(8)]
        self.assertTrue(all(any(row) for row in rows))
        self.assertEqual(rows[0][:3] + rows[0][5:], bytes(6))    # the top row: two pixels in the middle
        self.assertNotEqual(rows[0][3:5], bytes(2))


if __name__ == '__main__':
    unittest.main()
