#!/usr/bin/env python3
"""Names of an assembled file as equates for another one.

usage: sbsyms.py SYMBOLS PREFIX...

SYMBOLS is what RASM wrote with -s. Every name that starts with one of the
prefixes comes out as `NAME equ #ADDRESS`: the compiler gets the runtime's
jump table that way.
"""
import sys

from z80test import read_symbols


def main():
    path, prefixes = sys.argv[1], tuple(sys.argv[2:])
    print('; Written by tools/sbsyms.py from %s. Do not edit.\n' % path)
    for name, address in sorted(read_symbols(path).items(), key=lambda item: item[1]):
        if name.startswith(prefixes):
            print('%-15s equ #%04X' % (name, address))


if __name__ == '__main__':
    main()
