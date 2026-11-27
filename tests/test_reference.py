"""docs/REFERENCE.md has every keyword of the language and every name it
provides, and each of its examples compiles with both compilers."""
import os
import re
import unittest

from common import ROOT
import sbcompiler
import sbtokens
from test_native import Differential


def page():
    with open(os.path.join(ROOT, 'docs', 'REFERENCE.md')) as f:
        return f.read()


class Reference(Differential):
    def test_every_keyword_has_its_row(self):
        """As the first thing in a row of a table: `keyword ...` or
        `[let] ...`, or among the operators of a row."""
        text = page()
        rows = [line for line in text.split('\n') if line.startswith('|')]
        first_cells = [row.split('|')[1] for row in rows]
        for keyword in sbtokens.KEYWORDS:
            pattern = r'`(\[)?' + re.escape(keyword) + r'(?![a-z$])'
            self.assertTrue(any(re.search(pattern, cell) for cell in first_cells), keyword)

    def test_every_name_the_language_has(self):
        text = page()
        for name in sbcompiler.PREDEFINED:
            self.assertIn('`%s`' % (name if name in ('true', 'false') else name.upper()), text, name)

    def test_the_values_of_the_names(self):
        """A row of names, then their values in the same order."""
        text = page()
        for row in re.findall(r'^\| (`(?:JOY|KEY)_[^|]*) \| ([0-9, ]+) \|', text, re.M):
            names = re.findall(r'`(\w+)`', row[0])
            values = [int(value) for value in row[1].split(',')]
            self.assertEqual([sbcompiler.PREDEFINED[name.lower()] for name in names], values, names)

    def test_every_example_compiles_with_both_compilers(self):
        examples = re.findall(r'```basic\n(.*?)```', page(), re.S)
        self.assertGreaterEqual(len(examples), 10)
        for text in examples:
            with self.subTest(text=text.split('\n')[0]):
                self.same(text)


if __name__ == '__main__':
    unittest.main()
