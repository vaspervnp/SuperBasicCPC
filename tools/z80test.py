"""Run Z80 routines from a RASM build in a bare Z80 emulator.

For unit tests of the runtime library and of compiled code: load a binary,
call a routine by its symbol name, look at the registers and memory after.

    m = Machine()
    m.load('build/test/math.bin', 0x4000, 'build/test/math.sym')
    r = m.call('RT_MUL16', hl=7, de=6)
    assert r.hl == 42

This is a Z80 with 64K of RAM and nothing else: no firmware, no gate array,
no banks, no interrupts. A firmware entry can be trapped: the Python
function given for its address runs in its place, and the routine carries
on as after a RET.

    m.trap(0xBB5A, lambda cpu: text.append(chr(cpu.a)))     # TXT OUTPUT

A handler that returns an address sends the program on from there instead.

Whatever depends on the real firmware belongs in the Caprice32 tests.
The T-state count is that of a plain Z80; a CPC stretches every instruction
to a multiple of four T-states, so the real figure is somewhat higher.

Needs the `z80` package (pip install z80).
"""
from types import SimpleNamespace

import z80

# Below #C000: the routines under test may draw all over screen memory.
STUB = 0xBF00           # CALL routine / JP DONE
DONE = 0xBF10           # JR $, with the breakpoint that ends a call
STACK = 0xBF00
TICKS_MASK = 0xFFFFFF   # z80 1.0.0 reads back a wrong top byte of ticks_to_stop
SLICE = 4_000_000       # T-states asked of the emulator at a time
REGISTERS = ('a', 'bc', 'de', 'hl', 'ix', 'iy')


class Timeout(Exception):
    pass


def read_symbols(path):
    """RASM -s output: one 'NAME #ADDR ...' per line."""
    symbols = {}
    with open(path) as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2 and parts[1].startswith('#'):
                symbols[parts[0].upper()] = int(parts[1][1:], 16)
    return symbols


class Machine:
    def __init__(self):
        self.cpu = z80.Z80Machine()
        self.cpu.set_memory_block(0, bytes(65536))
        self.symbols = {}
        self.traps = {}
        self.cpu.set_memory_block(DONE, bytes([0x18, 0xFE]))
        self.cpu.set_breakpoint(DONE)

    def load(self, binary, address, symbols=None):
        with open(binary, 'rb') as f:
            self.cpu.set_memory_block(address, f.read())
        if symbols:
            self.symbols.update(read_symbols(symbols))

    def address(self, target):
        return self.symbols[target.upper()] if isinstance(target, str) else target

    def trap(self, address, handler=None):
        """Run handler(cpu) in place of the code at address, then return."""
        self.traps[address] = handler
        self.cpu.set_breakpoint(address)

    def word(self, address):
        low, high = self.peek(address, 2)
        return low | high << 8

    def poke(self, address, data):
        self.cpu.set_memory_block(self.address(address), bytes(data))

    def peek(self, address, length=1):
        address = self.address(address)
        return bytes(self.cpu.memory[address:address + length])

    def call(self, target, max_ticks=5_000_000, **registers):
        """Call a routine; return its registers, flags and T-states used."""
        cpu = self.cpu
        address = self.address(target)
        # The breakpoint is not on the return address: the emulator reports
        # it as soon as the CALL has read its operand.
        cpu.set_memory_block(STUB, bytes([0xCD, address & 255, address >> 8,
                                          0xC3, DONE & 255, DONE >> 8]))
        for name, value in registers.items():
            if name not in REGISTERS:
                raise ValueError('unknown register: ' + name)
            setattr(cpu, name, value)
        cpu.sp, cpu.pc = STACK, STUB
        used = 0
        while True:
            # The emulator counts down from at most 24 bits, and run() also
            # returns at the end of each emulated video frame.
            slice_ = min(max_ticks - used, SLICE)
            cpu.ticks_to_stop = slice_
            cpu.run()
            left = cpu.ticks_to_stop & TICKS_MASK
            used += slice_ - left if left <= slice_ else slice_ + (TICKS_MASK + 1 - left)
            self.elapsed = used                         # for a trap that wants the time
            if cpu.pc == DONE:
                break
            if cpu.pc in self.traps:
                handler = self.traps[cpu.pc]
                onward = handler(cpu) if handler else None
                if onward is not None:                  # the handler says where to go on
                    cpu.pc = onward
                    continue
                cpu.pc = self.word(cpu.sp)              # as a RET
                cpu.sp = (cpu.sp + 2) & 0xFFFF
            elif used >= max_ticks:
                raise Timeout('%s did not return within %d T-states' % (target, max_ticks))
        result = SimpleNamespace(**{name: getattr(cpu, name) for name in REGISTERS})
        result.f = cpu.f
        result.carry = bool(cpu.f & 1)
        result.zero = bool(cpu.f & 0x40)
        # Less the stub's own CALL (17) and JP (10).
        result.ticks = used - 27
        return result
