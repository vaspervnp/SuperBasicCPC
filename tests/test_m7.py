"""What M7 added last: pictures placed to the pixel (PRESHIFT), a second
screen (FLIP), and the extra memory (BANK)."""
import random
import unittest

from common import DONE, Computer, Runtime, runtime_entries, word
from sbcompiler import CompileError, compile_source
from screen import PIXELS, Screen, picture_bytes, random_picture
from test_gfx import ARG0, GfxCase, Machine

PICTURE, ROOM = 0x6000, 0x6800
HEAP = 0x0040 + 31
RT_BREAK, RT_ERR, RT_EXIT = 0x0040 + 47, 0x0040 + 13, 0x0040 + 6


class ToThePixel(GfxCase):
    def set_of(self, m, picture):
        m.poke(PICTURE, picture_bytes(picture))
        m.poke(ROOM, bytes(3000))
        m.call('SB_PRESHIFT', hl=PICTURE, de=ROOM, max_ticks=20_000_000)

    def test_a_set_is_the_picture_at_every_pixel_of_a_byte(self):
        for mode in (0, 1, 2):
            m = Machine(mode)
            rng = random.Random(40 + mode)
            width, height = 3, 9
            picture = random_picture(rng, mode, width, height, masked=True)
            self.set_of(m, picture)
            per = PIXELS[mode]
            one = 2 + 2 * (width + 1) * height
            self.assertEqual(m.peek(ROOM), b'\x00')
            self.assertEqual(m.word(ROOM + 1), one)
            for which in range(per):
                self.assertEqual(m.peek(ROOM + 3 + which * one, 2), bytes([width + 1, height]), which)
            self.assertEqual(m.peek(ROOM + 3 + per * one, 8), bytes(8))    # and no more than that
            model = m.noise(rng)
            places = [(x, 20 + 11 * x % 150) for x in range(40, 40 + 2 * per + 1)]
            places += [(-1, 3), (-2, 190), (-per - 1, 60), (model.width - 3, 90), (model.width - per * 2 - 1, 120)]
            places += [(rng.randrange(-20, model.width + 5), rng.randrange(-10, 205)) for _ in range(30)]
            for x, y in places:
                m.call('SB_BLITM', hl=ROOM, de=word(x), bc=word(y))
                model.blit_to_the_pixel(picture, x, y)
                self.same(m, model, 'mode %d, at %d, %d' % (mode, x, y))

    def test_a_picture_that_is_not_a_set_is_drawn_as_before(self):
        m = Machine(0)
        rng = random.Random(5)
        picture = random_picture(rng, 0, 4, 8, masked=True)
        m.poke(PICTURE, picture_bytes(picture))
        model = m.noise(rng)
        m.call('SB_BLITM', hl=PICTURE, de=41, bc=30)
        model.blit(picture, 41, 30, 'mask')             # on the byte x falls in
        self.same(m, model)

    def test_sprites_of_a_set(self):
        """A sprite goes a pixel at a time, keeps what it covers, and
        touches what it touches."""
        m = Machine(0)
        rng = random.Random(6)
        m.poke(HEAP, [0x00, 0x90])
        picture = random_picture(rng, 0, 3, 7, masked=True)
        self.set_of(m, picture)
        background = m.noise(rng)
        for x in range(50, 61):
            m.args(0)
            m.call('SB_SPRITE', hl=ROOM, de=x, bc=40 + x)
            m.args(1)
            m.call('SB_SPRITE', hl=ROOM, de=200 - x, bc=100)
            m.call('SB_SPRITES')
            model = background.copy()
            model.blit_to_the_pixel(picture, x, 40 + x)
            model.blit_to_the_pixel(picture, 200 - x, 100)
            self.same(m, model, x)
        self.assertEqual(m.call('SB_COLLIDE', hl=0, de=1).hl, 0)
        m.args(1)
        m.call('SB_SPRITE', hl=ROOM, de=66, bc=103)     # 60 + 8 pixels of the wider picture reach it
        self.assertEqual(m.call('SB_COLLIDE', hl=0, de=1).hl, 0xFFFF)
        m.call('SB_SPRITEOFF', hl=0)
        m.call('SB_SPRITEOFF', hl=1)
        m.call('SB_SPRITES')
        self.same(m, background)

    def test_in_a_program(self):
        source = '''mode 0
dim byte room(200)
preshift @ship, @room(0)
for x = 20 to 23 : blitm @room(0), x, x * 8 : next
end
:ship bytes 2, 2
pixelsm 0, "1.2."
pixelsm 0, ".3.4"
'''
        program = compile_source(source, runtime_entries())
        computer = Computer()
        computer.run(program.code)
        model = Screen(0)
        for x in range(20, 24):
            for pixel, pen in enumerate((1, 0, 2, 0)):
                if pen:
                    model.plot(x + pixel, x * 8, pen)
            for pixel, pen in enumerate((0, 3, 0, 4)):
                if pen:
                    model.plot(x + pixel, x * 8 + 1, pen)
        self.assertEqual(Screen.of(computer, 0).differences(model), [])


class TwoScreens(GfxCase):
    PICTURE = 0x9800                    # not where the second screen is

    def drawn(self, m, model, rng):
        """A little of everything the runtime draws with."""
        PICTURE = self.PICTURE
        picture = random_picture(rng, m.mode, 3, 10, masked=True)
        m.poke(PICTURE, picture_bytes(picture))
        plain = random_picture(rng, m.mode, 5, 20)
        m.poke(PICTURE + 0x100, picture_bytes(plain))
        m.call('SB_PLOT', hl=3, de=199, bc=1)
        model.plot(3, 199, 1)
        m.args(10, 5)
        m.call('SB_FILL', hl=37, de=60, bc=1)           # down through three rows of characters
        model.fill(10, 5, 37, 60, 1)
        m.args(0, 0)
        m.call('SB_LINE', hl=model.width - 1, de=199, bc=1, max_ticks=40_000_000)
        model.line(0, 0, model.width - 1, 199, 1)
        m.args(word(-5), 190)
        m.call('SB_LINE', hl=70, de=3, bc=1, max_ticks=40_000_000)      # one that leaves the screen
        model.line(-5, 190, 70, 3, 1)
        m.call('SB_BLIT', hl=PICTURE + 0x100, de=24, bc=59)
        model.blit(plain, 24, 59)
        m.call('SB_BLITM', hl=PICTURE, de=40, bc=190)                   # and one cut off at the bottom
        model.blit(picture, 40, 190, 'mask')
        m.call('SB_PEN', hl=1)
        m.call('SB_PAPER', hl=0)
        m.call('SB_LOCATE', hl=3, de=9)
        for code in b'Two':
            m.call('SB_PRINT_CHR', a=code)
        from common import glyph
        model.text('Two', 2, 8, 1, 0, glyph)

    def test_what_is_drawn_goes_to_the_screen_that_is_not_shown(self):
        for mode in (0, 1, 2):
            m = Machine(mode)
            rng = random.Random(60 + mode)
            first = m.noise(rng)
            second = Screen(mode, memory=[bytearray(rng.randrange(256) for _ in range(0x800)) for _ in range(8)])
            second.to(m, 0x4000)
            self.drawn(m, first, rng)                           # before any FLIP: the one screen
            self.assertEqual(Screen.of(m, mode).differences(first), [], mode)
            m.call('SB_FLIP')
            self.assertEqual(m.fw_base, 0xC0)                   # what was drawn is shown,
            second = first.copy()                               # the other starts as a copy of it,
            self.assertEqual(Screen.of(m, mode, base=0x4000).differences(second), [], mode)
            self.drawn(m, second, rng)                          # and is drawn on
            self.assertEqual(Screen.of(m, mode, base=0x4000).differences(second), [], mode)
            self.assertEqual(Screen.of(m, mode).differences(first), [], mode)
            m.call('SB_FLIP')
            self.assertEqual(m.fw_base, 0x40)
            self.drawn(m, first, rng)
            self.assertEqual(Screen.of(m, mode).differences(first), [], mode)
            self.assertEqual(Screen.of(m, mode, base=0x4000).differences(second), [], mode)

    def test_sprites_start_again_on_each_screen(self):
        """What a sprite covered is of the screen it was drawn on: it is
        not put back on the other."""
        m = Machine(0)
        rng = random.Random(8)
        m.poke(HEAP, [0x00, 0x90])
        picture = random_picture(rng, 0, 3, 7, masked=True)
        m.poke(self.PICTURE, picture_bytes(picture))
        first = m.noise(rng)
        second = Screen(0, memory=[bytearray(rng.randrange(256) for _ in range(0x800)) for _ in range(8)])
        second.to(m, 0x4000)
        m.args(0)
        m.call('SB_SPRITE', hl=self.PICTURE, de=40, bc=50)
        m.call('SB_SPRITES')
        first.blit(picture, 40, 50, 'mask')
        m.call('SB_FLIP')
        second = first.copy()
        m.args(0)
        m.call('SB_SPRITE', hl=self.PICTURE, de=60, bc=90)
        m.call('SB_SPRITES')
        second.blit(picture, 60, 90, 'mask')
        self.assertEqual(Screen.of(m, 0, base=0x4000).differences(second), [])
        self.assertEqual(Screen.of(m, 0).differences(first), [])

    def test_cls_clears_the_screen_that_is_drawn_on(self):
        """The firmware would clear the one that is shown."""
        from common import glyph
        for mode, paper in ((0, 5), (1, 2), (2, 1), (1, 0)):
            m = Machine(mode)
            rng = random.Random(mode)
            first = m.noise(rng)
            m.call('SB_PEN', hl=1)
            m.call('SB_PAPER', hl=paper)
            m.call('SB_FLIP')
            m.call('SB_PLOT', hl=9, de=9, bc=1)
            del m.calls[:]
            m.call('SB_CLS')
            blank = Screen(mode)
            blank.fill(0, 0, blank.width, 200, paper)
            self.assertEqual(Screen.of(m, mode, base=0x4000).differences(blank), [], mode)
            self.assertEqual(Screen.of(m, mode).differences(first), [], mode)
            self.assertNotIn('TXT_CLEAR_WINDOW', [name for name, *_ in m.calls])
            m.call('SB_FLIP')
            m.call('SB_CLS')                                    # and the other, when it is its turn
            self.assertEqual(Screen.of(m, mode).differences(blank), [], mode)
            m.call('SB_PRINT_CHR', a=65)                        # the text starts at the top left again
            blank.text('A', 0, 0, 1, paper, glyph)
            self.assertEqual(Screen.of(m, mode).differences(blank), [], mode)
            m.call('SB_MODE', hl=mode)                          # one screen again: the firmware clears it
            del m.calls[:]
            m.call('SB_CLS')
            self.assertIn('TXT_CLEAR_WINDOW', [name for name, *_ in m.calls])

    def test_mode_and_the_end_go_back_to_the_one_screen(self):
        m = Machine(1)
        m.call('SB_FLIP')
        m.call('SB_FLIP')
        self.assertEqual(m.fw_base, 0x40)
        m.call('SB_MODE', hl=1)
        self.assertEqual(m.fw_base, 0xC0)
        m.mode = 1
        m.call('SB_PLOT', hl=0, de=0, bc=1)
        model = Screen(1)
        model.plot(0, 0, 1)
        self.same(m, model)
        m.call('SB_FLIP')
        m.call('SB_FLIP')
        m.poke(RT_EXIT, [DONE & 255, DONE >> 8])
        m.call('SB_END')
        self.assertEqual(m.fw_base, 0xC0)

    def test_a_program_with_flip_ends_below_the_second_screen(self):
        """And its variables start above it: #8000."""
        entries = runtime_entries()
        source = 'dim byte big(3000)\na = 5\nflip\nplot 1, 1, 1\nflip\nbig(2999) = a\nprint big(2999)\n'
        program = compile_source(source, entries)
        self.assertLess(program.code_end, 0x4000)
        self.assertEqual(min(address for address, size in program.variables.values()), 0x8000)
        computer = Computer()
        self.assertEqual(computer.run(program.code)[:-1], ['5'])
        self.assertEqual(computer.peek(0x4800, 1), bytes([0x40]))               # the pixel, on the second screen
        without = compile_source(source.replace('flip\n', ''), entries)
        self.assertLess(min(address for address, size in without.variables.values()), 0x4000)
        long = ''.join('a = a + %d\n' % n for n in range(1500)) + 'flip\n'
        with self.assertRaises(CompileError) as caught:
            compile_source(long, entries)
        self.assertEqual(caught.exception.number, 22)
        self.assertEqual(compile_source(long.replace('flip\n', ''), entries).code[:1], b'\x21')


class Banked(Runtime):
    """A CPC with more memory: what the port #7Fxx is given says which 16K
    is seen from #4000 to #7FFF. Without an expansion only three bits of
    it count, as on a 6128 by itself: bank 5 is bank 1 again."""

    def __init__(self, expansion=True):
        super().__init__()
        self.expansion = expansion
        self.window = 0xC0
        self.banks = {}                                 # what the port was given -> 16K
        self.cpu.set_output_callback(self.out)
        self.outs = []

    def out(self, address, value):
        if address >> 8 == 0x7F and value & 0xC0 == 0xC0:
            self.outs.append(value)
            if not self.expansion:
                value &= 0xC7
            self.banks[self.window] = bytearray(self.peek(0x4000, 0x4000))
            self.window = value
            self.poke(0x4000, self.banks.setdefault(value, bytearray(0x4000)))

    def bank(self, value):
        return bytes(self.banks.get(value, bytearray(0x4000)))

    def copy(self, from_bank, from_address, to_bank, to_address, length):
        self.poke(ARG0, [from_bank, 0, from_address & 255, from_address >> 8])
        return self.call('SB_BANK', hl=to_bank, de=to_address, bc=length, max_ticks=40_000_000)


class Banks(unittest.TestCase):
    def setUp(self):
        self.m = Banked()
        self.rng = random.Random(9)

    def some(self, length):
        return bytes(self.rng.randrange(256) for _ in range(length))

    def test_out_to_a_bank_and_back(self):
        m = self.m
        for length in (1, 2, 255, 256, 257, 1000, 4096):
            data = self.some(length)
            m.poke(0x9000, data)
            m.copy(0, 0x9000, 1, 0x4100, length)
            self.assertEqual(m.window, 0xC0)                    # the program's memory is back
            self.assertEqual(m.bank(0xC4)[0x100:0x100 + length], data, length)
            m.poke(0xA000, bytes(length + 2))
            m.copy(1, 0x4100, 0, 0xA001, length)
            self.assertEqual(m.peek(0xA000, length + 2), b'\x00' + data + b'\x00', length)
        self.assertEqual(m.peek(0x9000, 4096), data)

    def test_nothing_is_nothing(self):
        m = self.m
        m.poke(0xA000, b'abc')
        m.copy(1, 0x4000, 0, 0xA000, 0)
        self.assertEqual(m.peek(0xA000, 3), b'abc')
        self.assertEqual(m.outs, [])

    def test_an_address_in_a_bank_may_be_given_from_nothing(self):
        m = self.m
        m.poke(0x9000, b'level one')
        m.copy(0, 0x9000, 2, 0x0010, 9)                         # #0010 of bank 2 is at #4010 when it is in
        self.assertEqual(m.bank(0xC5)[0x10:0x19], b'level one')
        m.copy(2, 0x8010, 0, 0x9100, 9)
        self.assertEqual(m.peek(0x9100, 9), b'level one')

    def test_the_programs_own_memory_in_the_window(self):
        """A program may have its arrays between #4000 and #7FFF, where a
        bank is seen: the copy goes through memory that is always there."""
        m = self.m
        data = self.some(700)
        m.poke(0x5000, data)                                    # bank 0: the program's memory
        m.copy(0, 0x5000, 3, 0x5000, 700)
        self.assertEqual(m.bank(0xC6)[0x1000:0x1000 + 700], data)
        self.assertEqual(m.peek(0x5000, 700), data)
        m.copy(3, 0x5000, 0, 0x6000, 700)
        self.assertEqual(m.peek(0x6000, 700), data)
        m.copy(3, 0x5000, 4, 0x7000, 700)                       # and from one bank to another
        self.assertEqual(m.bank(0xC7)[0x3000:0x3000 + 700], data)

    def test_a_copy_stays_in_its_bank(self):
        """A bank ends at #7FFF: what would go past it would land in the
        program's own memory, which is not what was asked for."""
        m = self.m
        data = self.some(600)
        m.poke(0x9000, data)
        m.poke(0x8000, b'own' * 100)
        m.copy(0, 0x9000, 2, 0x3F00, 600)                       # 256 bytes of room
        self.assertEqual(m.bank(0xC5)[0x3F00:], data[:256])
        self.assertEqual(m.peek(0x8000, 300), b'own' * 100)
        m.poke(0xA000, bytes(600))
        m.copy(2, 0x3F80, 0, 0xA000, 600)                       # and reading: 128 bytes are there
        self.assertEqual(m.peek(0xA000, 600), data[128:256] + bytes(472))
        m.copy(0, 0x9000, 0, 0xA000, 600)                       # the program's own memory has no such end
        self.assertEqual(m.peek(0xA000, 600), data)
        m.copy(0, 0x7F00, 0, 0xA000, 600)
        self.assertEqual(m.peek(0xA100, 300), b'own' * 100)

    def test_the_banks_of_an_expansion(self):
        m = self.m
        m.poke(0x9000, b'x')
        for bank, port in ((1, 0xC4), (2, 0xC5), (3, 0xC6), (4, 0xC7), (5, 0xCC), (6, 0xCD), (8, 0xCF),
                           (9, 0xD4), (32, 0xFF)):
            del m.outs[:]
            m.copy(0, 0x9000, bank, 0, 1)
            self.assertEqual(m.outs, [0xC0, 0xC0, port, 0xC0], bank)

    def test_the_interrupts_go_on_while_a_bank_is_in(self):
        """With them off for a whole piece the firmware missed frame
        flybacks: TIME and the music fell behind."""
        m = self.m
        at = m.address('RT_BANK_COPY')
        code = m.peek(at, 25)
        self.assertEqual(code[-2:], b'\xFB\xC9')                # EI, RET
        copy = code.index(b'\xED\xB0')                          # LDIR
        self.assertEqual(code[:copy].count(b'\xF3'), 1)
        self.assertLess(code.index(b'\xFB'), copy)              # on again before the copy

    def test_the_frames_work_is_done_with_the_programs_memory(self):
        """A frame flyback in the middle of a copy: the tune it plays may
        lie where the bank is seen."""
        m = self.m
        now = 0x2190 + 88                                       # k_now, in the drawing routines' work area
        m.banks[0xC5] = bytearray(b'\xAA' * 0x4000)
        seen = []
        m.poke(0x4000, b'\x55' * 16)
        m.call('SB_BANK', hl=0, de=0x9000, bc=0)                 # nothing: only to have the machine as it is
        m.cpu.set_output_callback(m.out)
        m.out(0x7F00, 0xC5)                                     # as rt_bank_copy leaves it for its LDIR
        m.poke(now, [0xC5])
        del m.outs[:]
        m.call('RT_FLYBACK')
        self.assertEqual(m.outs, [0xC0, 0xC5])
        self.assertEqual(m.window, 0xC5)
        m.out(0x7F00, 0xC0)
        m.poke(now, [0])
        del m.outs[:]
        m.call('RT_FLYBACK')                                    # and without a bank, nothing of it
        self.assertEqual(m.outs, [])

    def test_a_program_the_editor_runs_keeps_off_the_editors_banks(self):
        """Banks 1 to 4 hold the editor, the compiler and the text."""
        m = self.m
        m.poke(RT_BREAK, [1])
        m.poke(RT_EXIT, [DONE & 255, DONE >> 8])
        m.poke(0x0040, [0xFB, 0xAB])                            # rt_mem_top, for the way out
        m.poke(0x9000, b'x')
        for bank in (1, 4):
            m.poke(RT_ERR, [0])
            m.copy(0, 0x9000, bank, 0, 1)
            self.assertEqual(m.peek(RT_ERR), bytes([56]), bank)
            m.poke(RT_ERR, [0])
            m.copy(bank, 0, 0, 0x9000, 1)
            self.assertEqual(m.peek(RT_ERR), bytes([56]), bank)
        self.assertEqual(m.outs, [])
        m.poke(RT_ERR, [0])
        m.copy(0, 0x9000, 5, 0, 1)                              # an expansion is free
        self.assertEqual(m.peek(RT_ERR), b'\x00')
        self.assertEqual(m.bank(0xCC)[:1], b'x')
        self.assertEqual(m.outs[-1], 0xC0)

    def test_nor_does_it_reach_them_through_an_expansion_that_is_not_there(self):
        """On a 6128 by itself bank 5 is bank 1 again: found in Caprice32,
        where a program that wrote to bank 5 took the editor with it."""
        m = Banked(expansion=False)
        m.poke(RT_BREAK, [1])
        m.poke(RT_EXIT, [DONE & 255, DONE >> 8])
        m.poke(0x0040, [0xFB, 0xAB])
        m.poke(0x9000, b'x')
        editor = bytes(self.rng.randrange(256) for _ in range(0x4000))
        for port in (0xC4, 0xC5, 0xC6, 0xC7):
            m.banks[port] = bytearray(editor)
        for bank in (5, 6, 8, 9, 32):
            m.poke(RT_ERR, [0])
            m.copy(0, 0x9000, bank, 0, 1)
            self.assertEqual(m.peek(RT_ERR), bytes([56]), bank)
            m.poke(RT_ERR, [0])
            m.copy(bank, 0, 0, 0x9000, 1)
            self.assertEqual(m.peek(RT_ERR), bytes([56]), bank)
        self.assertEqual(m.window, 0xC0)
        for port in (0xC4, 0xC5, 0xC6, 0xC7):
            self.assertEqual(m.bank(port), editor, port)        # and nothing of it was changed
        # Built to disc, the same program is let through: the memory is its own.
        m.poke(RT_BREAK, [0])
        m.poke(RT_ERR, [0])
        m.copy(0, 0x9000, 5, 0, 1)
        self.assertEqual(m.peek(RT_ERR), b'\x00')
        self.assertEqual(m.bank(0xC4)[:1], b'x')

    def test_an_expansion_is_looked_at_and_left_as_it_was(self):
        m = self.m
        m.poke(RT_BREAK, [1])
        m.poke(RT_EXIT, [DONE & 255, DONE >> 8])
        m.poke(0x0040, [0xFB, 0xAB])
        for port in (0xC4, 0xCC):
            m.banks[port] = bytearray(bytes([port]) * 0x4000)
        m.poke(0x9000, b'x')
        m.copy(0, 0x9000, 5, 77, 1)
        self.assertEqual(m.peek(RT_ERR), b'\x00')
        self.assertEqual(m.bank(0xC4), bytes([0xC4]) * 0x4000)
        self.assertEqual(m.bank(0xCC), bytes([0xCC]) * 77 + b'x' + bytes([0xCC]) * (0x4000 - 78))

    def test_in_a_program(self):
        source = '''dim byte a(9), b(9)
for i = 0 to 9 : a(i) = i * 3 : next
bank 0, @a(0), 1, 100, 10
bank 1, 100, 0, @b(0), 10
for i = 0 to 9 : print b(i); " "; : next
'''
        program = compile_source(source, runtime_entries())
        computer = Computer()
        seen = []
        computer.cpu.set_output_callback(lambda address, value: seen.append(value))
        self.assertEqual(computer.run(program.code)[0].split(), [str(i * 3) for i in range(10)])
        self.assertEqual(seen, [0xC0, 0xC0, 0xC4, 0xC0, 0xC4, 0xC0, 0xC0, 0xC0])


if __name__ == '__main__':
    unittest.main()
