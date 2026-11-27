#!/usr/bin/env python3
"""The stored form of a SuperBasic source line: docs/TOKENS.md, in Python.

usage: sbtokens.py --doc      write the generated parts of docs/TOKENS.md
       sbtokens.py --check    fail if docs/TOKENS.md is not up to date
       sbtokens.py --asm      write the keyword tables of the IDE's tokenizer
       sbtokens.py file.sb    show every line of a file with its bytes

    stored = tokenize('  goto mainloop')        # -> bytes
    text = detokenize(stored)                   # -> '  goto mainloop'

This is the reference for the editor's tokenizer in Z80 (src/ide/tokens.asm):
both must give the same bytes, and tests/test_ide_tokens.py checks that they do. The keyword table is read from src/tokens.def.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKENS_DEF = os.path.join(ROOT, 'src', 'tokens.def')
TOKENS_DOC = os.path.join(ROOT, 'docs', 'TOKENS.md')

END = 0x00
MAX_LINE = 255
TAB = '  '

RANGES = {'statement': (0x80, 0xCF), 'function': (0xD0, 0xEF), 'operator': (0xF0, 0xFE)}

EXAMPLES = [
    'x = x + 1',
    ':mainloop',
    '  if j and JOY_LEFT then x = x - SPEED',
    '  goto mainloop    \' again',
    'print "Score: "; score; chr$(7)',
    'for i = 1 to &FF step 2 : poke &C000 + i, i >> 1 : next',
    'rem  Anything at all: goto, "quotes", :labels',
    '',
]


class TokenError(Exception):
    pass


def load_table(path=TOKENS_DEF):
    """-> list of (value, keyword, class, milestone), in file order."""
    table = []
    with open(path) as f:
        for number, line in enumerate(f, 1):
            line = line.split('#')[0].split()
            if not line:
                continue
            if len(line) != 4:
                raise TokenError('%s:%d: four fields wanted' % (path, number))
            value, keyword, kind, milestone = line
            table.append((int(value, 16), keyword, kind, milestone))
    return table


TABLE = load_table()
KEYWORDS = {keyword: value for value, keyword, _, _ in TABLE}
SPELLINGS = {value: keyword for value, keyword, _, _ in TABLE}
SYMBOLS = sorted((k for k in KEYWORDS if not k[0].isalpha()), key=len, reverse=True)
REM = KEYWORDS['rem']

NAME = re.compile(r'[A-Za-z][A-Za-z0-9_]*')
HEX = re.compile(r'&(?:[Xx][01]+|[Hh][0-9A-Fa-f]+|[0-9A-Fa-f]+)')


def tokenize(text):
    """One line of source text (no line end) -> its stored bytes."""
    text = text.replace('\t', TAB).rstrip(' ')
    body = text.lstrip(' ')
    indent = len(text) - len(body)
    out = bytearray()
    i = 0
    while i < len(body):
        c = body[i]
        code = ord(c)
        if code > 255:
            raise TokenError('character outside the CPC set: %r' % c)
        if c == '"':                            # a string: as it is, to its end
            end = body.find('"', i + 1)
            end = len(body) if end < 0 else end + 1
            out += body[i:end].encode('latin-1')
            i = end
        elif c == "'":                          # a comment: the rest of the line
            out += body[i:].encode('latin-1')
            break
        elif c == '&' and HEX.match(body, i):   # digits A-F are not names
            end = HEX.match(body, i).end()
            out += body[i:end].encode('ascii')
            i = end
        elif c.isascii() and c.isalpha():
            end = NAME.match(body, i).end()
            if body[end:end + 1] in ('$', '%', '!'):
                end += 1
            name = body[i:end]
            if name.lower() in KEYWORDS:
                out.append(KEYWORDS[name.lower()])
                if KEYWORDS[name.lower()] == REM:
                    out += body[end:].encode('latin-1')
                    break
            else:
                out += name.encode('ascii')
            i = end
        elif not 0x20 <= code <= 0x7E:
            raise TokenError('character #%02X outside a string or comment' % code)
        else:
            for symbol in SYMBOLS:
                if body.startswith(symbol, i):
                    out.append(KEYWORDS[symbol])
                    i += len(symbol)
                    break
            else:
                out.append(code)
                i += 1
    if indent > 255 or len(out) + 3 > MAX_LINE:
        raise TokenError('line too long')
    return bytes([len(out) + 3, indent]) + bytes(out) + bytes([END])


def detokenize(stored):
    """The stored bytes of one line -> its text, keywords in lower case."""
    if stored[0] != len(stored) or stored[-1] != END:
        raise TokenError('not one stored line')
    out = [' ' * stored[1]]
    raw = False                                 # inside a comment
    quoted = False
    for b in stored[2:-1]:
        if raw or quoted or b < 0x80:
            out.append(chr(b))
            if quoted:
                quoted = b != 0x22
            elif not raw:
                quoted = b == 0x22
                raw = b == 0x27
        elif b in SPELLINGS:
            out.append(SPELLINGS[b])
            raw = b == REM
        else:
            raise TokenError('no keyword has the value #%02X' % b)
    return ''.join(out)


def hexdump(stored):
    return ' '.join('%02X' % b for b in stored)


# --- docs/TOKENS.md ----------------------------------------------------------

def table_markdown():
    lines = ['| Value | Keyword | Class | From |', '|---|---|---|---|']
    for value, keyword, kind, milestone in TABLE:
        lines.append('| `&%02X` | `%s` | %s | %s |' % (value, keyword, kind, milestone))
    return '\n'.join(lines)


def examples_markdown():
    lines = ['| Source line | Stored bytes |', '|---|---|']
    for text in EXAMPLES:
        shown = '`%s`' % text if text else '(an empty line)'
        lines.append('| %s | `%s` |' % (shown, hexdump(tokenize(text))))
    return '\n'.join(lines)


def generated(document):
    """The document with its generated parts written anew."""
    for name, content in (('table', table_markdown()), ('examples', examples_markdown())):
        begin, end = '<!-- %s:begin -->' % name, '<!-- %s:end -->' % name
        if begin not in document or end not in document:
            raise TokenError('docs/TOKENS.md: no %s markers' % name)
        head, rest = document.split(begin)
        tail = rest.split(end)[1]
        document = head + begin + '\n' + content + '\n' + end + tail
    return document


def assembly():
    """The keyword tables for src/ide/tokens.asm, as RASM source.

    An entry is a length byte, the keyword, its token. Entries of keywords
    with the same first letter follow each other and end with a zero byte:
    kw_letters has the address of each such list (0 for a letter with no
    keywords). The symbols are one more list. kw_index has the address of
    the entry of every token from #80 to #FE, or 0."""
    lines = ['; Written by tools/sbtokens.py --asm from src/tokens.def. Do not edit.', '',
             'KW_REM          equ #%02X' % REM, '']
    names = sorted((keyword, value) for value, keyword, _, _ in TABLE)
    letters = sorted({keyword[0] for keyword, _ in names if keyword[0].isalpha()})

    def entries(chosen):
        for keyword, value in chosen:
            lines.append("kw_%02X:  defb %d,'%s',#%02X" % (value, len(keyword), keyword, value))
        lines.append('        defb 0')

    lines.append('kw_letters:')
    for code in range(ord('a'), ord('z') + 1):
        lines.append('        defw %s' % ('kw_list_' + chr(code) if chr(code) in letters else '0'))
    for letter in letters:
        lines.append('kw_list_%s:' % letter)
        entries([pair for pair in names if pair[0][0] == letter])
    lines.append('kw_symbols:')
    entries([pair for pair in names if not pair[0][0].isalpha()])
    lines.append('kw_index:')
    for value in range(0x80, 0xFF):
        lines.append('        defw %s' % ('kw_%02X' % value if value in SPELLINGS else '0'))
    return '\n'.join(lines) + '\n'


SYMBOL_NAMES = {'<=': 'LE', '>=': 'GE', '<>': 'NE', '<<': 'SHL', '>>': 'SHR'}


def equates():
    """A name for every token, for src/compiler: T_IF, T_CHR_S (chr$), T_LE (<=)."""
    lines = ['; Written by tools/sbtokens.py --equ from src/tokens.def. Do not edit.', '']
    for value, keyword, _, _ in TABLE:
        name = SYMBOL_NAMES.get(keyword) or keyword.upper().replace('$', '_S')
        lines.append('%-15s equ #%02X' % ('TK_' + name, value))
    return '\n'.join(lines) + '\n'


def main():
    if sys.argv[1:] == ['--asm']:
        sys.stdout.write(assembly())
    elif sys.argv[1:] == ['--equ']:
        sys.stdout.write(equates())
    elif sys.argv[1:] in (['--doc'], ['--check']):
        with open(TOKENS_DOC) as f:
            document = f.read()
        fresh = generated(document)
        if sys.argv[1] == '--doc':
            with open(TOKENS_DOC, 'w') as f:
                f.write(fresh)
        elif fresh != document:
            sys.exit('docs/TOKENS.md is not up to date: run tools/sbtokens.py --doc')
    elif len(sys.argv) == 2:
        with open(sys.argv[1], encoding='latin-1') as f:
            for line in f.read().splitlines():
                print('%-40s %s' % (line, hexdump(tokenize(line))))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
