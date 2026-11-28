#!/usr/bin/env python3
"""The pages of the editor's help, src/ide/help.txt, as data for the editor.

usage: sbhelp.py [help.txt] > help.inc
       sbhelp.py --size [help.txt]      what it comes to

The help is cards of at most 24 lines of 40 columns, with a line of ----
between two cards. The editor shows two of them side by side in 80
columns and one in 40.

They are stored with their pairs replaced: the pair of bytes met most
often becomes one new byte, again and again, until no pair is worth its
place in the table or no byte is left. A byte of the stored text is

    0           the end of a card
    1           the end of a line
    2 to 96     the characters 32 to 126
    97 to 255   a pair: two bytes of the table, each of which may be a
                pair again
"""
import os
import sys

ROWS, COLUMNS = 24, 40
END, NEWLINE, FIRST, PAIR = 0, 1, 2, 97
DEFAULT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src', 'ide', 'help.txt')


def cards(path=DEFAULT):
    """-> the cards, each a list of lines."""
    with open(path) as f:
        text = f.read()
    result = []
    for number, card in enumerate(text.split('\n----\n'), 1):
        lines = [line.rstrip() for line in card.rstrip('\n').split('\n')]
        if len(lines) > ROWS:
            sys.exit('card %d has %d lines: %d fit' % (number, len(lines), ROWS))
        for line in lines:
            if len(line) > COLUMNS:
                sys.exit('card %d: %d columns in "%s"' % (number, len(line), line))
            if any(not 32 <= ord(c) <= 126 for c in line):
                sys.exit('card %d: a character the editor has no code for in "%s"' % (number, line))
        result.append(lines)
    return result


def stream(the_cards):
    """The cards as bytes, before any pair is replaced."""
    out = []
    for lines in the_cards:
        for i, line in enumerate(lines):
            if i:
                out.append(NEWLINE)
            out += [ord(c) - 32 + FIRST for c in line]
        out.append(END)
    return out


def pack(data):
    """-> the bytes with their pairs replaced, the table of pairs."""
    data = list(data)
    pairs = []
    while PAIR + len(pairs) < 256:
        counts = {}
        last = None                     # so that aaa counts as one pair, not two
        for pair in zip(data, data[1:]):
            if END in pair:
                last = None
                continue
            if pair == last:
                last = None
                continue
            counts[pair] = counts.get(pair, 0) + 1
            last = pair
        if not counts:
            break
        best = max(counts, key=lambda pair: (counts[pair], pair))
        if counts[best] < 4:            # two bytes of table, and one saved each time
            break
        code = PAIR + len(pairs)
        pairs.append(best)
        packed, i = [], 0
        while i < len(data):
            if tuple(data[i:i + 2]) == best:
                packed.append(code)
                i += 2
            else:
                packed.append(data[i])
                i += 1
        data = packed
    return data, pairs


def unpack(data, pairs):
    """What the editor does: -> the cards."""
    def expand(code):
        if code >= PAIR:
            a, b = pairs[code - PAIR]
            return expand(a) + expand(b)
        return '\n' if code == NEWLINE else chr(code - FIRST + 32)
    result, card = [], ''
    for code in data:
        if code == END:
            result.append(card.split('\n'))
            card = ''
        else:
            card += expand(code)
    return result


EDITOR_CARDS = 2                # the first cards are of the editor's keys, not of the language
NO_CARD = 15


def where(the_cards):
    """For f1 at a word: the card each keyword is told on, by its token
    from #80 on; NO_CARD for a token that is no keyword, or is on none.
    A line that starts with the word counts before one that only has it,
    and a card of the language before a card of the editor."""
    import re
    import sbtokens
    tokens = sbtokens.KEYWORDS
    cards_of = [NO_CARD] * (max(tokens.values()) - 0x7F)
    order = list(range(EDITOR_CARDS, len(the_cards))) + list(range(min(EDITOR_CARDS, len(the_cards))))
    for name, token in tokens.items():
        word = r'(?<![a-z$])' + re.escape(name) + r'(?![a-z$])'
        for pattern in (r'^ ?' + re.escape(name) + r'(?![a-z$])', word):
            found = [number for number in order
                     if any(re.search(pattern, line) for line in the_cards[number])]
            if found:
                cards_of[token - 0x80] = found[0]
                break
    return cards_of


def depth(pairs):
    """How deep a pair goes into the table."""
    deep = {}
    for i, (a, b) in enumerate(pairs):
        deep[PAIR + i] = 1 + max(deep.get(a, 0), deep.get(b, 0))
    return max(deep.values(), default=0)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    the_cards = cards(args[0] if args else DEFAULT)
    plain = stream(the_cards)
    data, pairs = pack(plain)
    assert unpack(data, pairs) == the_cards
    if '--size' in sys.argv:
        print('%d cards, %d bytes of text: %d stored and %d of pairs, %d deep'
              % (len(the_cards), len(plain), len(data), 2 * len(pairs), depth(pairs)))
        return
    print('; The help of the editor: written by tools/sbhelp.py from src/ide/help.txt.')
    print('HP_CARDS        equ %d' % len(the_cards))
    print('HP_PAIRS_FROM   equ %d' % PAIR)
    print('hp_pairs:')
    for i in range(0, len(pairs), 8):
        print('        defb ' + ','.join('%d,%d' % pair for pair in pairs[i:i + 8]))
    print('hp_text:')
    for i in range(0, len(data), 16):
        print('        defb ' + ','.join(str(b) for b in data[i:i + 16]))
    cards_of = where(the_cards)
    cards_of += [NO_CARD] * (len(cards_of) % 2)
    halves = [cards_of[i] | cards_of[i + 1] << 4 for i in range(0, len(cards_of), 2)]
    print('; the card of each keyword, half a byte each: the token from #80 on')
    print('hp_where:')
    for i in range(0, len(halves), 16):
        print('        defb ' + ','.join('#%02X' % b for b in halves[i:i + 16]))


if __name__ == '__main__':
    main()
