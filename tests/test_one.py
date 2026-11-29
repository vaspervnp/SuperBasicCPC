"""build/sbone.dsk: the three discs on one, as far as one disc goes. What is
on it is what is on the disc it comes from, byte for byte; what is left
off is what the documents say, and for the reason they give."""
import os
import unittest

from common import ROOT
import dskread

# On the one disc: from which of the three.
SYSTEM = ('SB.BIN', 'SBRT.BIN', 'SBED.BIN', 'SBCP.BIN')
FROM = {'superbasic': SYSTEM + ('STARCAT.SB', 'M1DEMO.SB', 'PROCS.SB', 'SOUND.SB', 'SCROLL.SB', 'GLIMMER.SB',
                                'STYPE.SB', 'FIRST.SB', 'DRIFT.SB', 'INCBIN.SB', 'SHAPE.BIN', 'BENCH.SB'),
        'sbtrack': ('TRACKER.BIN', 'PLAYMUS.SB', 'DEMO.MUS'),
        'sbsprite': ('SPRITES.BIN', 'SHOW.SB', 'DEMO.SPR', 'DEMO.TIL', 'DEMO.MAP')}
MENU = 'DISC.BAS'                       # made for this disc: it asks which of the three programs to start
# Left on its own disc: the texts of the two programs, and what f9 builds of a text.
LEFT = {'TRACKER.SB', 'SPRITES.SB', 'STARCAT.BIN', 'GLIMMER.BIN', 'STYPE.BIN', 'PLAYMUS.BIN', 'SHOW.BIN',
        'BENCH.BAS'}
ROOM = dskread.BLOCKS - dskread.DIRECTORY


def read(*path):
    with open(os.path.join(ROOT, *path), 'rb') as f:
        return f.read()


def kilobytes(blocks):
    return sum(len(used) for used in blocks.values())


class One(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = read('build', 'sbone.dsk')
        cls.files = dskread.files(cls.image)
        cls.discs = {name: read('build', name + '.dsk') for name in FROM}

    def test_what_is_on_it(self):
        self.assertEqual(set(self.files), {name for names in FROM.values() for name in names} | {MENU})

    def test_every_file_is_the_one_of_its_disc(self):
        for disc, names in FROM.items():
            for name in names:
                self.assertEqual(dskread.content(self.image, name), dskread.content(self.discs[disc], name), name)

    def test_the_three_programs_start(self):
        """RUN"SB, RUN"TRACKER and RUN"SPRITES: files with a header, loaded and entered where they should be."""
        self.assertEqual(dskread.content(self.image, 'SB.BIN')[1:], (0x8000, 0x8000))
        for name in ('TRACKER.BIN', 'SPRITES.BIN'):
            data, load, entry = dskread.content(self.image, name)
            self.assertEqual(load, 0x0100, name)
            self.assertTrue(0x0100 < entry < 0x0100 + len(data), name)

    def test_what_is_left_off_and_why(self):
        everything = {name for image in self.discs.values() for name in dskread.files(image)}
        self.assertEqual(everything - set(self.files), LEFT)
        self.assertEqual(set(self.files) - everything, {MENU})
        # Every text, tune, picture and map of the three discs is here but the texts of the two programs...
        kept = {name for name in everything if name.rsplit('.', 1)[1] in ('SB', 'MUS', 'SPR', 'TIL', 'MAP', 'PIC')}
        self.assertEqual(kept - set(self.files), {'TRACKER.SB', 'SPRITES.SB'})
        # ... because with them the disc would be full and over: 196K of 178.
        size = {name: len(blocks) for image in self.discs.values() for name, blocks in dskread.files(image).items()}
        self.assertEqual(kilobytes(self.files) + size['TRACKER.SB'] + size['SPRITES.SB'], 196)
        self.assertGreaterEqual(kilobytes(self.files) + size['TRACKER.SB'], ROOM - 4)     # with one of them: 4K to work in
        self.assertEqual(sum(size.values()), 249)

    def test_the_menu(self):
        """RUN"DISC: a program for Locomotive BASIC as text, each line ending in CR LF, that runs one of
        the three by the name it has on this disc."""
        import re
        data, load, entry = dskread.content(self.image, MENU)
        self.assertIsNone(load)
        lines = data.rstrip(b'\x1a\x00').decode('latin-1').split('\r\n')
        self.assertEqual(lines.pop(), '')
        self.assertEqual(lines, read('disc', 'disc.bas').decode('latin-1').splitlines())
        numbers = [int(line.split()[0]) for line in lines]
        self.assertEqual(numbers, sorted(set(numbers)))
        started = {key: name for key, name in re.findall(r'IF a\$="(\d)" THEN CLS:RUN"(\w+)"', '\n'.join(lines))}
        self.assertEqual(started, {'1': 'SB', '2': 'TRACKER', '3': 'SPRITES'})
        for name in started.values():
            self.assertIn(name + '.BIN', self.files)
        for line in lines:                                          # what it prints fits the 40 columns of mode 1
            for column, text in re.findall(r'LOCATE (\d+),\d+:PRINT "([^"]*)"', line):
                self.assertLessEqual(int(column) + len(text) - 1, 40, line)
        self.assertTrue(all(target in numbers for target in map(int, re.findall(r'(?:THEN|GOTO) (\d+)', data.decode('latin-1')))))

    def test_it_fits_a_real_disc_with_room_to_work(self):
        blocks = [number for used in self.files.values() for number in used]
        self.assertEqual(len(blocks), len(set(blocks)))
        self.assertTrue(all(dskread.DIRECTORY <= number < dskread.BLOCKS for number in blocks))
        self.assertLessEqual(sum(1 for _ in dskread.entries(self.image)), 64)
        free = dskread.free(self.image)
        self.assertGreaterEqual(free, 20)
        for document in ('README.md', os.path.join('docs', 'MANUAL.md')):
            self.assertIn('%dK free' % free, read(document).decode(), document)


if __name__ == '__main__':
    unittest.main()
