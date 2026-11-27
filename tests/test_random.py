"""src/runtime/random.asm in a Z80 emulator."""
import unittest

from common import Runtime

SEED = 0x2A5F


def xorshift(x):
    """The 16-bit xorshift of rt_rnd16: shifts 7, 9, 8."""
    x ^= (x << 7) & 0xFFFF
    x ^= x >> 9
    x ^= (x << 8) & 0xFFFF
    return x


class Random(unittest.TestCase):
    def setUp(self):
        self.m = Runtime()
        self.m.call('SB_RANDOMIZE', hl=SEED)

    def test_sequence_is_the_xorshift(self):
        x = SEED
        for _ in range(200):
            x = xorshift(x)
            self.assertEqual(self.m.call('RT_RND16').hl, x)

    def test_every_state_but_zero_comes_once(self):
        seen = set()
        for _ in range(65535):
            seen.add(self.m.call('RT_RND16').hl)
        self.assertEqual(len(seen), 65535)
        self.assertNotIn(0, seen)
        self.assertEqual(self.m.call('RT_RND16').hl, xorshift(SEED))    # round again

    def test_rnd_is_the_high_word(self):
        x = SEED
        for n in (1, 2, 6, 10, 100, 160, 200, 1000, 32767):
            for _ in range(50):
                x = xorshift(x)
                self.assertEqual(self.m.call('SB_RND', hl=n).hl, x * n >> 16)

    def test_rnd_covers_its_range_evenly(self):
        counts = [0] * 6
        for _ in range(6000):
            counts[self.m.call('SB_RND', hl=6).hl] += 1
        for count in counts:
            self.assertTrue(900 < count < 1100, counts)

    def test_randomize_zero_counts_as_one(self):
        self.m.call('SB_RANDOMIZE', hl=0)
        self.assertEqual(self.m.call('RT_RND16').hl, xorshift(1))

    def test_same_seed_same_numbers(self):
        first = [self.m.call('SB_RND', hl=100).hl for _ in range(20)]
        self.m.call('SB_RANDOMIZE', hl=SEED)
        self.assertEqual([self.m.call('SB_RND', hl=100).hl for _ in range(20)], first)


if __name__ == '__main__':
    unittest.main()
