"""The IDE's tokenizer gives the bytes of tools/sbtokens.py."""
import glob
import os
import random
import unittest

from common import ROOT
from ide import XBUF, Ide

import sbtokens

TEXT = 0x7C00           # in the bank, above the IDE's own bytes


class Tokens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Ide()

    def stored(self, line):
        """-> the stored bytes, or the number of the error."""
        m = self.m
        data = line.encode('latin-1')
        m.poke(TEXT, data)
        r = m.call('TK_TOKENIZE', hl=TEXT, bc=len(data) << 8)
        if r.carry:
            return r.a
        return bytes(m.peek(XBUF, m.peek(XBUF)[0]))

    def text(self, stored):
        m = self.m
        m.poke(XBUF, stored)
        r = m.call('TK_DETOKENIZE', hl=XBUF, de=TEXT)
        return bytes(m.peek(TEXT, r.a)).decode('latin-1')

    def same(self, line):
        try:
            wanted = sbtokens.tokenize(line)
        except sbtokens.TokenError as error:
            wanted = 3 if 'too long' in str(error) else 2
        self.assertEqual(self.stored(line), wanted, repr(line))
        if isinstance(wanted, bytes):
            self.assertEqual(self.text(wanted), sbtokens.detokenize(wanted), repr(line))

    def test_every_line_of_the_repository(self):
        files = (glob.glob(os.path.join(ROOT, 'examples', '*.sb')) +
                 glob.glob(os.path.join(ROOT, 'tests', 'programs', '*.sb')) +
                 glob.glob(os.path.join(ROOT, 'bench', '*.sb')))
        self.assertGreater(len(files), 10)
        count = 0
        for path in sorted(files):
            with open(path, encoding='latin-1') as f:
                for line in f.read().splitlines():
                    if len(line) <= 255:
                        self.same(line)
                        count += 1
        self.assertGreater(count, 500)

    def test_the_examples_of_the_document(self):
        for line in sbtokens.EXAMPLES:
            self.same(line)

    def test_every_keyword(self):
        for keyword in sbtokens.KEYWORDS:
            for line in (keyword, keyword.upper(), keyword + 'x', 'x' + keyword, keyword + ' 1',
                         keyword + '$', keyword + '%', '1' + keyword, keyword + '(1)', keyword[:-1]):
                self.same(line)

    def test_corners(self):
        for line in ['', ' ', '    ', '\t', '\tx', ' \t x \t ', 'a\tb', '"a\tb"', "' \t ", '&', '&&', '&g',
                     '&X', '&X2', '&X1012', '&x10 and 1', '&H', '&Hg', '&HFg', '&hffand', '&FFand',
                     '&1', '&fx', '&XA', '&HX1', 'a&b', '"', '"abc', '"a" b "c', "'", "a ' b \" c",
                     'rem', 'rem"x', 'REM goto', 'remx goto', 'x<=y', 'x<y', 'x<>y', 'x><y', 'x>>=y',
                     'x<<<y', '<', '>', '=<', 'a_b$ = c%!', 'a$$', 'x!=1', '1to5', 'for i=1to 5',
                     'if a then:else', ':label', ':.local', 'a.b', 'x = 1.5', 'goto goto',
                     '"\xe9\xff"', "' \x01\xff", 'x \x7f', 'x \x80', '\x01', 'a\xa3', '{|}~',
                     'print "a";:print', 'x=-1', 'time%', 'chr$(1)+str$(2)', 'CHR$(1)', 'Chr$',
                     ' ' * 255, ' ' * 254 + 'x', '\t' * 127 + 'x', '\t' * 128 + 'x']:
            self.same(line)

    def test_lengths(self):
        for n in (250, 251, 252, 253, 254, 255):
            self.same('x' * n)
            self.same('"' + 'x' * (n - 1))
            self.same("'" + '\t' * (n // 2))
            self.same((' ' + 'goto ' * (n // 5))[:255])
            self.same('rem' + 'y' * (n - 3))
        self.same('<=' * 127)
        self.same('<<' * 126 + 'ab')

    def test_random_lines(self):
        rng = random.Random(8)
        pieces = (list(sbtokens.KEYWORDS) + ['x', 'y1', 'a_b', 'n$', 'k%', 'f!', '"s t"', "'c", '&FF', '&X10',
                                             '&h1F', '1', '25', ' ', '  ', '\t', ':', ',', ';', '(', ')', '=',
                                             '+', '-', '*', '/', '<', '>', '@', '.', '"', '&', '_', '$'])
        for _ in range(3000):
            line = ''.join(rng.choice(pieces) + rng.choice(('', ' ')) for _ in range(rng.randrange(12)))
            if rng.random() < 0.3:
                line = line.upper()
            self.same(line[:255])

    def test_where_the_error_is(self):
        m = self.m
        m.poke(TEXT, b'  x = \x80 + 1')
        r = m.call('TK_TOKENIZE', hl=TEXT, bc=12 << 8)
        self.assertTrue(r.carry)
        self.assertEqual((r.a, r.bc & 255), (2, 6))

    def test_a_long_text_comes_back_cut(self):
        # 252 tokens of six letters each: far more text than a line holds.
        stored = bytes([255, 0] + [sbtokens.KEYWORDS['elseif']] * 252 + [0])
        self.assertEqual(self.text(stored), ('elseif' * 252)[:255])

    def test_a_token_no_keyword_has(self):
        self.assertEqual(self.text(bytes([6, 0, 0x41, 0xFE, 0x42, 0])), 'AB')


if __name__ == '__main__':
    unittest.main()
