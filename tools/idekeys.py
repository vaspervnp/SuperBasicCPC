#!/usr/bin/env python3
"""Write a script of keys for SBT.BIN, the loader that types them to the
editor (src/ide/loader.asm).

usage: idekeys.py 'KEYS' > keys.inc

KEYS is words with spaces between:

    "text"      those characters ('text' too)
    UP DOWN LEFT RIGHT      the cursor keys; S-UP, C-UP and so on with
                            SHIFT and CTRL
    RETURN DEL CLR TAB ESC COPY SPACE
    F0 to F9
    ^X          CTRL and a letter
    START       note the time
    TIME        type the frames (fiftieths of a second) since START
    HOLD        no more keys at all: without it, the keyboard takes over
    word*N      N times
"""
import shlex
import sys

KEYS = {'UP': 0xF0, 'DOWN': 0xF1, 'LEFT': 0xF2, 'RIGHT': 0xF3,
        'S-UP': 0xF4, 'S-DOWN': 0xF5, 'S-LEFT': 0xF6, 'S-RIGHT': 0xF7,
        'C-UP': 0xF8, 'C-DOWN': 0xF9, 'C-LEFT': 0xFA, 'C-RIGHT': 0xFB,
        'RETURN': 0x0D, 'DEL': 0x7F, 'CLR': 0x10, 'TAB': 0x09, 'ESC': 0xFC, 'COPY': 0xE0, 'SPACE': 0x20,
        'START': 1, 'TIME': 2, 'HOLD': 3}
KEYS.update({'F%d' % n: 0x80 + n for n in range(10)})


def codes(script):
    out = []
    lexer = shlex.shlex(script, posix=False)
    lexer.whitespace_split = True
    for word in lexer:
        times = 1
        if word[:1] not in '"\'' and '*' in word:
            word, _, count = word.partition('*')
            times = int(count)
        if word[:1] in '"\'':
            one = list(word[1:-1].encode('latin-1'))
        elif word.upper() in KEYS:
            one = [KEYS[word.upper()]]
        elif len(word) == 2 and word[0] == '^' and word[1].isalpha():
            one = [ord(word[1].upper()) - 64]
        else:
            sys.exit('idekeys: no such key: ' + word)
        out += one * times
    return out


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    keys = codes(sys.argv[1])
    for start in range(0, len(keys), 16):
        print('        defb ' + ','.join('#%02X' % key for key in keys[start:start + 16]))


if __name__ == '__main__':
    main()
