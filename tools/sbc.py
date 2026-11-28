#!/usr/bin/env python3
"""sbc - the SuperBasic reference compiler.

usage: sbc.py SOURCE.sb -o OUT [--listing FILE] [--name NAME] [--runtime DIR] [--whole]

OUT ending in .bin is the program as the editor's f9 writes it, with the
128 bytes AMSDOS has before a file: the parts of the runtime it uses, the
compiled code, and the few bytes that put them where they belong when
RUN"NAME" starts it (tools/sbpack.py). iDSK puts such a file on a disc as
it is (-t 1).

OUT ending in .dsk is a new Extended DSK image holding that file as
NAME.BIN (NAME is the source's name unless --name gives another). This
needs iDSK.

--whole writes the memory as it is once the program runs instead, with no
header: the runtime from #0100, zeros, then the compiled code at #2400.
That too starts if it is loaded and entered at #0100.

--listing writes the code made for every line, with its addresses.
--runtime is the folder of runtime.bin and runtime.sym (default: build/runtime
of this repository; `make` builds it).

docs/LANGUAGE.md describes the language, docs/CODEGEN.md the code.
"""
import argparse
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sbpack  # noqa: E402
import sbtext  # noqa: E402
from sbcompiler import PROGRAM_START, CompileError, compile_source  # noqa: E402
from z80test import read_symbols  # noqa: E402

RUNTIME_START = 0x0100


def load_runtime(directory):
    """-> (the runtime's bytes, its jump table as SB_NAME -> address)."""
    try:
        with open(os.path.join(directory, 'runtime.bin'), 'rb') as f:
            code = f.read()
        symbols = read_symbols(os.path.join(directory, 'runtime.sym'))
    except OSError as error:
        sys.exit('sbc: no runtime in %s (%s); run make first' % (directory, error.strerror))
    return code, {name: address for name, address in symbols.items() if name.startswith('SB_')}


def image(runtime, program):
    """The memory of a running program: the runtime, zeros up to the
    program, the program."""
    return runtime.ljust(PROGRAM_START - RUNTIME_START, b'\0') + program.code


def built(runtime_dir, runtime, program, name):
    """The file of a program built to disc, with its AMSDOS header."""
    try:
        parts = sbpack.load_parts(runtime_dir)
    except OSError as error:
        sys.exit('sbc: no runtime.parts in %s (%s); run make first' % (runtime_dir, error.strerror))
    data, entry = sbpack.pack(runtime, program.code, parts)
    return sbtext.header(name, RUNTIME_START, len(data), entry) + data


def write_listing(program, out):
    for number, text, code in program.listing:
        if number:
            out.write('%5d                       %s\n' % (number, text))
        for address, data, mnemonic in code:
            out.write('      %04X  %-16s    %s\n' % (address, ' '.join('%02X' % b for b in data),
                                                    mnemonic))
    out.write('\n; code and data %04X-%04X (%d bytes), variables to %04X (%d bytes)\n' % (
        PROGRAM_START, program.code_end - 1, program.code_end - PROGRAM_START,
        program.variables_end - 1, program.variables_size))


def write_disc(path, data, name):
    with tempfile.TemporaryDirectory() as folder:
        binary = os.path.join(folder, name + '.BIN')
        with open(binary, 'wb') as f:
            f.write(data)
        if os.path.exists(path):
            os.remove(path)
        quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            subprocess.run(['iDSK', path, '-n'], check=True, **quiet)
            subprocess.run(['iDSK', path, '-i', binary, '-t', '1'], check=True, **quiet)
        except (OSError, subprocess.CalledProcessError):
            sys.exit('sbc: iDSK could not write ' + path)
    subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'tools', 'dsk_ext.py'), '--fit', path],
                   check=True)


def main():
    parser = argparse.ArgumentParser(usage=__doc__)
    parser.add_argument('source')
    parser.add_argument('-o', dest='out', required=True)
    parser.add_argument('--listing')
    parser.add_argument('--name')
    parser.add_argument('--debug', action='store_true',
                        help='as the editor compiles a program it runs: with its checks')
    parser.add_argument('--runtime', default=os.path.join(ROOT, 'build', 'runtime'))
    parser.add_argument('--whole', action='store_true',
                        help='the memory of the running program, not the file f9 writes')
    args = parser.parse_args()

    runtime, entries = load_runtime(args.runtime)
    with open(args.source, encoding='latin-1') as f:
        text = f.read()
    try:
        program = compile_source(text, entries, os.path.dirname(os.path.abspath(args.source)),
                                 args.debug)
    except CompileError as error:
        lines = text.split('\n')
        print('%s:%d:%d: error %d: %s' % (args.source, error.line, error.column, error.number,
                                          str(error).split(': ', 1)[1]), file=sys.stderr)
        if 0 < error.line <= len(lines):
            print('  ' + lines[error.line - 1].rstrip('\r'), file=sys.stderr)
            print('  ' + ' ' * (error.column - 1) + '^', file=sys.stderr)
        sys.exit(1)

    name = (args.name or os.path.splitext(os.path.basename(args.source))[0]).upper()[:8]
    if args.out.lower().endswith('.dsk'):
        write_disc(args.out, built(args.runtime, runtime, program, name + '.BIN'), name)
    elif args.whole:
        with open(args.out, 'wb') as f:
            f.write(image(runtime, program))
    else:
        data = built(args.runtime, runtime, program, args.name and name + '.BIN' or os.path.basename(args.out))
        with open(args.out, 'wb') as f:
            f.write(data)
    if args.listing:
        with open(args.listing, 'w', encoding='latin-1') as f:
            write_listing(program, f)


if __name__ == '__main__':
    main()
