"""The editor: keys go in; the text, the cursor and the screen come out."""
import random
import unittest

from ide import (CLR, CTRL_DOWN, CTRL_UP, DEL, DOWN, F0, LEFT, RETURN, RIGHT, SHIFT_DOWN, SHIFT_LEFT,
                 SHIFT_RIGHT, SHIFT_UP, TAB, UP, Ide, ctrl)

import sbtokens

TEXT_ROWS = 24
STATUS = 24


def stored(text):
    return sbtokens.tokenize(text)


def kept(text):
    """A line as it comes back after the cursor has left it."""
    return sbtokens.detokenize(sbtokens.tokenize(text))


class Model:
    """What the editor should do, in Python: the lines, the open line as
    it was typed, the cursor."""

    def __init__(self):
        self.lines = ['']
        self.at = 0                     # the cursor's line, from 0
        self.buf = ''
        self.col = 0
        self.want = 0

    def close(self):
        self.lines[self.at] = self.buf = kept(self.buf)

    def enter(self, at):
        self.close()
        self.at = at
        self.buf = self.lines[at]
        self.col = min(self.want, len(self.buf))

    def char(self, c):
        if len(self.buf) < 255:
            self.buf = self.buf[:self.col] + c + self.buf[self.col:]
            self.col += 1
        self.want = self.col

    def key(self, key):
        last = len(self.lines) - 1
        if isinstance(key, str):
            for c in key:
                self.char(c)
        elif key == LEFT:
            if self.col:
                self.col -= 1
                self.want = self.col
            elif self.at:
                self.want = 255
                self.enter(self.at - 1)
        elif key == RIGHT:
            if self.col < len(self.buf):
                self.col += 1
                self.want = self.col
            elif self.at < last:
                self.want = 0
                self.enter(self.at + 1)
        elif key == UP:
            if self.at:
                self.enter(self.at - 1)
        elif key == DOWN:
            if self.at < last:
                self.enter(self.at + 1)
        elif key == SHIFT_LEFT:
            self.col = self.want = 0
        elif key == SHIFT_RIGHT:
            self.col = self.want = len(self.buf)
        elif key == SHIFT_UP:
            self.enter(max(0, self.at - 23))
        elif key == SHIFT_DOWN:
            self.enter(min(last, self.at + 23))
        elif key == CTRL_UP:
            self.want = 0
            self.enter(0)
        elif key == CTRL_DOWN:
            self.want = 255
            self.enter(last)
        elif key == RETURN:
            head, tail = self.buf[:self.col], self.buf[self.col:]
            indent = len(head) - len(head.lstrip(' '))
            self.lines[self.at] = kept(head)
            self.at += 1
            self.buf = ' ' * indent + tail
            self.lines.insert(self.at, self.buf)
            self.col = self.want = indent
        elif key == DEL:
            if self.col:
                self.buf = self.buf[:self.col - 1] + self.buf[self.col:]
                self.col -= 1
                self.want = self.col
            elif self.at and len(self.lines[self.at - 1]) + len(self.buf) <= 255:
                before = self.lines.pop(self.at - 1)
                self.at -= 1
                self.buf = before + self.buf
                self.col = self.want = len(before)
        elif key == CLR:
            if self.col < len(self.buf):
                self.buf = self.buf[:self.col] + self.buf[self.col + 1:]
            elif self.at < last and len(self.buf) + len(self.lines[self.at + 1]) <= 255:
                self.buf += self.lines.pop(self.at + 1)
        elif key == TAB:
            self.char(' ')
            if self.col % 2:
                self.char(' ')
        elif key == ctrl('D'):
            self.col = self.want = 0
            if last == 0:
                self.buf = ''
            else:
                del self.lines[self.at]
                self.at = min(self.at, last - 1)
                self.buf = self.lines[self.at]
        else:
            raise ValueError(key)
        self.lines[self.at] = self.buf


class EditorCase(unittest.TestCase):
    def setUp(self):
        self.m = Ide()
        self.m.start()
        self.model = Model()

    def keys(self, *keys):
        self.m.type(*keys)
        for key in keys:
            self.model.key(key)

    def open_line(self):
        m = self.m
        return bytes(m.peek('E_BUF', m.peek('E_LEN')[0])).decode('latin-1')

    def check(self, screen=True, about=''):
        m, model = self.m, self.model
        self.assertEqual(self.open_line(), model.buf, about)
        self.assertEqual((m.word('T_LINE'), m.word('T_LINES'), m.peek('E_COL')[0]),
                         (model.at + 1, len(model.lines), model.col), about)
        others = [stored(line) for i, line in enumerate(model.lines) if i != model.at]
        self.assertEqual(m.lines(), others, about)
        if screen:
            self.check_screen(about)

    def check_screen(self, about=''):
        m, model = self.m, self.model
        top, left, cols = m.word('V_TOP') - 1, m.peek('V_LEFT')[0], m.cols
        self.assertTrue(top <= model.at < top + TEXT_ROWS, '%s: line %d, top %d' % (about, model.at, top))
        self.assertTrue(left <= model.col < left + cols, '%s: column %d, left %d' % (about, model.col, left))
        wanted = [(model.lines[top + row] if top + row < len(model.lines) else '')[left:left + cols].rstrip(' ')
                  for row in range(TEXT_ROWS)]
        self.assertEqual(m.rows(0, TEXT_ROWS - 1), wanted, about)
        for row in range(TEXT_ROWS):
            cursor = [model.col - left] if row == model.at - top else []
            self.assertEqual(m.inverse(row), cursor, '%s: row %d' % (about, row))
        self.assertEqual(m.inverse(STATUS), list(range(48 if cols == 80 else 24)), about)
        self.assertTrue(m.spare_is_blank(), about)

    def status(self):
        return self.m.row(STATUS)


class Typing(EditorCase):
    def test_an_empty_text(self):
        self.check()
        self.assertEqual(self.status().split(), ['(no', 'name)', '1:1', '32767', 'free'])

    def test_typing_and_leaving_a_line(self):
        self.keys('PRINT "Hello"  ', RETURN, 'Goto  start   ', UP)
        self.assertEqual(self.model.lines, ['print "Hello"', 'goto  start'])
        self.check()
        self.assertIn('*', self.status())
        self.assertIn('1:14', self.status())

    def test_return_keeps_the_indent(self):
        self.keys('  if x then', RETURN, 'y = 1', RETURN, LEFT, LEFT, RETURN)
        self.assertEqual(self.model.lines, ['  if x then', '  y = 1', '', '  '])
        self.check()
        self.keys(UP, UP, SHIFT_RIGHT, LEFT, LEFT, RETURN)
        self.assertEqual(self.model.lines, ['  if x then', '  y =', '   1', '', ''])
        self.check()

    def test_joining_lines(self):
        self.keys('abc', RETURN, 'def', RETURN, 'ghi', UP, SHIFT_LEFT, DEL)
        self.assertEqual(self.model.lines, ['abcdef', 'ghi'])
        self.check()
        self.keys(SHIFT_RIGHT, CLR)
        self.assertEqual(self.model.lines, ['abcdefghi'])
        self.check()
        self.keys(CLR, SHIFT_LEFT, DEL)                 # nothing to join
        self.check()

    def test_lines_too_long_to_join_stay_apart(self):
        self.keys('a' * 200, RETURN, 'b' * 100, SHIFT_LEFT, DEL)
        self.assertEqual(len(self.model.lines), 2)
        self.check()
        self.assertIn('Line too long', self.status())
        self.keys(UP, SHIFT_RIGHT, CLR)
        self.check()

    def test_a_full_line_takes_no_more(self):
        self.keys('x' * 250, 'yyyyyyyy')
        self.assertEqual(len(self.model.buf), 255)
        self.check()
        self.assertIn('Line too long', self.status())

    def test_typing_over(self):
        self.m.type('abcdef', SHIFT_LEFT, ctrl('O'), 'XY')
        self.assertEqual(self.open_line(), 'XYcdef')
        self.assertIn('OVER', self.status())
        self.m.type(SHIFT_RIGHT, 'Z', ctrl('O'), SHIFT_LEFT, 'q')
        self.assertEqual(self.open_line(), 'qXYcdefZ')
        self.assertNotIn('OVER', self.status())

    def test_a_character_that_may_not_be_stored(self):
        m = self.m
        m.type('x = \xa3', RETURN)
        self.assertIn('string', self.status())
        m.type(UP, DOWN)
        self.assertEqual(self.open_line(), 'x = \xa3')
        self.assertEqual((m.word('T_LINES'), m.peek('E_COL')[0]), (1, 4))
        m.type(CLR, '"\xa3"', RETURN)                   # in a string it may be
        self.assertEqual(m.lines(), [stored('x = "\xa3"')])

    def test_a_long_line_scrolls_sideways(self):
        text = ''.join(chr(48 + i % 75) for i in range(200))
        self.keys(text)
        self.check()
        self.assertGreater(self.m.peek('V_LEFT')[0], 100)
        self.keys(RETURN, 'short', UP)
        self.check()
        self.keys(SHIFT_LEFT)
        self.check()
        self.assertEqual(self.m.peek('V_LEFT')[0], 0)

    def test_scrolling_down_and_up_rolls_the_screen(self):
        for n in range(40):
            self.keys('line %d' % n, RETURN)
        self.check()
        self.assertEqual(self.m.word('V_TOP'), 18)
        self.assertEqual(self.m.offset, 17 * 80 % 2048)
        for _ in range(40):
            self.keys(UP)
            self.check()
        self.assertEqual(self.m.offset, 0)
        self.keys(SHIFT_DOWN, SHIFT_DOWN)
        self.check()
        self.keys(CTRL_UP, CTRL_DOWN)
        self.check()
        self.assertEqual(self.model.at, 40)

    def test_deleting_lines(self):
        self.keys('a', RETURN, 'b', RETURN, 'c', ctrl('D'))
        self.assertEqual(self.model.lines, ['a', 'b'])
        self.check()
        self.keys(UP, ctrl('D'), ctrl('D'), ctrl('D'))
        self.assertEqual(self.model.lines, [''])
        self.check()

    def test_random_keys(self):
        self.random_keys(1234, 900)

    def random_keys(self, seed, steps):
        rng = random.Random(seed)
        words = ['x', 'y = 1', 'GOTO ', 'Print ', '"s"', ' ', '  ', ': ', 'for i = 1 TO 9', "' c", 'a(i)', '+',
                 'IF a THEN ', 'next', '&FF', 'rem ', '1.5', '<=', '    ']
        moves = [UP, DOWN, LEFT, RIGHT, UP, DOWN, LEFT, RIGHT, SHIFT_LEFT, SHIFT_RIGHT, SHIFT_UP, SHIFT_DOWN,
                 CTRL_UP, CTRL_DOWN]
        for step in range(steps):
            keys = []
            for _ in range(rng.randrange(1, 5)):
                model, r = self.model, rng.random()
                if r < 0.35:
                    key = rng.choice(words)
                    if len(model.buf) + len(key) > 150:
                        key = DEL
                elif r < 0.50:
                    key = RETURN
                elif r < 0.62:
                    key = rng.choice((DEL, DEL, CLR, TAB, ctrl('D')))
                else:
                    key = rng.choice(moves)
                # A join that would make a very long line is left out: the
                # model does not say where the cursor goes when a line
                # cannot be stored.
                if key in (DEL, CLR) and len(model.buf) > 100:
                    key = rng.choice(moves)
                keys.append(key)
                model.key(key)
            self.m.type(*keys)
            self.check(screen=step % 3 == 0, about='step %d: %r' % (step, keys))
        return len(self.model.lines)




class Wide(Typing):
    """Mode 1: forty columns, and colours. Everything the editor does in
    mode 2 it does here."""

    def setUp(self):
        super().setUp()
        self.m.type(F0)
        self.assertEqual(self.m.mode, 1)

    def test_random_keys(self):
        self.random_keys(77, 500)

    def test_an_empty_text(self):
        self.check()
        self.assertEqual(self.status().split(), ['(no', 'name)', '1:1', '32767'])    # 24 columns of status

    def test_typing_and_leaving_a_line(self):
        self.keys('PRINT "Hello"  ', RETURN, 'Goto  start   ', UP)
        self.check()

    def test_typing_over(self):
        self.m.type('abcdef', SHIFT_LEFT, ctrl('O'), 'XY')
        self.assertEqual(self.open_line(), 'XYcdef')

    def test_a_character_that_may_not_be_stored(self):
        self.m.type('x = \xa3', RETURN)
        self.assertIn('This character may', self.status())

    def test_lines_too_long_to_join_stay_apart(self):
        self.keys('a' * 200, RETURN, 'b' * 100, SHIFT_LEFT, DEL)
        self.assertEqual(len(self.model.lines), 2)
        self.check()

    def test_a_full_line_takes_no_more(self):
        self.keys('x' * 250, 'yyyyyyyy')
        self.check()

    def test_scrolling_down_and_up_rolls_the_screen(self):
        for n in range(40):
            self.keys('line %d' % n, RETURN)
        self.check()
        for _ in range(40):
            self.keys(UP)
            self.check()
        self.keys(SHIFT_DOWN, SHIFT_DOWN, CTRL_UP, CTRL_DOWN)
        self.check()

    def test_colours(self):
        m = self.m
        m.type('IF x THEN PRINT "a b";y \' c d', RETURN, 'rem x "y"', RETURN, 'z="open', RETURN, 'Plain')
        self.assertEqual(m.row(0), 'if x then print "a b";y \' c d')
        self.assertEqual(m.ways(0), 'kk' + '.' + 'kkkk' + 'kkkkk' + 'qqqq' + '..' + 'qqq')
        self.assertEqual(m.ways(1), 'kkk' + 'qqqq')
        self.assertEqual(m.ways(2), '..' + 'qqqqq')
        self.assertEqual(m.ways(3), '.....')                     # the open line has no colours yet
        self.assertEqual(m.ways(STATUS), 'i' * len(m.row(STATUS).replace(' ', '')))
        m.type(UP, UP, UP)
        self.assertEqual(m.ways(0)[:2], 'kk')                   # a line opened and not changed keeps them
        self.assertEqual(m.ways(3), '.....')                    # 'Plain' is no keyword
        self.assertEqual(m.row(3), 'Plain')

    def test_back_to_eighty_columns(self):
        m = self.m
        self.keys('abc ' * 20, RETURN, 'second')
        self.check()
        m.type(F0)
        self.assertEqual(m.mode, 2)
        self.check()
        self.assertEqual(m.ways(0), '.' * 60)


if __name__ == '__main__':
    unittest.main()
