"""The sprite and map editor (sprites/sprites.sb, docs/SPRITES.md), its files
(tools/sbspr.py) and its disc (build/sbsprite.dsk).

The editor runs in the Z80 emulator and is given keys (tests/sprites.py).
What it saves is held to tools/sbspr.py byte for byte, and what it shows to
the bytes of the screen.
"""
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest

from common import ROOT
from sprites import (COPY, DEL, DOWN, ESC, LEFT, RETURN, RIGHT, ROLL_DOWN, ROLL_LEFT, ROLL_RIGHT, ROLL_UP,
                     SPACE, TAB, UP, Editor, frames)
from tracker import Keyed
import dskread
import sbspr
import sbtext
import sbtokens

GY, PREVIEW, VIEW = 12, 54, 176         # the grid's first line; where the picture is shown; the map's lines


def read(*path):
    with open(os.path.join(ROOT, *path), 'rb') as f:
        return f.read()


def demo():
    return sbspr.from_text(read('sprites', 'demo.txt').decode('latin-1'))


def demo_map():
    return sbspr.from_text(read('sprites', 'demomap.txt').decode('latin-1'))


def sheet_of_rows(mode, *pictures, inks=None):
    """A sheet from pictures written as rows of pens."""
    rows = [[[0 if c == '.' else sbspr.DIGITS.index(c) for c in row] for row in picture] for picture in pictures]
    return sbspr.Sheet(mode, len(rows[0][0]), len(rows[0]), inks, rows)


def random_sheet(seed, mode, width, height, count):
    chance = random.Random(seed)
    pens = 16 if mode == 0 else 4
    return sbspr.Sheet(mode, width, height, [chance.randrange(27) for _ in range(16)],
                       [[[chance.randrange(pens) for _ in range(width)] for _ in range(height)]
                        for _ in range(count)])


def editor_with(sheet, *keys):
    """The editor with a sheet loaded from a file, and then these keys."""
    editor = Editor({'T.SPR': sbspr.sheet_file(sheet, sbspr.SPRITES)})
    editor.type(ESC, 'l', 't', RETURN, *keys)
    return editor


def both(mode, pen):
    """A screen byte with every pixel in one pen."""
    return sum(sbspr.pixel_bits(mode, i, pen) for i in range(sbspr.PIXELS[mode]))


SMALL = ('12345678',
         '.2......',
         '..3.....',
         'FEDCBA98')


class Drawing(unittest.TestCase):
    def test_a_dot_goes_where_the_cursor_is_in_the_pen_chosen(self):
        editor = Editor()
        editor.type(SPACE, RIGHT, RIGHT, DOWN, 'x', SPACE, '5', DOWN, SPACE)
        self.assertEqual(editor.picture()[:3], ['1' + '.' * 15, '..2' + '.' * 13, '..5' + '.' * 13])
        self.assertEqual((editor.value('cx'), editor.value('cy'), editor.value('pn'), editor.value('chg')),
                         (2, 2, 5, 1))
        sheet = editor.sheet()
        self.assertEqual((sheet.mode, sheet.width, sheet.height, len(sheet.pictures)), (0, 16, 16, 1))
        self.assertEqual(sheet.inks, sbspr.INKS)

    def test_rubbing_out_and_taking_a_pen(self):
        editor = editor_with(sheet_of_rows(0, SMALL), RIGHT, DEL, RIGHT, COPY, DOWN, SPACE, LEFT, DEL)
        self.assertEqual(editor.picture()[:2], ['1.345678', '..3.....'])
        self.assertEqual(editor.value('pn'), 3)

    def test_the_cursor_stays_in_the_picture(self):
        editor = editor_with(sheet_of_rows(0, SMALL), *[LEFT, UP] * 3)
        self.assertEqual((editor.value('cx'), editor.value('cy')), (0, 0))
        editor.type(*[RIGHT, DOWN] * 20)
        self.assertEqual((editor.value('cx'), editor.value('cy')), (7, 3))

    def test_the_pens(self):
        editor = Editor()
        editor.type('z')
        self.assertEqual(editor.value('pn'), 0)
        editor.type('z')
        self.assertEqual(editor.value('pn'), 15)
        editor.type('x', 'x', 'X')
        self.assertEqual(editor.value('pn'), 2)
        editor.type('9')
        self.assertEqual(editor.value('pn'), 9)
        four = editor_with(sheet_of_rows(1, ('1231', '3210')), '7', 'z', 'z')
        self.assertEqual(four.value('pn'), 3)                       # mode 1 has pens 0 to 3: 7 is no pen
        four.type('x', 'x')
        self.assertEqual(four.value('pn'), 1)

    def test_the_colour_of_a_pen(self):
        editor = Editor()
        text = editor.type('3', 'i', 'i', 'o', 'o', 'o')
        self.assertEqual(editor.sheet().inks[3], 23)
        self.assertIn('ink 23', text)
        editor.type('0', 'o')
        self.assertEqual(editor.sheet().inks[0], 26)                # round from 0 to 26
        editor.type('i', 'i')
        self.assertEqual(editor.sheet().inks[0], 1)
        self.assertEqual(editor.value('chg'), 1)

    def test_what_is_on_the_screen(self):
        sheet = sheet_of_rows(0, SMALL)
        editor = Editor({'T.SPR': sbspr.sheet_file(sheet, sbspr.SPRITES)})
        text = editor.type(ESC, 'l', 't', RETURN, RIGHT, DOWN)
        for words in ('SPRITES mode 0', 'Pic 1/1 Pen 1', 'x 1 y 1 ink 26', 'H keys  ESC menu', 'Loaded T'):
            self.assertIn(words, text, words)
        # The picture as it is, beside the grid.
        for y in range(4):
            self.assertEqual(editor.screen(PREVIEW, 16 + y, 4), sheet.rows(0)[y * 4:y * 4 + 4], y)
        # And on the grid a square of five pixels by five lines for each of its pixels.
        for y in range(4):
            for x in range(8):
                pen = sheet.pictures[0][y][x]
                for line in (0, 4):
                    self.assertEqual(editor.screen(1 + 3 * x, GY + 6 * y + line, 2), bytes([both(0, pen)] * 2),
                                     (x, y))
        # The pens, each in its colour, and the one chosen with a box round it.
        for pen in range(16):
            self.assertEqual(editor.screen(PREVIEW + (pen // 8) * 7, 50 + (pen % 8) * 11 + 3, 4),
                             bytes([both(0, pen)] * 4), pen)
        editor.type(SPACE)
        self.assertEqual(editor.screen(PREVIEW, 17, 1)[0], sbspr.pixel_bits(0, 1, 1))
        self.assertEqual(editor.screen(4, GY + 6, 2), bytes([both(0, 1)] * 2))

    def test_mode_1_has_four_pixels_to_a_byte(self):
        sheet = sheet_of_rows(1, ('1231', '3.1.'), ('2222', '1111'))
        editor = editor_with(sheet, DOWN, RIGHT, '2', SPACE, RIGHT, RIGHT, SPACE)
        self.assertEqual(editor.picture(), ['1231', '3212'])
        self.assertEqual((editor.value('md'), editor.value('w'), editor.value('h')), (1, 1, 2))
        self.assertEqual(editor.screen(PREVIEW, 17, 1), editor.sheet().rows(0)[1:2])
        # A pixel of the grid is six pixels across in either mode: a byte and a half here.
        self.assertEqual(editor.screen(1, GY + 6, 1), bytes([both(1, 3)]))
        self.assertEqual(editor.screen(2, GY + 6, 1)[0],
                         sbspr.pixel_bits(1, 0, 3) | sbspr.pixel_bits(1, 2, 2) | sbspr.pixel_bits(1, 3, 2))


class Tools(unittest.TestCase):
    def test_fill(self):
        ring = ('........',
                '.111111.',
                '.1....1.',
                '.1.22.1.',
                '.1....1.',
                '.111111.')
        editor = editor_with(sheet_of_rows(0, ring), DOWN, DOWN, RIGHT, RIGHT, '4', 'f')
        self.assertEqual(editor.picture(), ['........', '.111111.', '.144441.', '.14224.1.'[:5] + '41.',
                                            '.144441.', '.111111.'])
        editor.type('f')                                            # nothing left to fill: nothing happens
        editor.type(UP, UP, '7', 'f')
        self.assertEqual(editor.picture()[0], '77777777')
        self.assertEqual(editor.picture()[2], '71444417')
        editor.type(DOWN, 'f')                                      # the line of pen 1, all round
        self.assertEqual(editor.picture()[1], '77777777')
        self.assertEqual(editor.picture()[3], '77422477')

    def test_mirror_and_upside_down(self):
        editor = editor_with(sheet_of_rows(0, SMALL), 'm')
        self.assertEqual(editor.picture(), [row[::-1] for row in SMALL])
        editor.type('v')
        self.assertEqual(editor.picture(), [row[::-1] for row in SMALL[::-1]])
        odd = editor_with(sheet_of_rows(1, ('123.', '3...', '.2.1')), 'v', 'm')
        self.assertEqual(odd.picture(), ['1.2.', '...3', '.321'])

    def test_the_picture_goes_round(self):
        for mode, rows in ((0, SMALL), (1, ('1231', '3.1.', '.2.3'))):
            editor = editor_with(sheet_of_rows(mode, rows), ROLL_UP)
            self.assertEqual(editor.picture(), list(rows[1:] + rows[:1]))
            editor.type(ROLL_DOWN, ROLL_DOWN)
            self.assertEqual(editor.picture(), list(rows[-1:] + rows[:-1]))
            editor.type(ROLL_UP, ROLL_LEFT)
            self.assertEqual(editor.picture(), [row[1:] + row[:1] for row in rows])
            editor.type(ROLL_RIGHT, ROLL_RIGHT)
            self.assertEqual(editor.picture(), [row[-1:] + row[:-1] for row in rows])

    def test_copy_paste_and_empty(self):
        editor = Editor({'T.SPR': sbspr.sheet_file(sheet_of_rows(0, SMALL), sbspr.SPRITES)})
        editor.type(ESC, 'l', 't', RETURN)
        self.assertIn('C copies first', editor.type('p'))
        editor.type('c', 'n', 'p', 'n', 'e')
        self.assertEqual(editor.picture(1), list(SMALL))
        self.assertEqual(editor.picture(2), ['........'] * 4)
        editor.type('b', 'e')
        self.assertEqual(editor.picture(1), ['........'] * 4)
        self.assertEqual(editor.picture(0), list(SMALL))

    def test_undo(self):
        editor = editor_with(sheet_of_rows(0, SMALL))
        self.assertIn('Nothing to undo', editor.type('u'))
        # Dots one after the other are one thing done.
        editor.type('9', SPACE, RIGHT, SPACE, RIGHT, SPACE)
        self.assertEqual(editor.picture()[0], '99945678')
        editor.type('u')
        self.assertEqual(editor.picture(), list(SMALL))
        editor.type('u')                                            # and U again brings them back
        self.assertEqual(editor.picture()[0], '99945678')
        editor.type('m', SPACE, 'u')
        self.assertEqual(editor.picture()[0], '87654999')
        for key, was in (('f', '87654999'), ('v', '87654999'), ('e', '87654999'), (ROLL_LEFT, '87654999')):
            editor.type(key, 'u')
            self.assertEqual(editor.picture()[0], was, key)
        # Another picture, and there is nothing to take back.
        editor.type('n', 'b')
        self.assertIn('Nothing to undo', editor.type('u'))

    def test_more_pictures(self):
        editor = Editor()
        text = editor.type(SPACE, 'n')
        self.assertIn('New picture', text)
        self.assertIn('Pic 2/2', text)
        editor.type('3', SPACE, 'b')
        self.assertEqual((editor.value('cur'), editor.value('cnt')), (0, 2))
        self.assertEqual((editor.picture(0)[0][0], editor.picture(1)[0][0]), ('1', '3'))
        editor.type('b', 'n')
        self.assertEqual((editor.value('cur'), editor.value('cnt')), (1, 2))
        # 31 pictures of 16 by 16 fill the room there is.
        text = editor.type('n' * 40)
        self.assertEqual(editor.value('cnt'), sbspr.STORE // (2 + 8 * 16))
        self.assertIn('No room for more', text)
        self.assertEqual(len(editor.sheet().pictures), 31)
        small = editor_with(sheet_of_rows(1, ('1...',)), 'n' * 70)
        self.assertEqual(small.value('cnt'), sbspr.MOST)

    def test_the_pictures_one_after_the_other(self):
        sheet = sheet_of_rows(0, SMALL, SMALL[::-1], ('3' * 8,) * 4)
        editor = editor_with(sheet)
        text = editor.type(RETURN, frames(8 * 2 + 4))
        self.assertIn('Any key stops', text)
        self.assertEqual(editor.screen(PREVIEW, 16, 4), sheet.rows(2)[:4])
        editor.type('q')
        self.assertEqual(editor.screen(PREVIEW, 16, 4), sheet.rows(0)[:4])
        self.assertEqual(editor.value('pn'), 1)                     # the key that stopped it did nothing else

    def test_the_keys_are_listed(self):
        editor = Editor()
        text = editor.type('h')
        for words in ('SPACE   a dot', 'F       fill', 'TAB     the map', 'CTRL+arrows  roll'):
            self.assertIn(words, text)
        text = editor.type('x', TAB, 'h')
        self.assertIn('SPACE   put the tile', text)
        self.assertEqual(editor.value('pn'), 1)


class Sheets(unittest.TestCase):
    def test_what_is_saved_is_the_file_of_the_tool(self):
        sheet = demo()
        for key, ending, kind in (('s', '.SPR', sbspr.SPRITES), ('t', '.TIL', sbspr.TILES),
                                  ('p', '.PIC', sbspr.PICTURES)):
            editor = editor_with(sheet, SPACE)
            sheet.pictures[0][0][0] = 1
            self.assertEqual(editor.value('chg'), 1)
            text = editor.type(ESC, key, DEL, 'hero', RETURN)
            self.assertIn('Saved HERO', text)
            self.assertEqual(editor.files['HERO' + ending], sbspr.sheet_file(sheet, kind), ending)
            self.assertIn('HERO' + ending, editor.headers)
            self.assertEqual((editor.value('chg'), editor.string('name$')), (0, 'HERO'))

    def test_each_kind_of_file_comes_back(self):
        sheet = demo()
        for ending, kind in (('.SPR', sbspr.SPRITES), ('.TIL', sbspr.TILES), ('.PIC', sbspr.PICTURES)):
            editor = Editor({'DEMO' + ending: sbspr.sheet_file(sheet, kind)})
            text = editor.type(ESC, 'l', 'demo', RETURN)
            self.assertIn('Loaded DEMO', text)
            self.assertTrue(editor.sheet().same(sheet), ending)
            self.assertEqual((editor.value('chg'), editor.string('name$')), (0, 'DEMO'))
        # Of a name saved more than one way the sprites are taken, then the pictures.
        other = sheet_of_rows(0, SMALL)
        editor = Editor({'A.TIL': sbspr.sheet_file(sheet, sbspr.TILES), 'A.PIC': sbspr.sheet_file(other, sbspr.PICTURES)})
        editor.type(ESC, 'l', 'a', RETURN)
        self.assertTrue(editor.sheet().same(other))

    def test_sheets_of_every_shape_come_back_as_they_were(self):
        for seed, (mode, width, height, count) in enumerate(((0, 2, 1, 64), (0, 16, 24, 21), (1, 32, 24, 21),
                                                             (1, 4, 3, 5), (0, 6, 7, 3), (1, 12, 16, 9))):
            sheet = random_sheet(seed, mode, width, height, count)
            for kind, key, ending in ((sbspr.SPRITES, 's', '.SPR'), (sbspr.TILES, 't', '.TIL')):
                data = sbspr.sheet_file(sheet, kind)
                self.assertLessEqual(len(data), 8224)
                editor = Editor({'R' + ending: data})
                editor.type(ESC, 'l', 'r', RETURN)
                # A masked picture has no pen 0 that is not a hole, so nothing is lost either way.
                self.assertTrue(editor.sheet().same(sheet), (mode, width, height, kind))
                editor.type(ESC, key, RETURN)
                self.assertEqual(editor.files['R' + ending], data, (mode, width, height, kind))

    def test_what_is_not_a_sheet_is_refused_and_the_pictures_are_kept(self):
        good = sbspr.sheet_file(demo(), sbspr.SPRITES)
        tiles = sbspr.sheet_file(demo(), sbspr.TILES)
        wrong = {'TEXT': b'hello', 'LONG': bytes(8225), 'SHORT': good[-25:], 'CUT': good[1:],
                 'TAIL': good[:-25] + b'SBQ' + good[-22:], 'KIND': good[:-21] + b'\x03' + good[-20:],
                 'MODE': good[:-20] + b'\x02' + good[-19:], 'INK': good[:-1] + b'\x1b',
                 'SIZES': b'\x07' + good[1:], 'MAP': sbspr.map_file(demo_map()),
                 'MANY': tiles[:-17] + b'\x07' + tiles[-16:], 'PLAIN': good}
        for name, data in wrong.items():
            if name != 'PLAIN':
                with self.assertRaises(sbspr.SheetError, msg=name):
                    sbspr.sheet_of(data)
        editor = Editor({name + '.SPR': data for name, data in wrong.items()})
        editor.headers.discard('PLAIN.SPR')
        editor.type(SPACE)
        for name in ['NONE'] + list(wrong):
            text = editor.type(ESC, 'l', 'y', name.lower(), RETURN)
            self.assertIn('No such file' if name == 'NONE' else 'Not pictures', text, name)
            self.assertEqual(editor.picture()[0], '1' + '.' * 15, name)
            self.assertEqual((editor.string('name$'), editor.value('cnt'), editor.value('chg')), ('SHEET', 1, 1), name)
        self.assertEqual(len(editor.closed), len(wrong))            # none was left open

    def test_loading_and_a_new_sheet_ask_before_pictures_are_lost(self):
        editor = Editor({'DEMO.SPR': sbspr.sheet_file(demo(), sbspr.SPRITES)})
        for key in ('l', 'n'):
            text = editor.type(SPACE, ESC, key, 'n')
            self.assertIn('Lose changes? Y', text)
            self.assertEqual(editor.picture()[0][0], '1')
        editor.type(ESC, 'l', 'y', 'demo', RETURN)
        self.assertTrue(editor.sheet().same(demo()))

    def test_a_new_sheet(self):
        editor = Editor()
        text = editor.type(ESC, 'n', '1', RETURN, '10', RETURN, '9', RETURN)
        self.assertIn('Mode 0 or 1: ', text)
        self.assertIn('Pixels wide: ', text)
        self.assertIn('Lines high: ', text)
        self.assertIn('SPRITES mode 1', text)
        sheet = editor.sheet()
        # Ten pixels is not a whole number of screen bytes: it is twelve.
        self.assertEqual((sheet.mode, sheet.width, sheet.height, len(sheet.pictures)), (1, 12, 9, 1))
        self.assertEqual(editor.picture(), ['.' * 12] * 9)
        self.assertEqual(editor.value('pn'), 1)
        # RETURN alone leaves a thing as it is; what is too much is the most there is.
        editor.type('3', SPACE, ESC, 'n', 'y', RETURN, RETURN, '99', RETURN)
        sheet = editor.sheet()
        self.assertEqual((sheet.mode, sheet.width, sheet.height), (1, 12, 24))
        editor.type(ESC, 'n', '0', RETURN, '999', RETURN, '0', RETURN)
        sheet = editor.sheet()
        self.assertEqual((sheet.mode, sheet.width, sheet.height), (0, 16, 1))
        # ESC at any of the three, and nothing is new.
        editor.type('5', SPACE, ESC, 'n', 'y', '1', RETURN, '8', RETURN, ESC)
        self.assertEqual((editor.value('md'), editor.picture()), (0, ['5' + '.' * 15]))

    def test_the_last_picture_is_dropped(self):
        editor = editor_with(sheet_of_rows(0, SMALL, SMALL[::-1], SMALL), 'n', 'n')
        self.assertIn('Drop last? Y', editor.type(ESC, 'x', 'n'))
        self.assertEqual(editor.value('cnt'), 3)
        editor.type(ESC, 'x', 'y')
        self.assertEqual((editor.value('cnt'), editor.value('cur'), editor.value('chg')), (2, 1, 1))
        self.assertEqual(editor.picture(), list(SMALL[::-1]))
        editor.type(ESC, 'x', 'y', ESC, 'x', 'y', ESC, 'x')
        self.assertEqual((editor.value('cnt'), editor.value('cur')), (1, 0))

    def test_a_name_can_be_left_and_the_disc_can_refuse(self):
        editor = Editor()
        editor.type(SPACE, ESC, 's', ESC)
        editor.type(ESC, 's', *[DEL] * 8, RETURN)
        self.assertEqual(editor.files, {})
        editor.disc_full = True
        text = editor.type(ESC, 's', RETURN)
        self.assertIn('Disc refused', text)
        self.assertEqual(editor.value('chg'), 1)

    def test_the_catalogue_is_the_firmwares(self):
        editor = Editor()
        editor.type(SPACE)
        editor.firm.clear()
        editor.type(ESC, 'd')
        self.assertEqual([call[0] for call in editor.calls if call[0].startswith('CAS')], ['CAS_CATALOG'])
        self.assertEqual(bytes(editor.firm).decode('latin-1'), '\r\nPress a key')
        text = editor.type('q')
        self.assertIn('SPRITES mode 0', text)
        self.assertEqual(editor.picture()[0][0], '1')


class Maps(unittest.TestCase):
    def editor(self, *keys):
        editor = editor_with(demo())
        editor.files['DEMO.MAP'] = sbspr.map_file(demo_map())
        editor.headers.add('DEMO.MAP')
        editor.type(TAB, *keys)
        return editor

    def test_tiles_are_put_in_cells(self):
        editor = Editor()
        text = editor.type(SPACE, 'n', '2', SPACE, TAB)
        self.assertIn('20x12', text)
        self.assertIn('at 0,0 tile 0', text)
        editor.type('x', SPACE, RIGHT, DOWN, SPACE, DOWN, 'z', SPACE, UP, RIGHT, COPY, LEFT, DOWN, DOWN, SPACE)
        land = editor.land()
        self.assertEqual((land.columns, land.rows), (20, 12))
        self.assertEqual([row[:3] for row in land.cells[:4]], [[1, 0, 0], [0, 1, 0], [0, 0, 0], [0, 0, 0]])
        editor.type(UP, UP, COPY, DOWN, SPACE, UP, DEL)
        self.assertEqual([row[:3] for row in editor.land().cells[:3]], [[1, 0, 0], [0, 0, 0], [0, 1, 0]])
        self.assertEqual((editor.value('mchg'), editor.value('tl')), (1, 1))

    def test_the_cursor_stays_in_the_map_and_a_wide_map_moves(self):
        editor = self.editor(ESC, 'l', 'demo', RETURN, *[LEFT, UP] * 2)
        self.assertEqual((editor.value('mx'), editor.value('my')), (0, 0))
        editor.type(*[RIGHT, DOWN] * 30)
        self.assertEqual((editor.value('mx'), editor.value('my'), editor.value('ox'), editor.value('oy')),
                         (9, 10, 0, 0))
        # A map of 40 by 30 cells of 16 by 16: ten columns and eleven rows are seen at a time.
        editor.type(ESC, 'n', 'y' if editor.value('mchg') else '', '40', RETURN, '30', RETURN)
        editor.type(*[RIGHT] * 10)
        self.assertEqual((editor.value('mx'), editor.value('ox')), (10, 5))
        editor.type(*[RIGHT] * 40, *[DOWN] * 40, '3', 'x', 'x', 'x', SPACE)
        self.assertEqual((editor.value('mx'), editor.value('my'), editor.value('ox'), editor.value('oy')),
                         (39, 29, 30, 19))
        self.assertEqual(editor.land().cells[29][39], 3)
        # The cell is on the screen where the map now is: the last column, the last of eleven rows.
        tile = demo().rows(3)
        self.assertEqual(editor.screen(9 * 8 + 1, 10 * 16 + 8, 6), tile[8 * 8 + 1:9 * 8 - 1])   # in the cursor's box
        editor.type(*[LEFT] * 40, *[UP] * 40)
        self.assertEqual((editor.value('ox'), editor.value('oy')), (0, 0))

    def test_what_is_on_the_screen(self):
        editor = self.editor()
        text = editor.type(ESC, 'l', 'demo', RETURN)
        self.assertIn('DEMO  10x11', text)
        self.assertIn('Loaded DEMO', text)
        sheet, land = demo(), demo_map()
        self.assertEqual(editor.land().cells, land.cells)
        for row in range(11):
            for column in range(10):
                tile = sheet.rows(land.cells[row][column])
                for line in (1, 8, 14):
                    if (column, row) != (0, 0):                     # where the cursor's box is
                        self.assertEqual(editor.screen(column * 8, row * 16 + line, 8), tile[line * 8:line * 8 + 8],
                                         (column, row))
        # The tile that SPACE puts is shown under the map.
        editor.type('x', 'x')
        self.assertEqual(editor.screen(68, VIEW + 5, 8), sheet.rows(2)[40:48])

    def test_what_is_saved_is_the_file_of_the_tool(self):
        editor = self.editor(ESC, 'l', 'demo', RETURN, 'x', RIGHT, SPACE)
        land = demo_map()
        land.cells[0][1] = 1
        text = editor.type(ESC, 's', DEL, DEL, DEL, DEL, 'level1', RETURN)
        self.assertIn('Saved LEVEL1', text)
        self.assertEqual(editor.files['LEVEL1.MAP'], sbspr.map_file(land))
        self.assertEqual((editor.value('mchg'), editor.string('mname$')), (0, 'LEVEL1'))
        self.assertTrue(editor.sheet().same(demo()))                # the pictures are as they were

    def test_what_is_not_a_map_is_refused(self):
        good = sbspr.map_file(demo_map())
        wrong = {'TEXT': b'hello', 'CUT': good[1:], 'TAIL': good[:-6] + b'SBB' + good[-3:],
                 'EMPTY': good[-6:], 'NONE': good[:-2] + b'\x00\x0b', 'BIG': bytes(2001) + b'SBA\x01\x29\x31',
                 'SHEET': sbspr.sheet_file(demo(), sbspr.TILES)}
        for name, data in wrong.items():
            with self.assertRaises(sbspr.SheetError, msg=name):
                sbspr.map_of(data)
        editor = self.editor('x', SPACE)
        for name, data in wrong.items():
            editor.files[name + '.MAP'] = data
            editor.headers.add(name + '.MAP')
        for name in ['MISSING'] + list(wrong):
            text = editor.type(ESC, 'l', 'y', name.lower(), RETURN)
            self.assertIn('No such file' if name == 'MISSING' else 'Not a map', text, name)
            self.assertEqual((editor.value('mcols'), editor.value('mrows'), editor.string('mname$')), (20, 12, 'MAP'))
            self.assertEqual(editor.land().cells[0][0], 1)

    def test_a_new_map(self):
        editor = self.editor('x', SPACE)
        text = editor.type(ESC, 'n', 'n')
        self.assertIn('Lose changes? Y', text)
        text = editor.type(ESC, 'n', 'y', '50', RETURN, '40', RETURN)
        self.assertIn('Columns: ', text)
        self.assertIn('Rows: ', text)
        land = editor.land()
        self.assertEqual((land.columns, land.rows, land.cells[0][0], editor.value('mchg')), (50, 40, 0, 0))
        self.assertIn('2000 cells most', editor.type(ESC, 'n', '50', RETURN, '41', RETURN))
        self.assertEqual((editor.value('mcols'), editor.value('mrows')), (50, 40))
        editor.type(ESC, 'n', '999', RETURN, '1', RETURN)
        self.assertEqual((editor.value('mcols'), editor.value('mrows')), (255, 1))
        editor.type(ESC, 'n', RETURN, '7', RETURN)                  # RETURN alone: as it was
        self.assertEqual((editor.value('mcols'), editor.value('mrows')), (255, 7))

    def test_a_tile_that_the_sheet_has_not_got(self):
        land = sbspr.Map(3, 2, [[0, 9, 1], [200, 0, 5]])
        editor = editor_with(demo(), TAB)
        editor.files['ODD.MAP'] = sbspr.map_file(land)
        editor.headers.add('ODD.MAP')
        editor.type(ESC, 'l', 'odd', RETURN, RIGHT, COPY, RIGHT)
        self.assertEqual(editor.value('tl'), 0)                     # there is no tile 9 to take
        self.assertEqual(editor.screen(8, 5, 8), bytes(8))          # and nothing to show for it
        self.assertEqual(editor.screen(17, 5, 6), demo().rows(1)[41:47])    # inside the cursor's box
        editor.type(ESC, 's', RETURN)
        self.assertEqual(editor.files['ODD.MAP'], sbspr.map_file(land))


class Format(unittest.TestCase):
    """tools/sbspr.py on its own."""

    def test_the_text_and_the_files_come_back(self):
        sheet = demo()
        self.assertEqual((sheet.mode, sheet.width, sheet.height, len(sheet.pictures)), (0, 16, 16, 6))
        self.assertTrue(sbspr.from_text(sbspr.to_text(sheet)).same(sheet))
        for kind, size in ((sbspr.SPRITES, 258), (sbspr.TILES, 128), (sbspr.PICTURES, 130)):
            data = sbspr.sheet_file(sheet, kind)
            self.assertEqual(len(data), 6 * size + 25)
            self.assertEqual(sbspr.picture_size(kind, 8, 16), size)
            back, was = sbspr.sheet_of(data)
            self.assertTrue(back.same(sheet))
            self.assertEqual(was, kind)
            self.assertEqual(data[-25:-16], b'SBP\x01' + bytes([kind, 0, 8, 16, 6]))
            self.assertEqual(list(data[-16:]), sbspr.INKS)
        land = demo_map()
        self.assertEqual(sbspr.from_text(sbspr.to_text(land)).cells, land.cells)
        self.assertEqual(sbspr.map_file(land)[-6:], b'SBA\x01\x0a\x0b')
        self.assertEqual(sbspr.map_of(sbspr.map_file(land)).cells, land.cells)

    def test_a_masked_picture_is_what_PIXELSM_makes(self):
        """The compiler's own statement for the same rows, pen 0 a hole."""
        from common import runtime_entries
        from sbcompiler import compile_source
        rows = demo().pictures[4]
        lines = ''.join('pixelsm 0, "%s"\n' % ''.join(sbspr.DIGITS[pen] if pen else '.' for pen in row)
                        for row in rows)
        code = compile_source('end\n:p bytes 8, 16\n' + lines, runtime_entries()).code
        masked = sbspr.sheet_file(demo(), sbspr.SPRITES)[4 * 258:5 * 258]
        self.assertIn(masked, bytes(code))
        plain = compile_source('end\n:p bytes 8, 16\n' + lines.replace('pixelsm', 'pixels'), runtime_entries()).code
        self.assertIn(sbspr.sheet_file(demo(), sbspr.PICTURES)[4 * 130:5 * 130], bytes(plain))

    def test_wrong_texts(self):
        for wrong in ('', 'mode 2\nsize 8 1\npicture\n11111111', 'mode 0\nsize 3 1\npicture\n111',
                      'mode 0\nsize 2 1\npicture\n1G', 'mode 1\nsize 4 1\npicture\n1234',
                      'mode 0\nsize 2 1\n11', 'mode 0\nsize 2 2\npicture\n11', 'mode 0\nsize 18 1\npicture\n' + '1' * 18,
                      'map 3 2\n1 2 3', 'map 3 1\n1 2 300', 'map 100 21\n' + ('0 ' * 100 + '\n') * 21):
            with self.assertRaises(sbspr.SheetError, msg=wrong[:30]):
                sbspr.from_text(wrong)

    def test_from_the_command_line(self):
        tool = os.path.join(ROOT, 'tools', 'sbspr.py')
        with tempfile.TemporaryDirectory() as folder:
            for source, name, expected in (('demo.txt', 'DEMO.SPR', sbspr.sheet_file(demo(), sbspr.SPRITES)),
                                           ('demo.txt', 'DEMO.TIL', sbspr.sheet_file(demo(), sbspr.TILES)),
                                           ('demo.txt', 'DEMO.PIC', sbspr.sheet_file(demo(), sbspr.PICTURES)),
                                           ('demomap.txt', 'DEMO.MAP', sbspr.map_file(demo_map()))):
                out = os.path.join(folder, name)
                subprocess.run([sys.executable, tool, os.path.join(ROOT, 'sprites', source), out], check=True)
                with open(out, 'rb') as f:
                    data = f.read()
                self.assertTrue(sbtext.has_header(data))
                self.assertEqual(data[128:], expected, name)
                back = subprocess.run([sys.executable, tool, '--text', out], check=True, capture_output=True,
                                      text=True)
                again = sbspr.from_text(back.stdout)
                if name.endswith('.MAP'):
                    self.assertEqual(again.cells, demo_map().cells)
                else:
                    self.assertTrue(again.same(demo()))
            failed = subprocess.run([sys.executable, tool, os.path.join(ROOT, 'sprites', 'demomap.txt'),
                                     os.path.join(folder, 'X.SPR')], capture_output=True, text=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn('.MAP', failed.stderr)


class Show(Keyed):
    SOURCE = os.path.join(ROOT, 'sprites', 'show.sb')


class Programs(unittest.TestCase):
    """A SuperBasic program with what the editor saved."""

    def test_the_example_draws_the_map_and_walks_the_sprite(self):
        sheet, land = demo(), demo_map()
        files = {'DEMO.TIL': sbspr.sheet_file(sheet, sbspr.TILES), 'DEMO.SPR': sbspr.sheet_file(sheet, sbspr.SPRITES),
                 'DEMO.MAP': sbspr.map_file(land)}
        show = Show(files)
        show.type(frames(3))
        for row in range(11):
            for column in range(10):
                if row != 9:                                        # where the sprite walks
                    tile = sheet.rows(land.cells[row][column])
                    self.assertEqual(bytes(show.peek(0xC000 + (row * 2) * 80 + column * 8, 8)), tile[:8],
                                     (column, row))
        inks = [call[2] & 255 for call in show.calls if call[0] == 'SCR_SET_INK'][-16:]
        self.assertEqual(inks, sheet.inks)
        # The one who walks: its body in the cells of row 9, the stars of the sky showing round it.
        seen = set()
        for _ in range(12):
            show.type(frames(4))
            line = bytes(show.peek(0xC000 + (18 * 80) + 7 * 0x800, 80))    # the eighth line of row 9
            seen.add(line)
            self.assertIn(both(0, 3), line)                         # yellow, all of a byte
        self.assertGreater(len(seen), 6)                            # and it moves


class Disc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = read('build', 'sbsprite.dsk')
        cls.files = dskread.files(cls.image)

    def test_what_is_on_it(self):
        self.assertEqual(set(self.files), {'SPRITES.BIN', 'SHOW.BIN', 'DEMO.SPR', 'DEMO.TIL', 'DEMO.MAP',
                                           'SPRITES.SB', 'SHOW.SB'})

    def test_the_pictures_and_the_map(self):
        self.assertEqual(dskread.content(self.image, 'DEMO.SPR')[0], sbspr.sheet_file(demo(), sbspr.SPRITES))
        self.assertEqual(dskread.content(self.image, 'DEMO.TIL')[0], sbspr.sheet_file(demo(), sbspr.TILES))
        self.assertEqual(dskread.content(self.image, 'DEMO.MAP')[0], sbspr.map_file(demo_map()))

    def test_the_programs_are_what_the_sources_make(self):
        for name in ('SPRITES', 'SHOW'):
            data, load, entry = dskread.content(self.image, name + '.BIN')
            self.assertEqual(data, read('build', 'sprites', 'disc', name + '.BIN')[128:], name)
            self.assertEqual(load, 0x0100, name)
            text, at, _ = dskread.content(self.image, name + '.SB')
            source = read('sprites', name.lower() + '.sb').decode('latin-1').splitlines()
            self.assertEqual(sbtext.lines_of(sbtext.from_file(text, at)),
                             [sbtokens.detokenize(sbtokens.tokenize(line)) for line in source], name)

    def test_there_is_room_to_work(self):
        blocks = [number for used in self.files.values() for number in used]
        self.assertEqual(len(blocks), len(set(blocks)))
        self.assertTrue(all(dskread.DIRECTORY <= number < dskread.BLOCKS for number in blocks))
        self.assertGreaterEqual(dskread.free(self.image), 100)
        self.assertIn('%dK free' % dskread.free(self.image), read('docs', 'SPRITES.md').decode())

    def test_the_disc_routines_are_the_trackers(self):
        binary = read('build', 'tracker', 'disc.bin')
        symbols = {}
        for line in read('build', 'tracker', 'disc.sym').decode().splitlines():
            words = line.split()
            symbols[words[0].lower()] = int(words[1].lstrip('#'), 16)
        source = read('sprites', 'sprites.sb').decode('latin-1')
        for label, routine in (('disc_load', 'tk_load'), ('disc_save', 'tk_save'), ('disc_catalogue', 'tk_catalogue')):
            lines = re.search(r'^:%s\n((?:  bytes .*\n)+)' % label, source, re.M).group(1)
            written = bytes(int(value, 16) for value in re.findall(r'&([0-9A-F]{2})', lines))
            self.assertEqual(written, binary[symbols[routine]:symbols[routine + '_end']], label)
            self.assertIn('dpoke @%s + 4, @pb(0)' % label, source)


if __name__ == '__main__':
    unittest.main()
