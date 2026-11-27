"""A program compiled for the editor is checked as it runs: a subscript
outside its array, a division by zero, a READ with no DATA left, a stack
that is full and ESC all end it, and say at which line."""
import unittest

from common import Computer, runtime_entries
from sbcompiler import compile_source

RT_ERR, RT_AT_LINE, RT_BREAK = 0x4D, 0x4E, 0x6F
KEY_ESC = 66


def run(source, debug=True, checked=True, keys=()):
    """-> (the error, its line, what was printed)."""
    program = compile_source(source, runtime_entries(), debug=debug)
    computer = Computer()
    computer.keys = set(keys)
    computer.poke(RT_BREAK, [1 if checked else 0])
    lines = computer.run(program.code)
    return computer.peek(RT_ERR)[0], computer.word(RT_AT_LINE), lines


class Checks(unittest.TestCase):
    def fault(self, source, error, line):
        got = run(source)
        self.assertEqual(got[:2], (error, line), source)
        return got[2]

    def test_a_program_with_no_fault(self):
        error, line, printed = run('dim t(3), m(2, 3)\nfor i = 0 to 3\nt(i) = i * i\nnext\n'
                                   'm(2, 3) = 7 : j = 2\nprint t(3) + m(j, j + 1) / (j - 1)')
        self.assertEqual((error, printed[0]), (0, '16'))

    def test_subscripts(self):
        self.fault('dim t(3)\ni = 4\nt(i) = 1', 50, 3)
        self.fault('dim t(3)\ni = -1\nprint t(i)', 50, 3)
        self.fault('dim byte b(9)\n\n\ni = 10 : b(i) = 1', 50, 4)
        self.fault('dim m(2, 3)\ni = 3\nm(i, 0) = 1', 50, 3)
        self.fault('dim m(2, 3)\ni = 4\nprint 1\nm(0, i) = 1', 50, 4)
        self.fault('dim f!(1)\ni = 300\nf!(i) = 1.5', 50, 3)
        self.assertEqual(self.fault('dim t(3)\nprint 1\ni = 9\nprint 2\nprint t(i)\nprint 3', 50, 5)[:2],
                         ['1', '2'])

    def test_division_by_zero(self):
        self.fault('a = 0\nb = 5 / a', 51, 2)
        self.fault('a = 0\n\nb = 5 mod a', 51, 3)
        self.fault('a! = 0\nb! = 1.5 / a!', 51, 2)

    def test_out_of_data(self):
        self.fault('data 1, 2\nread a, b\nread c', 52, 3)
        self.fault('read a$', 52, 1)
        self.assertEqual(run('data 1, "x"\nread a, a$\nprint a; a$')[0], 0)

    def test_stack_full(self):
        self.fault(':again\ngosub again', 53, 2)

    def test_escape(self):
        error, line, _ = run(':again\na = a + 1\nframe\ngoto again', keys=[KEY_ESC])
        self.assertEqual(error, 54)
        self.assertIn(line, (2, 3, 4))

    def test_a_program_on_its_own_is_not_checked(self):
        self.assertEqual(run('a = 0\nb = 5 / a\nprint 7', debug=False, checked=False)[::2], (0, ['7', '']))
        self.assertEqual(run('data 1\nread a, b\nprint 7', debug=False, checked=False)[::2], (0, ['7', '']))


if __name__ == '__main__':
    unittest.main()
