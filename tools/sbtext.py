#!/usr/bin/env python3
"""Copy a text to the form the editor has on a CPC disc, or back.

The editor's own form is the lines as it stores them (docs/TOKENS.md),
each with its length again after it, in a file with an AMSDOS header:
AMSDOS reads and writes such a file in one go. Where the header says the
file loads tells how the lines lie in it (docs/EDITOR.md): a text of more
than 26,112 bytes has its last bytes first.

A file whose name ends in .TXT is plain text instead: lines ending in CR
LF, and the byte #1A after the last. A text file on a CPC disc has no
length of its own, only a number of 128-byte records: #1A is how its end
is known.

usage: sbtext.py SOURCE DESTINATION         to the CPC (the form by the name)
       sbtext.py --text SOURCE DESTINATION  a file from a CPC disc, either
                                            form, to text for this computer
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sbtokens

WINDOW = 0x4000         # where the first page of the text is while a file is read
ABOVE = 0x2600          # the bytes of a file that may lie above that page
LOWEST = 0x2600         # and where a file may start
MOST = 0x8000
BINARY = 2


def stored(lines):
    """The lines of a text (str), as the editor has them in memory."""
    out = bytearray()
    for number, line in enumerate(lines, 1):
        try:
            one = sbtokens.tokenize(line)
        except sbtokens.TokenError as error:
            raise ValueError('line %d: %s' % (number, error))
        out += one + bytes([len(one)])
    return bytes(out)


def lines_of(data):
    """The lines (str) of a text as the editor has it in memory."""
    found, place = [], 0
    while place < len(data):
        length = data[place]
        if length < 3 or place + length >= len(data) or data[place + length] != length:
            raise ValueError('not the lines of a text')
        found.append(sbtokens.detokenize(data[place:place + length]))
        place += length + 1
    return found


def layout(length):
    """Where a file of a text of so many bytes loads, and how many of its
    last bytes are first in the file."""
    if length > MOST:
        raise ValueError('a text is 32K at most')
    low = max(0, length - WINDOW - ABOVE)
    return WINDOW - low, low


def to_file(data):
    """The stored lines as they are in a file, and where it loads."""
    load, low = layout(len(data))
    return data[len(data) - low:] + data[:len(data) - low], load


def from_file(data, load):
    """The stored lines of a file that loads at that address."""
    low = WINDOW - load
    if not 0 <= low <= WINDOW - LOWEST or (low and load + len(data) < 0x8000):
        raise ValueError('not a text of the editor')
    return data[low:] + data[:low]


def header(name, load, length, entry=0):
    """The 128 bytes AMSDOS has before a file."""
    base, _, ext = os.path.basename(name).upper().partition('.')
    h = bytearray(128)
    h[1:9] = base[:8].ljust(8).encode('ascii')
    h[9:12] = ext[:3].ljust(3).encode('ascii')
    h[18] = BINARY
    h[21:23] = load.to_bytes(2, 'little')
    h[24:26] = length.to_bytes(2, 'little')
    h[26:28] = entry.to_bytes(2, 'little')
    h[64:67] = length.to_bytes(3, 'little')
    h[67:69] = (sum(h[:67]) & 0xFFFF).to_bytes(2, 'little')
    return bytes(h)


def has_header(data):
    return len(data) >= 128 and any(data[:67]) and sum(data[:67]) & 0xFFFF == int.from_bytes(data[67:69], 'little')


def cpc_file(lines, name):
    """The bytes of the file NAME on a CPC disc for these lines."""
    if name.upper().endswith('.TXT'):
        return b''.join(line.encode('latin-1') + b'\r\n' for line in lines) + b'\x1a'
    data, load = to_file(stored(lines))
    return header(name, load, len(data)) + data


def text_of(data):
    """The lines of a file from a CPC disc, in either form."""
    if has_header(data):
        length = int.from_bytes(data[24:26], 'little')
        load = int.from_bytes(data[21:23], 'little')
        return lines_of(from_file(data[128:128 + length], load))
    return data.split(b'\x1a')[0].decode('latin-1').splitlines()


def main():
    args = sys.argv[1:]
    back = args[:1] == ['--text']
    if back:
        args = args[1:]
    if len(args) != 2:
        sys.exit(__doc__)
    with open(args[0], 'rb') as f:
        data = f.read()
    try:
        if back:
            out = ''.join(line + '\n' for line in text_of(data)).encode('latin-1')
        else:
            out = cpc_file(data.decode('latin-1').splitlines(), args[1])
    except ValueError as error:
        sys.exit('sbtext: %s: %s' % (args[0], error))
    with open(args[1], 'wb') as f:
        f.write(out)


if __name__ == '__main__':
    main()
