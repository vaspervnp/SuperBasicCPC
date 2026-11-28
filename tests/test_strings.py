"""src/runtime/strings.asm and src/runtime/flow.asm in a Z80 emulator."""
import random
import unittest

from common import Runtime, signed, word

A, B, VAR = 0x8000, 0x8200, 0x8400
ACC = 0x2300
SYS = 0x0040
DATA_PTR = SYS + 9
MARK = 0x8800


def packed(text):
    return bytes([len(text)]) + text


class Strings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Runtime()

    def string_at(self, address):
        length = self.m.peek(address)[0]
        return self.m.peek(address + 1, length)

    def test_copy_cuts_at_the_capacity(self):
        for text in (b'', b'A', b'Hello', b'x' * 40, b'y' * 255):
            for capacity in (1, 5, 40, 255):
                self.m.poke(A, packed(text))
                self.m.poke(VAR, b'\xEE' * 300)
                self.m.call('SB_STR_COPY', hl=A, de=VAR, a=capacity)
                self.assertEqual(self.string_at(VAR), text[:capacity])
                kept = min(len(text), capacity)
                self.assertEqual(self.m.peek(VAR + 1 + kept, 4), b'\xEE' * 4)

    def test_start_and_add(self):
        rng = random.Random(3)
        for _ in range(200):
            parts = [bytes(rng.randrange(32, 127) for _ in range(rng.choice((0, 1, 7, 100, 200))))
                     for _ in range(rng.randrange(1, 5))]
            self.m.poke(A, packed(parts[0]))
            r = self.m.call('SB_STR_START', hl=A)
            self.assertEqual(r.hl, ACC)
            for part in parts[1:]:
                self.m.poke(B, packed(part))
                self.assertEqual(self.m.call('SB_STR_ADD', hl=B).hl, ACC)
            self.assertEqual(self.string_at(ACC), b''.join(parts)[:255])

    def test_cmp(self):
        words = [b'', b'A', b'AB', b'ABC', b'ABD', b'B', b'a', b'\xff', b'AB ', b'Z' * 255]
        for x in words:
            for y in words:
                self.m.poke(A, packed(x))
                self.m.poke(B, packed(y))
                r = self.m.call('SB_STR_CMP', hl=A, de=B)
                self.assertEqual((r.zero, r.carry), (x == y, x < y), (x, y))

    def test_chr_and_asc(self):
        for code in (0, 32, 65, 255):
            r = self.m.call('SB_STR_CHR', hl=code)
            self.assertEqual(self.string_at(r.hl), bytes([code]))
            self.assertEqual(self.m.call('SB_ASC', hl=r.hl).hl, code)
        self.m.poke(A, packed(b''))
        self.assertEqual(self.m.call('SB_ASC', hl=A).hl, 0)
        self.m.poke(A, packed(b'Zebra'))
        self.assertEqual(self.m.call('SB_ASC', hl=A).hl, ord('Z'))

    def test_str_int(self):
        for value in (0, 7, 10, 255, 1000, 32767, -1, -32768, 12345, -909):
            r = self.m.call('SB_STR_INT', hl=word(value))
            self.assertEqual(self.string_at(r.hl), str(value).encode())

    def test_str_hex(self):
        for value in (0, 1, 0xF, 0x10, 0xFF, 0x100, 0xABC, 0x1000, 0xBEEF, 0xFFFF):
            for digits in (1, 2, 3, 4):
                r = self.m.call('SB_STR_HEX', hl=value, de=digits)
                self.assertEqual(self.string_at(r.hl), ('%0*X' % (digits, value)).encode())


class Flow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Runtime()

    def on(self, entry, selector, count=3):
        """CALL entry / count / addresses / LD A,#EE / RET. Target n stores n
        at MARK, loads A with n and returns. -> (A at the end, the mark)."""
        m = self.m
        address = m.address(entry)
        targets = [0x9000 + 16 * i for i in range(count)]
        code = bytes([0xCD, address & 255, address >> 8, count])
        for target in targets:
            code += bytes([target & 255, target >> 8])
        code += bytes([0x3E, 0xEE, 0xC9])                    # after the table
        m.poke(A, code)
        for number, target in enumerate(targets, 1):
            m.poke(target, [0x3E, number, 0x32, MARK & 255, MARK >> 8, 0xC9])
        m.poke(MARK, [0])
        r = m.call(A, hl=word(selector), a=0)
        return r.a, m.peek(MARK)[0]

    def test_on_goto(self):
        # A target's RET goes back to our caller: nothing was left on the stack.
        for selector, a in ((1, 1), (2, 2), (3, 3), (0, 0xEE), (4, 0xEE), (-1, 0xEE), (257, 0xEE)):
            self.assertEqual(self.on('SB_ON_GOTO', selector), (a, a % 0xEE), selector)

    def test_on_gosub_comes_back_after_the_table(self):
        # The target's RET lands on LD A,#EE: A is #EE, the mark says who ran.
        for selector, mark in ((0, 0), (1, 1), (2, 2), (3, 3), (4, 0), (300, 0)):
            self.assertEqual(self.on('SB_ON_GOSUB', selector), (0xEE, mark), selector)

    def test_on_with_127_addresses(self):
        self.assertEqual(self.on('SB_ON_GOTO', 127, count=127), (127, 127))
        self.assertEqual(self.on('SB_ON_GOTO', 128, count=127), (0xEE, 0))

    def test_jphl(self):
        self.m.poke(0x9000, [0x21, 0x34, 0x12, 0xC9])       # LD HL,#1234 / RET
        entry = self.m.address('SB_JPHL')
        self.m.poke(A, [0x21, 0x00, 0x90, 0xCD, entry & 255, entry >> 8, 0xC9])
        self.assertEqual(self.m.call(A).hl, 0x1234)

    def test_read(self):
        m = self.m
        pool = bytes([0x34, 0x12, 0xFF, 0xFF]) + packed(b'Hello') + packed(b'') + bytes([7, 0])
        m.poke(B, pool)
        m.poke(DATA_PTR, [B & 255, B >> 8])
        self.assertEqual(m.call('SB_READ_INT').hl, 0x1234)
        self.assertEqual(signed(m.call('SB_READ_INT').hl), -1)
        r = m.call('SB_READ_STR')
        self.assertEqual(m.peek(r.hl, 6), packed(b'Hello'))
        self.assertEqual(m.peek(m.call('SB_READ_STR').hl), b'\0')
        self.assertEqual(m.call('SB_READ_INT').hl, 7)
        self.assertEqual(m.word(DATA_PTR), B + len(pool))

    def test_shifts(self):
        for value in (0, 1, 3, 0x1234, 0x8000, 0xFFFF, 0x7FFF, word(-100)):
            for count in list(range(17)) + [31, 255]:
                n = count & 15
                self.assertEqual(self.m.call('SB_SHL', hl=value, de=count).hl, word(value << n))
                self.assertEqual(signed(self.m.call('SB_SHR', hl=value, de=count).hl),
                                 signed(value) >> n)


if __name__ == '__main__':
    unittest.main()
