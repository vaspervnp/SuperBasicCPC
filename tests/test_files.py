"""LOAD and SAVE: a file of the disc into memory, memory into a file.

The disc is the test computer's: what AMSDOS is given is checked, not
what it does (that is tried in Caprice32).
"""
import unittest

from common import Computer, runtime_entries
from sbcompiler import compile_source


def run(source, files=None, headers=(), debug=False, break_=False, **settings):
    computer = Computer()
    computer.files.update(files or {})
    computer.headers.update(headers)
    for name, value in settings.items():
        setattr(computer, name, value)
    program = compile_source(source, runtime_entries(), debug=debug)
    if break_:
        computer.poke(0x40 + 47, [1])               # rt_break: the editor runs it
    lines = computer.run(program.code)
    return computer, lines, program


class Files(unittest.TestCase):
    def test_load_into_an_array(self):
        computer, lines, _ = run('''
dim byte level(9)
load "LEVEL.BIN", @level(0)
print level(0); level(1); level(4)
name$ = "level" : n = 2
load name$ + str$(n) + ".bin", @level(i + 5)
print level(5); level(6); level(9)
''', {'LEVEL.BIN': bytes([7, 8, 9, 1, 2]), 'LEVEL2.BIN': bytes([3, 4])}, {'LEVEL.BIN', 'LEVEL2.BIN'})
        self.assertEqual(lines[:2], ['782', '340'])

    def test_a_file_without_a_header_is_read_to_its_end(self):
        _, lines, _ = run('dim byte t(5)\nload "NOTES.TXT", @t(1)\nprint t(0); t(1); t(2); t(3); t(4)',
                          {'NOTES.TXT': b'\x41\x1a\x42'})
        self.assertEqual(lines[0], '06526660')

    def test_the_buffer_is_below_the_stack_and_above_the_program(self):
        computer, _, program = run('dim byte t(5)\nload "A", @t(0)\nsave "B", @t(0), 6', {'A': b'x'}, {'A'})
        for buffer in computer.buffers:
            self.assertGreater(buffer, program.variables_end)
            self.assertLess(buffer + 2048, computer.TOP - 31 - 256)
            self.assertGreaterEqual(buffer, 0x4000)

    def test_save(self):
        computer, _, _ = run('''
dim t(2)
t(0) = &1234 : t(1) = 5 : t(2) = -1
save "table.dat", @t(0), 6
save "part", @t(1), 2
''')
        self.assertEqual(computer.files, {'TABLE.DAT': bytes([0x34, 0x12, 5, 0, 255, 255]),
                                          'PART': bytes([5, 0])})
        self.assertEqual(computer.saved_as, (2, 0))         # a binary file, with no entry

    def test_what_was_saved_can_be_loaded(self):
        _, lines, _ = run('''
dim a(3), b(3)
for i = 0 to 3 : a(i) = i * 1000 : next
save "four", @a(0), 8
load "four", @b(0)
print b(1) + b(3)
''')
        self.assertEqual(lines[0], '4000')

    def test_a_program_on_its_own_goes_on_after_a_file_that_is_not_there(self):
        _, lines, _ = run('dim byte t(3)\nload "NONE", @t(0)\nprint "on"')
        self.assertEqual(lines[0], 'on')

    def test_a_program_the_editor_runs_ends_with_error_55(self):
        computer, lines, _ = run('dim byte t(3)\nprint "a"\nload "NONE", @t(0)\nprint "b"',
                                 debug=True, break_=True)
        self.assertEqual(lines[0], 'a')
        self.assertNotIn('b', lines)
        self.assertEqual(computer.peek(0x40 + 13)[0], 55)   # rt_err
        self.assertEqual(computer.word(0x40 + 14), 3)       # rt_at_line

    def test_a_full_disc(self):
        computer, lines, _ = run('save "x", &C000, 10\nprint "b"', debug=True, break_=True, disc_full=True)
        self.assertEqual(computer.peek(0x40 + 13)[0], 55)

    def test_a_disc_that_cannot_be_read_is_not_the_end_of_a_file(self):
        """A file without a header is read byte by byte to its end: a sector
        that cannot be read is no end."""
        source = 'dim byte t(9)\nprint "a"\nload "NOTES", @t(0)\nprint "b"; t(0); t(1); t(2)'
        computer, lines, _ = run(source, {'NOTES': bytes([5, 6, 7, 8])}, debug=True, break_=True, bad_after=2)
        self.assertEqual(lines[0], 'a')
        self.assertNotIn('b560', lines)
        self.assertEqual(computer.peek(0x40 + 13)[0], 55)
        self.assertEqual(computer.word(0x40 + 14), 3)
        self.assertEqual(computer.closed, ['in abandoned'])
        # On its own the program goes on, with what was read before.
        computer, lines, _ = run(source, {'NOTES': bytes([5, 6, 7, 8])}, bad_after=2)
        self.assertEqual(lines[:2], ['a', 'b560'])
        # And a file with a header.
        computer, lines, _ = run(source, {'NOTES': bytes([5, 6, 7, 8])}, {'NOTES'}, debug=True, break_=True,
                                 bad_after=0)
        self.assertEqual(computer.peek(0x40 + 13)[0], 55)
        self.assertEqual(computer.closed, ['in abandoned'])

    def test_a_file_that_cannot_be_closed(self):
        computer, lines, _ = run('save "x", &C000, 10\nprint "b"', debug=True, break_=True, close_fails=True)
        self.assertEqual(computer.peek(0x40 + 13)[0], 55)
        self.assertEqual(computer.closed, ['out', 'out abandoned'])
        self.assertEqual(computer.files, {})

    def test_the_address_of_an_element(self):
        _, lines, program = run('''
dim a(3), m(2, 2)
dim byte b(5)
dim s$(2) * 7
print @a(1) - @a(0); @b(3) - @b(0); @m(1, 2) - @m(0, 0); @s$(1) - @s$(0); @a(i + 1) - @a(i)
''')
        self.assertEqual(lines[0], '2314' + '82')


if __name__ == '__main__':
    unittest.main()
