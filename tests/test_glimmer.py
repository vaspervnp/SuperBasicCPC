"""The second game, examples/glimmer.sb, played in the Z80 emulator.

It scrolls, and draws only where the column that comes in is not the cave
that comes: so at every frame the whole screen is compared with the cave
the program holds in its arrays. And a turn must fit in a frame."""
import os
import unittest

from common import ROOT, Computer, runtime_entries
from sbcompiler import compile_source
from screen import encode
import sbmusic

GAME = os.path.join(ROOT, 'examples', 'glimmer.sb')
KEY_SPACE, KEY_A = 47, 69
JOY_UP = 1
OFFSET = 0x40 + 43                      # rt_scr_offset
# A frame is 79,872 T-states of a CPC, and the same code takes about 1.28
# times its T-states there (docs/CODEGEN.md, section 10): 62,400 of these.
# The firmware's part of a frame is not counted here either, so less.
A_TURN = 50000


class Enough(Exception):
    pass


def cell(rows):
    """The bytes of a cell of the screen, line by line, from rows of pens."""
    return [bytes(encode(0, [0 if c == '.' else int(c, 16) for c in row[i:i + 2]]) for i in (0, 2))
            for row in rows]


class Game:
    """The game compiled and loaded, with what a test wants to see of it."""

    def __init__(self):
        with open(GAME, encoding='latin-1') as f:
            self.source = f.read()
        self.program = compile_source(self.source, runtime_entries())
        self.computer = Computer()
        self.cells = {'air': cell(['....'] * 8)}
        for name, label, number in (('rock', ':stone', 0), ('gem', ':things', 1), ('mine', ':things', 2)):
            self.cells[name] = cell(self.pixels(label)[number * 8:number * 8 + 8])

    def pixels(self, label):
        """The rows of the PIXELS lines that follow a label."""
        rows = []
        for line in self.source[self.source.index('\n' + label + '\n'):].split('\n')[2:]:
            if not line.startswith('pixels'):
                break
            rows += [part.strip().strip('"') for part in line.split(',')[1:]]
        return rows

    def byte(self, name):
        return self.computer.peek(self.program.variables[name][0])[0]

    def integer(self, name):
        value = self.computer.word(self.program.variables[name][0])
        return value - 0x10000 if value & 0x8000 else value

    def array(self, name):
        return self.computer.peek(*self.program.variables[name])

    def in_a_turn(self):
        """Called from FRAME: is it the FRAME of the game's loop?"""
        back = self.computer.word(self.computer.cpu.sp)
        return self.program.labels['turn'] <= back < self.program.labels['ended']

    def wrong_cells(self):
        """The cells of the screen that are not what the cave says, as
        (column, row, what it should be). The board and the cells the
        ship is over are left out."""
        at, roof, floor, what = self.byte('at'), self.array('roof'), self.array('floor'), self.array('what')
        # A step that was begun has moved the screen already; the column it
        # brings is drawn after the frame, and until then the chip shows
        # the screen where it was.
        offset = self.computer.word(OFFSET) - 2 * self.byte('stepping')
        x, y = self.integer('x'), self.integer('y')
        wrong = []
        for column in range(40):
            w = (at - 39 + column) & 255
            for row in range(25):
                if row == 24 and column < 7:
                    continue
                if (x - 2) // 4 <= column <= (x + 13) // 4 and (y - 2) // 8 <= row <= (y + 13) // 8:
                    continue
                if row < roof[w] or row >= floor[w]:
                    want = 'rock'
                elif what[w] and what[w] & 31 == row:
                    want = 'mine' if what[w] & 128 else 'gem'
                else:
                    want = 'air'
                place = (offset + row * 80 + column * 2) & 0x7FF
                got = [self.computer.peek(0xC000 + line * 0x800 + place, 2) for line in range(8)]
                if got != self.cells[want]:
                    wrong.append((column, row, want))
        return wrong

    def play(self, on_turn, frames):
        """Run until so many frames have passed; on_turn(n) is called at
        each FRAME of the game's loop."""
        def on_frame(number):
            if number > frames:
                raise Enough
            if self.in_a_turn():
                on_turn(number)
        self.computer.on_frame = on_frame
        try:
            self.computer.run(self.program.code, max_ticks=400_000_000)
        except Enough:
            pass


class Glimmer(unittest.TestCase):
    def test_the_screen_is_the_cave_and_a_turn_fits_in_a_frame(self):
        """The game plays by itself: 300 frames of title, then the cave."""
        game = Game()
        seen = dict(turns=0, steps=0, last=None, heaviest=0, wrong=[], taken=0, score=0)

        def on_turn(number):
            now = game.computer.elapsed
            if seen['last'] is not None and seen['turns'] > 1:
                seen['heaviest'] = max(seen['heaviest'], now - seen['last'])
            seen['last'] = now
            seen['turns'] += 1
            seen['steps'] += game.byte('stepping')
            seen['taken'] += game.byte('taken')
            seen['score'] = game.integer('score')
            if seen['turns'] % 3 == 0 and not seen['wrong']:
                seen['wrong'] = [(number,) + found for found in game.wrong_cells()][:5]

        game.play(on_turn, 1700)
        self.assertEqual(seen['wrong'], [])
        self.assertGreater(seen['turns'], 1300)
        self.assertGreater(seen['steps'], 500)          # the cave has gone by, more than twice round
        self.assertGreater(seen['taken'], 3)            # and crystals were taken on the way
        self.assertGreater(seen['score'], 60)
        self.assertLess(seen['heaviest'], A_TURN)

    def test_a_player(self):
        """Space starts a game; the joystick climbs; held down, the ship
        meets the floor three times and the game is over."""
        game = Game()
        computer = game.computer
        seen = dict(turns=0, top=200, lives=[])

        def on_turn(number):
            if game.byte('auto'):                       # the game after it, which plays by itself
                raise Enough
            seen['turns'] += 1
            seen['lives'].append(game.byte('lives'))
            if seen['turns'] < 12:
                computer.keys = set()
                computer.joysticks = [JOY_UP, 0]
                seen['top'] = min(seen['top'], game.integer('y'))
            else:
                computer.joysticks = [0, 0]
                computer.keys = {KEY_A}

        computer.keys = {KEY_SPACE}                     # at the title
        game.play(on_turn, 1500)
        self.assertGreater(seen['turns'], 100)
        self.assertLess(seen['top'], 92 - 8)            # it climbed from where it starts
        self.assertEqual(sorted(set(seen['lives']), reverse=True), [3, 2, 1])
        text = computer.printed()
        self.assertIn('GAME OVER', text)
        best = text[text.rindex('BEST ') + 5:].split('\x1f')[0]
        self.assertGreater(int(''.join(c for c in best if c.isdigit()) or 0), 0)

    def test_the_tunes_are_what_the_tool_writes(self):
        for name in ('glimmer', 'sound'):
            with open(os.path.join(ROOT, 'examples', name + '.txt')) as f:
                written = sbmusic.source(sbmusic.convert(f.read()))
            with open(os.path.join(ROOT, 'examples', name + '.sb')) as f:
                program = f.read()
            self.assertTrue(program.endswith(written), name)


if __name__ == '__main__':
    unittest.main()
