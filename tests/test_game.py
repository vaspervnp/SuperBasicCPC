"""The game library from compiled programs: what ends up on the screen,
what the keyboard gives, what goes to the sound chip."""
import unittest

from common import Computer, runtime_entries
from sbcompiler import compile_source
from screen import PIXELS, Screen, encode


def picture(mode, rows, masked=False):
    """A picture from rows of pens, a dot being pen 0 or a hole: built here
    from the pens, not by the compiler."""
    per = PIXELS[mode]
    out = []
    for row in rows:
        data = bytearray()
        for start in range(0, len(row), per):
            cells = row[start:start + per]
            pens = [0 if c == '.' else int(c, 16) for c in cells]
            if masked:
                top = {0: 15, 1: 3, 2: 1}[mode]
                data += bytes([encode(mode, [top if c == '.' else 0 for c in cells]),
                               encode(mode, pens)])
            else:
                data.append(encode(mode, pens))
        out.append(data)
    return len(rows[0]) // per, len(rows), out


def run(source, prepare=None):
    computer = Computer()
    if prepare:
        prepare(computer)
    lines = computer.run(compile_source(source, runtime_entries()).code)
    return computer, lines[:-1]


SHIP = ['..1111..', '.122221.', '12233221', '.1....1.']
ROCK = ['3333', '3223', '3333']
BRICK = ['11112222', '33330000', '12301230', '32103210', '11112222', '33330000',
         '12301230', '32103210']


def source_rows(keyword, mode, rows):
    return '\n'.join('%s %d, "%s"' % (keyword, mode, row) for row in rows)


class Drawing(unittest.TestCase):
    def test_points_lines_boxes_pictures(self):
        computer, _ = run('''
mode 1
fill 10, 20, 50, 30, 2
plot 5, 5, 3 : plot 319, 199, 1 : plot 320, 0, 1
line 0, 0, 100, 60, 1
x = 40 : y! = 100.5
blit @brick, x, y!
blitm @ship, x + 4, y! + 2
blitx @brick, 200, 50 : blitx @brick, 200, 50 : blitx @brick, 240, 50
blit @brick, -4, 196
end
:brick bytes 2, 8
%s
:ship bytes 2, 4
%s
''' % (source_rows('pixels', 1, BRICK), source_rows('pixelsm', 1, SHIP)))
        model = Screen(1)
        brick, ship = picture(1, BRICK), picture(1, SHIP, masked=True)
        model.fill(10, 20, 50, 30, 2)
        model.plot(5, 5, 3)
        model.plot(319, 199, 1)
        model.line(0, 0, 100, 60, 1)
        model.blit(brick, 40, 100)
        model.blit(ship, 44, 102, 'mask')
        model.blit(brick, 240, 50, 'xor')
        model.blit(brick, -4, 196)
        self.assertEqual(Screen.of(computer, 1).differences(model), [])

    def test_modes_0_and_2(self):
        for mode, width in ((0, 160), (2, 640)):
            rows = ['1F3.5.7.'] if mode == 0 else ['1.11..1.']
            computer, _ = run('''
mode %d
fill 3, 3, 21, 5, 1
line %d, 0, 0, 199, 1
blit @p, 16, 50
end
:p bytes %d, 1
pixels %d, "%s"
''' % (mode, width - 1, 4 if mode == 0 else 1, mode, rows[0]))
            model = Screen(mode)
            model.fill(3, 3, 21, 5, 1)
            model.line(width - 1, 0, 0, 199, 1)
            model.blit(picture(mode, rows), 16, 50)
            self.assertEqual(Screen.of(computer, mode).differences(model), [], mode)


class SpritesAndTiles(unittest.TestCase):
    def test_sprites_over_a_map(self):
        computer, lines = run('''
mode 1
tileset @tiles, 2, 8
drawmap @level, 4, 3
tile 5, 1, 1
sprite 0, @ship, 20, 10
sprite 1, @ship, 24, 12
sprite 2, @ship, 100, 100
sprites
print collide(0, 1); " "; collide(0, 2); " "; mapget(1, 2); " "; mapget(5, 1); " "; mapget(9, 9)
sprite 0, @ship, 60, 4
spriteoff 1
x! = 100
for i = 1 to 8 : x! = x! + 0.5 : sprite 2, @ship, x!, 100 : frame : sprites : next
tile 2, 0, 0
print mapget(2, 0)
end
:tiles
%s
%s
:level bytes 0, 1, 0, 1,  1, 1, 1, 1,  0, 0, 1, 0
:ship bytes 2, 4
%s
''' % (source_rows('pixels', 1, ['........'] * 8), source_rows('pixels', 1, BRICK),
       source_rows('pixelsm', 1, SHIP)))
        self.assertEqual(lines, ['-1 0 0 0 0', '0'])
        model = Screen(1)
        blank, brick = picture(1, ['........'] * 8), picture(1, BRICK)
        ship = picture(1, SHIP, masked=True)
        cells = [0, 1, 0, 1, 1, 1, 1, 1, 0, 0, 1, 0]
        for row in range(3):
            for column in range(4):
                model.blit(brick if cells[row * 4 + column] else blank, column * 8, row * 8)
        model.blit(brick, 5 * 8, 8)
        model.blit(ship, 60, 4, 'mask')
        model.blit(ship, 104, 100, 'mask')
        model.blit(blank, 16, 0)
        self.assertEqual(Screen.of(computer, 1).differences(model), [])
        self.assertEqual(computer.frames, 8)


class Input(unittest.TestCase):
    PROGRAM = '''
print key(KEY_SPACE); " "; key(KEY_ESC); " "; joy(0); " "; joy(1)
if joy(0) and JOY_FIRE then print "fire"
if joy(0) and JOY_LEFT then print "left"
if key(KEY_O) or key(KEY_P) then print "o or p"
a$ = inkey$ : b$ = inkey$ : c$ = inkey$
print a$; b$; len(c$)
'''

    def test_nothing_pressed(self):
        _, lines = run(self.PROGRAM)
        self.assertEqual(lines, ['0 0 0 0', '0'])

    def test_keys_and_joystick(self):
        def prepare(computer):
            computer.keys = {47, 27}                    # space, P
            computer.joysticks = [0x24, 0x01]           # fire and left; up
            computer.typed = [ord('h'), ord('i')]
        _, lines = run(self.PROGRAM, prepare)
        self.assertEqual(lines, ['-1 0 36 1', 'fire', 'left', 'o or p', 'hi0'])


class Sound(unittest.TestCase):
    def test_registers(self):
        computer, _ = run('''
sound 1, 284, 12
sound 2, &123, 15
sound 3, 100, 31
sound 1, 0, 10
sound 4, 100, 10
''')
        start = [(7, 0x38), (8, 0), (9, 0), (10, 0)]
        self.assertEqual(computer.sound[:4], start)             # the runtime starting
        self.assertEqual(computer.sound[4:-4], [
            (0, 284 & 255), (1, 284 >> 8), (8, 12),
            (2, 0x23), (3, 0x01), (9, 15),
            (4, 100), (5, 0), (10, 15),                         # volume cut to 15
            (0, 0), (1, 0), (8, 0),                             # no period: silence
        ])
        self.assertEqual(computer.sound[-4:], start)            # and ending

    def test_a_sound_for_some_frames(self):
        computer = Computer()
        seen = {}
        computer.on_frame = lambda frame: seen.__setitem__(frame, len(computer.sound))
        computer.run(compile_source('''
sound 1, 200, 10, 3
sound 2, 300, 9
for i = 1 to 5 : frame : next
''', runtime_entries()).code)
        writes = computer.sound[4:-4]
        self.assertEqual(writes, [(0, 200), (1, 0), (8, 10), (2, 300 & 255), (3, 1), (9, 9),
                                  (8, 0)])                      # channel 1 falls silent, 2 goes on
        # The silence came with the third frame.
        self.assertEqual(seen[3] - 4, 6)
        self.assertEqual(seen[4] - 4, 7)


if __name__ == '__main__':
    unittest.main()
