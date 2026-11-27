"""The runtime library loaded in a Z80 emulator, with the firmware trapped."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from z80test import DONE, Machine  # noqa: E402,F401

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
