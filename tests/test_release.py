"""build/superbasic.dsk, the disc that is given out: what is on it is what
the sources make, it starts where it should, and it fits a real disc."""
import os
import unittest

from common import ROOT, RUNTIME, runtime_entries
import dskread
from sbcompiler import compile_source

BUILD = os.path.join(ROOT, 'build')
PROGRAM = 0x2400
RUNTIME_AT = 0x0100

# On the disc: the file it is made from, where it loads (None: a text).
SYSTEM = {'SB.BIN': ('ide/loader.bin', 0x8000), 'SBRT.BIN': ('runtime/runtime.bin', 0x0100),
          'SBED.BIN': ('ide/ide.bin', 0x4000), 'SBCP.BIN': ('compiler/compiler.bin', 0x4000)}
TEXTS = {'FIRST.SB': 'examples/first.sb', 'STARCAT.SB': 'examples/starcatch.sb',
         'GLIMMER.SB': 'examples/glimmer.sb', 'STYPE.SB': 'examples/stype.sb', 'M1DEMO.SB': 'examples/m1demo.sb',
         'PROCS.SB': 'examples/procs.sb', 'SOUND.SB': 'examples/sound.sb',
         'SCROLL.SB': 'examples/scroll.sb', 'DRIFT.SB': 'examples/drift.sb',
         'INCBIN.SB': 'tests/programs/incbin.sb',
         'BENCH.SB': 'bench/bench.sb', 'BENCH.BAS': 'bench/bench.bas'}
GAMES = {'STARCAT.BIN': 'examples/starcatch.sb', 'GLIMMER.BIN': 'examples/glimmer.sb',
         'STYPE.BIN': 'examples/stype.sb'}
OTHERS = {'SHAPE.BIN': 'tests/programs/SHAPE.BIN'}


def read(*path):
    with open(os.path.join(ROOT, *path), 'rb') as f:
        return f.read()


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = read('build', 'superbasic.dsk')
        cls.files = dskread.files(cls.image)

    def test_what_is_on_it(self):
        self.assertEqual(set(self.files), set(SYSTEM) | set(TEXTS) | set(GAMES) | set(OTHERS))

    def test_every_example_is_on_it(self):
        examples = {name for name in os.listdir(os.path.join(ROOT, 'examples')) if name.endswith('.sb')}
        self.assertEqual(examples, {os.path.basename(path) for path in TEXTS.values()
                                    if path.startswith('examples/')})

    def test_the_system(self):
        for name, (path, at) in SYSTEM.items():
            data, load, entry = dskread.content(self.image, name)
            self.assertEqual(data, read('build', path), name)
            self.assertEqual((load, entry), (at, at), name)

    def test_the_texts(self):
        """Line by line what the source has, each line ending in CR LF."""
        for name, path in TEXTS.items():
            data, load, _ = dskread.content(self.image, name)
            self.assertIsNone(load, name)
            lines = data.rstrip(b'\x1a\x00').split(b'\r\n')
            self.assertEqual(lines.pop(), b'', name)
            self.assertEqual(lines, read(path).splitlines(), name)

    def test_the_games(self):
        """The runtime from &0100 and the program from &2400, with none of
        the checks: what f9 writes."""
        runtime = read('build', 'runtime', 'runtime.bin')
        for name, path in GAMES.items():
            data, load, entry = dskread.content(self.image, name)
            self.assertEqual((load, entry), (RUNTIME_AT, RUNTIME_AT), name)
            program = compile_source(read(path).decode(), runtime_entries()).code
            self.assertEqual(data[:len(runtime)], runtime, name)
            self.assertEqual(data[PROGRAM - RUNTIME_AT:], bytes(program), name)

    def test_the_other_files(self):
        for name, path in OTHERS.items():
            self.assertEqual(dskread.content(self.image, name)[0], read(path), name)

    def test_it_fits_a_real_disc(self):
        blocks = [number for used in self.files.values() for number in used]
        self.assertEqual(len(blocks), len(set(blocks)))             # no block belongs to two files
        self.assertTrue(all(dskread.DIRECTORY <= number < dskread.BLOCKS for number in blocks))
        self.assertGreaterEqual(dskread.free(self.image), 16)       # room to work on it
        manual = read('docs', 'MANUAL.md').decode()
        self.assertIn('The disc has %dK free' % dskread.free(self.image), manual)

    def test_the_editors_disc_is_part_of_it(self):
        ide = read('build', 'sbide.dsk')
        for name in dskread.files(ide):
            self.assertEqual(dskread.content(ide, name), dskread.content(self.image, name), name)


if __name__ == '__main__':
    unittest.main()
