"""f5 and f6 in the editor: the program is compiled, an error takes the
cursor to its place, and a program that compiles is run and comes back."""
import os
import unittest

from common import ROOT, RUNTIME, Computer, runtime_entries
from ide import ESC, F5, F6, F9, LOOK, RETURN, ctrl
from native import Native
from sbcompiler import compile_source

STATUS = 24


def editor(*lines):
    ide = Native()
    for line in lines:
        ide.type(line, RETURN)
    return ide


class Build(unittest.TestCase):
    def test_no_errors(self):
        ide = editor('a = 6 * 7', 'print a')
        ide.type(F6, LOOK)
        length = len(compile_source('a = 6 * 7\nprint a\n', runtime_entries()).code)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' No errors: %d bytes' % length)
        self.assertEqual(ide.looks[-1][0].rstrip(), 'a = 6 * 7')
        ide.type('x')                           # and the editor goes on as before
        self.assertEqual(ide.row(2).rstrip(), 'x')

    def test_an_error_takes_the_cursor_there(self):
        ide = editor('a = 1', '  if a then b = = 2', 'print a')
        ide.type(F6, LOOK)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Syntax error')
        ide.type('#', LOOK)                     # typed where the error is
        self.assertEqual(ide.looks[-1][1].rstrip(), '  if a then b = #= 2')

    def test_an_error_of_a_whole_line(self):
        ide = editor('a = 1', 'goto nowhere', '')
        ide.type(F5, LOOK)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Unknown label')
        ide.type('#', LOOK)
        self.assertEqual(ide.looks[-1][1].rstrip(), 'goto #nowhere')

    def test_run_and_come_back(self):
        ide = editor('for i = 1 to 3', 'print i * 7;" ";', 'next', 'print "done"')
        ide.type(F5, ' ', LOOK)                 # the space is the key that ends the wait
        self.assertEqual(ide.printed(), '7 14 21 done\r\n')
        self.assertEqual(ide.page, 0xC4)
        self.assertEqual([row.rstrip() for row in ide.looks[-1][:4]],
                         ['for i = 1 to 3', 'print i * 7;" ";', 'next', 'print "done"'])
        ide.type('x', LOOK)                     # the cursor is where it was
        self.assertEqual(ide.looks[-1][4].rstrip(), 'x')

    def test_a_file_that_is_included(self):
        """Its lines are read from the disc as the program is compiled:
        the text in the editor is only the line that names it."""
        ide = editor('include "PART.SB"', 'for i = 1 to LIMIT : twice i : next', 'print total')
        with open(os.path.join(ROOT, 'tests', 'programs', 'PART.SB'), 'rb') as f:
            ide.files['PART.SB'] = f.read()
        ide.type(F5, ' ', LOOK)
        self.assertEqual(ide.printed(), '30\r\n')
        self.assertEqual(ide.looks[-1][0].rstrip(), 'include "PART.SB"')
        self.assertIsNone(ide.reading)

    def test_an_error_in_a_file_that_is_included(self):
        """The cursor cannot go into the file: it goes to the INCLUDE, and
        the status line says which line of the file it is."""
        ide = editor('a = 1', 'include "WRONG.SB"', 'print a')
        ide.files['WRONG.SB'] = b'a = 1\r\n  b = = 2\r\n\x1a'
        ide.type(F6, LOOK)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Syntax error: file line 2')
        ide.type('#', LOOK)
        self.assertEqual(ide.looks[-1][1].rstrip(), '#include "WRONG.SB"')
        self.assertIsNone(ide.reading)                  # and the file was let go
        ide = editor('include "NOPE.SB"')
        ide.type(F6, LOOK)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' File not found')

    def test_run_twice(self):
        ide = editor('print 1')
        ide.type(F5, ' ', F5, ' ')
        self.assertEqual(ide.printed(), '1\r\n1\r\n')

    def test_escape_stops_a_program_at_a_frame(self):
        ide = editor(':again', 'print "a";', 'frame', 'goto again')
        frames = []

        def flyback():
            frames.append(1)
            if len(frames) == 5:
                ide.down = {66}                 # ESC goes down after five frames
        ide.on_frame = flyback
        ide.type(F5, LOOK)                      # no key is waited for: it comes straight back
        self.assertEqual(ide.printed(), 'aaaaa')
        self.assertEqual(ide.looks[-1][0].rstrip(), ':again')
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Stopped.')
        self.assertIn(ide.word('T_LINE'), (2, 3, 4))


class Faults(unittest.TestCase):
    def test_a_subscript_takes_the_cursor_to_its_line(self):
        ide = editor('dim t(3)', 'for i = 0 to 9', '  print i;', '  t(i) = i', 'next', 'print "end"')
        ide.type(F5, LOOK)
        self.assertEqual(ide.printed(), '01234')
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Subscript out of range')
        self.assertEqual(ide.word('T_LINE'), 4)
        self.assertIn('t(i) = i', ide.looks[-1][3])

    def test_division_by_zero(self):
        ide = editor('a = 3', 'while a >= 0', 'print 12 / a;" ";', 'a = a - 1', 'wend')
        ide.type(F5, LOOK)
        self.assertEqual(ide.printed(), '4 6 12 ')
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Division by zero')
        self.assertEqual(ide.word('T_LINE'), 3)

    def test_every_fault_has_its_words(self):
        """The status line says exactly these, and nothing after them."""
        for lines, words, where in (
                (('dim t(3)', 'i = 4', 't(i) = 1'), ' Subscript out of range', 3),
                (('a = 0', 'print 1 / a'), ' Division by zero', 2),
                (('data 1', 'read a', 'read a'), ' Out of data', 3),
                ((':again gosub again',), ' Stack full', 1),
                (('print 1', 'load "none", &C000'), ' Cannot read or write the file', 2)):
            ide = editor(*lines)
            ide.type(F5, LOOK)
            self.assertEqual(ide.looks[-1][STATUS].rstrip(), words)
            self.assertEqual(ide.word('T_LINE'), where, words)


class Values(unittest.TestCase):
    def ask(self, ide, what):
        ide.type(ctrl('W'), what, RETURN, LOOK)
        return ide.looks[-1][STATUS].rstrip()

    def test_values_after_a_run(self):
        ide = editor('const SIZE = 9', 'dim t(3), m(2, 3)', 'dim byte b(5)', 'byte k',
                     'a = -1234 : x! = 2.5 : s$ = "hello" : k = 200',
                     't(2) = 77 : m(1, 3) = 555 : b(5) = 9')
        ide.type(ctrl('W'), LOOK)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Run the program first.')
        ide.type(F5, ' ')
        self.assertEqual(self.ask(ide, 'a'), ' a = -1234')
        self.assertEqual(self.ask(ide, 'x!'), ' x! = 2.5')
        self.assertEqual(self.ask(ide, 'S$'), ' S$ = "hello"')
        self.assertEqual(self.ask(ide, 'k'), ' k = 200')
        self.assertEqual(self.ask(ide, 't(2)'), ' t(2) = 77')
        self.assertEqual(self.ask(ide, 't(3)'), ' t(3) = 0')
        self.assertEqual(self.ask(ide, 'm(1, 3)'), ' m(1, 3) = 555')
        self.assertEqual(self.ask(ide, 'b(5)'), ' b(5) = 9')
        self.assertEqual(self.ask(ide, 'size'), ' size = 9')
        self.assertEqual(self.ask(ide, 'nothing'), ' The program has no such name.')
        self.assertEqual(self.ask(ide, 't'), ' Not that many subscripts.')
        self.assertEqual(self.ask(ide, 't(4)'), ' Subscript out of range.')
        self.assertEqual(self.ask(ide, 'm(3, 0)'), ' Subscript out of range.')

    def test_what_a_procedure_keeps_and_arrays_of_strings(self):
        """A parameter or a LOCAL is asked for as proc.name; an element of
        an array of strings as any other."""
        ide = editor('dim n$(3) * 6, w$(2)', 'total = 5 : count = 77',
                     'n$(0) = "zero" : n$(2) = "two" : n$(3) = "three!" : w$(1) = "a longer one"',
                     'add 3, 2.5, "x"', 'twice 20', 'end',
                     'proc add(n, f!, s$)', '  local count', '  local byte flag', '  local dim part(2)',
                     '  count = n * 10 : flag = 200 : part(2) = -9 : total = total + n', 'endproc',
                     'proc twice(n)', '  local w$', '  w$ = "mine" : n = n * 2', 'endproc')
        ide.type(F5, ' ')
        self.assertEqual(self.ask(ide, 'total'), ' total = 8')
        self.assertEqual(self.ask(ide, 'count'), ' count = 77')                 # the program's own
        self.assertEqual(self.ask(ide, 'add.count'), ' add.count = 30')         # and the procedure's
        self.assertEqual(self.ask(ide, 'add.n'), ' add.n = 3')
        self.assertEqual(self.ask(ide, 'ADD.f!'), ' ADD.f! = 2.5')
        self.assertEqual(self.ask(ide, 'add.s$'), ' add.s$ = "x"')
        self.assertEqual(self.ask(ide, 'add.flag'), ' add.flag = 200')
        self.assertEqual(self.ask(ide, 'add.part(2)'), ' add.part(2) = -9')
        self.assertEqual(self.ask(ide, 'add.part(3)'), ' Subscript out of range.')
        self.assertEqual(self.ask(ide, 'twice.n'), ' twice.n = 40')
        self.assertEqual(self.ask(ide, 'twice.w$'), ' twice.w$ = "mine"')
        self.assertEqual(self.ask(ide, 'twice.total'), ' twice.total = 8')      # what the procedure sees
        for wrong in ('n', 'flag', 'nobody.n', 'total.n', '.n', 'add.', 'add.nothing', 'add'):
            self.assertEqual(self.ask(ide, wrong), ' The program has no such name.', wrong)
        self.assertEqual(self.ask(ide, 'n$(0)'), ' n$(0) = "zero"')
        self.assertEqual(self.ask(ide, 'n$(1)'), ' n$(1) = ""')
        self.assertEqual(self.ask(ide, 'n$(2)'), ' n$(2) = "two"')
        self.assertEqual(self.ask(ide, 'n$(3)'), ' n$(3) = "three!"')
        self.assertEqual(self.ask(ide, 'w$(1)'), ' w$(1) = "a longer one"')
        self.assertEqual(self.ask(ide, 'n$(4)'), ' Subscript out of range.')
        self.assertEqual(self.ask(ide, 'n$'), ' Not that many subscripts.')
        self.assertEqual(self.ask(ide, 'n$(1, 1)'), ' Not that many subscripts.')

    def test_values_where_it_stopped(self):
        ide = editor('dim t(3)', 'for i = 0 to 9', 't(i) = i * 2', 'next')
        ide.type(F5)
        self.assertEqual(self.ask(ide, 'i'), ' i = 4')
        self.assertEqual(self.ask(ide, 't(3)'), ' t(3) = 6')


class Building(unittest.TestCase):
    def test_a_program_on_its_own(self):
        """The file tools/sbpack.py makes of the same program: the parts
        of the runtime it uses, the program with none of the checks, and
        what puts them in their places."""
        import sbpack
        with open(RUNTIME + '.bin', 'rb') as f:
            runtime = f.read()
        parts = sbpack.load_parts(os.path.dirname(RUNTIME))
        for text in ('for i = 1 to 3\nprint i * 7\nnext\n',                 # the least there is,
                     'sound 1, 200, 10\nprint rnd(5)\n',                     # a part or two more,
                     'blit @s, 1, 1\nbank 0, 1, 5, 2, 3\nx = key(1)\nprint sin(3)\n'
                     'tileset @s, 1, 1\nsave "f", @s, 3\nsound 1, 2, 3\nrandomize 1\nend\n'
                     ':s bytes 1, 1, 255\n'):
            ide = editor(*text.split('\n')[:-1])
            before = ide.peek(0x100, len(runtime))
            ide.type(F9, 'game', RETURN, LOOK)
            self.assertNotIn('error', ide.looks[-1][STATUS], text)
            program = bytes(compile_source(text, runtime_entries()).code)
            want, entry = sbpack.pack(runtime, program, parts)
            built = ide.files['GAME.BIN']
            self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Built: %d bytes' % len(want))
            self.assertEqual((len(built), ide.entry), (len(want), entry))
            self.assertEqual(built[entry - 0x100 - len(program):], want[entry - 0x100 - len(program):])
            # The runtime as it is on the disc, but for the places it writes in itself.
            different = [i for i in range(len(want)) if built[i] != want[i]]
            self.assertLess(len(different), 8, different)
            # In the editor's memory everything is where it was.
            self.assertEqual(ide.peek(0x100, len(runtime)), before)
            self.assertEqual(ide.peek(0x2400, len(program)), program)
            self.assertEqual(ide.page, 0xC4)
            # And the file starts: its pieces go where they belong.
            computer = Computer()
            computer.load_built(built, ide.entry)
            self.assertEqual(computer.peek(0x2400, len(program)), program)
            for name, start, end, bit in parts['parts']:
                if name in sbpack.kept(parts, program):
                    self.assertEqual(sum(a != b for a, b in zip(computer.peek(start, end - start),
                                                                 runtime[start - 0x100:end - 0x100])) < 8, True, name)
        self.assertEqual(sbpack.kept(parts, program), [name for name, _, _, _ in parts['parts']])   # the last one has them all
        ide.type('x', LOOK)
        self.assertIn('x', ide.looks[-1][10])

    def test_a_disc_with_no_room_for_it(self):
        ide = editor('print 1', 'print 2')
        name = 'game'                                    # asked for once: after that it is offered
        for trouble in (dict(room=100), dict(close_fails=True), dict(disc_full=True)):
            for field, value in trouble.items():
                setattr(ide, field, value)
            ide.type(F9, name, RETURN, LOOK)
            name = ''
            self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Not saved: the disc refused.', trouble)
            self.assertEqual(ide.files, {})
            self.assertEqual([row.rstrip() for row in ide.looks[-1][:3]], ['print 1', 'print 2', ''])
            for field in trouble:
                delattr(ide, field)
        self.assertEqual(ide.closed, ['out abandoned', 'out abandoned'])
        ide.type(F9, RETURN, LOOK)                       # another disc
        self.assertIn('Built', ide.looks[-1][STATUS])
        self.assertEqual(list(ide.files), ['GAME.BIN'])

    def test_incbin_of_a_file_that_cannot_be_read(self):
        ide = editor('x = 1', 'end', ':shape incbin "shape.bin"')
        ide.files['SHAPE.BIN'] = bytes(range(40))
        ide.headers.add('SHAPE.BIN')
        ide.bad_after = 10
        ide.type(F5, LOOK)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Cannot read the file')
        self.assertEqual(ide.word('T_LINE'), 3)
        self.assertEqual(ide.closed[-1], 'in abandoned')
        # f6 only asks how long such a file is: it does not read it.
        ide.type(F6, LOOK)
        self.assertIn('No errors', ide.looks[-1][STATUS])
        # A file without a header is read to its end, by f6 too.
        ide.headers.clear()
        ide.bad_after = 10
        ide.type(F6, LOOK)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Cannot read the file')
        ide.bad_after = None
        ide.type(F6, LOOK)
        self.assertIn('No errors', ide.looks[-1][STATUS])

    def test_a_name_with_its_ending_and_a_program_with_an_error(self):
        ide = editor('print 1')
        ide.type(F9, 'a.sb', RETURN)
        self.assertIn('A.SB', ide.files)
        ide = editor('print 1 2')
        ide.type(F9, 'bad', RETURN, LOOK)
        self.assertEqual(ide.looks[-1][STATUS].rstrip(), ' Syntax error')
        self.assertEqual(ide.files, {})


if __name__ == '__main__':
    unittest.main()
