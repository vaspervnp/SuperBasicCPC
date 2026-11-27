"""The runtime library loaded in a Z80 emulator, with the firmware trapped."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from z80test import DONE, Machine, read_symbols  # noqa: E402,F401

RUNTIME = os.path.join(ROOT, 'build', 'runtime', 'runtime')
RUNTIME_START = 0x0100
PROGRAM_START = 0x2000

FIRMWARE = {
    'TXT_OUTPUT': 0xBB5A,
    'TXT_CLEAR_WINDOW': 0xBB6C,
    'TXT_SET_CURSOR': 0xBB75,
    'TXT_SET_PEN': 0xBB90,
    'TXT_SET_PAPER': 0xBB96,
    'SCR_SET_MODE': 0xBC0E,
    'SCR_SET_INK': 0xBC32,
    'SCR_SET_BORDER': 0xBC38,
    'KL_ROM_WALK': 0xBCCB,
    'KL_NEW_FRAME_FLY': 0xBCD7,
    'KL_DEL_FRAME_FLY': 0xBCDD,
}


def signed(value):
    return value - 0x10000 if value & 0x8000 else value


def word(value):
    return value & 0xFFFF


class Runtime(Machine):
    """self.text collects what TXT OUTPUT was given; self.calls lists every
    other firmware call as (name, a, bc, de, hl)."""

    def __init__(self):
        super().__init__()
        self.load(RUNTIME + '.bin', RUNTIME_START, RUNTIME + '.sym')
        self.text = []
        self.calls = []
        for name, address in FIRMWARE.items():
            self.trap(address, self._recorder(name))

    def _recorder(self, name):
        if name == 'TXT_OUTPUT':
            return lambda cpu: self.text.append(cpu.a)

        def record(cpu):
            self.calls.append((name, cpu.a, cpu.bc, cpu.de, cpu.hl))
        return record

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
        self.trap(self.address('RT_FRAME'), self._frame)

    def _frame(self, cpu):
        counter = self.word(0x0042)                     # rt_time_ptr
        value = (self.word(counter) + 1) & 0xFFFF
        self.poke(counter, [value & 255, value >> 8])

    def run(self, code, max_ticks=50_000_000):
        """Run program code (as loaded at PROGRAM_START); -> what it printed,
        as lines. The T-states it took are in self.ticks."""
        self.poke(PROGRAM_START, code)
        self.ticks = self.call('SB_RUN', max_ticks=max_ticks, hl=self.TOP, de=DONE).ticks
        return self.printed().split('\r\n')
