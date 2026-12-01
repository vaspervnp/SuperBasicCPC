"""Start-up, exit, the frame counter and the screen routines, firmware trapped.

What the real firmware does with these calls is tried in Caprice32
(make shot); here only what the runtime hands it is checked.
"""
import unittest

from common import DONE, PROGRAM_START, Runtime

TOP = 0xABFB                    # what KL ROM WALK leaves on a 6128 with AMSDOS
CENTRAL = TOP - 42              # the 43 bytes of the central area
TICK, COUNT = CENTRAL + 12, CENTRAL + 30
AMSDOS_AREA, WORKSPACE = 0xBE7D, 0xAC00
SYS = 0x0040
DUE = SYS + 19                  # rt_sound_due
S_COUNT = 0x2200 - 112 + 60     # s_count: RT_GFX+60


class Start(unittest.TestCase):
    def setUp(self):
        self.m = m = Runtime()
        m.poke(PROGRAM_START, [0xC3, DONE & 255, DONE >> 8])    # the "program"
        m.poke(AMSDOS_AREA, [WORKSPACE & 255, WORKSPACE >> 8])
        m.poke(WORKSPACE, [1])                                  # drive B
        self.walk = None

        def rom_walk(cpu):
            self.walk = (cpu.de, cpu.hl)
            self.m.poke(WORKSPACE, [0])                         # AMSDOS starts on A
            cpu.hl = TOP
        m.trap(0xBCCB, rom_walk)
        self.r = m.call('SB_START')

    def test_rom_walk_is_offered_all_memory(self):
        self.assertEqual(self.walk, (SYS, 0xB0FF))

    def test_drive_is_kept(self):
        self.assertEqual(self.m.peek(WORKSPACE), b'\x01')

    def test_system_variables(self):
        m = self.m
        self.assertEqual(m.word(SYS + 0), TOP)                  # rt_mem_top
        self.assertEqual(m.word(SYS + 2), COUNT)                # rt_time_ptr
        self.assertEqual(m.word(SYS + 4), 0x2A5F)               # rt_seed
        self.assertEqual(m.word(SYS + 6), m.address('RT_RESET'))  # rt_exit

    def test_stack_is_below_the_central_area(self):
        self.assertEqual(self.m.cpu.sp, CENTRAL)

    def test_frame_event_is_registered(self):
        calls = [c for c in self.m.calls if c[0] == 'KL_NEW_FRAME_FLY']
        self.assertEqual(len(calls), 1)
        _, _, bc, de, hl = calls[0]
        self.assertEqual((bc >> 8, de, hl), (0x81, TICK, CENTRAL))

    def test_tick_counts_frames(self):
        m = self.m
        self.assertEqual(m.call('SB_TIME').hl, 0)
        for _ in range(300):
            m.call(TICK)
        self.assertEqual(m.word(COUNT), 300)
        self.assertEqual(m.call('SB_TIME').hl, 300)

    def test_tick_has_the_sound_played_with_the_lower_rom_out_of_the_way(self):
        m = self.m
        m.poke(SYS + 21, [1, 0])                                # rt_arg0: channel 1
        m.call('SB_SOUND', hl=200, de=9, bc=0)
        m.calls.clear()
        del m.sound[:]
        m.call(TICK)
        self.assertEqual([c[0] for c in m.calls], ['KL_L_ROM_DISABLE', 'KL_ROM_RESTORE'])
        self.assertEqual(m.sound, [(0, 200), (7, 0x3E), (8, 9)])

    def test_with_sprites_the_sound_is_played_by_sprites(self):
        """A program with sprites: the time from the flyback to the top of the screen is theirs.
        SPRITES plays the frame's sound when it has drawn them, once; if it does not come to it
        before the next flyback, that plays it."""
        m = self.m
        played = []
        m.trap(m.address('RT_SOUND_FRAME'), lambda cpu: played.append(m.current))
        m.poke(S_COUNT, [1])                                    # a sprite in use (off: nothing to draw)

        def frame(*then):
            del played[:]
            m.current = 'flyback'
            m.call(TICK)
            for routine in then:
                m.current = routine
                m.call(routine)
            return played

        m.poke(DUE, [0])
        self.assertEqual(frame('SB_SPRITES'), ['SB_SPRITES'])   # after the sprites
        self.assertEqual(m.peek(DUE), b'\x00')
        self.assertEqual(frame('SB_SPRITES', 'SB_SPRITES'), ['SB_SPRITES'])     # once a frame
        self.assertEqual(frame(), [])                           # a frame with no SPRITES...
        self.assertEqual(frame('SB_SPRITES'), ['flyback', 'SB_SPRITES'])       # ...has its sound at the next flyback
        m.poke(S_COUNT, [0])
        self.assertEqual(frame('SB_SPRITES'), ['flyback'])      # no sprites: at the flyback, as ever

    def test_end_removes_the_event_and_leaves(self):
        m = self.m
        m.poke(SYS + 6, [DONE & 255, DONE >> 8])                # rt_exit
        m.calls.clear()
        m.call('SB_END')
        # the firmware's cursor is put after the program's text first
        self.assertEqual([(c[0], c[4]) for c in m.calls],
                         [('TXT_SET_CURSOR', 0x0101), ('KL_DEL_FRAME_FLY', CENTRAL)])

    def test_run_takes_top_and_exit_from_the_caller(self):
        m = Runtime()
        m.poke(PROGRAM_START, [0xC3, DONE & 255, DONE >> 8])
        m.call('SB_RUN', hl=0x9FFF, de=0x1234)
        self.assertEqual((m.word(SYS + 0), m.word(SYS + 6)), (0x9FFF, 0x1234))
        self.assertEqual(m.cpu.sp, 0x9FFF - 42)
        self.assertEqual([c[0] for c in m.calls], ['KL_NEW_FRAME_FLY'])   # no ROM walk


class Clear(unittest.TestCase):
    def test_clear(self):
        m = Runtime()
        for length in (0, 1, 2, 3, 255, 256, 257, 1000):
            m.poke(0x8000, b'\xAA' * 1200)
            m.call('SB_CLEAR', hl=0x8010, bc=length)
            self.assertEqual(m.peek(0x8000, 16), b'\xAA' * 16)
            self.assertEqual(m.peek(0x8010, length), bytes(length))
            self.assertEqual(m.peek(0x8010 + length, 16), b'\xAA' * 16, length)


class Screen(unittest.TestCase):
    def setUp(self):
        self.m = Runtime()

    def firmware(self, entry, **registers):
        self.m.calls.clear()
        self.m.call(entry, **registers)
        return self.m.calls

    def test_mode(self):
        for mode in (0, 1, 2):
            (name, a, _, _, _), = self.firmware('SB_MODE', hl=mode)
            self.assertEqual((name, a), ('SCR_SET_MODE', mode))
            self.assertEqual(self.m.peek(SYS + 8), bytes([mode]))   # rt_mode_now

    def test_mode_out_of_range_does_nothing(self):
        self.m.poke(SYS + 8, [1])
        self.assertEqual(self.firmware('SB_MODE', hl=3), [])
        self.assertEqual(self.m.peek(SYS + 8), b'\x01')

    def test_cls(self):
        self.assertEqual([c[0] for c in self.firmware('SB_CLS')], ['TXT_CLEAR_WINDOW'])

    def test_locate_moves_the_runtimes_own_cursor(self):
        """The firmware is told where it is when it is asked for something:
        here, a bell."""
        self.assertEqual(self.firmware('SB_LOCATE', hl=12, de=7), [])
        (name, _, _, _, hl), = self.firmware('SB_PRINT_CHR', a=7)
        self.assertEqual((name, hl), ('TXT_SET_CURSOR', 12 << 8 | 7))   # H column, L row
        self.assertEqual(self.m.firm, [7])

    def test_pen_and_paper(self):
        (name, a, _, _, _), = self.firmware('SB_PEN', hl=3)
        self.assertEqual((name, a), ('TXT_SET_PEN', 3))
        (name, a, _, _, _), = self.firmware('SB_PAPER', hl=2)
        self.assertEqual((name, a), ('TXT_SET_PAPER', 2))

    def test_ink(self):
        (name, a, bc, _, _), = self.firmware('SB_INK', hl=1, de=24, bc=6)
        self.assertEqual((name, a, bc), ('SCR_SET_INK', 1, 24 << 8 | 6))

    def test_border(self):
        (name, _, bc, _, _), = self.firmware('SB_BORDER', hl=3, de=3)
        self.assertEqual((name, bc), ('SCR_SET_BORDER', 3 << 8 | 3))


if __name__ == '__main__':
    unittest.main()
