"""The third game, examples/stype.sb, played in the Z80 emulator.

It scrolls, and draws only where the column that comes in is not the rock
that comes: so the whole screen is compared with the roof and the land the
program holds in its arrays, with its sprites left out and its stars let
be. And a turn must fit in a frame, the music included."""
import os
import re
import unittest

from common import ROOT, Computer, runtime_entries
from sbcompiler import compile_source
from screen import encode
import sbmusic
import sbtokens

GAME = os.path.join(ROOT, 'examples', 'stype.sb')
KEY_SPACE, KEY_A, KEY_X = 47, 69, 63
JOY_UP, JOY_DOWN, JOY_RIGHT, JOY_FIRE = 1, 2, 8, 32
OFFSET = 0x40 + 43                      # rt_scr_offset
BOLT, BEAM, OUT, BACK = 1, 2, 3, 4      # what flies from the ship
CRATE = 5
# A frame is 79,872 T-states of a CPC, and the same code takes about 1.28
# times its T-states there (docs/CODEGEN.md, section 10): 62,400 of these.
# The firmware's part of a frame is not counted here. In Caprice32 the
# turns that came to more than about 47,000 here took two frames; a step
# of the land in the hollow, with the board across the end of screen
# memory, comes to a little more a few times in a thousand turns.
A_TURN = 50000


class Enough(Exception):
    pass


def cell(rows):
    """The bytes of a cell of the screen, line by line, from rows of pens."""
    return [bytes(encode(0, [0 if c == '.' else int(c, 16) for c in row[i:i + 2]]) for i in (0, 2))
            for row in rows]


def game_source():
    with open(GAME, encoding='latin-1') as f:
        return f.read()


def table(source, label):
    """The numbers of the BYTES lines that follow a label."""
    numbers = []
    for line in source[source.index('\n:%s\n' % label):].split('\n')[2:]:
        if not line.startswith('bytes'):
            break
        numbers += [int(n) for n in re.findall(r'\d+', line)]
    return numbers


class Game:
    """The game compiled and loaded, with what a test wants to see of it."""

    def __init__(self, **changes):
        self.source = game_source()
        text = self.source
        for name, value in changes.items():             # a constant of the game, for this test
            line = [line for line in text.split('\n') if line.startswith('const %s = ' % name)][0]
            text = text.replace(line, 'const %s = %d' % (name, value))
        self.program = compile_source(text, runtime_entries())
        self.computer = Computer()
        rows = self.source[self.source.index('\n:stone\n'):].split('\n')[2]
        self.rock = cell([part.strip().strip('"') for part in rows.split(',')[1:]])
        self.sway = table(self.source, 'sway')

    def byte(self, name):
        return self.computer.peek(self.program.variables[name][0])[0]

    def set(self, name, value):
        self.computer.poke(self.program.variables[name][0], [value])

    def integer(self, name):
        value = self.computer.word(self.program.variables[name][0])
        return value - 0x10000 if value & 0x8000 else value

    def array(self, name):
        return self.computer.peek(*self.program.variables[name])

    def score(self):
        """The score: the game holds it as the five figures of the board."""
        return int(''.join(str(figure) for figure in reversed(self.array('figure')[:5])))

    def in_a_turn(self):
        """Called from FRAME: is it the FRAME of the game's loop?"""
        back = self.computer.word(self.computer.cpu.sp)
        return self.program.labels['turn'] <= back < self.program.labels['ended']

    def sprites(self):
        """Where a sprite may be on the screen, as (x, y, across, down):
        where each thing is now, and a little round it for where it was
        when it was drawn."""
        boxes = [(self.integer('x'), self.integer('y'), 12, 7)]
        if self.byte('what'):
            boxes.append((self.byte('sx'), self.byte('sy'), 8, 5))
        if self.byte('zon'):
            boxes.append((self.byte('zx'), self.byte('zy'), 4, 4))
        for e in range(2):
            if self.array('ek')[e]:
                boxes.append((self.array('ex')[e], self.array('ey')[e], 8, 7))
        if self.byte('won'):
            boxes.append((self.byte('wx'), self.byte('wy'), 12, 12))
        return [(x - 8, y - 6, across + 16, down + 12) for x, y, across, down in boxes]

    def wrong_cells(self, boxes):
        """The cells of the screen that are not what the rock says, as
        (column, row, what it should be). The board and the cells a sprite
        may be over (BOXES) are left out; a cell of sky may have a star
        in it."""
        at, floor, roof = self.byte('at'), self.array('floor'), self.array('roof')
        # A step that was begun has moved the screen already; the column it
        # brings is drawn after the frame, and until then the chip shows
        # the screen where it was.
        offset = self.computer.word(OFFSET) - 2 * self.byte('stepping')
        wrong = []
        for column in range(40):
            w = (at - 39 + column) & 255
            for row in range(25):
                if row == 24 and column < 8:
                    continue
                if any(x < column * 4 + 4 and column * 4 < x + across and y < row * 8 + 8 and row * 8 < y + down
                       for x, y, across, down in boxes):
                    continue
                place = (offset + row * 80 + column * 2) & 0x7FF
                got = [self.computer.peek(0xC000 + line * 0x800 + place, 2) for line in range(8)]
                if row >= floor[w] or row < roof[w]:
                    if got != self.rock:
                        wrong.append((column, row, 'rock'))
                elif sum(1 for line in got for byte in line if byte) > 3:       # a star is a byte
                    wrong.append((column, row, 'sky'))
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
            self.computer.run(self.program.code, max_ticks=900_000_000)
        except Enough:
            pass

    def aim(self):
        """The joystick of a player who flies as the program itself does
        at a warden: level with where it will be when a bolt gets there,
        out of the way of its shot, tapping fire."""
        x, y = self.integer('x'), self.integer('y')
        swing = self.sway[((self.byte('wt') + 12) >> 1) & 63]
        goal = 37 + (swing >> 1) + (swing >> 2)
        if self.byte('zon'):
            d = self.byte('zy') - y
            if self.byte('zx') < x + 30 and -6 < d < 11:
                goal = y - 8 if d > 2 else y + 8
        goal = max(12, min(150, goal))
        bits = JOY_FIRE if self.byte('wt') & 4 else 0
        if goal > y + 1:
            bits |= JOY_DOWN
        if goal < y - 1:
            bits |= JOY_UP
        if x < 80:
            bits |= JOY_RIGHT
        return bits


class Watch:
    """What is seen of a game that plays: its turns, the longest of them,
    the cells that were wrong."""

    def __init__(self, game):
        self.game = game
        self.turns = self.steps = self.heaviest = self.score = self.most = self.roof = 0
        self.last = self.frame = None
        self.wrong = []
        self.kinds, self.sent, self.stages, self.orbs = set(), set(), set(), set()
        self.before = []                # where the sprites were a turn ago: one that went is still drawn

    def turn(self, number):
        game = self.game
        now = game.computer.elapsed
        if self.frame == number - 1 and self.turns > 1:     # not the first turn of a game
            self.heaviest = max(self.heaviest, now - self.last)
        self.last, self.frame = now, number
        self.turns += 1
        self.steps += game.byte('stepping')
        self.score = max(self.score, game.score())
        self.kinds |= set(game.array('ek'))
        self.sent.add(game.byte('what'))
        self.orbs.add(game.byte('pod'))
        self.stages.add((game.byte('stage'), game.byte('won')))
        self.roof = max(self.roof, game.array('roof')[game.byte('at')])
        self.most = max(self.most, sum(1 for kind in game.array('ek') if kind)
                        + (game.byte('what') != 0) + game.byte('zon') + game.byte('won'))
        boxes = game.sprites()
        if self.turns % 3 == 0 and not self.wrong:
            self.wrong = [(number,) + found for found in game.wrong_cells(boxes + self.before)][:5]
        self.before = boxes


class SType(unittest.TestCase):
    def test_the_screen_is_the_rock_and_a_turn_fits_in_a_frame(self):
        """The game plays by itself: 300 frames of title, then the way
        over the moon."""
        game = Game()
        seen = Watch(game)
        game.play(seen.turn, 2600)
        self.assertEqual(seen.wrong, [])
        self.assertGreater(seen.turns, 1900)
        self.assertGreater(seen.steps, 450)
        # a drifter, a dart, a hunter, one that burst, and a crate
        self.assertTrue({1, 2, 3, 4, CRATE} <= seen.kinds)
        self.assertTrue({BOLT, BEAM} <= seen.sent)      # it taps, and it holds fire when it has time
        self.assertIn(1, seen.orbs)                     # a crate was taken
        self.assertGreater(seen.score, 150)
        self.assertLessEqual(seen.most, 3)              # with the ship, four sprites at most
        self.assertLess(seen.heaviest, A_TURN)

    def test_both_ways_and_both_wardens(self):
        """With shorter ways, the program plays the whole round: the moon,
        the eye, the hollow with its roof, the jaw, and then it stops."""
        game = Game(LAP=120)
        seen = Watch(game)
        state = dict(round=0, again=0)

        def on_turn(number):
            seen.turn(number)
            if (1, 1) in seen.stages and game.byte('stage') == 0:       # after the jaw: the next game
                state['again'] += 1
                if state['again'] > 20:
                    raise Enough

        game.play(on_turn, 7000)
        self.assertEqual(seen.wrong, [])
        self.assertEqual(seen.stages, {(0, 0), (0, 1), (1, 0), (1, 1)})
        self.assertGreaterEqual(seen.roof, 3)           # the roof came down, and moved
        self.assertGreater(state['again'], 20)
        self.assertTrue({OUT, BACK} <= seen.sent)       # the orb was thrown, and came back
        self.assertGreaterEqual(seen.score, 400)        # two wardens
        self.assertLessEqual(seen.most, 3)
        self.assertLess(seen.heaviest, A_TURN)

    def test_a_player_and_the_wardens(self):
        """With a short way to each, and a player at the joystick: the
        land stops for the eye, bolts reach it, it falls; the rock turns
        green and a roof comes; the jaw comes forward and goes back; when
        it falls the second lap begins."""
        game = Game(LAP=8)
        computer = game.computer
        seen = Watch(game)
        fight = {0: dict(turns=0, rows=set(), across=set(), life=[], stood=0),
                 1: dict(turns=0, rows=set(), across=set(), life=[], stood=0)}
        after = dict(turns=0, level=0)

        def on_turn(number):
            seen.turn(number)
            computer.keys = set()
            if game.byte('level') == 2:
                after['turns'] += 1
                if after['turns'] > 20:
                    raise Enough
            elif game.byte('won'):
                computer.joysticks = [game.aim(), 0]
                now = fight[game.byte('stage')]
                now['turns'] += 1
                now['rows'].add(game.byte('wy'))
                now['across'].add(game.byte('wx'))
                now['life'].append(game.byte('wlife'))
                now['stood'] += game.byte('stepping') == 0
            else:
                computer.joysticks = [0, 0]

        computer.keys = {KEY_SPACE}                                     # at the title
        game.play(on_turn, 6000)
        self.assertEqual(seen.wrong, [])
        for stage in (0, 1):
            now = fight[stage]
            self.assertGreater(now['turns'], 100, stage)
            self.assertEqual(now['stood'], now['turns'], stage)         # no step while it is there
            self.assertLess(min(now['rows']), 40, stage)
            self.assertGreater(max(now['rows']), 94, stage)
            self.assertEqual(sorted(set(now['life']), reverse=True), list(range(12, 0, -1)), stage)
        self.assertEqual(fight[0]['across'], {140})                     # the eye keeps its place;
        self.assertLess(min(fight[1]['across']), 104)                   # the jaw comes forward
        # The rock in the colours of the hollow, and of the moon again.
        inks = [(call[1], call[2] & 255) for call in computer.calls if call[0] == 'SCR_SET_INK']
        self.assertIn((3, 9), inks)
        self.assertEqual([colour for pen, colour in inks if pen == 3][-1], 4)
        self.assertGreater(after['turns'], 20)                          # the second lap
        self.assertGreaterEqual(seen.score, 400)                        # a warden is worth 200
        self.assertLess(seen.heaviest, A_TURN)

    def test_fire_the_beam_and_the_orb(self):
        """Space starts a game. A tap is a bolt; fire held down fills the
        charge on the board, and letting go sends a beam; an orb on the
        nose is thrown with X, comes back, and takes a blow for the ship;
        then the land takes three lives and the game is over."""
        game = Game()
        computer = game.computer
        seen = dict(turns=0, top=200, lives=[], bolt=[], beam=[], charge=[], bar=set(),
                    orb=[], away=set(), kept=None)

        def on_turn(number):
            if game.byte('auto'):                       # the game after it, which plays by itself
                raise Enough
            seen['turns'] += 1
            turn = seen['turns']
            seen['lives'].append(game.byte('lives'))
            seen['score'] = game.score()
            computer.keys, computer.joysticks = set(), [0, 0]
            if turn < 12:                               # climb
                computer.joysticks = [JOY_UP, 0]
                seen['top'] = min(seen['top'], game.integer('y'))
            elif turn < 16:                             # a tap
                computer.joysticks = [JOY_FIRE, 0]
            elif turn < 40:
                if game.byte('what') == BOLT:
                    seen['bolt'].append(game.byte('sx'))
            elif turn < 120:                            # hold
                computer.keys = {KEY_SPACE}
                seen['charge'].append(game.byte('charge'))
                seen['bar'].add(game.array('figure')[6])
            elif turn < 150:                            # and let go
                if game.byte('what') == BEAM:
                    seen['beam'].append(game.byte('sx'))
            elif turn == 150:
                game.set('pod', 1)                      # as a crate gives it
            elif turn < 160:
                computer.keys = {KEY_X}
            elif turn < 230:
                if game.byte('what') in (OUT, BACK):
                    seen['orb'].append(game.byte('sx'))
                seen['away'].add(game.byte('pod'))
            else:                                       # down into the land, the orb on the nose
                if turn == 230:
                    seen['kept'] = game.byte('pod')
                computer.keys = {KEY_A}

        computer.keys = {KEY_SPACE}                     # at the title
        game.play(on_turn, 2500)
        self.assertLess(seen['top'], 80 - 8)            # it climbed from where it starts
        self.assertGreater(len(seen['bolt']), 5)
        self.assertEqual(seen['bolt'][1] - seen['bolt'][0], 6)          # 6 pixels in a turn
        self.assertEqual(max(seen['charge']), 64)
        self.assertEqual(seen['bar'], {10, 11, 12, 13, 14})             # the heart, then more and more
        self.assertGreater(len(seen['beam']), 5)
        self.assertGreater(max(seen['orb']), 140)                       # out to the edge,
        self.assertEqual(seen['away'], {2, 1})                          # and back on the nose
        self.assertEqual(seen['kept'], 1)
        # The first blow takes the orb and no life; the next three take the lives.
        self.assertEqual(sorted(set(seen['lives']), reverse=True), [3, 2, 1])
        self.assertEqual(game.byte('pod'), 0)
        text = computer.printed()
        self.assertIn('GAME OVER', text)
        self.assertIn('S-TYPE', text)
        # the title that came after says the score of that game
        self.assertGreater(seen['score'], 0)
        self.assertIn('BEST %05d' % seen['score'], text)
        self.assertEqual(text.count('BEST 00000'), 1)

    def test_the_score_has_five_figures_and_stops_at_the_last(self):
        """A point comes every sixteen columns. After 09999 the board shows
        10000, and after 99999 it stays there."""
        game = Game()
        computer = game.computer
        figures, board = game.program.variables['figure'][0], game.program.variables['hud'][0]
        seen = dict(turns=0, after=[], last=[])

        def on_turn(number):
            seen['turns'] += 1
            turn = seen['turns']
            if turn == 5:
                computer.poke(figures, [9, 9, 9, 9, 0])
            elif 5 < turn < 100:
                seen['after'].append(game.score())
                if turn > 80 and not any(game.array('stale')):
                    # each figure of the board, from the left, is what the game holds
                    held = game.array('figure')
                    for cell in range(5):
                        picture = computer.peek(game.program.labels['figures'] + held[4 - cell] * 16, 16)
                        shown = b''.join(computer.peek(board + 2 + line * 16 + (1 + cell) * 2, 2)
                                         for line in range(8))
                        self.assertEqual(shown, picture, cell)
                    seen['shown'] = True
            elif turn == 100:
                computer.poke(figures, [8, 9, 9, 9, 9])
            elif turn > 100:
                seen['last'].append(game.score())

        game.play(on_turn, 1200)
        self.assertTrue(seen.get('shown'))
        self.assertEqual(seen['after'][0], 9999)
        self.assertEqual(seen['after'][-1], 10000)
        self.assertEqual(sorted(set(seen['after'])), [9999, 10000])
        self.assertGreater(len(seen['last']), 700)              # foes were shot after it was full
        self.assertEqual(sorted(set(seen['last'])), [99998, 99999])

    def test_the_program_flies_the_whole_round(self):
        """The game as it is, playing by itself: its first game goes over
        the moon and through the hollow, past both wardens."""
        game = Game()
        computer = game.computer
        seen = dict(lives=0, level=0, hurts=0, frames=0)

        def on_frame(number):                   # the end of a game is not a turn of it
            lives = game.byte('lives')
            if lives < seen['lives']:
                seen['hurts'] += 1
                if lives == 0:
                    seen['level'], seen['frames'] = game.byte('level'), number
                    raise Enough
            seen['lives'] = lives
            if number > 7000:
                raise Enough

        computer.on_frame = on_frame
        try:
            computer.run(game.program.code, max_ticks=900_000_000)
        except Enough:
            pass
        self.assertGreater(seen['frames'], 4000)                # it came to its end,
        self.assertEqual(seen['level'], 2)                      # which is after the second warden,
        self.assertEqual(seen['hurts'], 1)                      # where the game takes its lives: no blow before

    def test_the_editor_has_room_for_it(self):
        """The editor holds 32K of stored lines and adds none when fewer
        than 520 bytes are free: the game leaves room to work on it."""
        stored = sum(len(sbtokens.tokenize(line)) + 1 for line in game_source().split('\n')[:-1])
        self.assertLessEqual(stored, 0x8000 - 520 - 700)

    def test_the_tunes_are_what_the_tool_writes(self):
        with open(os.path.join(ROOT, 'examples', 'stype.txt')) as f:
            written = sbmusic.source(sbmusic.convert(f.read()))
        self.assertTrue(game_source().endswith(written))


if __name__ == '__main__':
    unittest.main()
