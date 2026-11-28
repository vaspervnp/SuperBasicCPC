"""Whole programs: compiled by tools/sbcompiler.py, run in a Z80 emulator.

Every tests/programs/*.sb says what it must print in the lines that begin
with '= at its top.
"""
import glob
import os
import unittest

from common import ROOT, Computer, runtime_entries
from sbcompiler import CompileError, compile_source

PROGRAMS = os.path.join(ROOT, 'tests', 'programs')


def expected_of(source):
    return [line[3:] for line in source.splitlines() if line.startswith("'= ")]


def run(source, directory=PROGRAMS):
    program = compile_source(source, runtime_entries(), directory)
    computer = Computer()
    lines = computer.run(program.code)
    assert lines[-1] == '', 'the program left a line unfinished: %r' % lines[-1]
    return lines[:-1]


class Programs(unittest.TestCase):
    pass


def add(path):
    name = os.path.splitext(os.path.basename(path))[0]

    def test(self):
        with open(path, encoding='latin-1') as f:
            source = f.read()
        self.assertEqual(run(source), expected_of(source))
    setattr(Programs, 'test_' + name, test)


for program_path in sorted(glob.glob(os.path.join(PROGRAMS, '*.sb'))):
    add(program_path)


class Errors(unittest.TestCase):
    """The compiler names the error, the line and the column."""

    CASES = [
        # source, error number, line, column
        ('x = ', 1, 1, 4),
        ('print 1 2', 1, 1, 9),
        ('x = 1 +* 2', 1, 1, 8),
        ('then', 1, 1, 1),
        ('x = \x80', 2, 1, 1),
        ('x' * 300, 3, 1, 1),
        ('abcdefghijklmnopqrstuvwxyz0123456 = 1', 4, 1, 1),
        ('print 1\ngoto nowhere', 5, 2, 6),
        ('x = @nowhere', 5, 1, 6),
        (':a\n:b\n:a', 6, 3, 2),
        ('x = "a"', 7, 1, 1),
        ('a$ = 1', 7, 1, 1),
        ('x = 1 + "a"', 7, 1, 7),
        ('x = len(5)', 7, 1, 5),
        ('x = 70000', 8, 1, 5),
        ('bytes 1, 256', 8, 1, 10),
        ('x = 1 : const c = x', 9, 1, 19),
        ('dim a(n)', 9, 1, 7),
        ('const c = 1\nconst c = 2', 10, 2, 7),
        ('x = 1\nbyte x', 10, 2, 6),
        ('dim a(3)\ndim a(4)', 10, 2, 5),
        ('x = 1 : y = x(2)', 11, 1, 13),
        ('dim a(3) : x = a(1, 2)', 12, 1, 16),
        ('dim a(3) : x = a', 12, 1, 16),
        ('mode', 13, 1, 1),
        ('ink 1', 13, 1, 1),
        ('x = abs(1, 2)', 13, 1, 5),
        ('next', 14, 1, 1),
        ('wend', 14, 1, 1),
        ('endif', 14, 1, 1),
        ('for i = 1 to 2\nwend', 14, 2, 1),
        ('for i = 1 to 2\nnext j', 14, 2, 6),
        ('for i = 1 to 2\nprint i', 15, 1, 1),
        ('if x then\nprint 1', 15, 1, 1),
        ('exit for', 16, 1, 1),
        ('while 1 : exit for : wend', 16, 1, 11),
        ('const c = 1 : c = 2', 18, 1, 15),
        ('x = 1 / 0', 19, 1, 7),
        ('for i = 1 to 9 step 0', 20, 1, 21),
        ('incbin "NOSUCH.BIN"', 21, 1, 8),
        ('dim a(30000)', 22, 1, 1),
        ('if a$ + b$ = c$ + d$ then print 1', 24, 1, 1),
        ('include "x"', 21, 1, 1),                      # no such file
        ('include 5', 1, 1, 1),
        ('include "PART.SB" : print 1', 1, 1, 1),       # and nothing else in the line
        ('a = 1 : include "PART.SB"', 25, 1, 9),        # nor anything before it
        ('a = 1\ninclude "NESTED.SB"', 25, 2, 1),       # nor an INCLUDE in a file that is included
        ('a = 1\n\ninclude "WRONG.SB"', 1, 3, 1),       # an error in a file is at the INCLUDE
        ('include "OPEN.SB"\nprint 1', 15, 1, 1),
        ('include "LONGLINE.SB"', 3, 1, 1),
        ('include "PART.SB"\ninclude "PART.SB"', 10, 2, 1),
        ('load "x"', 1, 1, 9),
        ('save 1, 2, 3', 7, 1, 1),
        ('x = @a(1)', 11, 1, 6),
        ('x = bank', 1, 1, 5),
        ('env 1', 13, 1, 1),
        ('x = music', 1, 1, 5),
        ('every 50 goto a\n:a', 1, 1, 10),
        ('after 5 gosub nowhere', 5, 1, 15),
        ('a = 1 : proc p', 28, 1, 9),
        ('local a', 28, 1, 1),
        ('proc p(a)\nendproc\np 1, 2', 13, 3, 1),
        ('proc p\nwhile a\nendproc', 14, 3, 1),
        ('p 1\nproc p(a$)\nendproc', 7, 1, 1),
        ('proc p\ngoto .x\nendproc\n:.x', 5, 2, 7),
        ('x$ = left$(a$, len(b$ + c$))', 24, 1, 6),
        ('x! = 1 : y = x! and 3', 7, 1, 17),
        ('x! = 1 : y = not x!', 7, 1, 14),
        ('x = 3000.5', 8, 1, 5),
        ('x! = 2048', 8, 1, 1),
        ('byte b!', 7, 1, 6),
        ('dim a(2.5)', 7, 1, 7),
        ('for i = 1 to 3 step 0.5', 7, 1, 21),
        ('sprite 0, 1, 2', 13, 1, 1),
        ('plot 1, 2', 13, 1, 1),
        ('pixels 3, "11"', 8, 1, 8),
        ('pixels 0, "123"', 26, 1, 11),
        ('pixels 1, "12G4"', 26, 1, 11),
        ('pixels 1, "1245"', 26, 1, 11),
        ('x = key("a")', 7, 1, 5),
    ]

    def test_errors(self):
        entries = runtime_entries()
        for source, number, line, column in self.CASES:
            with self.assertRaises(CompileError, msg=source) as caught:
                compile_source(source, entries, PROGRAMS)
            error = caught.exception
            self.assertEqual((error.number, error.line, error.column), (number, line, column),
                             '%r: %s' % (source, error))

    def test_a_file_that_is_included_runs_as_if_it_were_there(self):
        source = ('total = 1\ninclude "PART.SB"\nfor i = 1 to LIMIT : twice i : next\n'
                  'include "MORE.SB"\nthrice 2\nprint total; peek(@table + 2)\n')
        program = compile_source(source, runtime_entries(), PROGRAMS)
        self.assertEqual(Computer().run(program.code)[:-1], ['more', '373'])
        with open(os.path.join(PROGRAMS, 'PART.SB'), 'rb') as f:
            part = f.read().split(b'\x1a')[0].decode('latin-1').replace('\r\n', '\n')
        with open(os.path.join(PROGRAMS, 'MORE.SB'), 'rb') as f:
            more = f.read().split(b'\x1a')[0].decode('latin-1').replace('\r\n', '\n')
        whole = source.replace('include "PART.SB"\n', part).replace('include "MORE.SB"\n', more)
        self.assertEqual(compile_source(whole, runtime_entries()).code, program.code)

    def test_too_many_blocks(self):
        source = '\n'.join(['if x then'] * 17)
        with self.assertRaises(CompileError) as caught:
            compile_source(source, runtime_entries())
        self.assertEqual((caught.exception.number, caught.exception.line), (17, 17))


class CommandLine(unittest.TestCase):
    """tools/sbc.py: the file it writes, its listing, its error report."""

    def sbc(self, *arguments):
        import subprocess
        import sys
        return subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'sbc.py'), *arguments],
                              capture_output=True, text=True)

    def test_binary_and_listing(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            binary, listing = os.path.join(folder, 'x.bin'), os.path.join(folder, 'x.lst')
            done = self.sbc(os.path.join(PROGRAMS, 'sieve.sb'), '-o', binary, '--listing', listing)
            self.assertEqual((done.returncode, done.stderr), (0, ''))
            with open(binary, 'rb') as f:
                built = f.read()
            with open(listing) as f:
                text = f.read()
            whole = os.path.join(folder, 'whole.bin')
            done = self.sbc(os.path.join(PROGRAMS, 'sieve.sb'), '-o', whole, '--whole')
            self.assertEqual((done.returncode, done.stderr), (0, ''))
            with open(whole, 'rb') as f:
                image = f.read()
        # --whole: the runtime's jump table at #0100, the program at #2400.
        self.assertEqual(image[0], 0xC3)
        self.assertEqual(image[0x2300], 0x21)           # ld hl,variables
        computer = Computer()
        self.assertEqual(computer.run(image[0x2300:])[:-1], ['1899 primes'])
        # The file f9 writes, with AMSDOS's header: it loads at #0100, is
        # entered after the program, and is 5K shorter. Started, it has
        # the program where the other has it.
        import sbtext
        self.assertTrue(sbtext.has_header(built))
        self.assertEqual(built[1:12], b'X       BIN')
        load, length, entry = (int.from_bytes(built[at:at + 2], 'little') for at in (21, 24, 26))
        self.assertEqual((load, length), (0x100, len(built) - 128))
        self.assertLess(length, len(image) - 5000)
        computer = Computer()
        computer.load_built(built[128:], entry)
        self.assertEqual(computer.peek(0x2400, len(image) - 0x2300), image[0x2300:])
        self.assertEqual(computer.peek(0x100, 0x200), image[:0x200])
        self.assertIn('print count; " primes"', text)
        self.assertIn('call SB_PRINT_INT', text)

    def test_error_report(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, 'bad.sb')
            with open(source, 'w') as f:
                f.write('x = 1\nprint x +\n')
            done = self.sbc(source, '-o', os.path.join(folder, 'bad.bin'))
            self.assertEqual(done.returncode, 1)
            self.assertIn('bad.sb:2:10: error 1: Syntax error', done.stderr)
            self.assertFalse(os.path.exists(os.path.join(folder, 'bad.bin')))

    def test_a_file_that_cannot_be_read(self):
        """INCBIN of something that is there and is no file to read: error
        29, as on the CPC for a sector that cannot be read."""
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            os.mkdir(os.path.join(folder, 'SHAPE.BIN'))
            with self.assertRaises(CompileError) as caught:
                compile_source('x = 1\n:shape incbin "SHAPE.BIN"\n', runtime_entries(), folder)
        self.assertEqual((caught.exception.number, caught.exception.line), (29, 2))


if __name__ == '__main__':
    unittest.main()
