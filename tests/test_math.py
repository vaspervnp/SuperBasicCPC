"""src/runtime/math.asm in a Z80 emulator."""
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from z80test import Machine  # noqa: E402

BUILD = os.path.join(ROOT, 'build', 'test')
EDGES = [0, 1, 2, 3, 255, 256, 257, 0x7FFF, 0x8000, 0x8001, 0xFFFE, 0xFFFF]


class Mul16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Machine()
        cls.m.load(os.path.join(BUILD, 'math.bin'), 0x4000, os.path.join(BUILD, 'math.sym'))

    def check(self, a, b):
        r = self.m.call('RT_MUL16', hl=a, de=b)
        self.assertEqual(r.hl, (a * b) & 0xFFFF, '%d * %d' % (a, b))
        return r

    def test_edges(self):
        for a in EDGES:
            for b in EDGES:
                self.check(a, b)

    def test_random(self):
        rng = random.Random(1984)
        for _ in range(2000):
            self.check(rng.randrange(65536), rng.randrange(65536))

    def test_signed(self):
        # -3 * 7 = -21: the low word is right for two's complement operands.
        self.assertEqual(self.check(0xFFFD, 7).hl, 0x10000 - 21)

    def test_keeps_multiplicand(self):
        self.assertEqual(self.m.call('RT_MUL16', hl=5, de=1234).de, 1234)

    def test_time_is_bounded(self):
        worst = max(self.check(a, 0xFFFF).ticks for a in (0, 0xFFFF, 0xAAAA))
        self.assertLess(worst, 1000)


if __name__ == '__main__':
    unittest.main()
