"""src/runtime/print.asm in a Z80 emulator: what the runtime is given to
print, and what it draws of it."""
import random
import unittest

from common import PROGRAM_START, Computer, Runtime, glyph, runtime_entries, word
from sbcompiler import compile_source
from test_gfx import GfxCase, Machine

SCRATCH = 0x8000


class Print(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Machine()               # the runtime draws what it prints: it wants its tables

    def printed_by(self, entry, **registers):
        self.m.call(entry, **registers)
        return self.m.printed()

    def test_print_int(self):
        for value in (0, 1, 9, 10, 99, 100, 101, 999, 1000, 9999, 10000, 10001, 32767,
                      -1, -9, -10, -100, -1000, -10000, -32767, -32768, 12345, -20304, 7000, 60):
            self.assertEqual(self.printed_by('SB_PRINT_INT', hl=word(value)), str(value))

    def test_print_int_every_power(self):
        for value in range(0, 32768, 37):
            self.assertEqual(self.printed_by('SB_PRINT_INT', hl=value), str(value))

    def test_print_chr_keeps_registers(self):
        r = self.m.call('SB_PRINT_CHR', a=65, bc=0x1234, de=0x5678, hl=0x9ABC)
        self.assertEqual(self.m.printed(), 'A')
        self.assertEqual((r.a, r.bc, r.de, r.hl), (65, 0x1234, 0x5678, 0x9ABC))

    def test_newline(self):
        self.assertEqual(self.printed_by('SB_NEWLINE'), '\r\n')

    def test_print_str(self):
        for text in (b'', b'A', b'SuperBasic CPC', bytes(range(32, 255)) + b'\xff' * 32):
            self.m.poke(SCRATCH, bytes([len(text)]) + text + b'tail')
            self.assertEqual(self.printed_by('SB_PRINT_STR', hl=SCRATCH), text.decode('latin-1'))

    def test_print_lit_goes_on_after_the_text(self):
        entry = self.m.address('SB_PRINT_LIT')
        for text in (b'', b'x', b'Hello, world'):
            # CALL SB_PRINT_LIT / length, text / LD HL,#BEEF / RET
            code = bytes([0xCD, entry & 255, entry >> 8, len(text)]) + text
            code += bytes([0x21, 0xEF, 0xBE, 0xC9])
            self.m.poke(SCRATCH, code)
            r = self.m.call(SCRATCH, hl=0)
            self.assertEqual(self.m.printed(), text.decode('latin-1'))
            self.assertEqual(r.hl, 0xBEEF)

    def test_print_int_then_more(self):
        # As "print a; b" does it: nothing between the numbers.
        self.m.call('SB_PRINT_INT', hl=word(-5))
        self.m.call('SB_PRINT_INT', hl=42)
        self.assertEqual(self.m.printed(), '-542')


class Text(Machine):
    def __init__(self, mode=1):
        super().__init__(mode)
        self.call('SB_PEN', hl=1)       # as a program starts, with the firmware's colours
        self.call('SB_PAPER', hl=0)

    def write(self, text):
        self.poke(SCRATCH, bytes([len(text)]) + text.encode('latin-1'))
        return self.call('SB_PRINT_STR', hl=SCRATCH, max_ticks=20_000_000)


class Drawn(GfxCase):
    """The runtime draws the characters itself: eight pixels by eight lines
    in every mode, in the pen on the paper, from its own cursor."""

    COLUMNS = {0: 20, 1: 40, 2: 80}

    def test_every_mode_and_colour(self):
        for mode in (0, 1, 2):
            m = Text(mode)
            rng = random.Random(mode)
            model = m.noise(rng)
            for pen, paper in ((1, 0), (0, 1), (3, 2), (15, 6), (5, 5), (0, 0)):
                column = rng.randrange(self.COLUMNS[mode] - 12)
                row = rng.randrange(25)
                m.call('SB_PEN', hl=pen)
                m.call('SB_PAPER', hl=paper)
                m.call('SB_LOCATE', hl=column + 1, de=row + 1)
                m.write('Mode %d, a ~!' % mode)
                model.text('Mode %d, a ~!' % mode, column, row, pen, paper, glyph)
                self.same(m, model, 'mode %d, pen %d on paper %d' % (mode, pen, paper))
            self.assertEqual(m.firm, [])                # the firmware drew none of it
            self.assertEqual(m.printed().count('Mode'), 6)

    def test_every_character(self):
        m = Text(1)
        model = m.noise(random.Random(7))
        m.call('SB_PEN', hl=2)
        for row in range(6):
            text = bytes(range(32 + row * 40, min(72 + row * 40, 256))).decode('latin-1')
            m.call('SB_LOCATE', hl=1, de=row + 3)
            m.write(text)
            model.text(text, 0, row + 2, 2, 0, glyph)
        self.same(m, model)
        self.assertEqual(m.firm, [])

    def test_the_cursor_goes_on(self):
        """One piece after another; the corners of the screen; a new line
        is the firmware's, and the runtime goes on from where that leaves
        the cursor."""
        m = Text(1)
        model = m.noise(random.Random(8))
        m.call('SB_LOCATE', hl=1, de=1)
        m.write('ab')
        m.write('cd')
        m.call('SB_PRINT_INT', hl=word(-120))
        model.text('abcd-120', 0, 0, 1, 0, glyph)
        m.call('SB_NEWLINE')
        self.assertEqual(m.firm, [13, 10])
        m.write('next')
        model.text('next', 0, 1, 1, 0, glyph)
        m.call('SB_LOCATE', hl=40, de=25)
        m.write('z')
        model.text('z', 39, 24, 1, 0, glyph)
        self.same(m, model)

    def test_past_the_end_of_a_line_the_firmware_takes_over(self):
        """It is the firmware that knows how to go to the next line and
        to roll the screen: it is given the cursor and the character."""
        m = Text(1)
        model = m.noise(random.Random(9))
        m.call('SB_LOCATE', hl=39, de=5)
        m.calls.clear()
        m.write('12345')
        model.text('12', 38, 4, 1, 0, glyph)            # these two fit
        self.assertEqual(m.firm, [ord('3')])            # the firmware prints this at the start of the next line
        self.assertEqual([(c[0], c[4]) for c in m.calls], [('TXT_SET_CURSOR', 41 << 8 | 5)])
        model.text('45', 1, 5, 1, 0, glyph)             # and the runtime goes on after it
        self.same(m, model)

    def test_below_the_last_row_too(self):
        m = Text(0)
        model = m.noise(random.Random(10))
        m.call('SB_LOCATE', hl=3, de=26)
        m.write('x')
        self.assertEqual(m.firm, [ord('x')])
        self.same(m, model)                             # nothing was drawn outside the screen
        m.call('SB_LOCATE', hl=200, de=2)               # nor for a column that is nowhere
        m.write('y')
        self.assertEqual(m.firm, [ord('x'), ord('y')])
        self.same(m, model)

    def test_mode_and_cls_put_the_cursor_at_the_top_left(self):
        m = Text(1)
        m.call('SB_LOCATE', hl=9, de=9)
        m.call('SB_PEN', hl=3)
        m.call('SB_MODE', hl=0)
        m.mode = 0
        m.write('A')
        blank = m.screen()
        for y in range(200):
            for x in range(80):
                blank.rows[y][x] = 0
        blank.text('A', 0, 0, 3, 0, glyph)
        self.same(m, blank)
        m.call('SB_LOCATE', hl=5, de=5)
        m.call('SB_CLS')
        m.write('B')
        blank.text('B', 0, 0, 3, 0, glyph)
        self.same(m, blank)

    def test_on_a_scrolled_screen(self):
        for across, down in ((30, 3), (-5, -2), (77, 0)):
            m = Text(0)
            m.scroll(across, down)
            model = m.noise(random.Random(across))
            join = 0x800 - m.offset                     # the byte of the screen that starts a block
            column, row = (join % 80) // 4, join // 80
            m.call('SB_PEN', hl=9)
            m.call('SB_PAPER', hl=4)
            m.call('SB_LOCATE', hl=max(column - 1, 1), de=row + 1)
            m.write('over')
            model.text('over', max(column - 2, 0), row, 9, 4, glyph)
            self.same(m, model, 'scrolled %d, %d' % (across, down))

    def test_what_a_character_takes(self):
        """In Caprice32 the firmware takes 10,300 of these T-states for a
        character in mode 1, 15,000 in mode 0 and 5,000 in mode 2."""
        for mode, most in ((0, 5000), (1, 2900), (2, 2300)):
            m = Text(mode)
            m.call('SB_LOCATE', hl=1, de=1)
            m.write('x')                                # the first works out the colours
            ticks = m.write('The quick brown fox!').ticks
            self.assertLess(ticks / 20, most, mode)

    def test_a_program_goes_on_where_the_firmware_was(self):
        """Its text starts at the firmware's cursor, in its colours; and
        when it ends the firmware's cursor is after what it printed."""
        program = compile_source('print "Hi";\n', runtime_entries())
        computer = Computer()
        computer.fw_cursor, computer.fw_pen, computer.fw_paper = [7, 3], 2, 1
        computer.run(program.code)
        screen = Machine.screen
        computer.mode, computer.offset = 1, 0
        got = screen(computer)
        want = screen(computer)
        for y in range(200):
            for x in range(80):
                want.rows[y][x] = 0
        want.text('Hi', 6, 2, 2, 1, glyph)
        self.assertEqual(got.differences(want), [])
        self.assertEqual(computer.fw_cursor, [9, 3])


if __name__ == '__main__':
    unittest.main()
