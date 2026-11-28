#!/usr/bin/env python3
"""The file of a program built to disc: the parts of the runtime the
program can reach, the program, and a few bytes that put them where they
belong when the file is run.

In memory the runtime is at #0100, its work areas follow it, and the
program starts at #2400. The file has no work areas and none of the parts
of the runtime that the program does not use (tools/sbparts.py), so its
pieces lie lower than they belong:

    the runtime's parts that are kept, one after the other
    the program
    the start: it copies what follows to #0080 and goes on there
    the mover: for each piece, from the last to the first, where its
    last byte belongs and how long it is - LDDR - and then JP #0100

The file loads at #0100 and is entered at the start. A program uses a
part if a word of it is the address of an entry of the jump table that
reaches the part: every call is found so, and now and then a number that
only looks like one, which costs a part and harms nothing.

src/compiler/pack.asm does the same for the editor's f9, byte for byte.
"""
import json
import os

RUNTIME_START = 0x0100
PROGRAM_START = 0x2400
MOVER_AT = 0x0080
RET = 0xC9

MOVER_SIZE = 23
START_SIZE = 15
COPIED = 120            # the mover and its pieces: what the start copies down, and more


def load_parts(runtime_dir):
    with open(os.path.join(runtime_dir, 'runtime.parts')) as f:
        return json.load(f)


def used(program, parts):
    """The bits of the parts the program reaches."""
    mask, entries = 0, parts['entries']
    for at in range(len(program) - 1):
        word = program[at] | program[at + 1] << 8
        number, rest = divmod(word - RUNTIME_START, 3)
        if 0 <= number < len(entries) and rest == 0:
            mask |= entries[number]
    return mask


def pieces(parts, mask):
    """The runs of the runtime that are kept: (first address, the one after the last)."""
    runs = []
    for _, start, end, bit in parts['parts']:
        if bit and not bit & mask:
            continue
        if runs and runs[-1][1] == start:
            runs[-1][1] = end
        else:
            runs.append([start, end])
    return [tuple(run) for run in runs]


def start_code(at):
    """What the file is entered at, lying at that address."""
    after = at + START_SIZE
    return bytes([0xF3,                                         # di
                  0x21, after & 255, after >> 8,                # ld hl,the mover
                  0x11, MOVER_AT & 255, MOVER_AT >> 8,          # ld de,#0080
                  0x01, COPIED, 0,                              # ld bc,120
                  0xED, 0xB0,                                   # ldir
                  0xC3, MOVER_AT & 255, MOVER_AT >> 8])         # jp #0080


def mover_code(last):
    """The mover, which runs at #0080; last = the last byte of the program in the file."""
    table = MOVER_AT + MOVER_SIZE
    return bytes([0x21, last & 255, last >> 8,                  # ld hl,the last byte
                  0x31, table & 255, table >> 8,                # ld sp,the pieces
                  0xD1,                                         # next: pop de
                  0xC1,                                         # pop bc
                  0x78,                                         # ld a,b
                  0xB1,                                         # or c
                  0x28, 0x04,                                   # jr z,done
                  0xED, 0xB8,                                   # lddr
                  0x18, 0xF6,                                   # jr next
                  0x31, 0x00, 0xC0,                             # done: ld sp,#C000
                  0xFB,                                         # ei
                  0xC3, RUNTIME_START & 255, RUNTIME_START >> 8])   # jp #0100


def pack(runtime, program, parts):
    """-> (the bytes of the file, the address it is entered at)."""
    program = bytes(program)
    mask = used(program, parts)
    image = bytearray(runtime)
    for address, bit in parts['jumps']:
        if not bit & mask:
            image[address - RUNTIME_START] = RET
    runs = pieces(parts, mask)
    body = b''.join(bytes(image[start - RUNTIME_START:end - RUNTIME_START]) for start, end in runs) + program
    entry = RUNTIME_START + len(body)
    moves = [(PROGRAM_START + len(program), len(program))] + [(end, end - start) for start, end in reversed(runs)]
    table = b''.join((end - 1).to_bytes(2, 'little') + length.to_bytes(2, 'little') for end, length in moves)
    table += bytes(4)
    assert MOVER_SIZE + len(table) <= COPIED
    start, mover = start_code(entry), mover_code(entry - 1)
    assert len(start) == START_SIZE and len(mover) == MOVER_SIZE
    return body + start + mover + table, entry


def kept(parts, program):
    """The names of the parts of the runtime a program's file has."""
    mask = used(bytes(program), parts)
    return [name for name, _, _, bit in parts['parts'] if not bit or bit & mask]
