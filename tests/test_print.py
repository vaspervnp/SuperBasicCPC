"""src/runtime/print.asm in a Z80 emulator: what reaches TXT OUTPUT."""
import unittest

from common import Runtime, word

SCRATCH = 0x8000


class Print(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Runtime()

    def printed_by(self, entry, **registers):
        self.m.call(entry, **registers)
        return self.m.printed()

    def test_print_int(self):
        for value in (0, 1, 9, 10, 99, 100, 101, 999, 1000, 9999, 10000, 10001, 32767,
                      -1, -9, -10, -100, -1000, -10000, -32767, -32768, 12345, -20304, 7000, 60):
            self.assertEqual(self.printed_by('SB_PRINT_INT', hl=word(value)), str(value))

    def test_print_int_every_power(self):
        for value in range(0, 32768, 37):
            self.assertEqual(self.printed_by('SB_PRINT_INT', hl=value), str(value))

    def test_print_chr_keeps_registers(self):
        r = self.m.call('SB_PRINT_CHR', a=65, bc=0x1234, de=0x5678, hl=0x9ABC)
        self.assertEqual(self.m.printed(), 'A')
        self.assertEqual((r.a, r.bc, r.de, r.hl), (65, 0x1234, 0x5678, 0x9ABC))

    def test_newline(self):
        self.assertEqual(self.printed_by('SB_NEWLINE'), '\r\n')

    def test_print_str(self):
        for text in (b'', b'A', b'SuperBasic CPC', bytes(range(32, 255)) + b'\xff' * 32):
            self.m.poke(SCRATCH, bytes([len(text)]) + text + b'tail')
            self.assertEqual(self.printed_by('SB_PRINT_STR', hl=SCRATCH), text.decode('latin-1'))

    def test_print_lit_goes_on_after_the_text(self):
        entry = self.m.address('SB_PRINT_LIT')
        for text in (b'', b'x', b'Hello, world'):
            # CALL SB_PRINT_LIT / length, text / LD HL,#BEEF / RET
            code = bytes([0xCD, entry & 255, entry >> 8, len(text)]) + text
            code += bytes([0x21, 0xEF, 0xBE, 0xC9])
            self.m.poke(SCRATCH, code)
            r = self.m.call(SCRATCH, hl=0)
            self.assertEqual(self.m.printed(), text.decode('latin-1'))
            self.assertEqual(r.hl, 0xBEEF)

    def test_print_int_then_more(self):
        # As "print a; b" does it: nothing between the numbers.
        self.m.call('SB_PRINT_INT', hl=word(-5))
        self.m.call('SB_PRINT_INT', hl=42)
        self.assertEqual(self.m.printed(), '-542')


if __name__ == '__main__':
    unittest.main()
