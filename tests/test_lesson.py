"""lesson.md, the game it makes (lesson/) and its two discs.

What the lesson shows is held to what runs: its code to the step programs,
its keys to what the tracker and the sprite editor make of them, its
pictures to the texts of the pictures. Each step is run in the Z80 emulator
and does what its part of the lesson says, and a player (tests/pip.py) plays
the finished game from the title to the star on the tree.
"""
import os
import re
import unittest
from collections import Counter

from common import ROOT, runtime_entries
from pip import (CAVE, FIELD, GROTTO, HOME, KEY_JUMP, KEY_LEFT, KEY_RIGHT, LEFT, RIGHT, Game, Stuck, files, route,
                 text)
from sprites import DEL, ESC, RETURN, SPACE, TAB, Editor
from tracker import BAR_ON, DOWN, FIRST_BAR, Keyed, Tracker, frames
import dskread
import sblesson
import sbmus
import sbspr
import sbtext
from sbcompiler import compile_source

STEPS = 9
BUILD = os.path.join(ROOT, 'build')
CURSOR_DOWN, CURSOR_RIGHT = 241, 243


def read(*path):
    with open(os.path.join(ROOT, *path), 'rb') as f:
        return f.read()


def master():
    return text('pip.steps')


def step(number):
    return sblesson.step(master(), number)


def lesson():
    return read('lesson.md').decode('utf-8')


def sections():
    """-> {step: its part of lesson.md}"""
    parts = re.split(r'^### Step (\d+)\. .*$', lesson(), flags=re.M)
    found = {int(parts[i]): parts[i + 1] for i in range(1, len(parts), 2)}
    found[STEPS] = found[STEPS].split('\n---\n')[0]
    return found


def blocks(part, kind='basic'):
    return [block.split('\n') for block in re.findall(r'```%s\n(.*?)\n```' % kind, part, flags=re.S)]


def world():
    return sbspr.from_text(text('world.txt'))


def room_of(land, room):
    """A room of the world as the game has it: the snowman's mark is not a tile."""
    rx, ry = room
    return [0 if tile == 13 else tile for row in land.cells[ry * 11:ry * 11 + 11] for tile in row[rx * 20:rx * 20 + 20]]


class Notes(unittest.TestCase):
    """tools/sblesson.py: the notes that say which step a line belongs to."""

    TEXT = "one\n'@@ 2\ntwo\nthree   '@3\n\n\nfour    '@2-2\n'@@ 1-1\nfive\n'@@ 3\nsix\n"

    def test_a_step_is_the_lines_that_are_there_by_then(self):
        self.assertEqual(sblesson.step(self.TEXT, 1), ['one', 'five'])
        self.assertEqual(sblesson.step(self.TEXT, 2), ['one', 'two', '', 'four'])
        self.assertEqual(sblesson.step(self.TEXT, 3), ['one', 'two', 'three', '', 'six'])
        self.assertEqual(sblesson.how_many(self.TEXT), 3)

    def test_what_a_step_adds_and_takes_away(self):
        self.assertEqual(sblesson.new(self.TEXT, 2), (['two', '', '', 'four'], ['five']))
        self.assertEqual(sblesson.new(self.TEXT, 3), (['three', 'six'], ['four']))


class Steps(unittest.TestCase):
    def test_there_are_nine_and_the_last_is_the_game(self):
        self.assertEqual(sblesson.how_many(master()), STEPS)
        self.assertEqual(text('pip.sb'), '\n'.join(step(STEPS)) + '\n')

    def test_every_step_compiles_both_ways(self):
        entries = runtime_entries()
        for number in range(1, STEPS + 1):
            source = '\n'.join(step(number))
            for debug in (False, True):
                compile_source(source, entries, debug=debug)

    def test_no_note_is_left_in_a_step(self):
        for number in range(1, STEPS + 1):
            self.assertNotIn("'@", '\n'.join(step(number)), number)

    def test_a_step_keeps_what_the_one_before_had_but_what_the_lesson_takes_out(self):
        """Nothing goes without the lesson saying so: the lines a step drops are few."""
        for number in range(2, STEPS + 1):
            gone = Counter(step(number - 1)) - Counter(step(number))
            self.assertLessEqual(sum(gone.values()), 12, number)


class Document(unittest.TestCase):
    def test_its_code_is_the_code_of_the_steps(self):
        """Every block of a step is a piece of that step's program as it stands, and every line the step
        adds is in one of its blocks."""
        parts = sections()
        self.assertEqual(sorted(parts), list(range(1, STEPS + 1)))
        before = []
        for number in range(1, STEPS + 1):
            program = step(number)
            shown = blocks(parts[number])
            self.assertTrue(shown, number)
            for block in shown:
                self.assertTrue(any(program[i:i + len(block)] == block for i in range(len(program))),
                                'step %d: %s' % (number, block[0]))
            lines = {line for block in shown for line in block}
            new = Counter(line for line in program if line.strip()) - Counter(line for line in before if line.strip())
            self.assertEqual([line for line in new if line not in lines], [], number)
            before = program

    def test_the_pictures_it_draws_are_the_pictures(self):
        grids = [block for block in blocks(lesson(), '') if len(block) == 16 and all(len(row) == 8 for row in block)]
        self.assertEqual(len(grids), 2)
        for grid, (name, number) in zip(grids, (('land.txt', 1), ('pip.txt', 0))):
            picture = sbspr.from_text(text(name)).pictures[number]
            self.assertEqual(grid, [''.join(sbspr.DIGITS[pen] if pen else '.' for pen in row) for row in picture], name)

    def test_its_inks_are_the_inks_of_the_pictures(self):
        """Part 2.1 as it is typed: a new sheet of 8 by 16 in mode 0, and three pens given another colour."""
        editor = Editor()
        editor.type(ESC, 'n', '0', RETURN, '8', RETURN, '16', RETURN, '5', 'i' * 7, '7', 'iii', 'xxxx', 'iii')
        made = editor.sheet()
        self.assertEqual((made.mode, made.width, made.height), (0, 8, 16))
        for name in ('land.txt', 'pip.txt'):
            self.assertEqual(made.inks, sbspr.from_text(text(name)).inks, name)
        for said in ('`I` seven times', '`ink 9`', '`ink 11`', '`X` four times', '`Pen 11`', '`ink 12`'):
            self.assertIn(said, lesson())
        # ... saved as the lesson says, and a second sheet keeps the colours.
        editor.type(ESC, 't', *[DEL] * 5, 'land', RETURN, ESC, 'n', RETURN, RETURN, RETURN)
        self.assertEqual(list(editor.files['LAND.TIL'][-16:]), made.inks)
        self.assertEqual(editor.sheet().inks, made.inks)
        editor.type(SPACE, ESC, 's', *[DEL] * 5, 'pip', RETURN)
        self.assertIn('PIP.SPR', editor.files)

    def test_the_editor_opens_what_the_lesson_made(self):
        editor = Editor(files())
        editor.type(ESC, 'l', 'pip', RETURN)
        self.assertTrue(editor.sheet().same(sbspr.from_text(text('pip.txt'))))
        editor.type(ESC, 'l', 'land', RETURN, TAB, ESC, 'l', 'world', RETURN)
        self.assertTrue(editor.sheet().same(sbspr.from_text(text('land.txt'))))
        self.assertEqual(editor.land().cells, world().cells)
        # ... and a room of it is a screen of the map: 20 tiles by 11.
        self.assertEqual((editor.value('vcols'), editor.value('vrows')), (20, 11))

    def test_the_first_room_as_the_lesson_lays_it_out(self):
        """Part 3: a new map of 60 by 22, and home put tile by tile where the lesson says."""
        editor = Editor(files())
        editor.type(ESC, 'l', 'land', RETURN, TAB, ESC, 'n', '60', RETURN, '22', RETURN)
        self.assertEqual((editor.value('mcols'), editor.value('mrows')), (60, 22))

        def put(tile, cells):
            for column, row in cells:
                keys = ['z'] * editor.value('tl') + ['x'] * tile
                keys += [242] * editor.value('mx') + [240] * editor.value('my')
                keys += [CURSOR_RIGHT] * column + [CURSOR_DOWN] * row + [SPACE]
                editor.type(*keys)

        put(1, [(column, 10) for column in range(20)])
        put(2, [(0, row) for row in range(10)])
        put(9, [(4, 8)]), put(10, [(5, 8)]), put(11, [(4, 9)]), put(12, [(5, 9)])
        put(4, [(12, 9), (14, 8), (15, 7), (16, 7), (17, 7)])
        put(5, [(16, 6)])
        home = [tile for row in editor.land().cells[:11] for tile in row[:20]]
        sky = [0 if tile == 15 else tile for tile in room_of(world(), HOME)]       # the snowflakes are where one likes
        self.assertEqual(home, sky)
        editor.type(ESC, 's', *[DEL] * 3, 'world', RETURN)
        self.assertEqual(len(editor.files['WORLD.MAP']), 60 * 22 + 6)

    def keys_of(self, block):
        keys = []
        for number, line in enumerate(block, 1):
            words = line.split()
            self.assertEqual(words[:2], ['Bar', str(number)])
            self.assertEqual(len(words), 18, line)
            keys += [DOWN if word == '·' else SPACE if word == '_' else word.lower() for word in words[2:]]
        return keys

    def test_the_tune_as_the_lesson_types_it_is_the_tune(self):
        """Part 4, key by key: what the tracker then saves is SONG.MUS."""
        tables = [block for block in blocks(lesson(), '') if block[0].startswith('Bar 1 ')]
        self.assertEqual([len(table) for table in tables], [8, 8])
        tracker = Tracker()
        tracker.type(ESC, 'c', ESC, 'b', '8', RETURN, TAB, TAB, ESC, 'r', ESC, 'y',
                     *[BAR_ON, ESC, 'p'] * 7, FIRST_BAR, TAB,
                     *self.keys_of(tables[0]),
                     FIRST_BAR, TAB, '5', ',', *self.keys_of(tables[1]),
                     ESC, 's', *[DEL] * 4, 'song', RETURN)
        self.assertEqual(tracker.files['SONG.MUS'], files()['SONG.MUS'])
        self.assertIn('%d bytes' % len(files()['SONG.MUS']), lesson())
        self.assertTrue(tracker.tune().same(sbmus.from_text(text('song.txt'))))

    def test_what_it_points_to_is_there(self):
        for path in set(re.findall(r'\]\(([^)#]+)\)', lesson())):
            self.assertTrue(os.path.exists(os.path.join(ROOT, path)), path)

    def test_its_numbers(self):
        said = lesson()
        notes = sbmus.from_text(text('song.txt')).notes[0]
        self.assertIn('%d notes of melody' % sum(1 for note in notes if note and note != sbmus.STOP), said)
        self.assertIn('%d lines of program' % round(len(step(STEPS)), -1), said)
        self.assertIn('a program of %d lines' % round(len(step(STEPS)), -1), said)
        land = world()
        self.assertEqual((land.columns, land.rows), (60, 22))
        self.assertIn('%dK free' % dskread.free(read('build', 'sbwork.dsk')), said)


class Screen(Keyed):
    """A step that needs no player: it is given keys and looked at."""

    def __init__(self, number, with_files=True):
        self.SOURCE = os.path.join(BUILD, 'lesson', 'step%d.sb' % number)
        super().__init__(files() if with_files else None)

    def screen(self, byte, line, count=1):
        return bytes(self.peek(0xC000 + (line // 8) * 80 + (line % 8) * 0x800 + byte, count))

    def array(self, name, count):
        address, _ = self.program.variables[name]
        return list(self.peek(address, count))


def play(number, player):
    """A step of the lesson with a player, from the title on. -> the game when the player has done."""
    def from_the_title(game):
        if number < STEPS:
            yield                                       # the key of the title has been read
        else:
            yield from game.wait(5)
            game.hold(KEY_JUMP)
            yield
            yield
        yield from game.wait(3)
        yield from player(game)

    game = Game(number, from_the_title)
    game.said = game.type(' ' if number < STEPS else '')    # what it printed
    return game


def peek(game, name, count):
    return list(game.peek(game.program.variables[name][0], count))


def poke(game, name, value):
    address, size = game.program.variables[name]
    game.poke(address, [value & 255, value >> 8][:size])


class EachStep(unittest.TestCase):
    """What the lesson says to see after each step."""

    def test_1_a_title(self):
        machine = Screen(1, with_files=False)
        printed = machine.type(' ')
        for words in ('PIP AND THE STAR', 'A CHRISTMAS GAME', 'IN SUPERBASIC', 'PRESS SPACE'):
            self.assertIn(words, printed)
        self.assertEqual(machine.files, {})

    def test_2_the_tiles_in_a_row(self):
        machine = Screen(2)
        machine.type(' ', ' ')
        tiles = files()['LAND.TIL']
        for tile in (1, 2, 5, 8, 14):                   # tile i in column i of row 2
            for line in (0, 7, 15):
                self.assertEqual(machine.screen(tile * 4, 32 + line, 4), tiles[tile * 64 + line * 4:][:4], (tile, line))
        # ... in the colours of the file, and something of every sprite under them.
        self.assertEqual(machine.array('tiles', 1049)[-16:], sbspr.from_text(text('land.txt')).inks)
        for sprite in range(11):
            self.assertTrue(any(machine.screen(4 + sprite * 6, 96 + line, 4) != bytes(4) for line in range(16)), sprite)

    def test_3_the_cursor_keys_go_through_the_world(self):
        machine = Screen(3)
        machine.type(' ')
        self.assertEqual(machine.array('room', 220), room_of(world(), HOME))
        for key, room in ((243, FIELD), (241, CAVE), (243, GROTTO), (243, GROTTO), (240, (2, 0)), (242, FIELD),
                          (242, HOME), (242, HOME), (240, HOME)):
            machine.type(key)
            self.assertEqual((machine.value('rx'), machine.value('ry')), room, key)
            self.assertEqual(machine.array('room', 220), room_of(world(), room))
        # What is on the screen is the room: a tile of snow at the bottom left of home.
        self.assertEqual(machine.screen(4, 160, 4), files()['LAND.TIL'][64:68])

    def test_4_pip_walks(self):
        def player(game):
            game.hold(KEY_RIGHT)
            for _ in range(30):
                yield
            seen.append((game.value('x'), game.value('face')))
            game.hold(KEY_LEFT)
            for _ in range(200):
                yield
            seen.append((game.value('x'), game.value('face')))

        seen = []
        game = play(4, player)
        self.assertEqual(seen, [(64 + 30, 0), (0, 4)])  # a pixel a turn; through the wall to the edge of the screen
        self.assertEqual(game.value('y'), 144)

    def test_5_gravity_a_wall_and_a_jump(self):
        def player(game):
            yield from game.stand(144)
            game.hold(KEY_JUMP)
            for _ in range(40):
                yield
                high.append(game.signed('yi'))
            game.hold(KEY_LEFT)
            for _ in range(200):
                yield
            seen.append(game.at())
            game.hold(KEY_RIGHT)                        # no room next door yet: the edge of the screen stops him
            for _ in range(300):
                yield
            seen.append(game.value('x'))

        high, seen = [], []
        play(5, player)
        self.assertEqual(144 - min(high), 27)           # a tile and a half, and a little: not the two of a ledge
        self.assertIn('a tile and a half', lesson())
        self.assertEqual(seen[0], (8, 144))             # against the bricks
        self.assertLess(seen[1], 153)

    def test_6_into_the_field_and_down_the_hole(self):
        def player(game):
            yield from game.walk(86)                    # over the wooden steps, as the game is played
            yield from game.jump(RIGHT, 98)
            yield from game.jump(RIGHT, 112)
            yield from game.jump(RIGHT, 124)
            yield from game.leave(RIGHT, FIELD)
            seen.append(game.at())
            yield from game.walk(72)
            yield from game.room(CAVE)
            yield from game.stand(0)
            seen.append(game.where())
            # Down the stair of ledges, and it cannot be climbed again.
            for x, y in ((80, 16), (88, 48), (104, 80), (120, 112)):
                yield from game.walk(x)
                yield from game.stand(y)
            yield from game.jump(LEFT, 110, above=96)
            yield from game.landed()
            seen.append(game.signed('yi'))

        seen = []
        play(6, player)
        self.assertEqual(seen[0][0], 0)
        self.assertEqual(seen[1], CAVE)
        self.assertIn(seen[2], (112, 144))

    def test_7_a_present_is_taken_and_stays_taken(self):
        def player(game):
            seen.append((game.value('total'), game.value('gifts')))
            yield from game.walk(86)
            yield from game.jump(RIGHT, 98)
            yield from game.jump(RIGHT, 112)
            yield from game.jump(RIGHT, 124)
            yield from game.walk(130)
            seen.append(game.value('gifts'))
            yield from game.leave(RIGHT, FIELD)
            yield from game.leave(LEFT, HOME)
            seen.append(peek(game, 'room', 220)[6 * 20 + 16])

        seen = []
        game = play(7, player)
        self.assertEqual(seen, [(7, 0), 1, 0])
        self.assertIn('GIFTS1/7', game.said.replace(' ', ''))
        self.assertEqual(sum(1 for row in world().cells for tile in row if tile == 5), 7)

    def test_8_a_snowman_takes_a_heart_and_three_end_the_game(self):
        def player(game):
            yield from game.walk(86)
            yield from game.jump(RIGHT, 98)
            yield from game.jump(RIGHT, 112)
            yield from game.jump(RIGHT, 124)
            yield from game.leave(RIGHT, FIELD)
            self.assertEqual(game.value('foe'), 1)
            yield from game.landed()
            home = game.at()
            for hearts in (2, 1, 0):
                yield from game.walk(62)
                yield from game.jump(RIGHT)             # over the hole
                for _ in range(600):
                    game.hold(KEY_RIGHT)
                    if game.value('hearts') == hearts:
                        break
                    yield
                else:
                    raise Stuck('the snowman never came: ' + game.state())
                seen.append((game.at(), game.value('hurt') > 90))
                game.hold()
                for _ in range(110):                    # two seconds of flicker, and he can be hurt again
                    if game.value('over'):
                        break
                    yield
                self.assertEqual(game.value('hurt') if not game.value('over') else 0, 0)
            seen.append(home)
            for _ in range(400):
                yield

        seen = []
        game = play(8, player)
        home = seen.pop()
        self.assertEqual(seen, [(home, True)] * 3)      # each time back where he came into the room
        self.assertEqual((game.value('hearts'), game.value('over')), (0, 1))
        self.assertIn('NO HEARTS LEFT', game.said)


class TheGame(unittest.TestCase):
    def test_it_is_played_to_the_end(self):
        game = Game(player=route)
        printed = game.type()
        self.assertEqual(game.value('over'), 2, game.state())
        self.assertEqual((game.value('gifts'), game.value('total'), game.value('hearts')), (7, 7, 3))
        self.assertEqual((game.value('boots'), game.value('candle'), game.value('star')), (1, 1, 1))
        self.assertEqual(game.where(), HOME)
        self.assertIn('MERRY CHRISTMAS!', printed)
        said = lesson()
        self.assertIn('in {:,} frames ({} seconds)'.format(game.frames, round(game.frames / 50)), said)

    def test_the_cave_is_not_climbed_without_the_boots(self):
        def player(game):
            yield from game.walk(130)
            yield from game.leave(RIGHT, FIELD)
            yield from game.walk(72)
            yield from game.room(CAVE)
            for x, y in ((80, 16), (88, 48), (104, 80), (120, 112)):
                yield from game.walk(x)
                yield from game.stand(y)
            for boots in (0, 1):
                poke(game, 'boots', boots)
                yield from game.walk(120)
                yield from game.stand(112)
                yield from game.jump(LEFT, 110, above=96)
                yield from game.landed()
                seen.append(game.signed('yi'))
                yield from game.walk(120)

        seen = []
        play(STEPS, lambda game: self.over_the_steps(game, player))
        self.assertEqual(seen, [112, 80])               # back on the ledge he jumped from; with the boots, on the next

    @staticmethod
    def over_the_steps(game, then):
        yield from game.walk(86)
        yield from game.jump(RIGHT, 98)
        yield from game.jump(RIGHT, 112)
        yield from game.jump(RIGHT, 124)
        yield from then(game)

    def test_the_ice_does_not_melt_without_the_candle(self):
        def player(game):
            yield from game.walk(130)
            yield from game.leave(RIGHT, FIELD)
            yield from game.walk(72)
            yield from game.room(CAVE)
            for x, y in ((80, 16), (88, 48), (104, 80), (120, 112)):
                yield from game.walk(x)
                yield from game.stand(y)
            yield from game.past_snowman(RIGHT, 24)
            yield from game.walk(144)
            yield from game.stand(144)
            game.hold(KEY_RIGHT)                        # against the ice
            for _ in range(10):
                yield
            seen.append((game.where(), game.at()))
            poke(game, 'candle', 1)
            yield from game.leave(RIGHT, GROTTO)
            seen.append(game.where())
            yield from game.leave(LEFT, CAVE)           # and it stays melted
            seen.append((game.value('x'), peek(game, 'room', 220)[9 * 20 + 19]))

        seen = []
        play(STEPS, lambda game: self.over_the_steps(game, player))
        self.assertEqual(seen[:2], [(CAVE, (144, 144)), GROTTO])
        self.assertEqual(seen[2], (152, 0))

    def test_a_new_game_has_the_world_as_it_was(self):
        """A present taken, the hearts lost on the spikes... and the next game has all seven again."""
        def player(game):
            yield from game.walk(86)
            yield from game.jump(RIGHT, 98)
            yield from game.jump(RIGHT, 112)
            yield from game.jump(RIGHT, 124)
            yield from game.walk(130)
            seen.append(game.value('gifts'))
            poke(game, 'hearts', 1)
            yield from game.leave(RIGHT, FIELD)
            game.hold(KEY_RIGHT)
            for _ in range(900):
                if game.value('over'):
                    break
                yield
            seen.append(game.value('over'))
            game.hold()
            for _ in range(110):                        # the end waits two seconds, then for a key
                yield

        seen = []
        game = play(STEPS, player)
        self.assertEqual(seen, [1, 1])
        # The key, the title again, SPACE: a new game.
        game.player = self.again(game, seen)
        game.type(frames(1), ' ')
        self.assertEqual(seen[2:], [(HOME, 0, 3, 0), 7])

    @staticmethod
    def again(game, seen):
        yield from game.wait(5)
        game.hold(KEY_JUMP)
        yield
        yield
        yield from game.wait(3)
        seen.append((game.where(), game.value('gifts'), game.value('hearts'), game.value('over')))
        seen.append(peek(game, 'world', 1320).count(5))


class Discs(unittest.TestCase):
    PROGRAMS = {'SB.BIN', 'SBRT.BIN', 'SBED.BIN', 'SBCP.BIN', 'TRACKER.BIN', 'SPRITES.BIN', 'DISC.BAS'}
    GAME = {'PIP.BIN', 'PIP.SB', 'LAND.TIL', 'PIP.SPR', 'WORLD.MAP', 'SONG.MUS'}

    @classmethod
    def setUpClass(cls):
        cls.lesson = read('build', 'sblesson.dsk')
        cls.work = read('build', 'sbwork.dsk')
        cls.one = read('build', 'sbone.dsk')

    def test_what_is_on_them(self):
        self.assertEqual(set(dskread.files(self.work)), self.PROGRAMS)
        self.assertEqual(set(dskread.files(self.lesson)),
                         self.PROGRAMS | self.GAME | {'STEP%d.SB' % number for number in range(1, STEPS)})

    def test_the_three_programs_are_those_of_the_one_disc(self):
        for image in (self.lesson, self.work):
            for name in self.PROGRAMS:
                self.assertEqual(dskread.content(image, name), dskread.content(self.one, name), name)

    def test_the_files_of_the_game(self):
        for name, data in files().items():
            self.assertEqual(dskread.content(self.lesson, name)[0], data, name)

    def test_the_texts_are_the_steps(self):
        for number in range(1, STEPS + 1):
            name = 'PIP.SB' if number == STEPS else 'STEP%d.SB' % number
            data, load, _ = dskread.content(self.lesson, name)
            self.assertEqual(sbtext.lines_of(sbtext.from_file(data, load)), step(number), name)

    def test_the_game_starts_from_basic(self):
        data, load, entry = dskread.content(self.lesson, 'PIP.BIN')
        self.assertEqual(load, 0x0100)
        self.assertTrue(0x0100 < entry < 0x0100 + len(data))
        self.assertLess(len(data), 11 * 1024)
        self.assertIn('`PIP.BIN`, %dK' % (len(data) // 1024), lesson())

    def test_room_to_work(self):
        said = lesson()
        self.assertGreaterEqual(dskread.free(self.work), 100)
        self.assertIn('there is %dK free' % dskread.free(self.work), said)
        self.assertGreaterEqual(dskread.free(self.lesson), 30)
        for document in ('README.md',):
            self.assertIn('%dK free' % dskread.free(self.lesson), read(document).decode(), document)


if __name__ == '__main__':
    unittest.main()
