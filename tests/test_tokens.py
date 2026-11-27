"""tools/sbtokens.py, src/tokens.def and docs/TOKENS.md agree."""
import os
import random
import unittest

import common  # noqa: F401  (puts tools/ on the path)
import sbtokens
from sbtokens import TABLE, TokenError, detokenize, tokenize

EXAMPLE = os.path.join(common.ROOT, 'examples', 'm1demo.sb')


class Table(unittest.TestCase):
    def test_values_and_keywords_are_used_once(self):
        self.assertEqual(len({value for value, _, _, _ in TABLE}), len(TABLE))
        self.assertEqual(len({keyword for _, keyword, _, _ in TABLE}), len(TABLE))

    def test_values_are_in_the_range_of_their_class(self):
        for value, keyword, kind, _ in TABLE:
            low, high = sbtokens.RANGES[kind]
            self.assertTrue(low <= value <= high, keyword)

    def test_keywords_are_lower_case(self):
        for _, keyword, _, _ in TABLE:
            self.assertEqual(keyword, keyword.lower())

    def test_document_is_up_to_date(self):
        with open(sbtokens.TOKENS_DOC) as f:
            document = f.read()
        self.assertEqual(sbtokens.generated(document), document,
                         'run tools/sbtokens.py --doc')


class Lines(unittest.TestCase):
    def test_layout(self):
        self.assertEqual(tokenize(''), bytes([3, 0, 0]))
        self.assertEqual(tokenize('   '), bytes([3, 0, 0]))
        self.assertEqual(tokenize('  x'), bytes([4, 2, ord('x'), 0]))
        self.assertEqual(tokenize('\tx  '), bytes([4, 2, ord('x'), 0]))

    def test_keywords_become_one_byte(self):
        self.assertEqual(tokenize('goto loop'), bytes([9, 0, 0x85]) + b' loop\0')
        self.assertEqual(tokenize('GoTo loop'), tokenize('goto loop'))
        self.assertEqual(tokenize('a<=b'), bytes([6, 0, ord('a'), 0xF5, ord('b'), 0]))
        self.assertEqual(tokenize('chr$(7)'), bytes([7, 0, 0xE2]) + b'(7)\0')

    def test_a_keyword_is_a_whole_name(self):
        for name in ('fori', 'goto_', 'to5', 'endx', 'time$', 'x_for', 'printer'):
            self.assertEqual(tokenize(name)[2:-1], name.encode())

    def test_names_keep_their_case(self):
        self.assertEqual(tokenize('JOY_LEFT')[2:-1], b'JOY_LEFT')

    def test_strings_and_comments_are_left_alone(self):
        self.assertEqual(tokenize('"goto <= for"')[2:-1], b'"goto <= for"')
        self.assertEqual(tokenize('"no end goto')[2:-1], b'"no end goto')
        self.assertEqual(tokenize("' if then <>")[2:-1], b"' if then <>")
        self.assertEqual(tokenize('rem goto <>')[2:-1], bytes([0x80]) + b' goto <>')
        self.assertEqual(tokenize('print "\xe9\xff"')[2:-1], bytes([0x9F]) + b' "\xe9\xff"')

    def test_a_quote_in_a_comment_and_an_apostrophe_in_a_string(self):
        self.assertEqual(tokenize('print "it\'s" \' "for"')[2:-1],
                         bytes([0x9F]) + b' "it\'s" \' "for"')

    def test_hexadecimal_digits_are_not_names(self):
        self.assertEqual(tokenize('&DEF')[2:-1], b'&DEF')
        self.assertEqual(tokenize('&HFF and &X101')[2:-1], b'&HFF ' + bytes([0xF0]) + b' &X101')
        self.assertEqual(tokenize('&FFand')[2:-1], b'&FFand')       # the documented trap

    def test_errors(self):
        for text in ('x = \x80', 'a \x01', 'x' * 253, 'α'):
            with self.assertRaises(TokenError):
                tokenize(text)
        tokenize('x' * 252)

    def test_round_trip_of_the_example_program(self):
        with open(EXAMPLE, encoding='latin-1') as f:
            for line in f.read().splitlines():
                self.assertEqual(detokenize(tokenize(line)), line.rstrip(' '))

    def test_round_trip_of_random_lines(self):
        rng = random.Random(7)
        pieces = [keyword for _, keyword, _, _ in TABLE]
        pieces += ['x', 'Score', 'a$', 'n%', 'v!', '12', '&FF', '1.5', '"a b"', '"it\'s"', '(',
                   ')', ',', ';', ':', '+', '-', '*', '/', '=', '<', '>', '@', '_x'[1:]]
        for _ in range(3000):
            line = ' ' * rng.randrange(5) + ' '.join(rng.choices(pieces, k=rng.randrange(1, 10)))
            if rng.random() < 0.2:
                line += " ' goto \"x"
            stored = tokenize(line)
            text = detokenize(stored)
            self.assertEqual(text, line)
            self.assertEqual(tokenize(text), stored)

    def test_tokenizing_saves_room(self):
        with open(EXAMPLE, encoding='latin-1') as f:
            lines = f.read().splitlines()
        stored = sum(len(tokenize(line)) for line in lines)
        self.assertLess(stored, sum(len(line) + 2 for line in lines))


if __name__ == '__main__':
    unittest.main()
