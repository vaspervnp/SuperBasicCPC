"""Random expressions: what the compiled code works out against a model.

The model here knows nothing of the compiler: it builds its own trees,
writes them as SuperBasic text with only the brackets the precedence
rules need, and evaluates them as docs/LANGUAGE.md says. So it checks the
parser's precedence as well as the code for every operation, in the four
places an expression can stand: as a 16-bit value, cut to a byte, as a
condition, and as a subscript.
"""
import random
import unittest

from common import Computer, runtime_entries
from sbcompiler import compile_source

# Binding strength, as in LANGUAGE.md section 3.
LEVEL = {'xor': 0, 'or': 1, 'and': 2, 'not': 3,
         '=': 4, '<>': 4, '<': 4, '>': 4, '<=': 4, '>=': 4,
         '<<': 5, '>>': 5, '+': 6, '-': 6, 'mod': 7, '*': 8, '/': 8, 'neg': 9}
PRIMARY = 10
BINARY = [op for op in LEVEL if op not in ('not', 'neg')]
INTERESTING = [0, 1, 2, 3, 4, 5, 7, 8, 10, 16, 60, 100, 127, 128, 129, 200, 255, 256, 257,
               1000, 4096, 12345, 32767, -1, -2, -3, -8, -100, -128, -129, -255, -256,
               -1000, -32767, -32768]
SMALL = [0, 1, 2, 3, 4, 7, 8, 15, 16, 31, 64, 100, 128, 200, 255]


def s16(value):
    return ((value + 0x8000) & 0xFFFF) - 0x8000


class Model:
    """The variables of a test program, and how expressions come out."""

    def __init__(self, rng):
        self.rng = rng
        self.ints = {name: rng.choice(INTERESTING) for name in 'abc'}
        self.bytes = {name: rng.choice(SMALL) for name in 'pq'}
        self.t = [rng.choice(INTERESTING) for _ in range(4)]        # dim t(3)
        self.u = [rng.choice(SMALL) for _ in range(4)]              # dim byte u(3)

    def setup(self):
        lines = ['byte p, q, r', 'dim t(3)', 'dim byte u(3)']
        lines += ['%s = %d' % item for item in list(self.ints.items()) + list(self.bytes.items())]
        lines += ['t(%d) = %d' % item for item in enumerate(self.t)]
        lines += ['u(%d) = %d' % item for item in enumerate(self.u)]
        return lines

    # Trees: ('const', n), ('var', name), ('elem', 't' or 'u', index tree),
    # ('neg', x), ('not', x), ('fn', name, args), (operator, left, right).

    def tree(self, depth):
        rng = self.rng
        if depth == 0 or rng.random() < 0.25:
            pick = rng.random()
            if pick < 0.35:
                return ('const', rng.choice(INTERESTING + SMALL))
            if pick < 0.65:
                return ('var', rng.choice('abc'))
            if pick < 0.85:
                return ('var', rng.choice('pq'))
            return ('elem', rng.choice('tu'), ('and', self.tree(depth and depth - 1), ('const', 3)))
        pick = rng.random()
        if pick < 0.08:
            return ('neg', self.tree(depth - 1))
        if pick < 0.14:
            return ('not', self.tree(depth - 1))
        if pick < 0.22:
            name = rng.choice(('abs', 'sgn', 'min', 'max'))
            count = 1 if name in ('abs', 'sgn') else 2
            return ('fn', name, [self.tree(depth - 1) for _ in range(count)])
        op = rng.choice(BINARY)
        left, right = self.tree(depth - 1), self.tree(depth - 1)
        if op in ('*', '/', 'mod', '<<', '>>') and rng.random() < 0.6:
            right = ('const', rng.choice([1, 2, 3, 4, 5, 6, 7, 8, 10, 16, 25, 64, 100, 128, 255,
                                          256, 300, 1024, -1, -2, -4, -7]))
        elif op in ('/', 'mod'):                    # never by zero
            right = ('or', right, ('const', 1))
        return (op, left, right)

    def level(self, node):
        if node[0] == 'const':
            return PRIMARY if node[1] >= 0 else LEVEL['neg']
        return LEVEL.get(node[0], PRIMARY)

    def text(self, node):
        kind = node[0]
        if kind == 'const':
            return str(node[1])
        if kind == 'var':
            return node[1]
        if kind == 'elem':
            return '%s(%s)' % (node[1], self.text(node[2]))
        if kind == 'fn':
            return '%s(%s)' % (node[1], ', '.join(self.text(a) for a in node[2]))
        if kind in ('neg', 'not'):
            inner = self.text(node[1])
            if self.level(node[1]) < LEVEL[kind]:
                inner = '(%s)' % inner
            return ('-' if kind == 'neg' else 'not ') + inner
        left, right = self.text(node[1]), self.text(node[2])
        if self.level(node[1]) < LEVEL[kind]:
            left = '(%s)' % left
        if self.level(node[2]) <= LEVEL[kind]:
            right = '(%s)' % right
        return '%s %s %s' % (left, kind, right)

    def value(self, node):
        kind = node[0]
        if kind == 'const':
            return node[1]
        if kind == 'var':
            return self.ints[node[1]] if node[1] in self.ints else self.bytes[node[1]]
        if kind == 'elem':
            return getattr(self, node[1])[self.value(node[2])]
        if kind == 'neg':
            return s16(-self.value(node[1]))
        if kind == 'not':
            return s16(~self.value(node[1]))
        if kind == 'fn':
            args = [self.value(a) for a in node[2]]
            if node[1] == 'abs':
                return s16(abs(args[0]))
            if node[1] == 'sgn':
                return (args[0] > 0) - (args[0] < 0)
            return min(args) if node[1] == 'min' else max(args)
        a, b = self.value(node[1]), self.value(node[2])
        if kind in ('/', 'mod'):
            quotient = abs(a) // abs(b)
            if (a < 0) != (b < 0):
                quotient = -quotient
            return s16(quotient) if kind == '/' else s16(a - quotient * b)
        if kind in ('<<', '>>'):
            return s16(a << (b & 15)) if kind == '<<' else a >> (b & 15)
        if kind in ('=', '<>', '<', '>', '<=', '>='):
            return -1 if {'=': a == b, '<>': a != b, '<': a < b, '>': a > b,
                          '<=': a <= b, '>=': a >= b}[kind] else 0
        return s16({'+': a + b, '-': a - b, '*': a * b,
                    'and': a & b, 'or': a | b, 'xor': a ^ b}[kind])

    def statement(self):
        """One line of the test program and what it must print."""
        rng = self.rng
        while True:
            tree = self.tree(rng.choice((1, 2, 2, 3, 3, 4)))
            text = self.text(tree)
            if len(text) < 150:
                break
        value = self.value(tree)
        place = rng.randrange(6)
        if place == 0:                              # cut to a byte
            return 'r = %s : print r' % text, str(value & 255)
        if place == 1:                              # a condition
            return 'if %s then print 1 else print 0' % text, '1' if value else '0'
        if place == 2:                              # stored through a subscript
            array = rng.choice('tu')
            index_tree = ('and', self.tree(1), ('const', 3))
            index = self.value(index_tree)
            getattr(self, array)[index] = value if array == 't' else value & 255
            return ('%s(%s) = %s : print %s(%d)' % (array, self.text(index_tree), text, array, index),
                    str(getattr(self, array)[index]))
        if place == 3:                              # into a variable used later
            name = rng.choice('abc')
            self.ints[name] = value
            return '%s = %s : print %s' % (name, text, name), str(value)
        return 'print ' + text, str(value)


class Expressions(unittest.TestCase):
    PROGRAMS = 60
    STATEMENTS = 40

    def test_random_expressions(self):
        entries = runtime_entries()
        for seed in range(self.PROGRAMS):
            model = Model(random.Random(seed))
            lines, expected = model.setup(), []
            setup = list(lines)
            for _ in range(self.STATEMENTS):
                line, result = model.statement()
                lines.append(line)
                expected.append(result)
            program = compile_source('\n'.join(lines), entries)
            printed = Computer().run(program.code)[:-1]
            for number, (line, want, got) in enumerate(zip(lines[-self.STATEMENTS:], expected, printed)):
                if want != got:
                    self.fail('seed %d, statement %d:\n  %s\n  wanted %s, printed %s\n  with %s'
                              % (seed, number, line, want, got, '\n       '.join(setup)))
            self.assertEqual(len(printed), len(expected))


if __name__ == '__main__':
    unittest.main()
