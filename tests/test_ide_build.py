"""f5 and f6 in the editor: the program is compiled, an error takes the
cursor to its place, and a program that compiles is run and comes back."""
import unittest

from common import runtime_entries
from ide import ESC, F5, F6, LOOK, RETURN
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
        ide.type(F5, ESC, LOOK)
        self.assertEqual(ide.printed(), 'aaaaa')
        self.assertEqual(ide.looks[-1][0].rstrip(), ':again')


if __name__ == '__main__':
    unittest.main()
