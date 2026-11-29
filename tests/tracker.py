"""The tracker (tracker/tracker.sb) in the Z80 emulator: it is given keys,
and frames to wait between them, and stops when it asks for a key and
there are none left. Keyed is that for any program that reads its keys
with INKEY$ (tests/sprites.py has the sprite editor)."""
import os

from common import ROOT, Computer, runtime_entries
from z80test import DONE, SLICE, TICKS_MASK, Timeout
import sbmus
from sbcompiler import compile_source

SOURCE = os.path.join(ROOT, 'tracker', 'tracker.sb')
UP, DOWN, LEFT, RIGHT = 240, 241, 242, 243
BAR_BACK, BAR_ON, FIRST_BAR, LAST_BAR = 244, 245, 248, 249
RETURN, ESC, COPY, DEL, TAB, SPACE = 13, 252, 224, 127, 9, 32
KM_READ_CHAR = 0xBB09
NO_KEY = 0xBEF0                         # where the frame's routine comes back to

_programs = {}


def compiled(source):
    if source not in _programs:
        with open(source, encoding='latin-1') as f:
            _programs[source] = compile_source(f.read(), runtime_entries())
    return _programs[source]


def program():
    return compiled(SOURCE)


def frames(count):
    """In a list of keys: so many frames pass, with the sound played in each."""
    return ('frames', count)


class OutOfKeys(Exception):
    pass


class Keyed(Computer):
    """A program that is given its keys."""

    SOURCE = None

    def __init__(self, files=None):
        super().__init__()
        self.program = compiled(self.SOURCE)
        self.script = []
        if files:
            self.files.update(files)
            self.headers.update(files)
        self.marks = []                 # for each frame that passed: how much had gone to the chip
        self.started = False
        self.trap(NO_KEY, self._no_key)

    def _no_key(self, cpu):
        cpu.f = 0x00                    # and the program is told that no key is down

    def _read_char(self, cpu):
        if not self.script:
            raise OutOfKeys
        item = self.script[0]
        if isinstance(item, tuple):
            if item[1] <= 1:
                self.script.pop(0)
            else:
                self.script[0] = (item[0], item[1] - 1)
            # A frame: the counter goes on, the routine of the frame
            # interrupt is called, and the program is told there is no key,
            # so that it goes round once in every frame.
            counter = self.word(0x0042)
            value = (self.word(counter) + 1) & 0xFFFF
            self.poke(counter, [value & 255, value >> 8])
            self.marks.append(len(self.sound))
            cpu.sp = (cpu.sp - 2) & 0xFFFF
            self.poke(cpu.sp, [NO_KEY & 255, NO_KEY >> 8])
            return self.address('RT_FLYBACK')
        self.script.pop(0)
        cpu.a = item
        cpu.f = 0x01

    def type(self, *keys):
        """Give the tracker these keys: strings, key codes, frames(n). The
        first time starts it; after that it goes on from where it asked
        for a key and there was none. -> what it printed."""
        for key in keys:
            self.script += list(key.encode('latin-1')) if isinstance(key, str) else [key]
        try:
            if self.started:
                self._go_on(4_000_000_000)
            else:
                self.started = True
                # A program that ends has its text from run().
                return '\r\n'.join(self.run(bytes(self.program.code), max_ticks=4_000_000_000))
        except OutOfKeys:
            pass
        return self.printed()

    def _go_on(self, max_ticks):
        """Machine.call's loop over again, from where the processor is: at
        the trap of the key that was not there."""
        cpu = self.cpu
        used = 0
        waiting = True
        while True:
            if not waiting:
                slice_ = min(max_ticks - used, SLICE)
                cpu.ticks_to_stop = slice_
                cpu.run()
                left = cpu.ticks_to_stop & TICKS_MASK
                used += slice_ - left if left <= slice_ else slice_ + (TICKS_MASK + 1 - left)
            waiting = False
            if cpu.pc == DONE:
                return
            if cpu.pc in self.traps:
                handler = self.traps[cpu.pc]
                onward = handler(cpu) if handler else None
                if onward is not None:
                    cpu.pc = onward
                    continue
                cpu.pc = self.word(cpu.sp)
                cpu.sp = (cpu.sp + 2) & 0xFFFF
            elif used >= max_ticks:
                raise Timeout('the program did not ask for a key within %d T-states' % max_ticks)

    def value(self, name):
        address, size = self.program.variables[name]
        return self.word(address) if size == 2 else self.peek(address)[0]

    def string(self, name):
        address, _ = self.program.variables[name]
        return bytes(self.peek(address + 1, self.peek(address)[0])).decode('latin-1')

    def played(self):
        """What went to the chip in each frame that passed."""
        marks = self.marks + [len(self.sound)]
        return [self.sound[a:b] for a, b in zip(marks, marks[1:])]


class Tracker(Keyed):
    SOURCE = SOURCE

    def tune(self):
        """What is in the tracker, as tools/sbmus.py has a tune."""
        tune = sbmus.Tune(self.value('bars'), self.value('speed'), self.value('scale'), self.value('root'))
        notes, _ = program().variables['gn']
        sounds, _ = program().variables['gs']
        for channel in range(3):
            for step in range(tune.steps):
                tune.put(channel, step, self.peek(notes + step * 3 + channel)[0],
                         self.peek(sounds + step * 3 + channel)[0])
        return tune
