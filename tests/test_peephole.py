"""The two things M8 made cheaper, and that they still mean the same.

A whole number compared with a constant is one ADC HL, and the answer is
in the overflow flag. A CALL that RETURN or ENDPROC follows is a jump."""
import itertools
import unittest

from common import Computer, runtime_entries
from sbcompiler import compile_source
from test_native import Differential

ENTRIES = runtime_entries()
RELATIONS = {'<': lambda a, b: a < b, '<=': lambda a, b: a <= b, '>': lambda a, b: a > b,
             '>=': lambda a, b: a >= b, '=': lambda a, b: a == b, '<>': lambda a, b: a != b}
CONSTANTS = (-32768, -32767, -32766, -257, -256, -255, -2, -1, 0, 1, 2, 255, 256, 257, 32766, 32767)


def near(constants):
    values = set()
    for k in constants:
        values.update(v for v in (k - 1, k, k + 1) if -32768 <= v <= 32767)
    return sorted(values | {-32768, -20000, -1, 0, 1, 20000, 32767})


def run(source, **more):
    computer = Computer()
    lines = computer.run(compile_source(source, ENTRIES, **more).code, max_ticks=400_000_000)
    return lines, computer


class Comparing(Differential):
    def test_every_relation_against_every_constant(self):
        """As a condition of IF, with the constant on either side, and
        the same as a value: both ways the code is made."""
        values = near(CONSTANTS)
        for k in CONSTANTS:
            tests = ''.join(
                '  if x %s %d then print "1"; else print "0";\n  if %d %s x then print "1"; else print "0";\n'
                '  v = x %s %d : print -v;\n' % (op, k, k, op, op, k) for op in RELATIONS)
            source = 'for n = 1 to %d\n  read x\n%s  print\nnext\nend\ndata %s\n' % (
                len(values), tests, ', '.join(map(str, values)))
            lines, _ = run(source)
            for x, line in zip(values, lines):
                want = ''.join('%d%d%d' % (truth(x, k), truth(k, x), truth(x, k)) for truth in RELATIONS.values())
                self.assertEqual(line, want, 'x = %d against %d' % (x, k))

    def test_in_loops_and_with_and_or(self):
        source = '''
for a = -3 to 3
  n = 0
  while n < 5 and a > -2 : n = n + 1 : wend
  m = 9
  repeat : m = m - 1 : until m <= 6 or a >= 2
  if a < -1 or a > 1 then print "o"; else print "i";
  print n; m; " ";
next
'''
        lines, _ = run(source)
        want = ''
        for a in range(-3, 4):
            n = 5 if a > -2 else 0
            m = 8 if a >= 2 else 6
            want += ('o' if a < -1 or a > 1 else 'i') + '%d%d ' % (n, m)
        self.assertEqual(lines[0], want)

    def test_for_counts_to_its_last_and_no_further(self):
        cases = ((1, 10, 1), (-3, 3, 1), (3, -3, -1), (32760, 32766, 1), (-32760, -32767, -1), (0, 0, 1),
                 (5, 4, 1), (4, 5, -1), (-1, 1, 2), (100, -30000, -8000), (-30000, 15000, 15000),
                 (-20000, -10, 4999), (250, 260, 3))
        source = ''.join('n = 0 : for i = %d to %d step %d : n = n + 1 : next : print n; " "; i\n' % case
                         for case in cases)
        lines, _ = run(source)
        for (first, last, step), line in zip(cases, lines):
            turns, i = 0, first
            while (i <= last) if step > 0 else (i >= last):
                turns, i = turns + 1, i + step
            self.assertEqual(line, '%d %d' % (turns, i), (first, last, step))

    def test_the_code(self):
        """Six bytes, and three fewer than the comparison through the carry."""
        listing = compile_source('if x < 100 then y = 1\nif x > -100 then y = 2\nv = x < 100\n', ENTRIES).listing
        texts = [[text for _, _, text in code] for _, _, code in listing]
        self.assertEqual(texts[1][:5], ['ld hl,(x)', 'ld de,32668', 'or a', 'adc hl,de', 'jp pe,L0'])
        self.assertEqual(texts[2][:5], ['ld hl,(x)', 'ld de,32867', 'or a', 'adc hl,de', 'jp pe,L1'])
        self.assertEqual(texts[3][:8], ['ld hl,(x)', 'ld a,h', 'xor 128', 'ld h,a', 'ld de,32868', 'sbc hl,de',
                                        'ld hl,0', 'jr nc,$+3'])


STATEMENTS = '''print "x"
print n
sound 1, 100, 10
sprites
frame
cls
pause 1
plot 1, 1, 1
poke &C000, n
n = rnd(5)
gosub other
show 1, 2
music 0
call &BB18
every 50 gosub other
read n
restore
randomize 4
scroll 1, 0
locate 1, 1'''.split('\n')


class TailCalls(Differential):
    def program(self, last):
        return ''.join('gosub s%d\n' % n for n in range(len(STATEMENTS))) + 'end\n' + ''.join(
            ':s%d n = n + 1\n%s\n%s\n' % (n, statement, last) for n, statement in enumerate(STATEMENTS)) + (
            ':other return\nproc show(a, b)\nn = a + b\nendproc\ndata 1, 2, 3\n')

    def test_both_compilers_make_the_same_jumps(self):
        self.same(self.program('return'))
        self.same(self.program('if n then return\nreturn'))
        self.same('\n'.join('proc p%d(a)\nn = a\n%s\nendproc' % (n, statement)
                            for n, statement in enumerate(STATEMENTS) if 'show' not in statement)
                  + '\n:other return\ndata 1\n')

    def test_which_calls_become_jumps(self):
        source = '''gosub a
end
:a gosub b
return
:b print n
if n then gosub c
return
:c n = n + 1 : gosub d : return
:d sound 1, 100, 10
:e return
proc p
  q 1
endproc
proc q(x)
  print x;
  if x then return
endproc
'''
        listing = compile_source(source, ENTRIES).listing
        code = {number: [text for _, _, text in lines] for number, _, lines in listing if number}
        self.assertEqual(code[3], ['jp b'])                     # :a gosub b, and RETURN on the next line
        self.assertEqual(code[4], [])
        self.assertEqual(code[6][-1], 'call c')                 # the IF comes to the RETURN too
        self.assertEqual(code[7], ['ret'])
        self.assertEqual(code[8][-1], 'jp d')
        self.assertEqual(code[9][-1], 'call SB_SOUND')          # a label is on the RETURN
        self.assertEqual(code[10], ['ret'])
        self.assertEqual(code[12][-1], 'jp q')                  # ENDPROC
        self.assertEqual(code[13], [])
        self.same(source)

    def test_a_subroutine_that_ends_by_calling_itself_takes_no_stack(self):
        """30,000 deep: with a RET after each CALL the stack would be gone."""
        source = '''n = 30000 : m = 0
gosub down
print m
end
:down m = m + 1 : n = n - 1 : if n = 0 then return
gosub down
return
'''
        lines, _ = run(source)
        self.assertEqual(lines[0], '30000')
        # A program for the editor says at each line which line it is: the
        # CALL is then not the last thing before a RETURN on the next line,
        # and this one fills the stack, as any that calls itself so deep.
        lines, computer = run(source, debug=True)
        self.assertEqual(computer.peek(0x40 + 13)[0], 53)       # Stack full
        # With the RETURN on the line of the GOSUB it is a jump there too.
        lines, computer = run(source.replace('gosub down\nreturn', 'gosub down : return'), debug=True)
        self.assertEqual((lines[0], computer.peek(0x40 + 13)[0]), ('30000', 0))

    def test_what_is_called_last_still_comes_back_to_the_caller(self):
        source = '''a = 0
gosub one
print a
tell 5
print a
end
:one a = a + 1
gosub two
return
:two a = a + 10
gosub three
return
:three a = a + 100
return
proc tell(n)
  a = n
  more n * 2
endproc
proc more(n)
  a = a + n
  print "m";
endproc
'''
        lines, _ = run(source)
        self.assertEqual(lines[:2], ['111', 'm15'])


if __name__ == '__main__':
    unittest.main()
