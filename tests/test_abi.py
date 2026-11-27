"""The jump table in docs/CODEGEN.md is the one in the assembled runtime."""
import os
import re
import unittest

from common import ROOT, RUNTIME, RUNTIME_START
from z80test import read_symbols

ROW = re.compile(r'^\| `&([0-9A-F]{4})` \| `(SB_[A-Z0-9_]+)` \|', re.M)


class JumpTable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, 'docs', 'CODEGEN.md')) as f:
            cls.documented = [(name, int(address, 16)) for address, name in ROW.findall(f.read())]
        symbols = read_symbols(RUNTIME + '.sym')
        cls.assembled = sorted(((n, a) for n, a in symbols.items() if n.startswith('SB_')),
                               key=lambda entry: entry[1])
        with open(RUNTIME + '.bin', 'rb') as f:
            cls.code = f.read()

    def test_document_lists_every_entry_at_its_address(self):
        self.assertEqual(self.documented, self.assembled)

    def test_entries_are_three_bytes_apart_from_the_start(self):
        for index, (name, address) in enumerate(self.assembled):
            self.assertEqual(address, RUNTIME_START + 3 * index, name)

    def test_every_entry_is_a_jump(self):
        for name, address in self.assembled:
            self.assertEqual(self.code[address - RUNTIME_START], 0xC3, name)


if __name__ == '__main__':
    unittest.main()
