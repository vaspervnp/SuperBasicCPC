"""The runtime library loaded in a Z80 emulator, with the firmware trapped."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from z80test import DONE, Machine, read_symbols  # noqa: E402,F401

RUNTIME = os.path.join(ROOT, 'build', 'runtime', 'runtime')
RUNTIME_START = 0x0100
PROGRAM_START = 0x2400
HALT = 0x76

FIRMWARE = {
    'KM_READ_CHAR': 0xBB09,
    'KM_TEST_KEY': 0xBB1E,
    'KM_GET_JOYSTICK': 0xBB24,
    'MC_SOUND_REGISTER': 0xBD34,
    'TXT_OUTPUT': 0xBB5A,
    'TXT_CLEAR_WINDOW': 0xBB6C,
    'TXT_SET_CURSOR': 0xBB75,
    'TXT_GET_CURSOR': 0xBB78,
    'TXT_SET_PEN': 0xBB90,
    'TXT_GET_PEN': 0xBB93,
    'TXT_SET_PAPER': 0xBB96,
    'TXT_GET_PAPER': 0xBB99,
    'SCR_SET_MODE': 0xBC0E,
    'SCR_SET_OFFSET': 0xBC05,
    'SCR_SET_BASE': 0xBC08,
    'SCR_GET_LOCATION': 0xBC0B,
    'SCR_INK_ENCODE': 0xBC2C,
    'SCR_SET_INK': 0xBC32,
    'SCR_SET_BORDER': 0xBC38,
    'KL_ROM_WALK': 0xBCCB,
    'KL_NEW_FRAME_FLY': 0xBCD7,
    'KL_DEL_FRAME_FLY': 0xBCDD,
    'KL_L_ROM_ENABLE': 0xB906,
    'KL_L_ROM_DISABLE': 0xB909,
    'KL_ROM_RESTORE': 0xB90C,
    'CAS_IN_OPEN': 0xBC77,
    'CAS_IN_CLOSE': 0xBC7A,
    'CAS_IN_ABANDON': 0xBC7D,
    'CAS_IN_CHAR': 0xBC80,
    'CAS_IN_DIRECT': 0xBC83,
    'CAS_OUT_OPEN': 0xBC8C,
    'CAS_OUT_CLOSE': 0xBC8F,
    'CAS_OUT_ABANDON': 0xBC92,
    'CAS_OUT_DIRECT': 0xBC98,
    'CAS_CATALOG': 0xBC9B,
}


ROM_SHAPES = 0x3800      # eight bytes for each character, in the lower ROM


def glyph(code):
    """The eight bytes of a character in the tests' own font: no two alike,
    none the inverse of another, and a space is blank."""
    if code == 32:
        return bytes(8)
    return bytes([code, code ^ 0x55, 0x01, code >> 1, 0x80 | code >> 2, 0, code, 0x7E])


FONT = b''.join(glyph(code) for code in range(256))


def signed(value):
    return value - 0x10000 if value & 0x8000 else value


def word(value):
    return value & 0xFFFF


class Runtime(Machine):
    """self.text collects what the runtime was given to print, self.firm
    what of it went to the firmware's TXT OUTPUT (the rest the runtime
    draws itself, in the tests' own font); self.calls lists every other
    firmware call as (name, a, bc, de, hl).

    Of the firmware's text there is the cursor, the pen and the paper, and
    where the screen starts: what a program can ask for. TXT OUTPUT moves
    the cursor and draws nothing; at the last row it stays there, and the
    screen is not rolled.

    The keyboard is what the test says it is: self.keys holds the numbers
    of the keys that are down, self.joysticks the bits of the two
    joysticks, self.typed the characters waiting to be read. self.sound
    lists what was written to the sound chip as (register, value)."""

    def __init__(self):
        super().__init__()
        self.load(RUNTIME + '.bin', RUNTIME_START, RUNTIME + '.sym')
        self.text = []
        self.firm = []
        self.calls = []
        self.fw_cursor = [1, 1]         # column, row
        self.fw_pen, self.fw_paper, self.fw_offset = 1, 0, 0
        self.fw_base = 0xC0             # the high byte of the screen that is shown
        self.under_rom = None           # the memory the lower ROM lies over, while it is in
        self.font = FONT                # the shapes of the characters in that ROM
        self.trap(self.address('RT_PRINT_CHR'), self._print_chr)
        # A runtime that no program was started on can still print: the
        # routine that copies a character's shape, where rt_time_ptr says
        # (start.asm puts the real one in the central area).
        self.poke(0x0042, [0x80, 0xBE])
        self.poke(0xBE82, bytes([0xCD, 0x06, 0xB9, 0x01, 0x08, 0x00, 0xED, 0xB0, 0xC3, 0x0C, 0xB9]))
        self.keys = set()
        self.joysticks = [0, 0]
        self.key_line = 0
        self.cpu.set_output_callback(self.port_out)
        self.cpu.set_input_callback(self.port_in)
        self.typed = []
        self.sound = []
        self.files = {}                 # the disc: name -> bytes
        self.headers = set()            # the names of the files that have a header
        self.buffers = []               # the 2K each file was opened with
        self.closed = []                # how each file was left: 'in', 'out', '... abandoned'
        self.disc_full = False
        for name, address in FIRMWARE.items():
            self.trap(address, self._recorder(name))

    # The keyboard as KEY and JOY read it: a line at a time, through the
    # 8255. The line is the low four bits last written to port C (#F6xx);
    # port A (#F4xx) then reads a 0 for each key of it that is down.

    def port_out(self, address, value):
        if address >> 8 == 0xF6:
            self.key_line = value & 15

    def port_in(self, address):
        if address >> 8 != 0xF4:
            return 0xFF
        down = 0
        for key in self.keys:
            if key >> 3 == self.key_line:
                down |= 1 << (key & 7)
        if self.key_line == 9:
            down |= self.joysticks[0] & 0x7F
        if self.key_line == 6:
            down |= self.joysticks[1] & 0x7F
        return ~down & 0xFF

    def _test_key(self, cpu):
        cpu.f = 0x00 if cpu.a in self.keys else 0x40          # Z unless it is down

    def _joysticks(self, cpu):
        cpu.hl = self.joysticks[0] << 8 | self.joysticks[1]
        cpu.a = self.joysticks[0]

    def _read_char(self, cpu):
        if self.typed:
            cpu.a = self.typed.pop(0)
            cpu.f = 0x01                                        # carry: a character
        else:
            cpu.f = 0x00

    def _print_chr(self, cpu):
        """The runtime is asked to print: note it, and let it (its first
        instruction is PUSH HL)."""
        self.text.append(cpu.a)
        cpu.sp = (cpu.sp - 2) & 0xFFFF
        self.poke(cpu.sp, [cpu.hl & 255, cpu.hl >> 8])
        return self.address('RT_PRINT_CHR') + 1

    def _note(self, name, cpu):
        self.calls.append((name, cpu.a, cpu.bc, cpu.de, cpu.hl))

    def _txt_output(self, cpu):
        self.firm.append(cpu.a)
        column, row = self.fw_cursor
        if cpu.a == 13:
            column = 1
        elif cpu.a == 10:
            row = min(row + 1, 25)
        elif cpu.a >= 32:
            if column > 80 >> (3 - self.peek(0x0040 + 25)[0]) or row > 25:     # rt_xshift
                column, row = 1, min(row + 1, 25)
            column += 1
        self.fw_cursor = [column, row]

    def _txt_set_cursor(self, cpu):
        self._note('TXT_SET_CURSOR', cpu)
        self.fw_cursor = [cpu.hl >> 8, cpu.hl & 255]

    def _txt_get_cursor(self, cpu):
        cpu.hl = self.fw_cursor[0] << 8 | self.fw_cursor[1]
        cpu.a = 0

    def _txt_set_pen(self, cpu):
        self._note('TXT_SET_PEN', cpu)
        self.fw_pen = cpu.a

    def _txt_get_pen(self, cpu):
        cpu.a = self.fw_pen

    def _txt_set_paper(self, cpu):
        self._note('TXT_SET_PAPER', cpu)
        self.fw_paper = cpu.a

    def _txt_get_paper(self, cpu):
        cpu.a = self.fw_paper

    def _txt_clear_window(self, cpu):
        self._note('TXT_CLEAR_WINDOW', cpu)
        self.fw_cursor = [1, 1]

    def _scr_set_mode(self, cpu):
        self._note('SCR_SET_MODE', cpu)
        self.poke(0xC000, bytes(0x4000))                        # the firmware clears the screen
        self.fw_cursor, self.fw_offset = [1, 1], 0

    def _scr_set_offset(self, cpu):
        self._note('SCR_SET_OFFSET', cpu)
        self.fw_offset = cpu.hl & 0x7FE

    def _scr_set_base(self, cpu):
        self.fw_base = cpu.a & 0xC0

    def _scr_ink_encode(self, cpu):
        """A = an ink: A = a byte with that ink in every pixel."""
        mode = self.peek(0x0040 + 25)[0] - 1                    # rt_xshift
        ink, value = cpu.a, 0
        if mode == 0:
            for pen_bit, byte_bit in ((0, 7), (1, 3), (2, 5), (3, 1)):
                if ink >> pen_bit & 1:
                    value |= 3 << (byte_bit - 1)
        elif mode == 1:
            value = (0xF0 if ink & 1 else 0) | (0x0F if ink & 2 else 0)
        else:
            value = 0xFF if ink & 1 else 0
        cpu.a = value

    def _scr_get_location(self, cpu):
        cpu.hl, cpu.a = self.fw_offset, 0xC0

    def _kl_l_rom_enable(self, cpu):
        self.under_rom = self.peek(ROM_SHAPES, len(self.font))
        self.poke(ROM_SHAPES, self.font)
        cpu.a = 0

    def _kl_rom_restore(self, cpu):
        if self.under_rom is None:
            self._note('KL_ROM_RESTORE', cpu)
        else:
            self.poke(ROM_SHAPES, self.under_rom)
            self.under_rom = None

    def _recorder(self, name):
        if hasattr(self, '_' + name.lower()):
            return getattr(self, '_' + name.lower())
        if name == 'KM_TEST_KEY':
            return self._test_key
        if name == 'KM_GET_JOYSTICK':
            return self._joysticks
        if name == 'KM_READ_CHAR':
            return self._read_char
        if name == 'MC_SOUND_REGISTER':
            return lambda cpu: self.sound.append((cpu.a, cpu.bc & 255))
        return lambda cpu: self._note(name, cpu)

    # The disc, as far as LOAD and SAVE use it.

    def _cas_in_open(self, cpu):
        name = bytes(self.peek(cpu.hl, cpu.bc >> 8)).decode('latin-1').upper()
        self.buffers.append(cpu.de)
        if name not in self.files:
            cpu.f = 0x00
            return
        self.reading = list(self.files[name])
        cpu.f = 0x01
        if name in self.headers:
            cpu.a, cpu.bc = 0x02, len(self.reading)
        else:
            cpu.a, cpu.bc = 0x16, 0

    def _cas_in_direct(self, cpu):
        if self.bad_after is not None:
            cpu.a, cpu.f = self.READ_FAIL, 0x00
            return
        self.poke(cpu.hl, self.reading)
        cpu.f = 0x01

    def _cas_in_char(self, cpu):
        if self.bad_after is not None and self.bad_after <= 0:
            cpu.a, cpu.f = self.READ_FAIL, 0x00
        elif self.reading:
            cpu.a, cpu.f = self.reading.pop(0), 0x01
            if self.bad_after is not None:
                self.bad_after -= 1
        else:
            cpu.a, cpu.f = 0x0F, 0x00

    def _cas_in_close(self, cpu):
        self.closed.append('in')
        cpu.f = 0x01

    def _cas_in_abandon(self, cpu):
        self.closed.append('in abandoned')

    # A sector that cannot be read: after so many bytes of a file, AMSDOS
    # has said "read fail", was told to cancel, and gives this (an error of
    # the disc controller, already reported).
    bad_after = None
    READ_FAIL = 0xC8
    close_fails = False

    def _cas_out_open(self, cpu):
        self.buffers.append(cpu.de)
        self.writing = bytes(self.peek(cpu.hl, cpu.bc >> 8)).decode('latin-1').upper()
        cpu.f = 0x00 if self.disc_full else 0x01

    def _cas_out_direct(self, cpu):
        self.files[self.writing] = bytes(self.peek(cpu.hl, cpu.de))
        self.headers.add(self.writing)
        self.saved_as = (cpu.a, cpu.bc)
        cpu.f = 0x01

    def _cas_out_close(self, cpu):
        self.closed.append('out')
        cpu.f = 0x00 if self.close_fails else 0x01

    def _cas_out_abandon(self, cpu):
        self.closed.append('out abandoned')
        if self.close_fails:
            self.files.pop(self.writing, None)          # nothing of it is on the disc

    def printed(self):
        """The text printed since the last call of this, as a str."""
        text = bytes(self.text).decode('latin-1')
        self.text.clear()
        return text


def runtime_entries():
    """The jump table of the assembled runtime: SB_NAME -> address."""
    symbols = read_symbols(RUNTIME + '.sym')
    return {name: address for name, address in symbols.items() if name.startswith('SB_')}


class Computer(Runtime):
    """Runs a compiled program as SB_RUN does on the CPC, as far as a bare
    Z80 can: text goes to self.text, FRAME passes at once and counts a
    frame, END comes back here."""

    TOP = 0xABFB

    def __init__(self):
        super().__init__()
        self.frames = 0
        self.on_frame = None                            # called with the frame's number
        self.trap(self.address('RT_FRAME'), self._frame)

    def _frame(self, cpu):
        counter = self.word(0x0042)                     # rt_time_ptr
        value = (self.word(counter) + 1) & 0xFFFF
        self.poke(counter, [value & 255, value >> 8])
        self.frames += 1
        if self.on_frame:
            self.on_frame(self.frames)
        # The interrupt that counts the frame has the display chip told of
        # a SCROLL, and the sound played.
        cpu.sp = (cpu.sp - 2) & 0xFFFF
        done = self.address('RT_FRAME_DONE')            # and then rt_frame goes on
        self.poke(cpu.sp, [done & 255, done >> 8])
        return self.address('RT_FLYBACK')

    def load_built(self, data, entry, last=0x9FFF):
        """A built file as RUN\" has it: loaded at #0100 into memory that has
        nothing in it, and entered. Its start puts the pieces where they
        belong and jumps to #0100, which is as far as this goes."""
        self.poke(RUNTIME_START, bytes([HALT]) * (last + 1 - RUNTIME_START))
        self.poke(RUNTIME_START, data)
        self.trap(RUNTIME_START, lambda cpu: DONE)
        self.call(entry, max_ticks=5_000_000)
        del self.traps[RUNTIME_START]

    def load_packed(self, code):
        """The program as tools/sbpack.py builds it, started as above. A
        part of the runtime its file has not got is HALTs: a program that
        gets there stops, and the test with it."""
        import sbpack
        parts = sbpack.load_parts(os.path.dirname(RUNTIME))
        with open(RUNTIME + '.bin', 'rb') as f:
            runtime = f.read()
        data, entry = sbpack.pack(runtime, code, parts)
        self.load_built(data, entry)
        mask = sbpack.used(bytes(code), parts)
        for _, start, end, bit in parts['parts']:
            if bit and not bit & mask:
                self.poke(start, bytes([HALT]) * (end - start))

    def run(self, code, max_ticks=50_000_000):
        """Run program code (as loaded at PROGRAM_START); -> what it printed,
        as lines. The T-states it took are in self.ticks. With SB_PACKED
        set, every program is run as its built file has it."""
        if os.environ.get('SB_PACKED'):
            self.load_packed(code)
        else:
            self.poke(PROGRAM_START, code)
        self.ticks = self.call('SB_RUN', max_ticks=max_ticks, hl=self.TOP, de=DONE).ticks
        return self.printed().split('\r\n')
