"""tools/sbpic.py: an image becomes the bytes the runtime draws."""
import os
import random
import tempfile
import unittest

import sbpic
from common import runtime_entries
from sbcompiler import compile_source
from screen import PENS, PIXELS, encode

try:
    from PIL import Image
except ImportError:
    Image = None


def image_of(rows, inks, holes=()):
    """An RGBA image with a pixel of each pen's colour; holes are clear."""
    image = Image.new('RGBA', (len(rows[0]), len(rows)))
    for y, row in enumerate(rows):
        for x, pen in enumerate(row):
            alpha = 0 if (x, y) in holes else 255
            image.putpixel((x, y), sbpic.colour_rgb(inks[pen]) + (alpha,))
    return image


@unittest.skipUnless(Image, 'Pillow is not installed')
class Pictures(unittest.TestCase):
    INKS = [0, 26, 24, 6, 15, 2, 20, 13, 9, 18, 1, 3, 4, 5, 7, 8]

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def path(self, name):
        return os.path.join(self.folder.name, name)

    def save(self, name, rows, inks, holes=()):
        image_of(rows, inks, holes).save(self.path(name))
        return self.path(name)

    def compiles_to(self, text, data):
        """The text, as the last thing of a program, compiles to the data
        (the three bytes after it are the program's own end)."""
        code = compile_source('end\n' + text, runtime_entries(), self.folder.name).code
        self.assertEqual(code[-len(data) - 3:-3], data)

    def test_a_plain_picture_in_every_mode(self):
        rng = random.Random(3)
        for mode in (0, 1, 2):
            inks = self.INKS[:PENS[mode]]
            width, height = 6 * PIXELS[mode], 9
            rows = [[rng.randrange(PENS[mode]) for _ in range(width)] for _ in range(height)]
            pens, found = sbpic.to_pens(sbpic.read_image(self.save('p.png', rows, inks)), mode, inks)
            self.assertEqual(pens, rows)
            expected = bytes([6, height]) + bytes(
                encode(mode, row[x:x + PIXELS[mode]]) for row in rows
                for x in range(0, width, PIXELS[mode]))
            self.assertEqual(sbpic.as_bytes(pens, mode), expected)
            text = sbpic.as_text(pens, mode, name='p')
            self.compiles_to(text, expected)

    def test_a_masked_picture_has_holes(self):
        rows = [[1, 2, 3, 1], [2, 2, 1, 1]]
        holes = {(0, 0), (3, 1)}
        path = self.save('m.png', rows, self.INKS, holes)
        pens, _ = sbpic.to_pens(sbpic.read_image(path), 0, self.INKS)
        self.assertEqual(pens[0][0], sbpic.HOLE)
        text = sbpic.as_text(pens, 0, masked=True, name='m')
        self.assertIn(':m bytes 2, 2\npixelsm 0, ".231"\npixelsm 0, "221."\n', text)
        data = sbpic.as_bytes(pens, 0, masked=True)
        self.compiles_to(text, data)
        # The first byte of the first row keeps the left pixel of the screen.
        self.assertEqual(data[2], encode(0, [15, 0]))
        self.assertEqual(data[3], encode(0, [0, 2]))

    def test_pens_in_the_order_the_colours_appear(self):
        # No inks given: black is pen 0, the others as they come.
        image = Image.new('RGB', (4, 1))
        for x, rgb in enumerate([(250, 250, 10), (0, 0, 0), (250, 250, 10), (10, 120, 250)]):
            image.putpixel((x, 0), rgb)
        image.save(self.path('c.png'))
        pens, found = sbpic.to_pens(sbpic.read_image(self.path('c.png')), 1)
        self.assertEqual(pens, [[1, 0, 1, 2]])
        self.assertEqual(found, [0, 24, 11])

    def test_too_many_colours(self):
        rows = [[0, 1, 2, 3, 4, 5, 6, 7]]
        path = self.save('many.png', rows, self.INKS)
        with self.assertRaises(sbpic.PictureError):
            sbpic.to_pens(sbpic.read_image(path), 1)

    def test_a_width_is_filled_out_to_whole_bytes(self):
        rows = [[1, 1, 1]]
        pens, _ = sbpic.to_pens(sbpic.read_image(self.save('w.png', rows, self.INKS)), 1, self.INKS[:4])
        self.assertIn(':w bytes 1, 1\npixels 1, "111."\n', sbpic.as_text(pens, 1, name='w'))

    def test_tiles(self):
        rng = random.Random(4)
        rows = [[rng.randrange(4) for _ in range(16)] for _ in range(16)]     # 2 by 2 tiles of 8 by 8
        pens, _ = sbpic.to_pens(sbpic.read_image(self.save('t.png', rows, self.INKS)), 1, self.INKS[:4])
        data = sbpic.as_bytes(pens, 1, tile=(8, 8))
        self.assertEqual(len(data), 4 * 2 * 8)
        # The second tile is the top right corner.
        self.assertEqual(data[16:18], bytes(encode(1, rows[0][x:x + 4]) for x in (8, 12)))
        text = sbpic.as_text(pens, 1, name='t', tile=(8, 8))
        self.compiles_to(text, data)
        with self.assertRaises(sbpic.PictureError):
            sbpic.as_bytes(pens, 1, tile=(6, 8))

    def test_command_line(self):
        rows = [[1, 2], [2, 1]]
        path = self.save('Ship One.png', rows, self.INKS)
        sbpic.main([path, '--inks', '0,26,24', '-o', self.path('ship.sb')])
        with open(self.path('ship.sb')) as f:
            text = f.read()
        self.assertIn(':ship_one bytes 1, 2\npixels 0, "12"\npixels 0, "21"\n', text)
        self.assertIn("' ink 0,0 : ink 1,26 : ink 2,24", text)
        sbpic.main([path, '--inks', '0,26,24', '--masked', '-o', self.path('ship.bin')])
        with open(self.path('ship.bin'), 'rb') as f:
            self.assertEqual(f.read(), sbpic.as_bytes(rows, 0, masked=True))


if __name__ == '__main__':
    unittest.main()
