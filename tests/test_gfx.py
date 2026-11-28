"""The graphics of the runtime against a model of screen memory."""
import random
import unittest

from common import Runtime, signed, word
from screen import BYTES, LINES, Screen, line_address, picture_bytes, random_picture

ARG0, ARG1 = 0x0040 + 21, 0x0040 + 23
PICTURE = 0x6000
HEAP = 0x0040 + 31
RT_LINES, RT_SPRITE_TABLE = 0x2000, 0x2200      # src/runtime/sysvars.inc


class Machine(Runtime):
    SCROLLS = ()                        # what SCROLL is given before anything is drawn

    def __init__(self, mode=1):
        super().__init__()
        self.offset = 0
        self.call('RT_GFX_INIT')
        self.set_mode(mode)
        for across, down in self.SCROLLS:
            self.scroll(across, down)

    def scroll(self, across, down):
        """SCROLL, and the frame flyback after it, which tells the chip."""
        told = len(self.calls)
        self.call('SB_SCROLL', hl=word(across), de=word(down))
        self.offset = (self.offset + 2 * across + BYTES * down) % 0x800
        assert len(self.calls) == told, 'the chip is not told before the flyback'
        self.call('RT_FLYBACK')
        assert self.calls[told:] == [('SCR_SET_OFFSET',) + self.calls[-1][1:4] + (self.offset,)]
        self.call('RT_FLYBACK')
        assert len(self.calls) == told + 1, 'and it is told once'

    def set_mode(self, mode):
        self.mode = mode
        self.call('RT_GFX_MODE', a=mode)

    def args(self, first, second=0):
        self.poke(ARG0, [first & 255, first >> 8 & 255, second & 255, second >> 8 & 255])

    def screen(self):
        return Screen.of(self, self.mode, self.offset)

    def noise(self, rng):
        """Fill the screen with random bytes; -> the model of it."""
        model = Screen(self.mode, offset=self.offset,
                       memory=[bytearray(rng.randrange(256) for _ in range(0x800)) for _ in range(8)])
        model.to(self)
        return model


class GfxCase(unittest.TestCase):
    def same(self, machine, model, about=''):
        got = machine.screen()
        self.assertEqual(got.differences(model), [], about)


class Tables(GfxCase):
    def test_line_addresses(self):
        m = Machine()
        table = RT_LINES
        for y in range(LINES):
            self.assertEqual(m.word(table + 2 * y), line_address(y), y)

    def test_mode_variables(self):
        for mode, values in ((0, (1, 1, 0xAA, 15, 160)), (1, (2, 3, 0x88, 3, 320)),
                             (2, (3, 7, 0x80, 1, 640))):
            m = Machine(mode)
            base = 0x0040 + 25
            self.assertEqual(tuple(m.peek(base, 4)) + (m.word(base + 4),), values)


class Drawing(GfxCase):
    def test_plot(self):
        for mode in (0, 1, 2):
            m = Machine(mode)
            rng = random.Random(mode)
            model = m.noise(rng)
            for _ in range(400):
                x, y = rng.randrange(-20, model.width + 20), rng.randrange(-10, 210)
                pen = rng.randrange(16)
                m.call('SB_PLOT', hl=word(x), de=word(y), bc=pen)
                model.plot(x, y, pen)
            self.same(m, model, 'mode %d' % mode)

    def test_plot_far_off_the_screen(self):
        m = Machine(1)
        model = m.noise(random.Random(9))
        for x, y in ((-1, 0), (320, 0), (0, -1), (0, 200), (32767, 5), (-32768, 5), (5, 32767),
                     (5, -32768), (256, 256), (-256, 100)):
            m.call('SB_PLOT', hl=word(x), de=word(y), bc=3)
        self.same(m, model)

    def test_fill(self):
        for mode in (0, 1, 2):
            m = Machine(mode)
            rng = random.Random(10 + mode)
            model = m.noise(rng)
            boxes = [(0, 0, model.width, 3), (-5, 190, 30, 30), (model.width - 9, -4, 40, 9),
                     (17, 20, 0, 5), (17, 20, 5, 0), (30, 30, -4, 4), (3, 50, 1, 1)]
            boxes += [(rng.randrange(-20, model.width), rng.randrange(-10, 200),
                       rng.randrange(1, 70), rng.randrange(1, 12)) for _ in range(25)]
            for x, y, w, h in boxes:
                pen = rng.randrange(16)
                m.args(word(x), word(y))
                m.call('SB_FILL', hl=word(w), de=word(h), bc=pen)
                model.fill(x, y, w, h, pen)
                self.same(m, model, 'mode %d, fill %r' % (mode, (x, y, w, h)))

    def test_line(self):
        for mode in (0, 1, 2):
            m = Machine(mode)
            rng = random.Random(20 + mode)
            model = m.noise(rng)
            lines = [(0, 0, model.width - 1, 199), (10, 10, 10, 10), (5, 100, 60, 100),
                     (70, 5, 70, 60), (60, 60, 5, 5), (-10, 50, 30, -10), (40, 190, 90, 230)]
            lines += [tuple(rng.randrange(-30, model.width + 30) if i % 2 == 0
                            else rng.randrange(-20, 220) for i in range(4)) for _ in range(20)]
            # all on the screen, every way: these go from byte to byte
            lines += [(rng.randrange(model.width), rng.randrange(200), rng.randrange(model.width),
                       rng.randrange(200)) for _ in range(30)]
            lines += [(0, 0, model.width - 1, 0), (model.width - 1, 199, 0, 199), (0, 199, 0, 0),
                      (model.width - 1, 0, model.width - 1, 199), (model.width - 1, 0, 0, 199)]
            for x0, y0, x1, y1 in lines:
                pen = rng.randrange(16)
                m.args(word(x0), word(y0))
                m.call('SB_LINE', hl=word(x1), de=word(y1), bc=pen, max_ticks=40_000_000)
                model.line(x0, y0, x1, y1, pen)
                self.same(m, model, 'mode %d, line %r' % (mode, (x0, y0, x1, y1)))

    def test_a_line_on_the_screen_is_quick(self):
        """From byte to byte it is under a third of what a pixel at a time
        takes, which a line with an end off the screen still does."""
        m = Machine(0)
        m.args(0, 0)
        on = m.call('SB_LINE', hl=159, de=99, bc=1).ticks
        m.args(0, 0)
        off = m.call('SB_LINE', hl=160, de=99, bc=1, max_ticks=40_000_000).ticks
        self.assertLess(on, 50_000)
        self.assertGreater(off, 3 * on)


class Pictures(GfxCase):
    PLACES = [(0, 0), (-1, 0), (1, 1), (-9, -5), (300, 190), (-1000, 0), (0, -300), (0, 199),
              (5, 200), (319, 100), (10000, 10000)]

    def blits(self, entry, how, masked):
        for mode in (0, 1, 2):
            m = Machine(mode)
            rng = random.Random(30 + mode)
            model = m.noise(rng)
            per = {0: 2, 1: 4, 2: 8}[mode]
            places = [(x * per // 4, y) for x, y in self.PLACES]
            places += [(rng.randrange(-40, model.width + 10), rng.randrange(-30, 215))
                       for _ in range(40)]
            for x, y in places:
                picture = random_picture(rng, mode, rng.choice((1, 2, 3, 5, 8, 80)),
                                         rng.choice((1, 2, 7, 8, 16, 21)), masked)
                m.poke(PICTURE, picture_bytes(picture))
                m.call(entry, hl=PICTURE, de=word(x), bc=word(y))
                model.blit(picture, x, y, how)
                self.same(m, model, 'mode %d, %s at %r, %dx%d' % ((mode, entry, (x, y)) + picture[:2]))

    def test_blit(self):
        self.blits('SB_BLIT', 'copy', False)

    def test_blitx(self):
        self.blits('SB_BLITX', 'xor', False)

    def test_blitm(self):
        self.blits('SB_BLITM', 'mask', True)

    def test_a_whole_screen_picture(self):
        m = Machine(0)
        rng = random.Random(5)
        picture = random_picture(rng, 0, 80, 200)
        m.poke(0x4000, picture_bytes(picture))
        m.call('SB_BLIT', hl=0x4000, de=0, bc=0)
        model = Screen(0)
        model.blit(picture, 0, 0)
        self.same(m, model)


class Sprites(GfxCase):
    def setUp(self):
        self.m = Machine(0)
        self.rng = random.Random(77)
        self.m.poke(HEAP, [0x00, 0x90])                 # free memory from #9000
        self.m.call('RT_CLEAR_BYTES', hl=RT_SPRITE_TABLE, bc=256)
        self.m.poke(RT_SPRITE_TABLE - 112 + 60, [0])    # s_count: no sprites in use
        self.pictures = {}
        address = 0x6000
        for name, (w, h) in (('a', (2, 8)), ('b', (4, 16)), ('c', (3, 5)), ('big', (6, 30)),
                             ('w16', (16, 9)), ('w17', (17, 7)), ('w30', (30, 12))):
            picture = random_picture(self.rng, 0, w, h, masked=True)
            self.m.poke(address, picture_bytes(picture))
            self.pictures[name] = (address, picture)
            address += 0x400

    def sprite(self, number, name, x, y):
        self.m.args(number)
        self.m.call('SB_SPRITE', hl=self.pictures[name][0], de=word(x), bc=word(y))

    def test_sprites_keep_the_background(self):
        self.dance(('a', 'b', 'c'), 60)

    def test_wide_sprites(self):
        # Up to 16 bytes across a sprite is drawn by a run of instructions,
        # a wider one by loops: both, and the two together.
        self.dance(('w16', 'w17', 'w30', 'a'), 40)

    def dance(self, names, frames):
        m, rng = self.m, self.rng
        background = m.noise(rng)
        on = {}                                         # number -> (name, x, y)
        for frame in range(frames):
            for _ in range(rng.randrange(1, 4)):
                number = rng.randrange(6)
                if rng.random() < 0.15:
                    m.call('SB_SPRITEOFF', hl=number)
                    on.pop(number, None)
                else:
                    name = rng.choice(names)
                    x, y = rng.randrange(-40, 165), rng.randrange(-20, 210)
                    self.sprite(number, name, x, y)
                    on[number] = (name, x, y)
            if m.SCROLLS and frame % 5 == 2:            # the screen moves under them
                across, down = rng.randrange(-3, 4), rng.randrange(-2, 3)
                m.scroll(across, down)
                background.scroll(across, down)
            m.call('SB_SPRITES')
            model = background.copy()
            for number in sorted(on):
                name, x, y = on[number]
                model.blit(self.pictures[name][1], x, y, 'mask')
            self.same(m, model, 'frame %d: %r' % (frame, on))
        for number in list(on):
            m.call('SB_SPRITEOFF', hl=number)
        m.call('SB_SPRITES')
        self.same(m, background, 'all off')

    def test_a_larger_picture_takes_new_room(self):
        m = self.m
        background = m.noise(self.rng)
        for name in ('a', 'big', 'a', 'b'):
            self.sprite(0, name, 40, 60)
            m.call('SB_SPRITES')
            model = background.copy()
            model.blit(self.pictures[name][1], 40, 60, 'mask')
            self.same(m, model, name)
        self.assertEqual(m.word(HEAP), 0x9000 + 2 * 8 + 6 * 30)

    def test_no_memory_no_sprite(self):
        m = self.m
        background = m.noise(self.rng)
        m.poke(HEAP, [0x80, 0xBE])                      # just under the test's stack
        self.sprite(0, 'b', 40, 60)
        m.call('SB_SPRITES')
        self.same(m, background)

    def test_mode_and_cls_forget_what_was_kept(self):
        m = self.m
        m.noise(self.rng)
        self.sprite(0, 'a', 40, 60)
        m.call('SB_SPRITES')
        m.call('SB_CLS')
        fresh = m.noise(self.rng)                       # as if the screen were redrawn
        m.call('SB_SPRITEOFF', hl=0)
        m.call('SB_SPRITES')
        self.same(m, fresh)

    def test_collide(self):
        m = self.m
        boxes = {'a': (4, 8), 'b': (8, 16), 'c': (6, 5)}        # pixels in mode 0
        rng = self.rng
        for _ in range(300):
            first, second = rng.choice('abc'), rng.choice('abc')
            x1, y1 = rng.randrange(0, 40), rng.randrange(0, 40)
            x2, y2 = rng.randrange(0, 40), rng.randrange(0, 40)
            self.sprite(1, first, x1, y1)
            self.sprite(2, second, x2, y2)
            (w1, h1), (w2, h2) = boxes[first], boxes[second]
            overlap = x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1
            self.assertEqual(signed(m.call('SB_COLLIDE', hl=1, de=2).hl), -1 if overlap else 0,
                             (first, x1, y1, second, x2, y2))
        m.call('SB_SPRITEOFF', hl=2)
        self.sprite(1, 'a', 0, 0)
        self.assertEqual(m.call('SB_COLLIDE', hl=1, de=2).hl, 0)
        self.assertEqual(m.call('SB_COLLIDE', hl=2, de=1).hl, 0)


class Tiles(GfxCase):
    TILES, MAP = 0x6000, 0x7000

    def setUp(self):
        self.m = Machine(1)
        self.rng = random.Random(3)
        self.w, self.h = 2, 8
        self.pictures = [random_picture(self.rng, 1, self.w, self.h) for _ in range(6)]
        self.m.poke(self.TILES, b''.join(picture_bytes(p)[2:] for p in self.pictures))
        self.m.call('SB_TILESET', hl=self.TILES, de=self.w, bc=self.h)

    def draw(self, model, column, row, tile):
        if (column + 1) * self.w <= BYTES and (row + 1) * self.h <= LINES:
            model.blit(self.pictures[tile], column * self.w * 4, row * self.h)

    def test_drawmap_tile_mapget(self):
        m, rng = self.m, self.rng
        cols, rows = 40, 25
        cells = [rng.randrange(6) for _ in range(cols * rows)]
        m.poke(self.MAP, bytes(cells))
        model = m.noise(rng)
        m.call('SB_DRAWMAP', hl=self.MAP, de=cols, bc=rows, max_ticks=80_000_000)
        for row in range(rows):
            for column in range(cols):
                self.draw(model, column, row, cells[row * cols + column])
        self.same(m, model, 'drawmap')
        for _ in range(60):
            column, row, tile = rng.randrange(-2, 44), rng.randrange(-2, 28), rng.randrange(6)
            m.call('SB_TILE', hl=word(column), de=word(row), bc=tile)
            if 0 <= column < cols and 0 <= row < rows:
                cells[row * cols + column] = tile
                self.draw(model, column, row, tile)
            self.same(m, model, 'tile %r' % ((column, row, tile),))
        self.assertEqual(list(m.peek(self.MAP, cols * rows)), cells)
        for _ in range(100):
            column, row = rng.randrange(-3, 45), rng.randrange(-3, 30)
            inside = 0 <= column < cols and 0 <= row < rows
            self.assertEqual(m.call('SB_MAPGET', hl=word(column), de=word(row)).hl,
                             cells[row * cols + column] if inside else 0)

    def test_a_small_map_and_tiles_outside_it(self):
        m, rng = self.m, self.rng
        cells = [rng.randrange(6) for _ in range(5 * 3)]
        m.poke(self.MAP, bytes(cells) + b'\xEE' * 8)
        model = m.noise(rng)
        m.call('SB_DRAWMAP', hl=self.MAP, de=5, bc=3)
        for row in range(3):
            for column in range(5):
                self.draw(model, column, row, cells[row * 5 + column])
        m.call('SB_TILE', hl=7, de=4, bc=2)             # on the screen, not in the map
        self.draw(model, 7, 4, 2)
        self.same(m, model)
        self.assertEqual(m.peek(self.MAP, 23), bytes(cells) + b'\xEE' * 8)
        self.assertEqual(m.call('SB_MAPGET', hl=7, de=4).hl, 0)

    def test_tile_with_no_map(self):
        m = Machine(1)
        m.poke(self.TILES, b''.join(picture_bytes(p)[2:] for p in self.pictures))
        m.call('SB_TILESET', hl=self.TILES, de=self.w, bc=self.h)
        model = m.noise(self.rng)
        m.poke(0x0040 + 39, [0, 0])                     # rt_map: none
        m.call('SB_TILE', hl=3, de=2, bc=4)
        self.draw(model, 3, 2, 4)
        self.same(m, model)
        self.assertEqual(m.call('SB_MAPGET', hl=3, de=2).hl, 0)



# --- the same on a screen that SCROLL has moved -------------------------------
#
# Every test above again, with the screen starting somewhere else in its
# memory: so that a row of characters is in two pieces, at another place
# each time.

class Scrolled:
    def setUp(self):
        Machine.SCROLLS = self.SCROLLS
        self.addCleanup(setattr, Machine, 'SCROLLS', ())
        super().setUp()


class ScrolledDrawing(Scrolled, Drawing):
    SCROLLS = ((30, 3),)                # the row in two pieces is the 22nd


class ScrolledPictures(Scrolled, Pictures):
    SCROLLS = ((10, 20), (7, -8))       # the 14th


class ScrolledPicturesBack(Scrolled, Pictures):
    SCROLLS = ((-5, -2),)               # the 3rd, scrolled the other way


class ScrolledSprites(Scrolled, Sprites):
    SCROLLS = ((33, 9),)

    def test_a_larger_picture_takes_new_room(self):
        pass                            # (it counts memory, which is the same)


class ScrolledTiles(Scrolled, Tiles):
    SCROLLS = ((12, 11),)


class Scrolling(GfxCase):
    def test_what_scroll_asks_of_the_firmware(self):
        m = Machine(1)
        for across, down, offset in ((1, 0, 2), (0, 1, 82), (-1, -1, 0), (-1, 0, 0x7FE),
                                     (2, 25, 0x7FE + 4 + 2000 - 0x800), (1000, 1000, None)):
            m.scroll(across, down)
            if offset is not None:
                self.assertEqual(m.offset, offset)
            self.assertEqual(m.word(0x40 + 43), m.offset)

    def test_the_picture_moves(self):
        m = Machine(1)
        model = m.noise(random.Random(4))
        before = [bytes(model.rows[y][x] for x in range(BYTES)) for y in range(LINES)]
        m.scroll(3, 2)
        after = m.screen()
        for y in range(LINES - 16):
            self.assertEqual(bytes(after.rows[y][x] for x in range(BYTES - 6)), before[y + 16][6:], y)

    def test_mode_puts_the_screen_back(self):
        m = Machine(1)
        m.scroll(5, 5)
        m.call('SB_MODE', hl=0)
        self.assertEqual((m.word(0x40 + 43), m.peek(0x40 + 45)[0]), (0, 0))
        m.offset, m.mode = 0, 0
        model = m.noise(random.Random(1))
        m.call('SB_PLOT', hl=159, de=199, bc=5)
        model.plot(159, 199, 5)
        self.same(m, model)



class AcrossTheJoin(GfxCase):
    """Things drawn right over the place where a row of the scrolled screen
    is in two pieces."""

    SCROLLS = ((30, 3), (10, 12), (-5, -2), (0, 13), (77, 0))
    PER = 2                             # pixels in a byte, in mode 0

    def machines(self):
        for across, down in self.SCROLLS:
            m = Machine(0)
            m.scroll(across, down)
            join = 0x800 - m.offset     # the byte of the screen that starts a block
            self.assertLess(join, BYTES * 25)
            yield m, join % BYTES, join // BYTES * 8, random.Random(across * 100 + down)

    def test_fill_and_plot(self):
        for m, column, line, rng in self.machines():
            model = m.noise(rng)
            for x, y, w, h in ((column * 2 - 5, line - 3, 11, 14), (0, line, 160, 8),
                               (column * 2 - 1, line + 7, 2, 1), (column * 2 - 2, line - 1, 3, 3)):
                pen = rng.randrange(1, 16)
                m.args(word(x), word(y))
                m.call('SB_FILL', hl=word(w), de=word(h), bc=pen)
                model.fill(x, y, w, h, pen)
                self.same(m, model, 'fill %r, the join at byte %d of line %d' % ((x, y, w, h), column, line))
            for x in range(column * 2 - 3, column * 2 + 3):
                m.call('SB_PLOT', hl=word(x), de=line + 2, bc=9)
                model.plot(x, line + 2, 9)
            self.same(m, model, 'plot')

    def test_lines(self):
        """Lines that are all on the screen go from byte to byte of it:
        right and left over the join, down and up through its row."""
        for m, column, line, rng in self.machines():
            model = m.noise(rng)
            x = column * 2
            lines = [(x - 9, line + 3, x + 9, line + 3), (x + 9, line + 5, x - 9, line + 5),
                     (x - 7, line - 12, x + 8, line + 19), (x + 8, line + 19, x - 7, line - 12),
                     (x - 1, line - 9, x + 1, line + 17), (0, line + 7, 159, line), (159, 0, 0, 199),
                     (x, 199, x + 3, 0)]
            lines += [(rng.randrange(160), rng.randrange(200), rng.randrange(160), rng.randrange(200))
                      for _ in range(12)]
            for x0, y0, x1, y1 in lines:
                x0, x1 = min(max(x0, 0), 159), min(max(x1, 0), 159)
                y0, y1 = min(max(y0, 0), 199), min(max(y1, 0), 199)
                pen = rng.randrange(1, 16)
                m.args(word(x0), word(y0))
                m.call('SB_LINE', hl=word(x1), de=word(y1), bc=pen, max_ticks=40_000_000)
                model.line(x0, y0, x1, y1, pen)
                self.same(m, model, 'line %r, the join at byte %d of line %d' % ((x0, y0, x1, y1), column, line))

    def test_pictures(self):
        for m, column, line, rng in self.machines():
            model = m.noise(rng)
            for entry, how, masked in (('SB_BLIT', 'copy', False), ('SB_BLITX', 'xor', False),
                                       ('SB_BLITM', 'mask', True)):
                for width, height in ((2, 5), (3, 20), (7, 9), (20, 3), (80, 30)):
                    picture = random_picture(rng, 0, width, height, masked)
                    m.poke(PICTURE, picture_bytes(picture))
                    # over the join, and just to the left and to the right of it
                    for back in sorted({0, 1, width // 2, width - 1, width}):
                        x, y = (column - back) * self.PER, line - height // 2
                        m.call(entry, hl=PICTURE, de=word(x), bc=word(y))
                        model.blit(picture, x, y, how)
                        self.same(m, model, '%s %dx%d at %r' % (entry, width, height, (x, y)))

    def test_sprites(self):
        for m, column, line, rng in self.machines():
            m.poke(HEAP, [0x00, 0x90])
            m.call('RT_CLEAR_BYTES', hl=RT_SPRITE_TABLE, bc=256)
            m.poke(0x1D90 + 60, [0])
            pictures = []
            for number, (width, height) in enumerate(((2, 8), (4, 16), (16, 9), (17, 7), (30, 12))):
                picture = random_picture(rng, 0, width, height, masked=True)
                m.poke(0x6000 + number * 0x400, picture_bytes(picture))
                pictures.append(picture)
            background = m.noise(rng)
            for step in range(6):
                model = background.copy()
                for number, picture in enumerate(pictures):
                    x = (column - 1 - (step * (number + 1)) % picture[0]) * self.PER
                    y = line - 2 - step
                    m.args(number)
                    m.call('SB_SPRITE', hl=0x6000 + number * 0x400, de=word(x), bc=word(y))
                    model.blit(picture, x, y, 'mask')
                m.call('SB_SPRITES')
                self.same(m, model, 'step %d, the join at byte %d of line %d' % (step, column, line))
            for number in range(len(pictures)):
                m.call('SB_SPRITEOFF', hl=number)
            m.call('SB_SPRITES')
            self.same(m, background, 'all off')

    def test_tiles(self):
        for m, column, line, rng in self.machines():
            width, height = 5, 6
            pictures = [random_picture(rng, 0, width, height) for _ in range(3)]
            m.poke(0x6000, b''.join(picture_bytes(p)[2:] for p in pictures))
            m.call('SB_TILESET', hl=0x6000, de=width, bc=height)
            model = m.noise(rng)
            for tile_column in range(BYTES // width):
                for tile_row in range(max(line // height - 2, 0), min(line // height + 3, 33)):
                    tile = rng.randrange(3)
                    m.call('SB_TILE', hl=tile_column, de=tile_row, bc=tile)
                    model.blit(pictures[tile], tile_column * width * self.PER, tile_row * height)
            self.same(m, model, 'the join at byte %d of line %d' % (column, line))


if __name__ == '__main__':
    unittest.main()
