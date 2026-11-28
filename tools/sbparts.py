#!/usr/bin/env python3
"""Which parts of the runtime a program needs.

The runtime is its jump table and seventeen source files, one after the
other in memory. A program built to disc has only those of them it can
reach (tools/sbpack.py, and the same thing in src/compiler/pack.asm for
the editor's f9). This finds, from the sources and the symbols of the
assembled runtime:

  the parts        each file's bytes, in the order they lie
  what is always   the part the program is started by, and all it reaches
  kept
  for each entry   the other parts that entry reaches: a bit for each
  of the jump
  table
  the jumps that   rt_opt_NAME: jp somewhere - in a file without the part
  may be RET       that is jumped to, the jump is made a RET

A part reaches another if it names one of its labels. That is more than
it calls, never less.

usage: sbparts.py RUNTIME_DIR OUT.parts OUT.inc
       (RUNTIME_DIR has runtime.sym; the sources are found from this file)
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = os.path.join(ROOT, 'src', 'runtime')
RUNTIME_START = 0x0100
OPTIONAL = re.compile(r'^(rt_opt_[a-z0-9_]+):\s+jp\s+([a-z0-9_]+)', re.M)


def symbols_of(path):
    found = {}
    with open(path) as f:
        for line in f:
            fields = line.split()
            if len(fields) >= 2 and fields[1].startswith('#'):
                found[fields[0].upper()] = int(fields[1][1:], 16)
    return found


def analyse(runtime_dir):
    symbols = symbols_of(os.path.join(runtime_dir, 'runtime.sym'))
    with open(os.path.join(SOURCES, 'runtime.asm')) as f:
        main = f.read()
    files = re.findall(r"include 'runtime/([a-z_]+\.asm)'", main)
    text, home = {}, {}
    for name in files:
        with open(os.path.join(SOURCES, name)) as f:
            text[name] = f.read()
        for label in re.findall(r'^([a-z_][a-z0-9_]*):', text[name], re.M):
            home[label] = name
    # Where each file's bytes are: from its first label to the next file's.
    first = {name: min(symbols[label.upper()] for label, where in home.items()
                       if where == name and label.upper() in symbols) for name in files}
    assert files == sorted(files, key=first.get), 'the files are not in the order they are included'
    starts = [RUNTIME_START] + [first[name] for name in files[1:]] + [symbols['RUNTIME_END']]
    # Which other files each one names.
    reaches, jumps = {}, []
    for name in files:
        code = re.sub(r';.*', '', text[name])
        for label, target in OPTIONAL.findall(code):
            jumps.append((symbols[label.upper()], home[target]))
        code = OPTIONAL.sub('', code)
        reaches[name] = {home[word] for word in set(re.findall(r'\b[a-z_][a-z0-9_]*\b', code))
                         if word in home and home[word] != name}

    def all_of(names):
        seen, todo = set(), list(names)
        while todo:
            name = todo.pop()
            if name not in seen:
                seen.add(name)
                todo += reaches[name]
        return seen

    always = all_of(files[:1])
    optional = [name for name in files if name not in always]
    assert len(optional) <= 16
    bit = {name: number for number, name in enumerate(optional)}

    def mask(names):
        return sum(1 << bit[name] for name in names if name in bit)

    table = re.findall(r'^SB_[A-Z0-9_]+:\s+jp\s+([a-z0-9_]+)', main, re.M)
    assert symbols['RUNTIME_START' if 'RUNTIME_START' in symbols else 'SB_START'] == RUNTIME_START
    assert 3 * len(table) <= first[files[0]] - RUNTIME_START
    return {
        'parts': [[name[:-4], starts[number], starts[number + 1], mask([name])]
                  for number, name in enumerate(files)],
        'entries': [mask(all_of([home[target]])) for target in table],
        'jumps': [[address, mask([target])] for address, target in sorted(jumps)],
    }


def include(info):
    """The same for the assembler: src/compiler/pack.asm."""
    out = ['; Made by tools/sbparts.py from the runtime: which of its parts each entry',
           '; of the jump table needs. A part that is always kept has no bit.',
           'PK_ENTRIES      equ %d' % len(info['entries']),
           'pk_masks:']
    for at in range(0, len(info['entries']), 8):
        out.append('        defw ' + ','.join('#%04X' % mask for mask in info['entries'][at:at + 8]))
    out.append('; Each part: where it starts, and its bit. Then where the last one ends.')
    out.append('pk_parts:')
    for name, start, end, mask in info['parts']:
        out.append('        defw #%04X,#%04X           ; %s: %d bytes' % (start, mask, name, end - start))
    out.append('PK_RUNTIME_END  equ #%04X' % info['parts'][-1][2])
    out.append('pk_parts_end:')
    out.append('        defw #%04X' % info['parts'][-1][2])
    out.append('; The jumps that are RET in a file without the part they jump to.')
    out.append('pk_jumps:')
    for address, mask in info['jumps']:
        out.append('        defw #%04X,#%04X' % (address, mask))
    out.append('PK_JUMP_COUNT   equ %d' % len(info['jumps']))
    return '\n'.join(out) + '\n'


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    info = analyse(sys.argv[1])
    with open(sys.argv[2], 'w') as f:
        json.dump(info, f, indent=1)
    with open(sys.argv[3], 'w') as f:
        f.write(include(info))


if __name__ == '__main__':
    main()
