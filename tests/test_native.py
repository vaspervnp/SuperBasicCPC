"""The compiler of the CPC against the reference compiler.

The two must give the same bytes for the same program, and the same error
at the same place for a program that is wrong. Here they are given the
programs of the suite and the examples, programs made of random
expressions (those of test_expressions.py), and random programs out of a
grammar that covers the language and is wrong often enough to try the
errors as well.
"""
import glob
import os
import random
import unittest

from common import ROOT, runtime_entries
from native import Native
import sbtokens
from sbcompiler import CompileError, compile_source
from test_expressions import Model

PROGRAMS = os.path.join(ROOT, 'tests', 'programs')


def reference(text, debug=False):
    try:
        return 'ok', compile_source(text, ENTRIES, PROGRAMS, debug).code
    except CompileError as error:
        return 'error', error.number, error.line, error.column


def native(text, debug=False):
    result = MACHINE.compile(text, debug=debug)
    if result.error:
        return 'error', result.error, result.line, result.column
    return 'ok', result.code


def describe(outcome):
    if outcome[0] == 'error':
        return 'error %d at line %d, column %d' % outcome[1:]
    return '%d bytes' % len(outcome[1])


class Differential(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        global ENTRIES, MACHINE
        ENTRIES = runtime_entries()
        MACHINE = Native()
        for path in glob.glob(os.path.join(PROGRAMS, '*.BIN')):
            name = os.path.basename(path)
            with open(path, 'rb') as f:
                MACHINE.files[name] = f.read()
            MACHINE.headers.add(name)   # as a binary file is on a disc

    def same(self, text):
        """As a program on its own, and as the editor compiles one to run it."""
        self.same_as(text, False)
        self.same_as(text, True)

    def same_as(self, text, debug):
        want = reference(text, debug)
        if want[:2] in (('error', 2), ('error', 3)):
            return                      # a line the editor would not have stored
        got = native(text, debug)
        if want == got:
            return
        where = ''
        if want[0] == got[0] == 'ok':
            a, b = want[1], got[1]
            at = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
            where = '\nfirst difference at byte %d:\n  %s\n  %s' % (
                at, a[max(0, at - 8):at + 16].hex(' '), b[max(0, at - 8):at + 16].hex(' '))
        self.fail('%sthe reference compiler: %s; the compiler of the CPC: %s%s\n%s'
                  % ('for the editor: ' if debug else '', describe(want), describe(got), where, text))


class Files(Differential):
    pass


def add_file(path):
    name = os.path.splitext(os.path.basename(path))[0]

    def test(self):
        with open(path, encoding='latin-1') as f:
            self.same(f.read())
    setattr(Files, 'test_' + name, test)


for pattern in ('tests/programs/*.sb', 'examples/*.sb', 'bench/*.sb'):
    for found in sorted(glob.glob(os.path.join(ROOT, pattern))):
        add_file(found)


class Lines(Differential):
    """Lines that are wrong, each in its own way, and a few that only look it."""

    WRONG = '''
a = = 1
a = 1 +
a = (1 + 2
a = 1 2
a$ = 1
a = "x"
a = "x" - "y"
a = 1.5 and 2
a = not 1.5
a = - "x"
a = 100000
a = 5000.5
a = &
a = &XZ
a = &H12345
a = &X11111111111111111
abcdefghijklmnopqrstuvwxyzabcdefgh = 1
a = 1 / 0
a = 1 mod 0
a! = 1.5 / 0.0
a! = 4000
const k = a
const k = 1 : const k = 2
const k$ = 1
k = 1 : const k = 2
true = 1
byte b! : b! = 1
byte b, b
dim t(3) : dim t(4)
dim t(-1)
dim t(200, 200)
dim t(32767)
dim byte t!(3)
dim s$(3)
dim s$*0
dim s$*256
dim t(3) : t = 1
dim t(3) : a = t(1, 2)
a = b(1)
dim t(2,2) : a = t(1)
goto nowhere
:here : :here
a = abs()
a = abs(1, 2)
a = len(1)
a = asc(a)
a = abs("x")
a = min(1, "x")
a = hex$(1)
a$ = hex$(1, 2, 3)
a = left$(a$, 1)
proc p
then
endif
wend
until a
next
else
if a then
while a
repeat
for i = 1 to 3
exit for
for i = 1 to 3 : exit while : next
for i = 1 to 3 : next j
for a$ = 1 to 3
dim t(3) : for t(1) = 1 to 3
for i = 1 to 3 step 0
for i = 1 to 3 step a
for i = 1 to 3 step 0.5
byte b : for b = 1 to 300
byte b : for b = 1 to 3 step 256
for i! = 1 to 5000
mode
mode 1, 2
ink 1
ink 1, 2, 3, 4
plot 1, 2
plot "x", 1, 2
poke 1
call
randomize 1, 2
bytes 256
bytes -129
bytes a
words a
data a
data 1.5, "x", 2
pixels 3, "11"
pixels 1, "111"
pixels 1, "1114"
pixels 2, "10102010"
pixels 0, ""
pixels 1, 5
pixelsm 0, "1G"
on a goto
on a foo x
print 1 2
print a$ +
a$ = a$ + (b$ + c$)
if a$ + b$ = c$ + d$ then a = 1
a = ((((((((((((((((((1))))))))))))))))))
restore 5
read 5
read true
let 5 = 1
dim byte b(3) : b(1) = "x"
a = 1 :: b = 2
a = 1 : : : b = 2
if a then b = 1 else c = 2 else d = 3
if a then goto
x% = 1 : x = x% + 1
if% = 1
a = time% + 1
a = 1.
a = .5 + 1.
a! = 0.03125
a! = 0.03124999
a! = 2047.96875
a! = 2047.97
dim a(32000), b(32000)
dim a(16382)
dim byte a(40000)
a = 1 << 16
a = -32768 / -1
a = -32768 mod -1
a = 32767 * 2 / 0
a = b<=c : d = e>=f : g = h<>i : j = k<<2 : l = m>>n
incbin "NOTTHERE.BIN"
incbin 5
'''

    def test_wrong_lines(self):
        for line in self.WRONG.strip('\n').split('\n'):
            with self.subTest(line=line):
                self.same(line)

    def test_blocks_left_open(self):
        self.same('if a then\nwhile b\nrepeat')
        self.same('a = 1\nfor i = 1 to 3\n\n\n')
        self.same('\n'.join('if a then' for _ in range(17)))
        self.same('\n'.join('if a then' for _ in range(16)) + '\n' + '\n'.join(['endif'] * 16))

    def test_labels(self):
        self.same(':here\na = 1\n:here')
        self.same('goto b\ngoto a\n:a\n')
        self.same('gosub a : goto b\n:a return\n\n')
        self.same('a = @here + 3 : b = @there - 1\n:here\nwords @here, @there + 2, 7\n:there data 1')
        self.same('restore x\ndata 1, 2\n:x data 3\nrestore x : restore\nread a')

    def test_empty_and_comments(self):
        self.same('')
        self.same('\n\n\n')
        self.same("' nothing\nrem nothing : a = 1\na = 1 ' something\n")
        self.same('  a = 1\n      b = 2\n')


class Grammar:
    """Random programs. Most of what it writes is right."""

    def __init__(self, rng):
        self.rng = rng
        self.loops = []                 # the loops a statement is inside

    def pick(self, *choices):
        return self.rng.choice(choices)

    def number(self):
        r = self.rng
        return self.pick(
            str(r.choice([0, 1, 2, 3, 4, 5, 7, 8, 15, 16, 100, 127, 128, 255, 256, 257, 1000,
                          2047, 2048, 4096, 32767, 32768, 65535])),
            '&%X' % r.randrange(65536), '&X%s' % bin(r.randrange(256))[2:],
            str(r.randrange(10)), str(r.randrange(300)))

    def fixed(self):
        r = self.rng
        return '%d.%s' % (r.choice([0, 1, 2, 10, 100, 2047]),
                          r.choice(['0', '5', '25', '0625', '03125', '99', '96875', '']))

    def atom(self, kind):
        e = lambda: self.expression(1, 'int')
        if kind == 'str':
            return self.pick(lambda: '"abc"', lambda: '""', lambda: 's$', lambda: 'n$', lambda: 'w$',
                             lambda: 'chr$(%s)' % e(), lambda: 'str$(%s)' % e(),
                             lambda: 'hex$(%s)' % e(), lambda: 'hex$(%s, %s)' % (e(), self.number()),
                             lambda: 'inkey$')()
        if kind == 'fix':
            return self.pick(lambda: 'x!', lambda: 'y!', self.fixed, lambda: 'H!',
                             lambda: 'f!(%s)' % e(), lambda: 'sin(%s)' % e(), lambda: 'cos(a)',
                             lambda: 'cos(b, x!)')()
        return self.pick(
            lambda: 'a', lambda: 'b', lambda: 'c', lambda: 'p', lambda: 'q', self.number, self.number,
            lambda: 'K', lambda: 'true', lambda: 'key_space',
            lambda: 't(%s)' % e(), lambda: 'u(%s)' % e(), lambda: 'm(%s, %s)' % (e(), e()),
            lambda: 't(2)', lambda: 'u(1)', lambda: 'm(1, 2)',
            lambda: 'peek(%s)' % e(), lambda: 'dpeek(%s)' % e(), lambda: 'rnd(%s)' % self.number(),
            lambda: 'time', lambda: 'len(%s)' % self.atom('str'), lambda: 'asc(%s)' % self.atom('str'),
            lambda: 'int(%s)' % self.atom('fix'), lambda: 'key(%s)' % self.number(), lambda: 'joy(0)',
            lambda: 'collide(a, 1)', lambda: 'mapget(a, b)', lambda: '@lab',
            lambda: '@lab + %s' % self.number(), lambda: 'sin(a, %s)' % e())()

    def expression(self, depth=3, kind=None):
        r = self.rng
        kind = kind or self.pick('int', 'int', 'int', 'int', 'fix', 'str')
        if r.random() < 0.01:
            kind = self.pick('int', 'fix', 'str')        # the wrong kind, now and then
        if depth <= 0 or r.random() < 0.3:
            return self.atom(kind)
        sub = lambda k=kind: self.expression(depth - 1, k)
        if kind == 'str':
            return '%s + %s' % (sub(), self.atom('str')) if r.random() < 0.6 else self.atom('str')
        pick = r.random()
        if pick < 0.08:
            return '-' + sub()
        if pick < 0.16:
            return '(%s)' % sub()
        if pick < 0.24:
            name = self.pick('abs', 'min', 'max')
            return '%s(%s)' % (name, ', '.join(sub() for _ in range(1 if name == 'abs' else 2)))
        if kind == 'fix':
            op = self.pick('+', '-', '*', '/')
            if r.random() < 0.3:                        # with an integer
                small = self.pick('a', 'p', '2', '3', '16', 't(1)', self.number())
                return '%s %s %s' % ((sub(), op, small) if r.random() < 0.6 else (small, op, sub()))
            return '%s %s %s' % (sub(), op, sub())
        if pick < 0.30:
            return 'not ' + sub()
        if pick < 0.34:
            return 'sgn(%s)' % sub(self.pick('int', 'fix'))
        if pick < 0.50:                                 # a relation, of any kind
            inner = self.pick('int', 'int', 'fix', 'str')
            text = '%s %s %s' % (sub(inner), self.pick('=', '<>', '<', '>', '<=', '>='), sub(inner))
            return text if inner == 'int' else '(%s)' % text
        op = self.pick('+', '-', '*', '/', '+', '-', 'and', 'or', 'xor', 'mod', '<<', '>>')
        return '%s %s %s' % (sub(), op, self.number() if r.random() < 0.3 else sub())

    def condition(self):
        return self.expression(3, self.pick('int', 'int', 'fix'))

    def target(self):
        return self.pick(('a', 'int'), ('b', 'int'), ('p', 'int'), ('q', 'int'), ('x!', 'fix'),
                         ('y!', 'fix'), ('s$', 'str'), ('w$', 'str'), ('t(%s)' % self.expression(1, 'int'), 'int'),
                         ('u(%s)' % self.expression(1, 'int'), 'int'), ('t(1)', 'int'), ('u(2)', 'int'),
                         ('m(%s, 2)' % self.expression(1, 'int'), 'int'),
                         ('f!(%s)' % self.expression(1, 'int'), 'fix'))

    def simple(self):
        r = self.rng
        pick = r.random()
        if pick < 0.45:
            name, kind = self.target()
            if r.random() < 0.15 and kind == 'int':
                return '%s = %s %s %s' % (name, name, self.pick('+', '-'), self.pick('1', '1', '2', 'a'))
            return '%s = %s' % (name, self.expression(3, kind))
        if pick < 0.55:
            items = [self.expression(2) for _ in range(r.randrange(4))]
            return 'print ' + self.pick('; ', ';', ' ; ').join(items) + self.pick('', '', ';')
        if pick < 0.75:
            name, low, high = self.pick(
                ('mode', 1, 1), ('cls', 0, 0), ('locate', 2, 2), ('pen', 1, 1), ('paper', 1, 1),
                ('ink', 2, 3), ('border', 1, 2), ('frame', 0, 0), ('pause', 1, 1), ('plot', 3, 3),
                ('line', 5, 5), ('fill', 5, 5), ('blit', 3, 3), ('blitm', 3, 3), ('blitx', 3, 3),
                ('sprite', 4, 4), ('spriteoff', 1, 1), ('sprites', 0, 0), ('tileset', 3, 3),
                ('tile', 3, 3), ('drawmap', 3, 3), ('sound', 3, 4), ('randomize', 0, 1),
                ('poke', 2, 2), ('dpoke', 2, 2), ('call', 1, 1))
            count = r.randint(low, high) if r.random() > 0.01 else r.randrange(7)
            return (name + ' ' + ', '.join(self.expression(2, self.pick('int', 'int', 'int', 'fix'))
                                           for _ in range(count))).strip()
        if pick < 0.80:
            if self.loops and r.random() < 0.3:
                return 'exit ' + r.choice(self.loops)
            if r.random() < 0.03:
                return self.pick('exit for', 'exit while', 'exit repeat')
            return self.pick('goto lab', 'gosub lab', 'return', 'end', 'restore', 'restore lab',
                             'on %s goto lab, lab2' % self.expression(2, 'int'), 'on a gosub lab')
        if pick < 0.86:
            return 'read ' + ', '.join(self.target()[0] for _ in range(r.randint(1, 3)))
        if pick < 0.90:
            return 'data ' + ', '.join(self.pick(self.number(), self.fixed(), '"text"', '-5')
                                       for _ in range(r.randint(1, 4)))
        if pick < 0.94:
            return self.pick('bytes ', 'inline ') + ', '.join(
                self.pick(str(r.randrange(256)), '-%d' % r.randrange(129), 'K', '&FF')
                for _ in range(r.randint(1, 6)))
        if pick < 0.97:
            return 'words ' + ', '.join(self.pick(self.number(), '@lab', '@lab2 + 4', '-1')
                                        for _ in range(r.randint(1, 4)))
        mode = r.randrange(3)
        per = (2, 4, 8)[mode]
        pens = ('0123456789abcdefABCDEF. ', '0123. ', '01. ')[mode]
        rows = ['"%s"' % ''.join(r.choice(pens) for _ in range(per * r.randint(1, 3)))
                for _ in range(r.randint(1, 3))]
        return '%s %d, %s' % (self.pick('pixels', 'pixelsm'), mode, ', '.join(rows))

    def block(self, depth, lines, indent=''):
        r = self.rng
        for _ in range(r.randint(1, 4)):
            pick = r.random()
            if depth <= 0 or pick < 0.55:
                lines.append(indent + ' : '.join(self.simple() for _ in range(self.pick(1, 1, 1, 2))))
            elif pick < 0.62:
                lines.append(indent + 'if %s then %s%s' % (
                    self.condition(), self.simple(),
                    self.pick('', '', ' else ' + self.simple(), ' : ' + self.simple())))
            elif pick < 0.66:
                lines.append(indent + 'if %s then goto lab' % self.condition())
            elif pick < 0.76:
                lines.append(indent + 'if %s then' % self.condition())
                self.block(depth - 1, lines, indent + '  ')
                for _ in range(self.pick(0, 0, 1)):
                    lines.append(indent + 'elseif %s then' % self.condition())
                    self.block(depth - 1, lines, indent + '  ')
                if r.random() < 0.4:
                    lines.append(indent + 'else')
                    self.block(depth - 1, lines, indent + '  ')
                lines.append(indent + 'endif')
            elif pick < 0.82:
                lines.append(indent + 'while %s' % self.condition())
                self.loop('while', depth, lines, indent)
                lines.append(indent + 'wend')
            elif pick < 0.88:
                lines.append(indent + 'repeat')
                self.loop('repeat', depth, lines, indent)
                lines.append(indent + 'until %s' % self.condition())
            else:
                name, kind = self.pick(('a', 'int'), ('i', 'int'), ('p', 'int'), ('q', 'int'),
                                       ('x!', 'fix'), ('g!', 'fix'))
                small = name in 'pq'
                first = self.pick(self.expression(1, kind), '1', '0', '10')
                last = self.pick(self.expression(1, kind), '10', '255' if small else '1000', '0', 'b')
                step = self.pick('', '', '', '', ' step 1', ' step -1', ' step 2', ' step -3', ' step K')
                if r.random() < 0.05:
                    step = self.pick(' step 0.5', ' step 300', ' step -255', ' step 0', ' step a')
                lines.append(indent + 'for %s = %s to %s%s' % (name, first, last, step))
                self.loop('for', depth, lines, indent)
                lines.append(indent + 'next' + self.pick('', '', ' ' + name))

    def loop(self, kind, depth, lines, indent):
        self.loops.append(kind)
        self.block(depth - 1, lines, indent + '  ')
        self.loops.pop()

    def program(self):
        lines = ['byte p, q', 'dim t(3), m(2, 3), f!(3)', 'dim byte u(3)', 'dim w$*10',
                 'const K = 5', 'const H! = 1.5', ':lab']
        self.block(2, lines)
        lines.append(':lab2 data 1, 2, "three"')
        self.block(1, lines)
        return '\n'.join(lines)


class Constants:
    """Random expressions of constants: what the compiler works out itself."""

    INTS = [0, 1, 2, 3, 7, 8, 15, 16, 17, 100, 255, 256, 1000, 2047, 2048, 4095, 4096, 12345,
            32767, 32768, 40000, 65535]

    def __init__(self, rng):
        self.rng = rng

    def literal(self, fixed):
        r = self.rng
        if fixed:
            return '%d.%s' % (r.choice([0, 1, 2, 7, 100, 2046, 2047, 2048, 4095, 4096, 70000]),
                              ''.join(r.choice('0123456789') for _ in range(r.randrange(12))))
        pick = r.random()
        if pick < 0.5:
            return str(r.choice(self.INTS))
        if pick < 0.7:
            return '&%x' % r.randrange(70000)
        if pick < 0.8:
            return '&h%X' % r.randrange(70000)
        if pick < 0.9:
            return '&x' + bin(r.randrange(1 << r.randrange(1, 18)))[2:]
        return str(r.randrange(70000))

    def expression(self, depth, fixed):
        r = self.rng
        sub = lambda: self.expression(depth - 1, fixed)
        if depth == 0 or r.random() < 0.3:
            return ('-' if r.random() < 0.2 else '') + self.literal(fixed and r.random() < 0.7)
        pick = r.random()
        if pick < 0.1:
            return '(%s)' % sub()
        if pick < 0.2:
            return '%s(%s)' % (r.choice(['abs', 'sgn', 'int'] if fixed else ['abs', 'sgn']), sub())
        if pick < 0.3:
            return '%s(%s, %s)' % (r.choice(['min', 'max']), sub(), sub())
        if not fixed and pick < 0.37:
            return 'not ' + sub()
        relations = ['=', '<>', '<', '>', '<=', '>=']
        operators = ['+', '-', '*', '/'] + ([] if fixed else ['mod', 'and', 'or', 'xor', '<<', '>>'])
        return '%s %s %s' % (sub(), r.choice(operators + relations), sub())

    def line(self):
        fixed = self.rng.random() < 0.4
        mark = '!' if fixed else ''
        form = self.rng.choice(['const c%s = %%s' % mark, 'print %s', 'a%s = %%s' % mark, 'words %s'])
        return form % self.expression(self.rng.randrange(1, 4), fixed)


class Random(Differential):
    PROGRAMS = 300

    def test_constants(self):
        constants = Constants(random.Random(5))
        for _ in range(800):
            self.same(constants.line())

    def test_a_long_program(self):
        """A text that fills both of its pages: 1000 lines and more."""
        head = ['byte p, q', 'dim t(3), m(2, 3), f!(3)', 'dim byte u(3)', 'dim w$*10',
                'const K = 5', 'const H! = 1.5', ':lab', ':lab2 data 1']
        body, size, seed = [], 0, 0
        while size < 29500:
            seed += 1
            lines = []
            Grammar(random.Random(seed)).block(2, lines)
            if reference('\n'.join(head + lines))[0] != 'ok':
                continue
            lines += ['n%d = %d : gosub sub%d' % (seed % 50, seed, seed % 7), "' " + 'x' * (seed % 40)]
            stored = sum(len(sbtokens.tokenize(line)) + 1 for line in lines)
            if size + stored <= 31000:
                body += lines
                size += stored
        text = '\n'.join(head + [':sub%d return' % number for number in range(7)] + body)
        self.assertEqual(reference(text)[0], 'ok')
        self.same(text)

    def test_random_expressions(self):
        for seed in range(40):
            model = Model(random.Random(seed))
            lines = model.setup() + [model.statement()[0] for _ in range(40)]
            self.same('\n'.join(lines))

    def test_random_programs(self):
        outcomes = {}
        for seed in range(self.PROGRAMS):
            text = Grammar(random.Random(seed)).program()
            self.same(text)
            outcome = reference(text)
            key = outcome[1] if outcome[0] == 'error' else 0
            outcomes[key] = outcomes.get(key, 0) + 1
        # Enough of them are whole programs, and enough are not.
        self.assertGreater(outcomes.get(0, 0), self.PROGRAMS // 4, outcomes)
        self.assertGreater(len(outcomes), 4, outcomes)


if __name__ == '__main__':
    unittest.main()
