"""src/runtime/math.asm in a Z80 emulator."""
import random
import unittest

from common import Runtime, signed, word

EDGES = [0, 1, 2, 3, 7, 10, 255, 256, 257, 0x7FFF, 0x8000, 0x8001, 0xFFF9, 0xFFFE, 0xFFFF]


def pairs(count=1500):
    for a in EDGES:
        for b in EDGES:
            yield a, b
    rng = random.Random(1984)
    for _ in range(count):
        yield rng.randrange(65536), rng.randrange(65536)
    for _ in range(count):                      # small numbers, as in real programs
        yield word(rng.randrange(-300, 300)), word(rng.randrange(-20, 20))


def divide(a, b):
    """Quotient cut towards zero, remainder with the sign of the dividend."""
    a, b = signed(a), signed(b)
    q = abs(a) // abs(b)
    if (a < 0) != (b < 0):
        q = -q
    return word(q), word(a - q * b)


class Math(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Runtime()

    def test_mul16(self):
        for a, b in pairs():
            r = self.m.call('SB_MUL16', hl=a, de=b)
            self.assertEqual(r.hl, word(a * b), '%d * %d' % (a, b))

    def test_mul16_is_quicker_with_a_byte(self):
        wide = self.m.call('SB_MUL16', hl=0xFFFF, de=0xFFFF).ticks
        self.assertLess(wide, 900)
        for a, b in ((255, 0xFFFF), (0xFFFF, 255), (0, 0x1234), (0x1234, 0)):
            self.assertLess(self.m.call("SB_MUL16", hl=a, de=b).ticks, 500)

    def test_div16_takes_sixteen_steps_only_when_the_quotient_needs_them(self):
        """A quotient below 256 is made in eight: a divisor over 255, or
        one that does not go into the high byte of the dividend."""
        long = self.m.call('SB_DIV16', hl=30000, de=7).ticks
        wide = self.m.call('SB_DIV16', hl=30000, de=300).ticks
        byte = self.m.call('SB_DIV16', hl=1234, de=7).ticks
        both = self.m.call('SB_DIV16', hl=200, de=7).ticks
        self.assertLess(long, 1250)
        for short in (wide, byte, both, self.m.call('SB_DIV16', hl=word(-32768), de=word(-32768)).ticks):
            self.assertLess(short, 850)
            self.assertLess(short, long)

    def test_umul32(self):
        for a, b in pairs():
            r = self.m.call('RT_UMUL32', bc=a, de=b)
            self.assertEqual(r.de << 16 | r.hl, a * b, '%d * %d' % (a, b))

    def test_div16_and_mod16(self):
        for a, b in pairs():
            if b == 0:
                continue
            q, rem = divide(a, b)
            r = self.m.call('SB_DIV16', hl=a, de=b)
            self.assertEqual((r.hl, r.de), (q, rem), '%d / %d' % (signed(a), signed(b)))
            self.assertEqual(self.m.call('SB_MOD16', hl=a, de=b).hl, rem)

    def test_div16_identity(self):
        # (a / b) * b + (a mod b) = a
        for a, b in pairs(300):
            if b == 0:
                continue
            r = self.m.call('SB_DIV16', hl=a, de=b)
            self.assertEqual(word(signed(r.hl) * signed(b) + signed(r.de)), a)

    def test_div16_examples(self):
        for a, b, q, rem in ((7, 2, 3, 1), (-7, 2, -3, -1), (7, -2, -3, 1), (-7, -2, 3, -1),
                             (-1000, 7, -142, -6), (32767, 1, 32767, 0), (0, 5, 0, 0)):
            r = self.m.call('SB_DIV16', hl=word(a), de=word(b))
            self.assertEqual((signed(r.hl), signed(r.de)), (q, rem), '%d / %d' % (a, b))

    def test_div16_by_zero_returns(self):
        self.m.call('SB_DIV16', hl=1234, de=0)          # no error, any result

    def test_cmp16(self):
        for a, b in pairs():
            r = self.m.call('SB_CMP16', hl=a, de=b)
            self.assertEqual(r.zero, a == b, '%d ? %d' % (signed(a), signed(b)))
            self.assertEqual(r.carry, signed(a) < signed(b), '%d ? %d' % (signed(a), signed(b)))

    def test_neg_abs_sgn(self):
        for a in EDGES:
            v = signed(a)
            self.assertEqual(self.m.call('SB_NEG', hl=a).hl, word(-v))
            self.assertEqual(self.m.call('SB_ABS', hl=a).hl, word(abs(v)))
            self.assertEqual(signed(self.m.call('SB_SGN', hl=a).hl), (v > 0) - (v < 0))

    def test_min_max(self):
        for a, b in pairs(200):
            low, high = sorted((signed(a), signed(b)))
            self.assertEqual(signed(self.m.call('SB_MIN', hl=a, de=b).hl), low)
            self.assertEqual(signed(self.m.call('SB_MAX', hl=a, de=b).hl), high)


class Fixed(unittest.TestCase):
    """12.4: sixteenths in a 16-bit integer."""

    @classmethod
    def setUpClass(cls):
        cls.m = Runtime()

    def test_fix_int_rounds_down(self):
        for value in list(range(-40, 41)) + [signed(e) for e in EDGES]:
            r = self.m.call('SB_FIXINT', hl=word(value))
            self.assertEqual(signed(r.hl), value >> 4, value)

    def test_fix_mul(self):
        rng = random.Random(4)
        cases = [(16, 16), (24, 40), (-24, 40), (24, -40), (-24, -40), (1, 1), (8, 8), (0, 999)]
        cases += [(rng.randrange(-700, 700), rng.randrange(-700, 700)) for _ in range(1500)]
        for a, b in cases:
            product = abs(a) * abs(b) >> 4              # cut towards zero
            if (a < 0) != (b < 0):
                product = -product
            r = self.m.call('SB_FIXMUL', hl=word(a), de=word(b))
            self.assertEqual(signed(r.hl), product, '%d * %d' % (a, b))

    def test_fix_mul_examples(self):
        # 1.5 * 2.5 = 3.75; -0.5 * 0.5 = -0.25
        self.assertEqual(self.m.call('SB_FIXMUL', hl=24, de=40).hl, 60)
        self.assertEqual(signed(self.m.call('SB_FIXMUL', hl=word(-8), de=8).hl), -4)


if __name__ == '__main__':
    unittest.main()
