"""The compiler of the CPC in a Z80 emulator.

    native = Native()
    result = native.compile(text)       # as the editor would ask for it
    result.error, result.line, result.column
    result.code                         # the bytes from #2000 up

The text is put straight into the pages of the source text, as the editor
keeps it, and the compiler is called through the system page as the
editor calls it.
"""
import os

import sbtokens
from common import ROOT, Computer
from ide import Ide
from z80test import read_symbols

COMPILER = os.path.join(ROOT, 'build', 'compiler', 'compiler')
PROGRAM_START = 0x2000
TEXT_SIZE = 0x8000
PAGE = 0x4000
X_COMPILE = 0x0080 + 34
CP_GAP, CP_TAIL, CP_TOP, CP_MODE = 0xE0, 0xE2, 0xE4, 0xE6
CP_ERROR, CP_POS, CP_LINE, CP_END, CP_VARS = 0xE7, 0xE8, 0xE9, 0xEB, 0xED
XBUF = 0x1F00
WHOLE_LINE = 0xFF


class Result:
    error = line = column = 0
    message = ''
    code = b''
    variables = 0
    ticks = 0


class Native(Ide):
    def __init__(self):
        super().__init__()
        with open(COMPILER + '.bin', 'rb') as f:
            code = f.read()
        self.pages[0xC5][:len(code)] = code
        self.compiler = read_symbols(COMPILER + '.sym')
        self.files = {}
        self.start()                    # the editor puts the system page in order

    def put_text(self, lines):
        """Stored lines -> the pages of the text, all before the gap."""
        text = b''.join(line + bytes([len(line)]) for line in lines)
        assert len(text) <= TEXT_SIZE, 'the text does not fit'
        text = text.ljust(TEXT_SIZE, b'\0')
        self.select(self.page)
        self.pages[0xC6][:] = text[:PAGE]
        self.pages[0xC7][:] = text[PAGE:]
        self.cpu.set_memory_block(0x4000, bytes(self.pages[self.page]))
        return len(b''.join(line + bytes([len(line)]) for line in lines))

    def compile(self, text, check_only=False, top=Computer.TOP, max_ticks=4_000_000_000, debug=False):
        lines = [sbtokens.tokenize(line.rstrip('\r')) for line in text.split('\n')]
        return self.compile_lines(lines, check_only, top, max_ticks, debug)

    def compile_lines(self, lines, check_only=False, top=Computer.TOP, max_ticks=4_000_000_000,
                      debug=False):
        end = self.put_text(lines)
        self.poke(CP_GAP, [end & 255, end >> 8, TEXT_SIZE & 255, TEXT_SIZE >> 8,
                           top & 255, top >> 8, (1 if check_only else 0) | (2 if debug else 0)])
        self.call(X_COMPILE, max_ticks=max_ticks)
        result = Result()
        result.ticks = self.elapsed
        result.error = self.peek(CP_ERROR)[0]
        if result.error:
            result.line = self.word(CP_LINE)
            position = self.peek(CP_POS)[0]
            result.column = 1
            if position != WHOLE_LINE and 1 <= result.line <= len(lines):
                stored = lines[result.line - 1]
                body = stored[2:-1]
                shown = sbtokens.detokenize(bytes([position + 3, 0]) + body[:position] + b'\0')
                result.column = stored[1] + len(shown) + 1
            length = self.peek(XBUF)[0]
            result.message = self.peek(XBUF + 1, length).decode('latin-1')
        else:
            end = self.word(CP_END)
            result.variables = self.word(CP_VARS)
            if not check_only:
                self.select(0xC0)
                result.code = self.peek(PROGRAM_START, end - PROGRAM_START)
                self.select(0xC4)
        return result
