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
        return 'error', error.number, error.line, error.column, error.file_line


def native(text, debug=False):
    result = MACHINE.compile(text, debug=debug)
    if result.error:
        return 'error', result.error, result.line, result.column, result.file_line
    return 'ok', result.code


def describe(outcome):
    if outcome[0] == 'error':
        return 'error %d at line %d, column %d' % outcome[1:4] + (', line %d of its file' % outcome[4] if outcome[4] else '')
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
        for path in glob.glob(os.path.join(PROGRAMS, '*.SB')):
            with open(path, 'rb') as f: # texts as the editor saves them, for INCLUDE
                MACHINE.files[os.path.basename(path)] = f.read()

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


for pattern in ('tests/programs/*.sb', 'examples/*.sb', 'bench/*.sb', 'tracker/*.sb', 'sprites/*.sb', 'lesson/*.sb'):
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

    INCLUDES = [
        'include "PART.SB"\nfor i = 1 to LIMIT : twice i : next\nprint total; peek(@table + 1)',
        'total = 1\n  include "PART.SB"\ntwice 4\ninclude "MORE.SB"\nthrice 2\nprint total',
        'thrice 1\nif total then\ninclude "MORE.SB"\nendif\ninclude "EMPTY.SB"\ninclude "NOEND.SB"',
        'include "NOEND.SB"',
        'include "x"', 'include 5', 'include "PART.SB" : print 1', 'a = 1 : include "PART.SB"',
        'a = 1\ninclude "NESTED.SB"', 'a = 1\n\ninclude "WRONG.SB"\nprint 2', 'include "OPEN.SB"\nprint 1',
        'include "PART.SB"\ninclude "PART.SB"', 'include "PART.SB"\ngoto nowhere',
        'include "PART.SB"\nx = 1 / 0', 'include', 'include "PART.SB', 'include "MORE.SB" \' a part',
    ]

    def test_files_that_are_included(self):
        """The lines of a file, where its INCLUDE is; and an error in one
        of them is of the whole line of the INCLUDE."""
        for text in self.INCLUDES:
            with self.subTest(text=text):
                self.same(text)
                self.assertIsNone(MACHINE.reading)          # no file is left open
        want = reference(self.INCLUDES[0])
        self.assertEqual(want[0], 'ok')
        # Which line of the file: the editor says it, the cursor being on the INCLUDE.
        for text, error, line, inside in (('a = 1\n\ninclude "WRONG.SB"\nprint 2', 1, 3, 2),
                                          ('a = 1\ninclude "NESTED.SB"', 25, 2, 2),
                                          ('include "PART.SB"\ninclude "PART.SB"', 10, 2, 3),     # its PROC, met first
                                          ('include "LONGLINE.SB"', 3, 1, 1),
                                          ('include "PART.SB"\ngoto nowhere', 5, 2, 0),
                                          ('include "OPEN.SB"\nprint 1', 15, 1, 0),
                                          ('include "x"', 21, 1, 0)):
            for outcome in (reference(text), native(text)):
                self.assertEqual((outcome[1], outcome[2], outcome[4]), (error, line, inside), text)
        self.assertEqual(reference('include "LONGLINE.SB"')[:3], ('error', 3, 1))
        self.assertEqual(native('include "LONGLINE.SB"')[:3], ('error', 3, 1))

    def test_included_files_as_the_editor_writes_them(self):
        """The same files as stored lines, in a file with a header: the
        same programs, and the same errors at the same lines."""
        import sbtext
        plain, headers, loads = dict(MACHINE.files), set(MACHINE.headers), dict(MACHINE.loads)
        try:
            stored = 0
            for name, data in plain.items():
                if name.endswith('.SB'):
                    try:
                        lines = sbtext.stored(data.split(b'\x1a')[0].decode('latin-1').splitlines())
                    except ValueError:
                        continue                            # a line the editor would not have stored
                    MACHINE.files[name], MACHINE.loads[name] = sbtext.to_file(lines)
                    MACHINE.headers.add(name)
                    stored += 1
            self.assertGreaterEqual(stored, 4)
            # The byte that ends a text is one of a stored line: here a length, twice.
            odd = ["' a line of 26 bytes, ...", 'const ODD = 26', "' and one more after it"]
            MACHINE.files['ODD.SB'] = '\r\n'.join(odd).encode()
            want = native('include "ODD.SB"\nprint ODD')
            self.assertEqual(want[0], 'ok')
            MACHINE.files['ODD.SB'], MACHINE.loads['ODD.SB'] = sbtext.to_file(sbtext.stored(odd))
            MACHINE.headers.add('ODD.SB')
            self.assertEqual(MACHINE.files['ODD.SB'].count(0x1A), 2)
            self.assertEqual(native('include "ODD.SB"\nprint ODD'), want)
            for text in self.INCLUDES:
                with self.subTest(text=text):
                    self.same(text)
                    self.assertIsNone(MACHINE.reading)
            for text, error, line, inside in (('a = 1\n\ninclude "WRONG.SB"\nprint 2', 1, 3, 2),
                                              ('include "PART.SB"\ninclude "PART.SB"', 10, 2, 3)):
                outcome = native(text)
                self.assertEqual((outcome[1], outcome[2], outcome[4]), (error, line, inside), text)
            # A file that is cut short, and a text of more than 26K (its last lines are first in the file).
            whole = MACHINE.files['PART.SB']
            for data, load in ((whole[:-1], 0x4000), (whole[:-3], 0x4000), (whole + b'\x02', 0x4000),
                               (whole, 0x3F00)):
                MACHINE.files['PART.SB'], MACHINE.loads['PART.SB'] = data, load
                outcome = native('a = 1\ninclude "PART.SB"')
                self.assertEqual(outcome[:3], ('error', 29, 2), (len(data), load))
                self.assertIsNone(MACHINE.reading)
        finally:
            MACHINE.files, MACHINE.headers, MACHINE.loads = plain, headers, loads

    NEW = ['flip', 'a = 1\nflip\nprint a', 'dim byte r(99)\npreshift @p, @r(0)\n:p bytes 1, 1, 255, 0',
           'bank 0, 1, 2, 3, 4', 'bank 1, 2, 3', 'preshift 1', 'flip 1', 'x = bank', 'x = flip',
           'x = preshift', 'dim a(3000)\nflip', 'include "PART.SB"\nflip\ntwice 2\nprint total']

    def test_the_last_of_m7(self):
        """PRESHIFT, FLIP and BANK are commands like any other; with FLIP
        the variables go above the second screen, and the program must
        end below it."""
        for text in self.NEW:
            with self.subTest(text=text):
                self.same(text)
        long = ''.join('a = a + %d\n' % n for n in range(1500))
        self.same(long + 'flip')
        self.same('flip\n' + long)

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

    # Programs with procedures, their lines separated by |. Most are wrong.
    PROCEDURES = '''
proc p|proc p
proc true
x = 1 : proc p
:here proc p
if a then|proc p|endproc|endif
proc p|proc q|endproc|endproc
endproc
local a
proc p|local a, a|endproc
proc p(a, a)|endproc
proc p(a, a!, a$, byte b)|endproc
proc p(byte a$)|endproc
proc p(byte a!)|endproc
proc p(a|endproc
proc p(a,)|endproc
proc
proc 5
proc p()|endproc|p
proc p|endproc|p 1
proc p(a)|endproc|p
proc p(a)|endproc|p 1, 2
proc p(a)|endproc|p 1,
proc p(a)|endproc|p "x"
proc p(a$)|endproc|p 1
proc p(a$, b!, byte c)|endproc|p "x" + a$, 1, 300 : p left$(b$, 2), 1.5, c + 1
proc p|endproc|x = p
proc p|endproc|p = 1
proc p|endproc|dim p(3)
proc p|endproc|const p = 3
proc p|endproc|for p = 1 to 3
proc p|endproc|:p
:p|proc p|endproc
proc p|while a|endproc
proc p
proc p|if a then|endproc
proc p(a)|local a|endproc
proc p(a)|local b, c!, d$|b = a : c! = b : d$ = "x" : a = len(d$)|endproc|b = 1 : d$ = "y"
proc p|a = 1|local a|a = 2|endproc
proc p|local byte a, b|local dim t(3), byte u(2, 2)|a = t(b) + u(a, b)|endproc
const K = 3|proc p|local dim a(K), b$ * K|local byte c, d|a(1) = c : b$ = "abcdef"|endproc
proc p|local dim a(nn)|endproc
proc p|local byte a$|endproc
proc p|local dim a$|endproc
proc p|local i|for i = 1 to 3|next i|endproc
proc p|local i|for j = 1 to 3|next i|endproc
proc p(i)|for i = 1 to 3|next i|endproc|for i = 1 to 2|next i
goto .x
proc p|goto .x|endproc|:.x
proc p|:.x|endproc|proc q|:.x|goto .x|endproc|:.x|goto .x
proc p|:.x|:.x|endproc
proc p|restore .d|read a|return|:.d data 1, 2|endproc|:.d data 3|restore .d|x = @.d
proc p|on a goto .x, .y, z|:.x|:.y|endproc|:z
proc p|if a then goto .x|:.x|endproc
gosub p : goto p|proc p|endproc
p 1, 2 : p 3, 4|proc p(a, b)|print a + b|endproc
proc p(a, b) : print a + b : endproc : p 1, 2
proc p(a)|if a > 0 then p a - 1|return|endproc|p 3
proc p(a)|q a|endproc|proc q(a)|p a|endproc
x = proc
x = local 3
proc p|endproc extra
proc p|endproc|p : p : if a then p else p
x$ = left$(a$)
x$ = left$(1, 2)
x$ = left$(a$, "b")
x$ = mid$(a$, 1, "c")
x$ = mid$(a$, 1, 2, 3)
x$ = mid$(a$)
x = val(1)
x = val()
x = val("1" + a$) + 2 * val(a$)
x$ = a$ + left$(b$, 2) + mid$(c$, 2, 3) + right$(d$, n) + mid$(a$, n + 1)
x$ = left$(a$, len(b$ + c$))
x$ = left$(a$, val(left$(b$, 1)))
x$ = mid$(a$, 1, val(right$(b$, 1)))
x$ = left$(a$ + b$, 3) + c$
x$ = a$ + left$(b$ + c$, 2)
x$ = left$(right$(mid$(a$, 2, 9), 5), 2)
if left$(a$, 1) = right$(b$, 1) then x = 1
if left$(a$, 1) = b$ then x = 1 else if "x" < mid$(a$, 2) then x = 2
x = len(left$(a$, 2.5)) + asc(mid$(a$, x!, 1)) + val(right$(a$, 1))
print left$(a$, 3); mid$("abc", 2); val("12")
x$ = left$ : y$ = mid$(
dim a$(3)|a$(1) = "x" : a$(i) = a$(i + 1) + "y" : print a$(2); len(a$(i))
dim a$(3, 3)
dim a$(-1)
dim a$(3) * 0
dim a$(3) * 256
dim a$(300) * 255
dim a$(255) * 255, b$(0) * 1, c$(0), d$ * 1
dim a$
dim a$ *
dim a$(
dim byte a$(3)
dim a$(3)|a$ = "x"
dim a$(3)|x$ = a$
dim a$(3)|a$(1, 2) = "x"
a$(1) = "x"
dim a$(3) * 5, b$(2)|if a$(i) = b$(j) then x = 1
dim a$(3) * 5, b$(2)|if a$(i) + "x" = b$(j) then x = 1
dim a$(3) * 5, b$(2)|if a$(i) >= b$(j) + "x" then x = 1
dim a$(3)|if a$(i) + "x" = chr$(1) then x = 1
dim a$(3)|if chr$(2) > a$(i) then x = 1 else if a$(1) <= str$(x) then x = 2
dim a$(3)|if a$(1) = a$(2) then x = 1
dim a$(3)|if a$(i) < "m" then x = 1 else if "m" < a$(i) then x = 2
dim a$(3)|read a$(0), a$(i), x, x$|data "a", "b", 3, "c"
dim a$(3)|x$ = "a" + a$(i) + left$(a$(i + 1), 2) + a$(len(a$(1)))
dim a$(3)|x$ = "a" + a$(len(b$ + c$))
dim a$(3)|x = val(a$(i)) + asc(a$(2))
dim a$(3)|for a$(1) = 1 to 2
dim a$(3)|a$(i) = mid$(a$(i), 2) : a$(a$(1) = "x") = "y"
proc p|local dim a$(2) * 4|a$(1) = "abcdefg"|endproc
proc p(t$)|endproc|dim a$(3)|p a$(i) : p a$(2) + a$(i)
every 50 gosub a : after n * 2 gosub a : every 0 gosub a|:a return
every 50 goto a|:a
every gosub a|:a
every 50 gosub
every "x" gosub a|:a
every 1.5 gosub a|:a
after 10 gosub nowhere
proc p|after 5 gosub .x : every 5 gosub p|:.x|endproc
x = every
x = after 3
env 1, 2, 3, 4, 5 : sfx 1, @zap : music @tune : music 0|:tune words @zap, 0, 0|:zap bytes 37, 4, 255
env 1, 2, 3, 4
env 1, 2, 3, 4, 5, 6
sfx 1
music
music "tune"
x = music
x = env + sfx
load "SCREEN.BIN", &C000 : save "PART", &C000 + i * 80, 80
dim byte a(9)|load n$ + str$(i) + ".bin", @a(0) : save left$(n$, 4), @a(i), len(n$ + "x")
load "A"
load "A",
load 5, 6
load "A", "B"
load "A", 1.5 : save "A", x!, y!
save "A", 5
save "A", 5,
save "A", 5, "B"
save x$ + y$, a + b, a * b : load x$ + y$, a + b
x = load
scroll 1, 0 : scroll -dx, dy * 2 : scroll 0, 0
scroll 1
scroll 1, 2, 3
scroll "a", 1
x = scroll
scroll = 1
dim a(3), m(2, 2)|dim byte b(5)|dim s$(2) * 7|x = @a(1) + @b(i) + @m(i, j) + @s$(2) + @s$(i)
x = @a(1)
const K = 3|x = @K(1)
dim a(3)|x = @a
dim a(3)|x = @a(1, 2) : y = @a()
proc p|local dim t(3)|x = @t(i) + @.l|:.l|endproc
'''

    def test_procedures(self):
        for line in self.PROCEDURES.strip('\n').split('\n'):
            with self.subTest(line=line):
                self.same(line.replace('|', '\n'))

    def test_many_procedures(self):
        many = lambda count: '\n'.join('proc p%d(a%d)\nendproc' % (i, i) for i in range(count))
        self.same(many(127) + '\np126 5\n')
        self.same(many(128))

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
                             lambda: 'inkey$', lambda: 'z$', lambda: self.slice(),
                             lambda: 'sa$(1)', lambda: 'sa$(%s)' % e())()
        if kind == 'fix':
            return self.pick(lambda: 'x!', lambda: 'y!', self.fixed, lambda: 'H!',
                             lambda: 'f!(%s)' % e(), lambda: 'sin(%s)' % e(), lambda: 'cos(a)',
                             lambda: 'cos(b, x!)')()
        return self.pick(
            lambda: 'a', lambda: 'b', lambda: 'c', lambda: 'p', lambda: 'q', self.number, self.number,
            lambda: 'n', lambda: 'e', lambda: 'i', lambda: 'lt(%s)' % e(),
            lambda: 'val(%s)' % self.atom('str'),
            lambda: 'K', lambda: 'true', lambda: 'key_space',
            lambda: 't(%s)' % e(), lambda: 'u(%s)' % e(), lambda: 'm(%s, %s)' % (e(), e()),
            lambda: 't(2)', lambda: 'u(1)', lambda: 'm(1, 2)',
            lambda: 'peek(%s)' % e(), lambda: 'dpeek(%s)' % e(), lambda: 'rnd(%s)' % self.number(),
            lambda: 'time', lambda: 'len(%s)' % self.atom('str'), lambda: 'asc(%s)' % self.atom('str'),
            lambda: 'int(%s)' % self.atom('fix'), lambda: 'key(%s)' % self.number(), lambda: 'joy(0)',
            lambda: 'collide(a, 1)', lambda: 'mapget(a, b)', lambda: '@lab',
            lambda: '@t(%s)' % e(), lambda: '@u(2)', lambda: '@sa$(%s)' % e(), lambda: '@m(1, %s)' % e(),
            lambda: '@lab + %s' % self.number(), lambda: 'sin(a, %s)' % e())()

    def slice(self):
        """LEFT$, RIGHT$ or MID$ of something plain; now and then of
        something that is not."""
        plain = self.rng.random() < 0.9
        count = lambda: (self.pick('a', 'n', '2', '3', 'p', 't(1)', 'a + 1') if plain
                         else self.expression(1, 'int'))
        string = (self.pick('s$', 'w$', 'z$', '"abcdef"') if plain
                  else self.expression(1, 'str'))
        return self.pick(lambda: 'left$(%s, %s)' % (string, count()),
                         lambda: 'right$(%s, %s)' % (string, count()),
                         lambda: 'mid$(%s, %s)' % (string, count()),
                         lambda: 'mid$(%s, %s, %s)' % (string, count(), count()))()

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
            other = sub(inner)
            if inner == 'str' and r.random() < 0.8:     # two that are not plain are an error
                other = self.pick('s$', 'w$', 'n$', '"abc"')
            text = '%s %s %s' % (sub(inner), self.pick('=', '<>', '<', '>', '<=', '>='), other)
            return text if inner == 'int' else '(%s)' % text
        op = self.pick('+', '-', '*', '/', '+', '-', 'and', 'or', 'xor', 'mod', '<<', '>>')
        return '%s %s %s' % (sub(), op, self.number() if r.random() < 0.3 else sub())

    def condition(self):
        return self.expression(3, self.pick('int', 'int', 'fix'))

    def target(self):
        return self.pick(('a', 'int'), ('b', 'int'), ('p', 'int'), ('q', 'int'), ('x!', 'fix'),
                         ('y!', 'fix'), ('s$', 'str'), ('w$', 'str'), ('t(%s)' % self.expression(1, 'int'), 'int'),
                         ('n', 'int'), ('e', 'int'), ('z$', 'str'), ('d!', 'fix'), ('lt(1)', 'int'),
                         ('sa$(2)', 'str'), ('sa$(%s)' % self.expression(1, 'int'), 'str'),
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
                ('env', 5, 5), ('sfx', 2, 2), ('music', 1, 1), ('scroll', 2, 2),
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
                             'on %s goto lab, lab2' % self.expression(2, 'int'), 'on a gosub lab',
                             'goto .loc', 'gosub .loc', 'restore .loc', 'on a goto .loc, lab',
                             'every %s gosub lab' % self.expression(1, 'int'),
                             'load %s, %s' % (self.expression(1, 'str'), self.expression(2, 'int')),
                             'save %s, %s, %s' % (self.atom('str'), self.expression(1, 'int'),
                                                  self.expression(1, 'int')),
                             'after %s gosub .loc' % self.expression(1, 'int'), 'every 0 gosub pa',
                             'gosub pa', 'pa', 'pa',
                             'pb %s, %s' % (self.expression(2, 'int'), self.expression(2, 'fix')),
                             'pb %s, %s' % (self.expression(1, 'fix'), self.expression(1, 'int')),
                             'pc %s, %s' % (self.expression(2, 'str'), self.expression(2, 'int')),
                             'pc %s, %s' % (self.atom('str'), self.number()),
                             self.pick('pa', 'pa', 'pb', 'pc') + ' ' + ', '.join(
                                 self.expression(1) for _ in range(r.randrange(4))))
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
        lines = ['byte p, q', 'dim t(3), m(2, 3), f!(3), lt(4)', 'dim byte u(3)', 'dim w$*10, sa$(3) * 6',
                 'const K = 5', 'const H! = 1.5', ':lab']
        self.block(2, lines)
        lines.append(':lab2 data 1, 2, "three"')
        self.block(1, lines)
        lines.append(':.loc')
        # Procedures: the names they make their own are names of the
        # program too, so the same statements mean other things in them.
        for header, own in (('proc pa', ['local i, d!, z$', 'local byte e', 'local dim lt(2)']),
                            ('proc pb(n, d!)', ['local dim byte lt(3)']),
                            ('proc pc(z$, byte e)', ['local n'])):
            lines.append(header)
            lines.extend('  ' + line for line in own if self.rng.random() < 0.8)
            for _ in range(self.rng.randrange(3)):
                lines.append('  ' + self.simple())
            lines.append(':.loc data 4')
            if self.rng.random() < 0.3:
                self.block(1, lines, '  ')
            lines.append('endproc')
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
