#!/usr/bin/env python3
"""Copy a text file as the CPC wants it: lines ending in CR LF, and the
byte #1A after the last. A text file on a CPC disc has no length of its own,
only a number of 128-byte records: #1A is how its end is known.

usage: sbtext.py SOURCE DESTINATION
"""
import sys


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], 'rb') as f:
        lines = f.read().splitlines()
    with open(sys.argv[2], 'wb') as f:
        f.write(b''.join(line + b'\r\n' for line in lines) + b'\x1a')


if __name__ == '__main__':
    main()
