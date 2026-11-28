"""The file of a program built to disc (tools/sbpack.py, and
src/compiler/pack.asm for the editor's f9): the parts of the runtime the
program can reach, the program, and what puts them in their places."""
import glob
import os
import unittest

from common import HALT, PROGRAM_START, ROOT, RUNTIME, RUNTIME_START, Computer, runtime_entries
from ide import F3, F9, LOOK, RETURN
from native import Native
import sbpack
import sbparts
from sbcompiler import compile_source

STATUS = 24
OPTIONAL = ['random', 'fixed', 'blit', 'sprites', 'tiles', 'input', 'sound', 'files', 'bank']


def source(path):
    with open(os.path.join(ROOT, path), encoding='latin-1') as f:
        return f.read()


def compiled(path):
    return bytes(compile_source(source(path), runtime_entries(), os.path.join(ROOT, os.path.dirname(path))).code)


class Parts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts = sbpack.load_parts(os.path.dirname(RUNTIME))
        with open(RUNTIME + '.bin', 'rb') as f:
            cls.runtime = f.read()

    def test_the_parts_are_the_runtime(self):
        """One after the other from #0100 to its end; what build/ has is
        what the sources give now."""
        parts = self.parts['parts']
        self.assertEqual(parts[0][1], RUNTIME_START)
        self.assertEqual(parts[-1][2], RUNTIME_START + len(self.runtime))
        for (_, _, end, _), (_, start, _, _) in zip(parts, parts[1:]):
            self.assertEqual(end, start)
        self.assertEqual([name for name, _, _, bit in parts if bit], OPTIONAL)
        self.assertEqual(sbparts.analyse(os.path.dirname(RUNTIME)), self.parts)
        # A part with no bit is always there: 3.3K of the 7.2K.
        always = sum(end - start for _, start, end, bit in parts if not bit)
        self.assertLess(always, 3400)

    def test_the_jumps_that_may_be_ret(self):
        for address, bit in self.parts['jumps']:
            self.assertEqual(self.runtime[address - RUNTIME_START], 0xC3)
            target = int.from_bytes(self.runtime[address - RUNTIME_START + 1:address - RUNTIME_START + 3], 'little')
            (name,) = [name for name, start, end, _ in self.parts['parts'] if start <= target < end]
            self.assertEqual([b for n, _, _, b in self.parts['parts'] if n == name], [bit])

    def test_what_each_program_keeps(self):
        for path, wanted in (('examples/procs.sb', []), ('bench/bench.sb', []),
                             ('examples/m1demo.sb', ['random']),
                             ('examples/sound.sb', ['input', 'sound']),
                             ('examples/starcatch.sb', ['random', 'fixed', 'blit', 'sprites', 'tiles', 'input', 'sound']),
                             ('examples/drift.sb', ['fixed', 'blit', 'sprites', 'input', 'bank'])):
            kept = sbpack.kept(self.parts, compiled(path))
            self.assertEqual([name for name in kept if name in OPTIONAL], wanted, path)

    def test_every_program_starts_from_its_file(self):
        """Loaded where RUN" loads it, into memory with nothing in it: the
        start puts every kept part and the program where they belong, and
        makes a RET of a jump into a part that is not there."""
        paths = sorted(glob.glob(os.path.join(ROOT, 'examples', '*.sb'))) + [os.path.join(ROOT, 'bench', 'bench.sb')]
        for path in paths:
            program = compiled(os.path.relpath(path, ROOT))
            data, entry = sbpack.pack(self.runtime, program, self.parts)
            mask = sbpack.used(program, self.parts)
            whole = PROGRAM_START - RUNTIME_START + len(program)
            self.assertLess(len(data), whole - 1700, path)                  # the room between the two, at the least
            self.assertEqual(entry, RUNTIME_START + len(data) - sbpack.START_SIZE - sbpack.MOVER_SIZE
                             - 4 * (len(sbpack.pieces(self.parts, mask)) + 2), path)
            computer = Computer()
            computer.load_built(data, entry)
            image = bytearray(self.runtime)
            for address, bit in self.parts['jumps']:
                if not bit & mask:
                    image[address - RUNTIME_START] = 0xC9
            for name, start, end, bit in self.parts['parts']:
                if not bit or bit & mask:
                    self.assertEqual(computer.peek(start, end - start),
                                     bytes(image[start - RUNTIME_START:end - RUNTIME_START]), (path, name))
            self.assertEqual(computer.peek(PROGRAM_START, len(program)), program, path)

    def test_a_program_runs_without_the_parts_it_has_not_got(self):
        """Every part that is not kept is HALTs: the program must not get
        there, not at its start, not at a frame, not at its end."""
        for text, wanted in (('for i = 1 to 3\nprint i * 7\nframe\nnext\nmode 1\ncls\nprint "done"\n',
                              ['7', '14', '21', 'done']),
                             ('print sin(64, 100); rnd(1)\nsound 1, 200, 5\nframe\nframe\nprint "ok"\n',
                              ['1000', 'ok'])):
            program = bytes(compile_source(text, runtime_entries()).code)
            computer = Computer()
            computer.load_packed(program)
            dropped = [name for name, start, _, _ in self.parts['parts'] if computer.peek(start)[0] == HALT]
            self.assertEqual(dropped, [name for name in OPTIONAL if name not in sbpack.kept(self.parts, program)])
            self.assertGreaterEqual(len(dropped), 5)
            from common import DONE
            computer.call('SB_RUN', hl=computer.TOP, de=DONE, max_ticks=20_000_000)
            self.assertEqual(computer.printed().split('\r\n')[:-1], wanted)

    def test_a_word_that_only_looks_like_a_call_costs_a_part(self):
        sound = self.parts['entries'].index(next(m for m in self.parts['entries'] if m == 0x40))
        address = RUNTIME_START + 3 * sound
        program = bytes([0x21, address & 255, address >> 8, 0xC9])         # ld hl,that number
        self.assertIn('sound', sbpack.kept(self.parts, program))
        self.assertNotIn('sound', sbpack.kept(self.parts, bytes([0x21, (address + 1) & 255, address >> 8, 0xC9])))


class Editor(unittest.TestCase):
    """f9 writes the same file, and leaves the memory as it found it."""

    def built(self, lines, name):
        with open(RUNTIME + '.bin', 'rb') as f:
            runtime = f.read()
        parts = sbpack.load_parts(os.path.dirname(RUNTIME))
        ide = Native()
        ide.put_file('GAME.SB', lines)
        ide.type(F3, 'game.sb', RETURN)
        before = ide.peek(RUNTIME_START, len(runtime))
        ide.type(F9, 'game', RETURN, LOOK)
        self.assertEqual(ide.page, 0xC4)
        program = bytes(compile_source('\n'.join(lines) + '\n', runtime_entries()).code)
        want, entry = sbpack.pack(runtime, program, parts)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Built: %d bytes' % len(want), name)
        built = ide.files['GAME.BIN']
        self.assertEqual((len(built), ide.entry), (len(want), entry), name)
        different = [at for at in range(len(want)) if built[at] != want[at]]
        self.assertLess(len(different), 8, (name, different))               # what the runtime writes in itself
        self.assertEqual(ide.peek(RUNTIME_START, len(runtime)), before, name)
        ide.select(0xC0)                        # base memory, under the window too
        there = ide.peek(PROGRAM_START, len(program))
        ide.select(0xC4)
        self.assertEqual(there, program, name)
        return ide, program

    def test_the_games(self):
        """Programs that reach under the window where the compiler is, and
        runs of parts longer than the room there is to move them in."""
        for name in ('glimmer', 'stype'):
            ide, _ = self.built(source('examples/%s.sb' % name).splitlines(), name)
            self.assertEqual(ide.page, 0xC4)
            ide.type('x', LOOK)                                             # the editor goes on
            self.assertTrue(ide.looks[-1][0].startswith('x'), name)

    def test_a_long_program_with_none_of_the_parts(self):
        """Everything that can be left out is, and 20K of program moves
        each time."""
        lines = ['x = %d : y = x * 3 + %d : print x; y' % (number, number) for number in range(700)]
        _, program = self.built(lines, 'long')
        self.assertGreater(len(program), 0x5000)


if __name__ == '__main__':
    unittest.main()
