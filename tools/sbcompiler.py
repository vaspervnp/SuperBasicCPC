"""The SuperBasic reference compiler: source lines in, Z80 code out.

    from sbcompiler import compile_source, CompileError
    program = compile_source(text, entries)     # entries: the runtime's SB_ names
    program.code                                # bytes, to load at PROGRAM_START

docs/LANGUAGE.md says what is compiled, docs/CODEGEN.md what comes out.
The native compiler (M5) must give the same bytes, so this one is written
the way that one can be: it reads the stored form of each line
(docs/TOKENS.md), builds a small tree for one expression at a time, and
writes code statement by statement, twice over. The first pass finds where
everything lies; the second writes the same code with the addresses in.
Every choice of code depends on the source alone, never on an address, so
both passes give code of the same length.
"""
import os

import sbtokens

PROGRAM_START = 0x2400
SECOND_SCREEN = 0x4000          # where FLIP has its other screen: 16K
SYS_PAGE = 0x0040
RT_DATA_PTR = SYS_PAGE + 9
RT_AT_LINE = SYS_PAGE + 14      # the line a program for the editor is at
RT_DATA_END = SYS_PAGE + 16     # where the DATA items end: such a program says
RT_ARG0 = SYS_PAGE + 21         # where the first arguments of a long command go
FIXED_ONE = 16                  # fixed point counts sixteenths
MEMORY_END = 0xABD1             # the runtime's central area, 6128 with AMSDOS alone
STACK_ROOM = 256
STRING_CAPACITY = 40
MAX_NAME = 31
MAX_BLOCKS = 16
MAX_DEPTH = 16                  # brackets inside brackets
MAX_PROCEDURES = 127

ERRORS = {
    1: 'Syntax error', 2: 'Bad character', 3: 'Line too long', 4: 'Name too long',
    5: 'Unknown label', 6: 'Label defined twice', 7: 'Type mismatch',
    8: 'Number too large', 9: 'Not a constant', 10: 'Defined twice',
    11: 'Not an array', 12: 'Wrong number of subscripts',
    13: 'Wrong number of arguments', 14: 'No block to end here',
    15: 'Block not closed', 16: 'Exit outside a loop',
    17: 'Too many nested blocks', 18: 'Cannot assign', 19: 'Division by zero',
    20: 'Step is zero', 21: 'File not found', 22: 'Program too large',
    23: 'Too many names', 24: 'String expression too complex',
    25: 'Not in this version yet', 26: 'Bad picture row', 27: 'Expression too complex',
    28: 'Procedure in the wrong place', 29: 'Cannot read the file',
}


class CompileError(Exception):
    """file_line: in a file that was included, which of its lines; line is
    then the line of the INCLUDE."""

    def __init__(self, number, line=0, column=0, detail='', file_line=0, file=''):
        self.number, self.line, self.column, self.detail = number, line, column, detail
        self.file_line, self.file = file_line, file
        text = ERRORS[number] + (': ' + detail if detail else '')
        if file_line:
            text += ' (line %d of %s)' % (file_line, file)
        super().__init__('line %d, column %d: %s' % (line, column, text))


def shown_name(name):
    """A name of the tables, as the source has it: one of a procedure's own
    has the procedure's number at its end."""
    return '.' + name[:-1] if ord(name[-1]) >= 0x80 else name


def s16(value):
    return ((value + 0x8000) & 0xFFFF) - 0x8000


def u16(value):
    return value & 0xFFFF


# What a byte of a stored line is. Bytes from #80 up are tokens, never
# letters or digits, whatever characters they would be.
def is_digit(byte):
    return 0x30 <= byte <= 0x39


def is_letter(byte):
    return 0x41 <= byte <= 0x5A or 0x61 <= byte <= 0x7A


# --- the lexer: one stored line -> tokens ------------------------------------

FUNCTIONS = {k for _, k, kind, _ in sbtokens.TABLE if kind == 'function'}
WORD_OPERATORS = {'and', 'or', 'xor', 'not', 'mod'}


class Lexer:
    """Tokens are (kind, value, position): kind is 'kw', 'name', 'num',
    'str', 'sym' or 'eol'; position is the offset in the body."""

    def __init__(self, stored, line):
        self.body = stored[2:-1]
        self.indent = stored[1]
        self.line = line
        self.tokens = []
        self.scan()
        self.index = 0

    def column(self, position):
        text = sbtokens.detokenize(bytes([position + 3, 0]) + self.body[:position] + b'\0')
        return self.indent + len(text) + 1

    def error(self, number, position, detail=''):
        raise CompileError(number, self.line, self.column(position), detail)

    def scan(self):
        body, i, add = self.body, 0, self.tokens.append
        while i < len(body):
            b = body[i]
            c = chr(b)
            if b == 0x20:
                i += 1
            elif b >= 0x80:
                word = sbtokens.SPELLINGS[b]
                if word == 'rem':
                    break
                add(('kw' if word[0].isalpha() else 'sym', word, i))
                i += 1
            elif c == "'":
                break
            elif c == '"':
                end = body.find(b'"', i + 1)
                end = len(body) if end < 0 else end
                add(('str', bytes(body[i + 1:end]), i))
                i = end + 1
            elif is_digit(b) or (c == '.' and is_digit(body[i + 1] if i + 1 < len(body) else 0)):
                start = i
                while i < len(body) and is_digit(body[i]):
                    i += 1
                if i < len(body) and body[i] == ord('.'):       # fixed point
                    i += 1
                    while i < len(body) and is_digit(body[i]):
                        i += 1
                    whole, _, decimals = body[start:i].decode('ascii').partition('.')
                    # To the nearest sixteenth, a half going up.
                    sixteenths = (int(decimals or '0') * 32 + 10 ** len(decimals)) // (2 * 10 ** len(decimals))
                    value = int(whole or '0') * FIXED_ONE + sixteenths
                    if value > 32767:
                        self.error(8, start)
                    add(('fix', value, start))
                    continue
                value = int(body[start:i])
                if value > 65535:
                    self.error(8, start)
                add(('num', s16(value), start))
            elif c == '&':
                match = sbtokens.HEX.match(body.decode('latin-1'), i)
                if not match:
                    self.error(1, i)
                digits = match.group()[1:]
                if digits[0] in 'Xx':
                    value = int(digits[1:], 2)
                elif digits[0] in 'Hh':
                    value = int(digits[1:], 16)
                else:
                    value = int(digits, 16)
                if value > 65535:
                    self.error(8, i)
                add(('num', s16(value), i))
                i = match.end()
            elif is_letter(b):
                start = i
                while i < len(body) and (is_letter(body[i]) or is_digit(body[i]) or body[i] == ord('_')):
                    i += 1
                if i - start > MAX_NAME:
                    self.error(4, start)
                name = body[start:i].decode('ascii').lower()
                if i < len(body) and chr(body[i]) in '$%!':
                    suffix = chr(body[i])
                    i += 1
                    if suffix == '%' and name in sbtokens.KEYWORDS:
                        self.error(1, start)
                    if suffix != '%':
                        name += suffix
                add(('name', name, start))
            else:
                add(('sym', c, i))
                i += 1
        add(('eol', None, len(body)))

    # The parser's view.
    def peek(self, ahead=0):
        return self.tokens[min(self.index + ahead, len(self.tokens) - 1)]

    def next(self):
        token = self.peek()
        if token[0] != 'eol':
            self.index += 1
        return token

    def at(self, kind, value=None):
        token = self.peek()
        return token[0] == kind and (value is None or token[1] == value)

    def accept(self, kind, value=None):
        if self.at(kind, value):
            return self.next()
        return None

    def expect(self, kind, value=None):
        if not self.at(kind, value):
            self.error(1, self.peek()[2])
        return self.next()

    def fail(self, number, detail=''):
        self.error(number, self.peek()[2], detail)


# --- expression trees ---------------------------------------------------------

class Node:
    fixed = False               # whether the value is fixed point: sixteenths


class Const(Node):
    def __init__(self, value, fixed=False):
        self.value = s16(value)
        self.fixed = fixed


class Addr(Node):
    """An address the compiler knows only in the second pass: of a label,
    a variable, a string literal or a DATA item. Never looked into."""

    def __init__(self, kind, ref, offset=0):
        self.kind, self.ref, self.offset = kind, ref, offset


class Mem(Node):
    """A number in memory: 'int' or 'fix' (two bytes) or 'byte', at address addr.
    If addr is an Addr, the place is known when compiling: a variable or an
    array element with constant subscripts."""

    def __init__(self, addr, kind, symbol):
        self.addr, self.kind, self.symbol = addr, kind, symbol
        self.fixed = kind == 'fix'

    @property
    def direct(self):
        return isinstance(self.addr, Addr)


class Un(Node):
    def __init__(self, op, operand):
        self.op, self.operand = op, operand


class Bin(Node):
    def __init__(self, op, left, right):
        self.op, self.left, self.right = op, left, right


class Cmp(Node):
    def __init__(self, op, left, right):
        self.op, self.left, self.right = op, left, right


class Call(Node):
    def __init__(self, name, args):
        self.name, self.args = name, args


class StrLit(Node):
    def __init__(self, text):
        self.text = text


class StrVar(Node):
    """A string variable, or an element of an array of strings: then addr
    is what its subscript comes to."""

    def __init__(self, symbol, addr=None):
        self.symbol = symbol
        self.addr = addr or Addr('var', symbol)

    @property
    def direct(self):
        return isinstance(self.addr, Addr)


class Concat(Node):
    def __init__(self, parts):
        self.parts = parts


STRING_FUNCTIONS = ('chr$', 'str$', 'hex$', 'inkey$', 'left$', 'right$', 'mid$')
SLICES = ('left$', 'right$', 'mid$')    # they give their string in a buffer of their own
MIRROR = {'<': '>', '>': '<', '<=': '>=', '>=': '<=', '=': '=', '<>': '<>'}
INVERSE = {'z': 'nz', 'nz': 'z', 'c': 'nc', 'nc': 'c', 'always': 'never', 'never': 'always',
           'pe': 'po', 'po': 'pe'}                 # the overflow of a signed sum: there, not there


def is_string(node):
    return (isinstance(node, (StrLit, StrVar, Concat))
            or (isinstance(node, Call) and node.name in STRING_FUNCTIONS))


def is_byte(node):
    """Whether the value is known to be from 0 to 255."""
    if isinstance(node, Const):
        return 0 <= node.value <= 255 and not node.fixed
    if isinstance(node, Mem):
        return node.kind == 'byte'
    if isinstance(node, Call):
        return node.name in ('peek', 'len', 'asc', 'joy', 'mapget')
    if isinstance(node, Bin):
        if node.op == 'and':
            return is_byte(node.left) or is_byte(node.right)
        if node.op in ('or', 'xor'):
            return is_byte(node.left) and is_byte(node.right)
        if node.op in ('/', '>>'):
            return is_byte(node.left) and shift_count(node) is not None
    return False


def is_bool(node):
    """Whether the value is a truth: -1 or 0."""
    if isinstance(node, Cmp):
        return True
    if isinstance(node, Bin) and node.op in ('and', 'or'):
        return is_bool(node.left) and is_bool(node.right)
    return isinstance(node, Un) and node.op == 'not' and is_bool(node.operand)


def is_simple(node):
    """Whether a register can be loaded with it in one step."""
    return isinstance(node, (Const, Addr)) or (isinstance(node, Mem) and node.direct)


def is_simple8(node):
    return isinstance(node, Const) or (isinstance(node, Mem) and node.direct)


def power_of_two(value):
    """n if value is 2 to the n, n from 1 to 14; else None."""
    if value >= 2 and value & (value - 1) == 0:
        return value.bit_length() - 1
    return None


def shift_count(node):
    """For x / 2^n and x >> n with constant n: n. Else None."""
    if not isinstance(node.right, Const):
        return None
    if node.op == '/':
        return power_of_two(node.right.value)
    if node.op == '>>':
        return node.right.value & 15
    return None


def contains_concat(node):
    if isinstance(node, Concat):
        return True
    if isinstance(node, Call):
        return any(contains_concat(a) for a in node.args)
    if isinstance(node, (Bin, Cmp)):
        return contains_concat(node.left) or contains_concat(node.right)
    if isinstance(node, Un):
        return contains_concat(node.operand)
    if isinstance(node, (Mem, StrVar)):
        return contains_concat(node.addr)
    return False


def contains_slice(node):
    if isinstance(node, Concat):
        return any(contains_slice(part) for part in node.parts)
    if isinstance(node, Call):
        return node.name in SLICES or any(contains_slice(a) for a in node.args)
    if isinstance(node, (Bin, Cmp)):
        return contains_slice(node.left) or contains_slice(node.right)
    if isinstance(node, Un):
        return contains_slice(node.operand)
    if isinstance(node, (Mem, StrVar)):
        return contains_slice(node.addr)
    return False


def fold(op, a, b):
    """The value of a constant operation, or None for division by zero."""
    if op == '+':
        return a + b
    if op == '-':
        return a - b
    if op == '*':
        return a * b
    if op in ('/', 'mod'):
        if b == 0:
            return None
        q = abs(a) // abs(b)
        if (a < 0) != (b < 0):
            q = -q
        return q if op == '/' else a - q * b
    if op == 'and':
        return a & b
    if op == 'or':
        return a | b
    if op == 'xor':
        return a ^ b
    if op == '<<':
        return a << (b & 15)
    if op == '>>':
        return a >> (b & 15)
    if op in ('fmul', 'fdiv'):                  # fixed point, cut towards zero
        if op == 'fdiv' and b == 0:
            return None
        size = abs(a) * abs(b) // FIXED_ONE if op == 'fmul' else abs(a) * FIXED_ONE // abs(b)
        return -size if (a < 0) != (b < 0) else size
    return {'=': a == b, '<>': a != b, '<': a < b, '>': a > b,
            '<=': a <= b, '>=': a >= b}[op] and -1 or 0


# --- symbols ------------------------------------------------------------------

class Symbol:
    """A variable, an array or a constant. Variables and arrays have an
    offset in the program's variable area."""

    def __init__(self, name, kind, offset=0, size=0, dims=None, capacity=0, value=0, fixed=False):
        self.name, self.kind = name, kind           # kind: int, fix, byte, str, const
        self.offset, self.size = offset, size
        self.dims, self.capacity, self.value = dims, capacity, value
        self.fixed = fixed                          # of a constant


class Block:
    def __init__(self, kind, line, column, **fields):
        self.kind, self.line, self.column = kind, line, column
        self.__dict__.update(fields)


class Program:
    def __init__(self):
        self.code = b''             # from PROGRAM_START, pools included
        self.listing = []           # (line number, source text, [(address, bytes, text)])
        self.labels = {}            # name -> address
        self.variables = {}         # name -> (address, size)
        self.code_end = self.variables_end = PROGRAM_START


# --- the compiler ---------------------------------------------------------------

COMMANDS = {    # keyword: (entry, fewest arguments, most)
    'mode': ('SB_MODE', 1, 1), 'cls': ('SB_CLS', 0, 0), 'locate': ('SB_LOCATE', 2, 2),
    'pen': ('SB_PEN', 1, 1), 'paper': ('SB_PAPER', 1, 1), 'ink': ('SB_INK', 2, 3),
    'border': ('SB_BORDER', 1, 2), 'frame': ('SB_FRAME', 0, 0), 'pause': ('SB_PAUSE', 1, 1),
    'plot': ('SB_PLOT', 3, 3), 'line': ('SB_LINE', 5, 5), 'fill': ('SB_FILL', 5, 5),
    'blit': ('SB_BLIT', 3, 3), 'blitm': ('SB_BLITM', 3, 3), 'blitx': ('SB_BLITX', 3, 3),
    'sprite': ('SB_SPRITE', 4, 4), 'spriteoff': ('SB_SPRITEOFF', 1, 1),
    'sprites': ('SB_SPRITES', 0, 0), 'tileset': ('SB_TILESET', 3, 3),
    'tile': ('SB_TILE', 3, 3), 'drawmap': ('SB_DRAWMAP', 3, 3), 'sound': ('SB_SOUND', 3, 4),
    'env': ('SB_ENV', 5, 5), 'sfx': ('SB_SFX', 2, 2), 'music': ('SB_MUSIC', 1, 1),
    'scroll': ('SB_SCROLL', 2, 2), 'preshift': ('SB_PRESHIFT', 2, 2), 'flip': ('SB_FLIP', 0, 0),
    'bank': ('SB_BANK', 5, 5),
}
NUMERIC_FUNCTIONS = {   # name: (fewest arguments, most)
    'abs': (1, 1), 'sgn': (1, 1), 'min': (2, 2), 'max': (2, 2), 'rnd': (1, 1), 'time': (0, 0),
    'peek': (1, 1), 'dpeek': (1, 1), 'len': (1, 1), 'asc': (1, 1),
    'chr$': (1, 1), 'str$': (1, 1), 'hex$': (1, 2), 'inkey$': (0, 0),
    'int': (1, 1), 'sin': (1, 2), 'cos': (1, 2), 'key': (1, 1), 'joy': (1, 1),
    'collide': (2, 2), 'mapget': (2, 2),
    'val': (1, 1), 'left$': (2, 2), 'right$': (2, 2), 'mid$': (2, 3),
}
STRING_ARGUMENT = ('len', 'asc', 'val', 'left$', 'right$', 'mid$')     # their first is a string
LATER = {'include'}             # as a statement it is taken before the lines are compiled
PREDEFINED = {
    'true': -1, 'false': 0,
    'joy_up': 1, 'joy_down': 2, 'joy_left': 4, 'joy_right': 8, 'joy_fire2': 16, 'joy_fire': 32,
    'key_up': 0, 'key_right': 1, 'key_down': 2, 'key_left': 8, 'key_copy': 9, 'key_return': 18,
    'key_shift': 21, 'key_ctrl': 23, 'key_space': 47, 'key_esc': 66,
    'key_q': 67, 'key_a': 69, 'key_o': 34, 'key_p': 27, 'key_z': 71, 'key_x': 63,
}
PIXELS_IN_BYTE = {0: 2, 1: 4, 2: 8}
RELATIONS = ('=', '<>', '<', '>', '<=', '>=')
# Statements that put data where they stand: no code may come before them.
DATA_STATEMENTS = ('data', 'bytes', 'inline', 'words', 'incbin', 'pixels', 'pixelsm')


class Compiler:
    def __init__(self, lines, entries, directory='.', debug=False):
        self.entries = entries              # SB_NAME -> address
        self.directory = directory
        self.last_line = len(lines)         # of the text itself
        # The stored lines, those of the files it includes among them, and
        # for each the line of the text it is, or is included at.
        self.lines, self.numbers, self.included = self.with_files(lines)
        self.debug = debug                  # for the editor: the program is checked as it runs
        # What the first pass finds and the second uses.
        self.label_addresses = {}
        self.label_data = {}
        self.inner_addresses = []
        self.code_end = self.data_base = self.literal_base = self.variable_base = 0
        self.final_variable_size = 0
        self.procedures = {}                # and their parameters: there before the first pass
        self.variable_start = 0             # the bytes of the parameters

    def with_files(self, lines):
        """A line that is INCLUDE "FILE" and nothing else is replaced by
        the lines of that file. An INCLUDE in such a file is not looked
        for: it is the error of the word that is not in this version."""
        out, numbers, included = [], [], []
        for number, stored in enumerate(lines, 1):
            if len(stored) < 4 or stored[2] != sbtokens.KEYWORDS['include']:
                out.append(stored)
                numbers.append(number)
                included.append(False)
                continue
            rest = stored[3:-1].decode('latin-1').lstrip(' ')
            name, quote, after = rest[1:].partition('"')
            if rest[:1] != '"' or not quote or after.strip(' '):
                raise CompileError(1, number, 1)
            try:
                with open(os.path.join(self.directory, name), 'rb') as f:
                    data = f.read()
            except FileNotFoundError:
                raise CompileError(21, number, 1, name) from None
            except OSError:
                raise CompileError(29, number, 1, name) from None
            # As the CPC reads it: a line ends at CR, LF is passed over,
            # and #1A ends the file. (A file of a PC with LF alone: at LF.)
            data = data.split(b'\x1a')[0]
            if b'\r' not in data:
                data = data.replace(b'\n', b'\r')
            pieces = data.replace(b'\n', b'').split(b'\r')
            if pieces and not pieces[-1]:
                pieces.pop()
            for inside, piece in enumerate(pieces, 1):
                if len(piece) > 255:
                    raise CompileError(3, number, 1, file_line=inside, file=name)
                try:
                    out.append(sbtokens.tokenize(piece.decode('latin-1')))
                except sbtokens.TokenError as error:
                    raise CompileError(3 if 'long' in str(error) else 2, number, 1,
                                       file_line=inside, file=name) from None
                numbers.append(number)
                included.append((inside, name))
        return out, numbers, included

    # --- driving the two passes

    def compile(self):
        self.find_procedures()
        self.run_pass(1)
        for name, (line, column) in self.label_uses.items():
            if name not in self.label_addresses:
                raise CompileError(5, line, column, shown_name(name))
        self.code_end = self.here
        self.data_base = self.code_end
        self.literal_base = self.data_base + len(self.data_pool)
        self.variable_base = program_end = self.literal_base + len(self.literal_pool)
        if self.two_screens:
            # FLIP has a second screen at #4000: the program ends below it,
            # and its variables start above it.
            if program_end > SECOND_SCREEN:
                raise CompileError(22, self.last_line, 1)
            self.variable_base = SECOND_SCREEN + 0x4000
        self.final_variable_size = self.variable_size
        if self.variable_base + self.variable_size + STACK_ROOM > MEMORY_END:
            raise CompileError(22, self.last_line, 1)
        self.run_pass(2)
        assert self.here == self.code_end, 'the two passes differ'
        program = Program()
        program.code = bytes(self.out) + bytes(self.data_pool) + bytes(self.literal_pool)
        program.listing = self.listing
        program.labels = {shown_name(name): address
                          for name, address in self.label_addresses.items()}
        program.code_end = program_end
        program.variables_end = self.variable_base + self.variable_size
        program.variables_size = self.variable_size
        program.variables = {shown_name(key): (self.variable_base + s.offset, s.size)
                             for key, s in self.symbols.items()
                             if s.kind not in ('const', 'proc')}
        return program

    def find_procedures(self):
        """Before the first pass: the lines that begin with PROC. A call can
        then come before the procedure, and still know what each parameter
        is."""
        for index, stored in enumerate(self.lines):
            if len(stored) < 4 or stored[2] != sbtokens.KEYWORDS['proc']:
                continue
            try:
                self.find_procedure(index, stored)
            except CompileError as error:
                raise self.placed(error, index) from None

    def placed(self, error, index):
        """An error in a line of a file that was included is of the whole
        line of its INCLUDE."""
        if self.included[index]:
            inside, name = self.included[index]
            return CompileError(error.number, self.numbers[index], 1, error.detail, inside, name)
        return error

    def find_procedure(self, index, stored):
        if True:
            self.line_number = self.numbers[index]
            lex = self.lex = Lexer(stored, self.line_number)
            lex.next()
            _, name, position = lex.expect('name')
            if name in self.procedures or name in PREDEFINED:
                lex.error(10, position, name)
            number = 1 + sum(1 for s in self.procedures.values() if s.kind == 'proc')
            if number > MAX_PROCEDURES:
                lex.error(23, position)
            procedure = Symbol(name, 'proc')
            procedure.number, procedure.parameters = number, []
            self.procedures[name] = procedure
            if not lex.accept('sym', '(') or lex.accept('sym', ')'):
                return
            while True:
                byte = lex.accept('kw', 'byte')
                _, parameter, position = lex.expect('name')
                key = parameter + chr(0x80 + number)
                if key in self.procedures:
                    lex.error(10, position, parameter)
                if parameter.endswith('$'):
                    kind, size, capacity = 'str', STRING_CAPACITY + 1, STRING_CAPACITY
                else:
                    kind, size, capacity = 'fix' if parameter.endswith('!') else 'int', 2, 0
                if byte:
                    if kind != 'int':
                        lex.error(7, position)
                    kind, size = 'byte', 1
                symbol = Symbol(parameter, kind, self.variable_start, size, None, capacity)
                self.variable_start += size
                self.procedures[key] = symbol
                procedure.parameters.append(symbol)
                if not lex.accept('sym', ','):
                    break
            lex.expect('sym', ')')

    def run_pass(self, number):
        self.pass_number = number
        self.out = bytearray()
        self.listing = []
        self.symbols = {name: Symbol(name, 'const', value=value)
                        for name, value in PREDEFINED.items()}
        self.symbols.update(self.procedures)
        self.variable_size = self.variable_start
        self.scope = 0              # the number of the procedure the line is in
        self.local = False          # the names being declared belong to it
        self.data_pool = bytearray()
        self.literal_pool = bytearray()
        self.label_uses = {}
        self.two_screens = False    # FLIP is used
        self.labels_defined = set()
        self.inner_count = 0
        self.blocks = []
        self.current = []           # the listing of the line being compiled
        self.last_call = None       # where the code was after a CALL, if that was written last
        self.keep_carry = False     # a comparison is wanted as a value
        # Every program begins by clearing its variables and pointing READ
        # at the first DATA item.
        self.line_number = 0
        self.emit('ld hl,variables', 0x21, *self.word(self.variable_base))
        self.emit('ld bc,size', 0x01, *self.word(self.final_variable_size))
        self.call('SB_CLEAR')
        self.emit('ld hl,data', 0x21, *self.word(self.data_base))
        self.emit('ld (rt_data_ptr),hl', 0x22, *self.word(RT_DATA_PTR))
        if self.debug:                      # and where they end
            self.emit('ld hl,literals', 0x21, *self.word(self.literal_base))
            self.emit('ld (rt_data_end),hl', 0x22, *self.word(RT_DATA_END))
        self.listing.append((0, '', self.current))
        for index, stored in enumerate(self.lines):
            self.line_number = self.numbers[index]
            self.current = []
            self.lex = Lexer(stored, self.line_number)
            self.depth = 0
            try:
                self.compile_line()
            except CompileError as error:
                raise self.placed(error, index) from None
            self.listing.append((self.line_number, sbtokens.detokenize(stored), self.current))
        if self.blocks:
            block = self.blocks[-1]
            raise CompileError(15, block.line, block.column, block.kind)
        self.current = []
        self.line_number = self.last_line + 1
        self.jump('jp', 'SB_END', self.entries['SB_END'])
        self.listing.append((0, '', self.current))

    # --- writing code

    @property
    def here(self):
        return PROGRAM_START + len(self.out)

    @staticmethod
    def word(value):
        return value & 255, (value >> 8) & 255

    def emit(self, text, *code):
        self.current.append((self.here, bytes(code), text))
        self.out += bytes(code)
        # A CALL as the last thing written: RETURN can make a jump of it.
        self.last_call = None
        if len(code) == 3 and code[0] == 0xCD and text.startswith('call'):
            self.last_call, self.last_listed = self.here, self.current

    def leave(self):
        """RETURN, ENDPROC. If what was written last is a CALL, and nothing
        comes here from elsewhere, that call becomes a jump: what it calls
        comes back for both."""
        if self.last_call == self.here:
            address, code, text = self.last_listed[-1]
            self.last_listed[-1] = (address, b'\xC3' + code[1:], 'jp' + text[4:])
            self.out[-3] = 0xC3
            self.last_call = None
        else:
            self.emit('ret', 0xC9)

    def raw(self, data, text):
        for i in range(0, len(data), 8):
            self.emit(text, *data[i:i + 8])

    def call(self, entry):
        self.emit('call ' + entry, 0xCD, *self.word(self.entries[entry]))

    def jump(self, opcode_name, target_text, address):
        opcode = {'jp': 0xC3, 'jp z': 0xCA, 'jp nz': 0xC2, 'jp c': 0xDA, 'jp nc': 0xD2,
                  'jp pe': 0xEA, 'jp po': 0xE2, 'call': 0xCD}[opcode_name]
        separator = ',' if ' ' in opcode_name else ' '
        self.emit(opcode_name + separator + target_text, opcode, *self.word(address))

    # Labels the compiler makes for itself: numbered in the order they are
    # made, which is the same in both passes.
    def new_label(self):
        self.inner_count += 1
        if self.pass_number == 1:
            self.inner_addresses.append(0)
        return self.inner_count - 1

    def place(self, label):
        self.last_call = None                   # something comes here from elsewhere
        if self.pass_number == 1:
            self.inner_addresses[label] = self.here
        else:
            assert self.inner_addresses[label] == self.here, 'the two passes differ'

    def jump_inner(self, condition, label):
        """condition: None, or a flag: z, nz, c, nc."""
        name = 'jp' if condition is None else 'jp ' + condition
        self.jump(name, 'L%d' % label, self.inner_addresses[label])

    def jump_flag(self, flag, label):
        """Jump if the flag holds; 'always' and 'never' are flags too."""
        if flag == 'always':
            self.jump_inner(None, label)
        elif flag != 'never':
            self.jump_inner(flag, label)

    def address_of(self, addr):
        """The number an Addr stands for. In the first pass, any number."""
        if addr.kind == 'label':
            base = self.label_addresses.get(addr.ref, 0)
        elif addr.kind == 'var':
            base = self.variable_base + addr.ref.offset
        elif addr.kind == 'literal':
            base = self.literal_base + addr.ref
        else:
            base = self.data_base + addr.ref
        return u16(base + addr.offset)

    def addr_text(self, addr):
        name = addr.ref.name if addr.kind == 'var' else '%s%s' % (
            {'label': '', 'literal': 'literal+', 'data': 'data+'}[addr.kind], addr.ref)
        return name + ('+%d' % addr.offset if addr.offset else '')

    # --- names

    def use_label(self, name, position):
        self.label_uses.setdefault(name, (self.line_number, self.lex.column(position)))
        return Addr('label', name)

    def label_name(self):
        """The name of a label, as the tables have it: '.name' is the name
        with the number of its procedure."""
        local = self.lex.accept('sym', '.')
        _, name, position = self.lex.expect('name')
        return (name + chr(0x80 + self.scope) if local else name), position

    def define_label(self, name, position):
        if name in self.labels_defined:
            self.lex.error(6, position, shown_name(name))
        self.labels_defined.add(name)
        self.last_call = None                   # something comes here from elsewhere
        if self.pass_number == 1:
            self.label_addresses[name] = self.here
            self.label_data[name] = len(self.data_pool)
        else:
            assert self.label_addresses[name] == self.here, 'the two passes differ'

    def variable(self, name, position, create=True):
        """The symbol of a name, made as an integer or a string if new."""
        symbol = self.symbols.get(name + chr(0x80 + self.scope)) if self.scope else None
        if symbol is None:
            symbol = self.symbols.get(name)
        if symbol is None and create:
            if name.endswith('$'):
                symbol = self.declare(name, 'str', STRING_CAPACITY + 1, capacity=STRING_CAPACITY)
            else:
                symbol = self.declare(name, 'fix' if name.endswith('!') else 'int', 2)
        return symbol

    def declare(self, name, kind, size, dims=None, capacity=0):
        symbol = Symbol(name, kind, self.variable_size, size, dims, capacity)
        self.variable_size += size
        self.symbols[self.new_key(name)] = symbol
        return symbol

    def new_key(self, name):
        """What the table calls a name that is being declared."""
        return name + chr(0x80 + self.scope) if self.local else name

    def hidden(self, kind):
        """A variable of the compiler's own, for the limit of a FOR."""
        name = '(for%d)' % sum(1 for s in self.symbols if s.startswith('(for'))
        return self.declare(name, kind, 1 if kind == 'byte' else 2)

    def literal(self, text):
        offset = len(self.literal_pool)
        self.literal_pool += bytes([len(text)]) + text
        return Addr('literal', offset)

    # --- parsing expressions

    def expression(self):
        self.depth += 1
        if self.depth > MAX_DEPTH:
            self.lex.fail(27)
        node = self.parse_binary(0)
        self.depth -= 1
        return node

    LEVELS = (('xor',), ('or',), ('and',), None, RELATIONS, ('<<', '>>'), ('+', '-'),
              ('mod',), ('*', '/'))

    def parse_binary(self, level):
        if level == len(self.LEVELS):
            return self.parse_unary()
        operators = self.LEVELS[level]
        if operators is None:                       # the level of NOT
            position = self.lex.peek()[2]
            if self.lex.accept('kw', 'not'):
                return self.make_un('not', self.parse_binary(level), position)
            return self.parse_binary(level + 1)
        node = self.parse_binary(level + 1)
        while True:
            kind, value, position = self.lex.peek()
            if kind not in ('kw', 'sym') or value not in operators:
                return node
            self.lex.next()
            right = self.parse_binary(level + 1)
            node = self.make_bin(value, node, right, position)

    def parse_unary(self):
        position = self.lex.peek()[2]
        if self.lex.accept('sym', '-'):
            return self.make_un('neg', self.parse_unary(), position)
        return self.parse_primary()

    def parse_primary(self):
        kind, value, position = self.lex.next()
        if kind == 'num':
            return Const(value)
        if kind == 'fix':
            return Const(value, fixed=True)
        if kind == 'str':
            return StrLit(value)
        if kind == 'sym' and value == '(':
            node = self.expression()
            self.lex.expect('sym', ')')
            return node
        if kind == 'sym' and value == '@':
            if self.lex.at('name') and self.lex.peek(1)[:2] == ('sym', '('):
                # @name(i): where an element of an array is.
                _, name, position = self.lex.next()
                node = self.parse_name(name, position)
                if not isinstance(node, (Mem, StrVar)):
                    self.lex.error(11, position, name)
                return node.addr
            return self.use_label(*self.label_name())
        if kind == 'kw' and value in NUMERIC_FUNCTIONS:
            return self.parse_function(value, position)
        if kind == 'kw' and value in LATER:
            self.lex.error(25, position, value)
        if kind == 'name':
            return self.parse_name(value, position)
        self.lex.error(1, position)

    def parse_function(self, name, position):
        fewest, most = NUMERIC_FUNCTIONS[name]
        args = []
        if most and self.lex.accept('sym', '('):
            args.append(self.expression())
            while self.lex.accept('sym', ','):
                args.append(self.expression())
            self.lex.expect('sym', ')')
        if not fewest <= len(args) <= most:
            self.lex.error(13, position, name)
        strings = (name in STRING_ARGUMENT, False, False)
        for arg, wanted in zip(args, strings):
            if is_string(arg) != wanted:
                self.lex.error(7, position, name)
        if name in SLICES:
            # MID$ is what is left from a place on, and of that the first few.
            if any(contains_concat(a) or contains_slice(a) for a in args[1:]):
                self.lex.error(24, position)
            node = Call(name, [args[0], self.to_int(args[1])])
            if len(args) == 3:
                node = Call('left$', [node, self.to_int(args[2])])
            return node
        if name == 'int':
            return self.to_int(args[0])
        if name in ('abs', 'min', 'max'):           # of fixed point: fixed point
            fixed = any(a.fixed for a in args)
            if fixed:
                args = [self.to_fixed(a, position) for a in args]
            if all(isinstance(a, Const) for a in args):
                values = [a.value for a in args]
                return Const({'abs': abs(values[0]), 'min': min(values), 'max': max(values)}[name],
                             fixed)
            node = Call(name, args)
            node.fixed = fixed
            return node
        if name == 'sgn':
            if isinstance(args[0], Const):
                return Const((args[0].value > 0) - (args[0].value < 0))
            return Call(name, args)
        if name in ('sin', 'cos'):
            args[0] = self.to_int(args[0])
            node = Call(name, args)
            node.fixed = len(args) == 1 or args[1].fixed
            return node
        if name not in ('len', 'asc', 'str$'):
            args = [self.to_int(a) for a in args]
        return Call(name, args)

    def to_int(self, node):
        """A fixed-point value as an integer: its whole part, rounded down."""
        if not node.fixed:
            return node
        if isinstance(node, Const):
            return Const(node.value >> 4)
        return Bin('>>', node, Const(4))

    def to_fixed(self, node, position):
        if node.fixed:
            return node
        if isinstance(node, Const):
            if not -2048 <= node.value <= 2047:
                self.lex.error(8, position)
            return Const(node.value * FIXED_ONE, fixed=True)
        node = Bin('*', node, Const(FIXED_ONE))
        node.fixed = True
        return node

    def integer(self, node, position):
        """A number wanted as an integer: fixed point gives its whole part."""
        return self.to_int(self.number(node, position))

    def parse_name(self, name, position):
        """A constant, a variable or an array element."""
        symbol = self.variable(name, position)
        if symbol.kind == 'const':
            return Const(symbol.value, symbol.fixed)
        if symbol.kind == 'proc':
            self.lex.error(7, position, name)
        if self.lex.at('sym', '('):
            if symbol.dims is None:
                self.lex.error(11, position, name)
            return self.parse_element(symbol, position)
        if symbol.dims is not None:
            self.lex.error(12, position, name)
        if symbol.kind == 'str':
            return StrVar(symbol)
        return Mem(Addr('var', symbol), symbol.kind, symbol)

    def parse_element(self, symbol, position):
        self.lex.expect('sym', '(')
        subscripts = [self.integer(self.expression(), position)]
        while self.lex.accept('sym', ','):
            subscripts.append(self.integer(self.expression(), position))
        self.lex.expect('sym', ')')
        if len(subscripts) != len(symbol.dims):
            self.lex.error(12, position, symbol.name)
        if self.debug:                      # a subscript worked out as it runs is checked
            subscripts = [s if isinstance(s, Const) else Call('bound', [s, Const(limit + 1)])
                          for s, limit in zip(subscripts, symbol.dims)]
        # Two dimensions: the first subscript runs fastest.
        index = subscripts[0]
        if len(subscripts) == 2:
            row = self.make_bin('*', subscripts[1], Const(symbol.dims[0] + 1), position)
            index = self.make_bin('+', row, index, position)
        if symbol.kind == 'str':
            index = self.make_bin('*', index, Const(symbol.capacity + 1), position)
        elif symbol.kind != 'byte':
            index = self.make_bin('*', index, Const(2), position)
        address = self.make_bin('+', index, Addr('var', symbol), position)
        if symbol.kind == 'str':
            return StrVar(symbol, address)
        return Mem(address, symbol.kind, symbol)

    def number(self, node, position):
        if is_string(node):
            self.lex.error(7, position)
        return node

    def make_un(self, op, operand, position):
        self.number(operand, position)
        if op == 'not' and operand.fixed:
            self.lex.error(7, position)
        if isinstance(operand, Const):
            return Const(-operand.value if op == 'neg' else ~operand.value, operand.fixed)
        node = Un(op, operand)
        node.fixed = operand.fixed
        return node

    def make_bin(self, op, left, right, position):
        if is_string(left) or is_string(right):
            if not (is_string(left) and is_string(right)):
                self.lex.error(7, position)
            if op == '+':
                parts = left.parts if isinstance(left, Concat) else [left]
                if contains_concat(right):
                    self.lex.error(24, position)
                return Concat(parts + [right])
            if op in RELATIONS:
                return Cmp(op, left, right)
            self.lex.error(7, position)
        fixed = False
        if left.fixed or right.fixed:
            # Fixed point with an integer: the integer is made fixed point,
            # except where multiplying or dividing by it is all that is wanted.
            if op in ('+', '-') or op in RELATIONS:
                left, right = self.to_fixed(left, position), self.to_fixed(right, position)
            elif op == '*':
                if left.fixed and right.fixed:
                    op = 'fmul'
            elif op == '/':
                if right.fixed:
                    left, op = self.to_fixed(left, position), 'fdiv'
            else:
                self.lex.error(7, position)
            fixed = op not in RELATIONS
        if isinstance(left, Const) and isinstance(right, Const):
            value = fold(op, left.value, right.value)
            if value is None:
                self.lex.error(19, position)
            return Const(value, fixed)
        if op in ('+', '-') and not fixed:          # an address and a constant: an address
            if isinstance(left, Addr) and isinstance(right, Const):
                sign = 1 if op == '+' else -1
                return Addr(left.kind, left.ref, left.offset + sign * right.value)
            if op == '+' and isinstance(right, Addr) and isinstance(left, Const):
                return Addr(right.kind, right.ref, right.offset + left.value)
        if op in RELATIONS:
            return Cmp(op, left, right)
        node = Bin(op, left, right)
        node.fixed = fixed
        return node

    def constant(self, allow_address=False, allow_fixed=False):
        """An expression that must be known now. -> its value, or an Addr."""
        position = self.lex.peek()[2]
        node = self.expression()
        if isinstance(node, Const):
            if node.fixed and not allow_fixed:
                self.lex.error(7, position)
            return node.value
        if allow_address and isinstance(node, Addr):
            return node
        self.lex.error(9, position)

    # --- code for expressions: the value in HL

    def load(self, register, node):
        """Load HL, DE or BC with a simple operand."""
        high = register[0]
        if isinstance(node, Const):
            opcode = {'hl': 0x21, 'de': 0x11, 'bc': 0x01}[register]
            self.emit('ld %s,%d' % (register, node.value), opcode, *self.word(node.value))
        elif isinstance(node, Addr):
            opcode = {'hl': 0x21, 'de': 0x11, 'bc': 0x01}[register]
            self.emit('ld %s,%s' % (register, self.addr_text(node)), opcode,
                      *self.word(self.address_of(node)))
        else:
            code = {'hl': (0x2A,), 'de': (0xED, 0x5B), 'bc': (0xED, 0x4B)}[register]
            self.emit('ld %s,(%s)' % (register, self.addr_text(node.addr)), *code,
                      *self.word(self.address_of(node.addr)))
            if node.kind == 'byte':
                self.emit('ld %s,0' % high, {'h': 0x26, 'd': 0x16, 'b': 0x06}[high], 0)

    def gen16(self, node):
        if is_simple(node):
            self.load('hl', node)
        elif isinstance(node, Cmp) or (is_bool(node) and isinstance(node, Un)):
            self.gen_truth(node)
        elif isinstance(node, Call) and node.name in ('joy', 'mapget'):
            self.gen_call(node)                     # a byte, but it comes in HL
        elif is_byte(node):
            self.gen8(node)
            self.emit('ld l,a', 0x6F)
            self.emit('ld h,0', 0x26, 0)
        elif isinstance(node, Mem):
            self.gen16(node.addr)
            self.emit('ld a,(hl)', 0x7E)
            self.emit('inc hl', 0x23)
            self.emit('ld h,(hl)', 0x66)
            self.emit('ld l,a', 0x6F)
        elif isinstance(node, Un):
            self.gen16(node.operand)
            if node.op == 'neg':
                self.negate()
            else:
                self.emit('ld a,h', 0x7C)
                self.emit('cpl', 0x2F)
                self.emit('ld h,a', 0x67)
                self.emit('ld a,l', 0x7D)
                self.emit('cpl', 0x2F)
                self.emit('ld l,a', 0x6F)
        elif isinstance(node, Bin):
            self.gen_bin(node)
        elif isinstance(node, Call):
            self.gen_call(node)
        else:
            raise AssertionError(node)

    def negate(self):
        self.emit('xor a', 0xAF)
        self.emit('sub l', 0x95)
        self.emit('ld l,a', 0x6F)
        self.emit('sbc a,a', 0x9F)
        self.emit('sub h', 0x94)
        self.emit('ld h,a', 0x67)

    def gen_truth(self, node):
        """A comparison as a value: -1 or 0."""
        if isinstance(node, Cmp):
            kept, self.keep_carry = self.keep_carry, True      # a JR follows: no overflow for it
            flag = self.gen_cmp(node)
            self.keep_carry = kept
            self.emit('ld hl,0', 0x21, 0, 0)       # leaves the flags alone
            if flag == 'always':
                self.emit('dec hl', 0x2B)
            elif flag != 'never':
                false = INVERSE[flag]
                self.emit('jr %s,$+3' % false, {'z': 0x28, 'nz': 0x20, 'c': 0x38, 'nc': 0x30}[false], 1)
                self.emit('dec hl', 0x2B)
        else:
            false, done = self.new_label(), self.new_label()
            self.gen_cond(node, false, False)
            self.emit('ld hl,-1', 0x21, 0xFF, 0xFF)
            self.jump_inner(None, done)
            self.place(false)
            self.emit('ld hl,0', 0x21, 0, 0)
            self.place(done)

    def pair(self, left, right, commutative):
        """Work out two operands: HL = left, DE = right, or the other way
        round if the operation does not mind."""
        if is_simple(right):
            self.gen16(left)
            self.load('de', right)
        elif is_simple(left):
            self.gen16(right)
            if commutative:
                self.load('de', left)
            else:
                self.emit('ex de,hl', 0xEB)
                self.load('hl', left)
        else:
            self.gen16(left)
            self.emit('push hl', 0xE5)
            self.gen16(right)
            if commutative:
                self.emit('pop de', 0xD1)
            else:
                self.emit('ex de,hl', 0xEB)
                self.emit('pop hl', 0xE1)

    def add_constant(self, value):
        value = s16(value)
        if 0 < value <= 3:
            for _ in range(value):
                self.emit('inc hl', 0x23)
        elif -3 <= value < 0:
            for _ in range(-value):
                self.emit('dec hl', 0x2B)
        elif value:
            self.emit('ld de,%d' % value, 0x11, *self.word(value))
            self.emit('add hl,de', 0x19)

    def multiply_constant(self, value):
        value = s16(value)
        size = abs(value)
        if value == 0:
            self.emit('ld hl,0', 0x21, 0, 0)
            return
        if size > 255:
            self.emit('ld de,%d' % value, 0x11, *self.word(value))
            self.call('SB_MUL16')
            return
        if size & (size - 1):                       # not a power of two: shift and add
            self.emit('ld d,h', 0x54)
            self.emit('ld e,l', 0x5D)
        for bit in range(size.bit_length() - 2, -1, -1):
            self.emit('add hl,hl', 0x29)
            if size >> bit & 1:
                self.emit('add hl,de', 0x19)
        if value < 0:
            self.negate()

    def logic_constant(self, op, value):
        """AND, OR, XOR of HL with a constant, a byte at a time."""
        for register, load, store, part in (('l', 0x7D, 0x6F, value & 255),
                                            ('h', 0x7C, 0x67, value >> 8 & 255)):
            if (op, part) in (('and', 255), ('or', 0), ('xor', 0)):
                continue
            if (op, part) in (('and', 0), ('or', 255)):
                self.emit('ld %s,%d' % (register, part), 0x2E if register == 'l' else 0x26, part)
                continue
            self.emit('ld a,' + register, load)
            if (op, part) == ('xor', 255):
                self.emit('cpl', 0x2F)
            else:
                self.emit('%s %d' % (op, part), {'and': 0xE6, 'or': 0xF6, 'xor': 0xEE}[op], part)
            self.emit('ld %s,a' % register, store)

    def gen_bin(self, node):
        op, left, right = node.op, node.left, node.right
        constant = right.value if isinstance(right, Const) else None
        if op == '+':
            if constant is not None:
                self.gen16(left)
                self.add_constant(constant)
            elif isinstance(left, Const):
                self.gen16(right)
                self.add_constant(left.value)
            else:
                self.pair(left, right, True)
                self.emit('add hl,de', 0x19)
        elif op == '-':
            if constant is not None:
                self.gen16(left)
                self.add_constant(-constant)
            else:
                self.pair(left, right, False)
                self.emit('or a', 0xB7)
                self.emit('sbc hl,de', 0xED, 0x52)
        elif op == '*':
            if constant is not None:
                self.gen16(left)
                self.multiply_constant(constant)
            elif isinstance(left, Const):
                self.gen16(right)
                self.multiply_constant(left.value)
            else:
                self.pair(left, right, True)
                self.call('SB_MUL16')
        elif op == '/':
            count = shift_count(node)
            if count is not None:
                self.gen16(left)
                self.emit('bit 7,h', 0xCB, 0x7C)    # a negative number is cut towards zero
                if count == 1:
                    self.emit('jr z,$+3', 0x28, 1)
                    self.emit('inc hl', 0x23)
                else:
                    self.emit('jr z,$+6', 0x28, 4)
                    self.emit('ld de,%d' % (constant - 1), 0x11, *self.word(constant - 1))
                    self.emit('add hl,de', 0x19)
                self.shift_right(count)
            else:
                self.pair(left, right, False)
                self.call('SB_DIV16')
        elif op == 'mod':
            self.pair(left, right, False)
            self.call('SB_MOD16')
        elif op == 'fmul':
            self.pair(left, right, True)
            self.call('SB_FIXMUL')
        elif op == 'fdiv':
            self.pair(left, right, False)
            self.call('SB_FIXDIV')
        elif op in ('and', 'or', 'xor'):
            if constant is not None:
                self.gen16(left)
                self.logic_constant(op, constant)
            elif isinstance(left, Const):
                self.gen16(right)
                self.logic_constant(op, left.value)
            else:
                self.pair(left, right, True)
                high, low = {'and': (0xA2, 0xA3), 'or': (0xB2, 0xB3), 'xor': (0xAA, 0xAB)}[op]
                self.emit('ld a,h', 0x7C)
                self.emit(op + ' d', high)
                self.emit('ld h,a', 0x67)
                self.emit('ld a,l', 0x7D)
                self.emit(op + ' e', low)
                self.emit('ld l,a', 0x6F)
        elif op == '<<':
            if constant is not None:
                self.gen16(left)
                for _ in range(constant & 15):
                    self.emit('add hl,hl', 0x29)
            else:
                self.pair(left, right, False)
                self.call('SB_SHL')
        elif op == '>>':
            if constant is not None:
                self.gen16(left)
                self.shift_right(constant & 15)
            else:
                self.pair(left, right, False)
                self.call('SB_SHR')
        else:
            raise AssertionError(op)

    def shift_right(self, count):
        for _ in range(count):
            self.emit('sra h', 0xCB, 0x2C)
            self.emit('rr l', 0xCB, 0x1D)

    def gen_call(self, node):
        name, args = node.name, node.args
        if name == 'time':
            self.call('SB_TIME')
        elif name in ('min', 'max'):
            self.pair(args[0], args[1], True)
            self.call('SB_' + name.upper())
        elif name in ('abs', 'sgn', 'rnd', 'key', 'joy'):
            self.gen16(args[0])
            self.call('SB_' + name.upper())
        elif name == 'collide':
            self.pair(args[0], args[1], True)
            self.call('SB_COLLIDE')
        elif name == 'mapget':
            self.pair(args[0], args[1], False)
            self.call('SB_MAPGET')
        elif name == 'bound':
            self.pair(args[0], args[1], False)
            self.call('SB_BOUND')
        elif name == 'val':
            self.gen_string(args[0])
            self.call('SB_VAL')
        elif name in ('sin', 'cos'):
            self.gen16(args[0])
            self.call('SB_' + name.upper())         # the sine times 256
            if len(args) == 1:
                self.shift_right(4)                 # as fixed point
            else:
                if is_simple(args[1]):
                    self.emit('ex de,hl', 0xEB)
                    self.load('hl', args[1])
                else:
                    self.emit('push hl', 0xE5)
                    self.gen16(args[1])
                    self.emit('pop de', 0xD1)
                self.call('SB_SCALE')
        elif name == 'dpeek':
            self.gen16(args[0])
            self.emit('ld a,(hl)', 0x7E)
            self.emit('inc hl', 0x23)
            self.emit('ld h,(hl)', 0x66)
            self.emit('ld l,a', 0x6F)
        else:
            raise AssertionError(name)

    # --- code for expressions: the low byte in A

    def operand8(self, mnemonic, node):
        """An 8-bit operation of A with a simple operand."""
        immediate, memory = {
            'add': (0xC6, 0x86), 'sub': (0xD6, 0x96), 'and': (0xE6, 0xA6),
            'or': (0xF6, 0xB6), 'xor': (0xEE, 0xAE), 'cp': (0xFE, 0xBE)}[mnemonic]
        if isinstance(node, Const):
            value = node.value & 255
            if mnemonic in ('add', 'sub') and value == 1:
                self.emit('inc a' if mnemonic == 'add' else 'dec a',
                          0x3C if mnemonic == 'add' else 0x3D)
            elif mnemonic in ('add', 'sub') and value == 255:
                self.emit('dec a' if mnemonic == 'add' else 'inc a',
                          0x3D if mnemonic == 'add' else 0x3C)
            else:
                self.emit('%s %d' % (mnemonic, value), immediate, value)
        else:
            self.emit('ld hl,' + self.addr_text(node.addr), 0x21,
                      *self.word(self.address_of(node.addr)))
            self.emit(mnemonic + ' (hl)', memory)

    def load_a(self, node):
        if isinstance(node, Const):
            value = node.value & 255
            if value:
                self.emit('ld a,%d' % value, 0x3E, value)
            else:
                self.emit('xor a', 0xAF)
        else:
            self.emit('ld a,(%s)' % self.addr_text(node.addr), 0x3A,
                      *self.word(self.address_of(node.addr)))

    def gen8(self, node):
        """The low 8 bits of the value, in A."""
        if is_simple8(node):
            self.load_a(node)
        elif isinstance(node, Mem):
            self.gen16(node.addr)
            self.emit('ld a,(hl)', 0x7E)
        elif isinstance(node, Un) and not is_bool(node):
            # (NOT of a truth goes the long way: its jumps are shorter)
            self.gen8(node.operand)
            if node.op == 'neg':
                self.emit('neg', 0xED, 0x44)
            else:
                self.emit('cpl', 0x2F)
        elif isinstance(node, Bin) and self.gen8_bin(node):
            pass
        elif isinstance(node, Call) and node.name == 'peek':
            self.gen16(node.args[0])
            self.emit('ld a,(hl)', 0x7E)
        elif isinstance(node, Call) and node.name == 'len':
            self.gen_string(node.args[0])
            self.emit('ld a,(hl)', 0x7E)
        elif isinstance(node, Call) and node.name == 'asc':
            self.gen_string(node.args[0])
            self.call('SB_ASC')
            self.emit('ld a,l', 0x7D)
        elif isinstance(node, Call) and node.name in ('joy', 'mapget'):
            self.gen_call(node)
            self.emit('ld a,l', 0x7D)
        else:
            # Nothing that comes here is known to fit a byte, so gen16 does
            # not come back through gen8.
            self.gen16(node)
            self.emit('ld a,l', 0x7D)

    def gen8_bin(self, node):
        """-> False if this operation has no 8-bit form."""
        op, left, right = node.op, node.left, node.right
        mnemonic = {'+': 'add', '-': 'sub', 'and': 'and', 'or': 'or', 'xor': 'xor'}.get(op)
        if mnemonic:
            if is_simple8(right):
                self.gen8(left)
                self.operand8(mnemonic, right)
            elif is_simple8(left) and op != '-':
                self.gen8(right)
                self.operand8(mnemonic, left)
            elif is_simple8(left):
                self.gen8(right)
                self.emit('ld b,a', 0x47)
                self.load_a(left)
                self.emit('sub b', 0x90)
            else:
                self.gen8(right)
                self.emit('push af', 0xF5)
                self.gen8(left)
                self.emit('pop bc', 0xC1)
                self.emit(mnemonic + ' b', {'add': 0x80, 'sub': 0x90, 'and': 0xA0,
                                             'or': 0xB0, 'xor': 0xA8}[mnemonic])
            return True
        if isinstance(right, Const):
            doublings = None
            if op == '<<':
                doublings = right.value & 15
            elif op == '*' and power_of_two(right.value) is not None:
                doublings = power_of_two(right.value)
            if doublings is not None:
                self.gen8(left)
                if doublings >= 8:
                    self.emit('xor a', 0xAF)
                else:
                    for _ in range(doublings):
                        self.emit('add a,a', 0x87)
                return True
            if op in ('/', '>>') and is_byte(left) and shift_count(node) is not None:
                self.gen8(left)
                count = shift_count(node)
                if count >= 8:
                    self.emit('xor a', 0xAF)
                else:
                    for _ in range(count):
                        self.emit('srl a', 0xCB, 0x3F)
                return True
        return False

    # --- strings: the address in HL

    def gen_string(self, node):
        if isinstance(node, StrLit):
            self.load('hl', self.literal(node.text))
        elif isinstance(node, StrVar):
            self.gen16(node.addr)
        elif isinstance(node, Concat):
            self.gen_string(node.parts[0])
            self.call('SB_STR_START')
            for part in node.parts[1:]:
                self.gen_string(part)
                self.call('SB_STR_ADD')
        elif node.name == 'chr$':
            self.gen16(node.args[0])
            self.call('SB_STR_CHR')
        elif node.name == 'inkey$':
            self.call('SB_INKEY')
        elif node.name == 'str$':
            self.gen16(node.args[0])
            self.call('SB_STR_FIX' if node.args[0].fixed else 'SB_STR_INT')
        elif node.name in SLICES:
            self.gen_string(node.args[0])
            if is_simple(node.args[1]):
                self.load('de', node.args[1])
            else:
                self.emit('push hl', 0xE5)
                self.gen16(node.args[1])
                self.emit('ex de,hl', 0xEB)
                self.emit('pop hl', 0xE1)
            self.call({'left$': 'SB_STR_LEFT', 'right$': 'SB_STR_RIGHT',
                       'mid$': 'SB_STR_MID'}[node.name])
        else:
            digits = node.args[1] if len(node.args) == 2 else Const(1)
            self.arguments([node.args[0], digits])
            self.call('SB_STR_HEX')

    def string_operand(self, node):
        """A literal or a variable, as the Addr to point a register at."""
        if isinstance(node, StrLit):
            return self.literal(node.text)
        return node.addr

    # --- conditions

    def gen_cond(self, node, label, when):
        """Jump to label if the truth of node is `when`; else go on."""
        if isinstance(node, Const):
            if bool(node.value) == when:
                self.jump_inner(None, label)
        elif is_bool(node) and isinstance(node, Un):
            self.gen_cond(node.operand, label, not when)
        elif is_bool(node) and isinstance(node, Bin):
            # AND jumps out on the first false, OR on the first true.
            decides = node.op == 'or'
            if when == decides:
                self.gen_cond(node.left, label, when)
                self.gen_cond(node.right, label, when)
            else:
                skip = self.new_label()
                self.gen_cond(node.left, skip, decides)
                self.gen_cond(node.right, label, when)
                self.place(skip)
        elif isinstance(node, Cmp):
            flag = self.gen_cmp(node)
            self.jump_flag(flag if when else INVERSE[flag], label)
        elif is_byte(node):
            self.gen8(node)
            self.emit('or a', 0xB7)
            self.jump_inner('nz' if when else 'z', label)
        else:
            self.gen16(node)
            self.emit('ld a,h', 0x7C)
            self.emit('or l', 0xB5)
            self.jump_inner('nz' if when else 'z', label)

    def gen_cmp(self, node):
        """Compare; -> the flag that holds when the comparison is true."""
        op, left, right = node.op, node.left, node.right
        if is_string(left):
            return self.cmp_strings(op, left, right)
        if isinstance(left, Const) and not isinstance(right, Const):
            op, left, right = MIRROR[op], right, left
        if is_byte(left) and is_byte(right):
            return self.cmp_bytes(op, left, right)
        return self.cmp_integers(op, left, right)

    def cmp_strings(self, op, left, right):
        if op in ('>', '<='):
            op, left, right = MIRROR[op], right, left
        def plain(node):
            return isinstance(node, StrLit) or (isinstance(node, StrVar) and node.direct)
        if plain(right):
            self.gen_string(left)
            self.load('de', self.string_operand(right))
        elif plain(left):
            self.gen_string(right)
            self.emit('ex de,hl', 0xEB)
            self.load('hl', self.string_operand(left))
        elif isinstance(right, StrVar):             # an element: where it is, first
            self.gen16(right.addr)
            self.emit('push hl', 0xE5)
            self.gen_string(left)
            self.emit('pop de', 0xD1)
        elif isinstance(left, StrVar):
            self.gen16(left.addr)
            self.emit('push hl', 0xE5)
            self.gen_string(right)
            self.emit('ex de,hl', 0xEB)
            self.emit('pop hl', 0xE1)
        else:                                       # both would want the same buffer
            raise CompileError(24, self.line_number, 1)
        self.call('SB_STR_CMP')
        return {'=': 'z', '<>': 'nz', '<': 'c', '>=': 'nc'}[op]

    def cmp8(self, first, second):
        """The flags of first - second, as bytes."""
        if is_simple8(second):
            self.gen8(first)
            self.operand8('cp', second)
        elif is_simple8(first):
            self.gen8(second)
            self.emit('ld b,a', 0x47)
            self.load_a(first)
            self.emit('cp b', 0xB8)
        else:
            self.gen8(second)
            self.emit('push af', 0xF5)
            self.gen8(first)
            self.emit('pop bc', 0xC1)
            self.emit('cp b', 0xB8)

    def cmp_bytes(self, op, left, right):
        if isinstance(right, Const):
            value = right.value
            if op in ('=', '<>'):
                if value == 0:
                    self.gen8(left)
                    self.emit('or a', 0xB7)
                else:
                    self.cmp8(left, right)
                return 'z' if op == '=' else 'nz'
            if op in ('>', '<='):                   # x > k is x >= k+1
                if value == 255:
                    return 'never' if op == '>' else 'always'
                op, value = ('>=' if op == '>' else '<'), value + 1
            if value == 0:
                return 'never' if op == '<' else 'always'
            self.cmp8(left, Const(value))
            return 'c' if op == '<' else 'nc'
        if op in ('>', '<='):
            op, left, right = MIRROR[op], right, left
        self.cmp8(left, right)
        return {'=': 'z', '<>': 'nz', '<': 'c', '>=': 'nc'}[op]

    def cmp_integers(self, op, left, right):
        if op in ('=', '<>'):
            if isinstance(right, Const) and right.value == 0:
                self.gen16(left)
                self.emit('ld a,h', 0x7C)
                self.emit('or l', 0xB5)
            else:
                self.pair(left, right, True)
                self.emit('or a', 0xB7)
                self.emit('sbc hl,de', 0xED, 0x52)
            return 'z' if op == '=' else 'nz'
        if isinstance(right, Const):
            value = right.value
            if op in ('>', '<='):                   # x > k is x >= k+1
                if value == 32767:
                    return 'never' if op == '>' else 'always'
                op, value = ('>=' if op == '>' else '<'), value + 1
            self.gen16(left)
            flag = self.hl_below_constant(value)
            return flag if op == '<' else INVERSE[flag]
        if op in ('>', '<='):
            op, left, right = MIRROR[op], right, left
        self.pair(left, right, False)
        self.signed_compare()
        return 'c' if op == '<' else 'nc'

    def hl_below_constant(self, value):
        """Compare HL with a constant, signed; -> the flag for HL < value.

        HL + (32768 - k), as signed numbers, goes over the top exactly when
        HL >= k, if k is above 0; and HL + (-32768 - k) goes under the
        bottom exactly when HL < k, if k is below 0. The two sums are the
        same 16 bits, and ADC HL says in P/V whether it overflowed: one
        addition, against two for the comparison through the carry. Where
        the value of the comparison is wanted the carry is kept, for JR."""
        if value == -32768:
            return 'never'
        if value == 0:
            self.emit('bit 7,h', 0xCB, 0x7C)
            return 'nz'
        if not self.keep_carry:
            self.emit('ld de,%d' % u16(0x8000 - value), 0x11, *self.word(0x8000 - value))
            self.emit('or a', 0xB7)
            self.emit('adc hl,de', 0xED, 0x5A)
            return 'pe' if value < 0 else 'po'
        self.emit('ld a,h', 0x7C)
        self.emit('xor 128', 0xEE, 0x80)
        self.emit('ld h,a', 0x67)
        self.emit('ld de,%d' % u16(value ^ 0x8000), 0x11, *self.word(value ^ 0x8000))
        self.emit('sbc hl,de', 0xED, 0x52)
        return 'c'

    def signed_compare(self):
        """Carry if HL < DE, signed: with the sign bits turned over, the
        order of signed numbers is that of unsigned ones."""
        self.emit('ld a,h', 0x7C)
        self.emit('xor 128', 0xEE, 0x80)
        self.emit('ld h,a', 0x67)
        self.emit('ld a,d', 0x7A)
        self.emit('xor 128', 0xEE, 0x80)
        self.emit('ld d,a', 0x57)
        self.emit('sbc hl,de', 0xED, 0x52)

    # --- arguments of runtime calls: HL, DE, BC

    def arguments(self, nodes):
        # The first of four or five go to memory, the last three to registers.
        for index, node in enumerate(nodes[:-3]):
            self.gen16(node)
            self.emit('ld (rt_arg%d),hl' % index, 0x22, *self.word(RT_ARG0 + 2 * index))
        nodes = nodes[-3:]
        registers = ('hl', 'de', 'bc')
        complex_ones = [i for i, node in enumerate(nodes) if not is_simple(node)]
        for i in complex_ones[:-1]:
            self.gen16(nodes[i])
            self.emit('push hl', 0xE5)
        if complex_ones:
            last = complex_ones[-1]
            self.gen16(nodes[last])
            if last == 1:
                self.emit('ex de,hl', 0xEB)
            elif last == 2:
                self.emit('ld b,h', 0x44)
                self.emit('ld c,l', 0x4D)
        for i in reversed(complex_ones[:-1]):
            self.emit('pop ' + registers[i], {0: 0xE1, 1: 0xD1}[i])
        for i, node in enumerate(nodes):
            if is_simple(node):
                self.load(registers[i], node)

    # --- lines and statements

    def compile_line(self):
        lex = self.lex
        if lex.at('sym', ':'):
            lex.next()
            self.define_label(*self.label_name())
            if lex.at('eol'):
                return
        if self.debug and not lex.at('eol') and not (
                lex.peek()[0] == 'kw' and lex.peek()[1] in DATA_STATEMENTS):
            # The line says which it is.
            self.emit('ld hl,%d' % self.line_number, 0x21, *self.word(self.line_number))
            self.emit('ld (rt_at_line),hl', 0x22, *self.word(RT_AT_LINE))
        self.statements(('eol',))

    def statements(self, stops):
        """Statements separated by ':' up to the end of the line, or up to
        ELSE when that is among the stops."""
        lex = self.lex
        while True:
            if not (lex.at('eol') or lex.at('sym', ':') or ('else' in stops and lex.at('kw', 'else'))):
                self.statement()
            if lex.accept('sym', ':'):
                continue
            if lex.at('eol') or ('else' in stops and lex.at('kw', 'else')):
                return
            lex.fail(1)

    def statement(self):
        lex = self.lex
        kind, value, position = lex.peek()
        if kind == 'name':
            symbol = self.variable(value, position, create=False)
            if symbol is not None and symbol.kind == 'proc':
                self.call_procedure(symbol, position)
            else:
                self.assignment()
        elif kind == 'kw':
            lex.next()
            handler = getattr(self, 'st_' + value.replace('$', '_'), None)
            if value in COMMANDS:
                self.command(value, position)
            elif handler:
                handler(position)
            elif value in LATER:
                lex.error(25, position, value)
            else:
                lex.error(1, position)
        else:
            lex.error(1, position)

    def target(self):
        """Where an assignment, READ or FOR stores: a Mem or a StrVar."""
        _, name, position = self.lex.expect('name')
        node = self.parse_name(name, position)
        if isinstance(node, Const):
            self.lex.error(18, position, name)
        return node

    def assignment(self):
        position = self.lex.peek()[2]
        target = self.target()
        self.lex.expect('sym', '=')
        value = self.expression()
        if is_string(target) != is_string(value):
            self.lex.error(7, position)
        self.store(target, self.suited(target, value, position))

    def st_let(self, position):
        self.assignment()

    def suited(self, target, value, position):
        """The value as the target wants it: fixed point or not."""
        if is_string(target):
            return value
        return self.to_fixed(value, position) if target.fixed else self.to_int(value)

    def store(self, target, value):
        if isinstance(target, StrVar):
            self.string_target(target)
            self.gen_string(value)
            self.store_string(target)
        elif target.kind != 'byte':
            if target.direct:
                self.gen16(value)
                self.emit('ld (%s),hl' % self.addr_text(target.addr), 0x22,
                          *self.word(self.address_of(target.addr)))
            else:
                self.gen16(target.addr)
                if is_simple(value):
                    self.load('de', value)
                else:
                    self.emit('push hl', 0xE5)
                    self.gen16(value)
                    self.emit('ex de,hl', 0xEB)
                    self.emit('pop hl', 0xE1)
                self.emit('ld (hl),e', 0x73)
                self.emit('inc hl', 0x23)
                self.emit('ld (hl),d', 0x72)
        elif target.direct:
            step = self.step_of(target, value)
            if step in (1, -1):                     # b = b + 1, b = b - 1
                self.emit('ld hl,' + self.addr_text(target.addr), 0x21,
                          *self.word(self.address_of(target.addr)))
                self.emit('inc (hl)' if step == 1 else 'dec (hl)', 0x34 if step == 1 else 0x35)
            else:
                self.gen8(value)
                self.store_a(target)
        else:
            self.gen16(target.addr)
            if isinstance(value, Const):
                self.emit('ld (hl),%d' % (value.value & 255), 0x36, value.value & 255)
            elif is_simple8(value):
                self.load_a(value)
                self.emit('ld (hl),a', 0x77)
            else:
                self.emit('push hl', 0xE5)
                self.gen8(value)
                self.emit('pop hl', 0xE1)
                self.emit('ld (hl),a', 0x77)

    def store_a(self, target):
        self.emit('ld (%s),a' % self.addr_text(target.addr), 0x32,
                  *self.word(self.address_of(target.addr)))

    def string_target(self, target):
        """Before the string that goes there is worked out: where an element
        of an array is, if that must be worked out too."""
        if not target.direct:
            self.gen16(target.addr)
            self.emit('push hl', 0xE5)

    def store_string(self, target):
        """Copy the string at HL into a string variable."""
        if target.direct:
            self.load('de', target.addr)
        else:
            self.emit('pop de', 0xD1)
        self.emit('ld a,%d' % target.symbol.capacity, 0x3E, target.symbol.capacity)
        self.call('SB_STR_COPY')

    @staticmethod
    def step_of(target, value):
        """For `v = v + k` and `v = v - k`: k. Else None."""
        if (isinstance(value, Bin) and value.op in ('+', '-')
                and isinstance(value.left, Mem) and value.left.direct
                and value.left.symbol is target.symbol
                and value.left.addr.offset == target.addr.offset
                and isinstance(value.right, Const)):
            return value.right.value if value.op == '+' else -value.right.value
        return None

    # Jumps.

    def check(self):
        """For the editor: where a program may go round again, the runtime
        looks at ESC and at the stack."""
        if self.debug:
            self.call('SB_DEBUG')

    def label_operand(self):
        name, position = self.label_name()
        return shown_name(name), self.use_label(name, position)

    def st_goto(self, position):
        name, addr = self.label_operand()
        self.check()
        self.jump('jp', name, self.address_of(addr))

    def st_gosub(self, position):
        name, addr = self.label_operand()
        self.check()
        self.jump('call', name, self.address_of(addr))

    def st_return(self, position):
        self.leave()

    # Files.

    def file_name(self, position):
        name = self.expression()
        if not is_string(name):
            self.lex.error(7, position)
        self.lex.expect('sym', ',')
        return name

    def st_load(self, position):
        """LOAD name$, address: the address is worked out first and kept on
        the stack, so that nothing can be in the way of the name."""
        name = self.file_name(position)
        address = self.integer(self.expression(), position)
        self.gen16(address)
        self.emit('push hl', 0xE5)
        self.gen_string(name)
        self.emit('pop de', 0xD1)
        self.call('SB_LOAD')

    def st_save(self, position):
        """SAVE name$, address, length."""
        name = self.file_name(position)
        address = self.integer(self.expression(), position)
        self.lex.expect('sym', ',')
        length = self.integer(self.expression(), position)
        self.gen16(address)
        self.emit('push hl', 0xE5)
        self.gen16(length)
        self.emit('push hl', 0xE5)
        self.gen_string(name)
        self.emit('pop de', 0xD1)
        self.emit('pop bc', 0xC1)
        self.call('SB_SAVE')

    # Timers.

    def st_every(self, position):
        self.timer(position, 'SB_EVERY')

    def st_after(self, position):
        self.timer(position, 'SB_AFTER')

    def timer(self, position, entry):
        """EVERY n GOSUB name, AFTER n GOSUB name: the frames in HL, the
        subroutine in DE."""
        frames = self.integer(self.expression(), position)
        self.lex.expect('kw', 'gosub')
        name, addr = self.label_operand()
        self.gen16(frames)
        self.emit('ld de,' + name, 0x11, *self.word(self.address_of(addr)))
        self.call(entry)

    # Procedures.

    def at_stop(self):
        lex = self.lex
        return lex.at('eol') or lex.at('sym', ':') or lex.at('kw', 'else')

    def call_procedure(self, procedure, position):
        """Each argument is stored in its parameter as it is worked out,
        and then the procedure is called."""
        lex = self.lex
        lex.next()
        parameters = procedure.parameters
        count = 0
        if not self.at_stop():
            while True:
                if count == len(parameters):
                    lex.error(13, position, procedure.name)
                symbol = parameters[count]
                target = (StrVar(symbol) if symbol.kind == 'str'
                          else Mem(Addr('var', symbol), symbol.kind, symbol))
                value = self.expression()
                if is_string(target) != is_string(value):
                    lex.error(7, position)
                self.store(target, self.suited(target, value, position))
                count += 1
                if not lex.accept('sym', ','):
                    break
        if count != len(parameters):
            lex.error(13, position, procedure.name)
        self.check()
        addr = self.use_label(procedure.name, position)
        self.jump('call', procedure.name, self.address_of(addr))

    def st_proc(self, position):
        lex = self.lex
        if position or self.blocks:         # first on its line, and inside nothing
            lex.error(28, position)
        _, name, name_position = lex.expect('name')
        if lex.accept('sym', '('):          # the parameters are known already
            while not lex.accept('sym', ')'):
                lex.next()
        # What comes down to the procedure goes round it.
        label = self.new_label()
        self.open_block('proc', position, skip=label)
        self.jump_inner(None, label)
        self.define_label(name, name_position)
        self.scope = self.procedures[name].number

    def st_endproc(self, position):
        block = self.block('proc', position)
        self.leave()
        self.place(block.skip)
        self.blocks.pop()
        self.scope = 0

    def st_local(self, position):
        lex = self.lex
        if not self.scope:
            lex.error(28, position)
        self.local = True
        if lex.accept('kw', 'byte'):
            self.st_byte(position)
        elif lex.accept('kw', 'dim'):
            self.st_dim(position)
        else:
            while True:
                name, name_position = self.new_name()
                if name.endswith('$'):
                    self.declare(name, 'str', STRING_CAPACITY + 1, capacity=STRING_CAPACITY)
                else:
                    self.declare(name, 'fix' if name.endswith('!') else 'int', 2)
                if not lex.accept('sym', ','):
                    break
        self.local = False

    def st_end(self, position):
        self.jump('jp', 'SB_END', self.entries['SB_END'])

    def st_on(self, position):
        selector = self.integer(self.expression(), position)
        if self.lex.accept('kw', 'goto'):
            entry = 'SB_ON_GOTO'
        else:
            self.lex.expect('kw', 'gosub')
            entry = 'SB_ON_GOSUB'
        targets = [self.label_operand()]
        while self.lex.accept('sym', ','):
            targets.append(self.label_operand())
        if len(targets) > 127:
            self.lex.error(13, position)
        self.check()
        self.gen16(selector)
        self.call(entry)
        self.emit('defb %d' % len(targets), len(targets))
        for name, addr in targets:
            self.emit('defw ' + name, *self.word(self.address_of(addr)))

    # Decisions.

    def open_block(self, kind, position, **fields):
        if len(self.blocks) == MAX_BLOCKS:
            self.lex.error(17, position)
        self.blocks.append(Block(kind, self.line_number, self.lex.column(position), **fields))

    def block(self, kind, position):
        if not self.blocks or self.blocks[-1].kind != kind:
            self.lex.error(14, position)
        return self.blocks[-1]

    def st_if(self, position):
        lex = self.lex
        condition = self.number(self.expression(), position)
        lex.expect('kw', 'then')
        if lex.at('eol'):
            otherwise = self.new_label()
            self.gen_cond(condition, otherwise, False)
            self.open_block('if', position, otherwise=otherwise, done=None)
            return
        # IF c THEN GOTO name, alone on its line: one jump, taken when true.
        if (lex.at('kw', 'goto') and lex.peek(1)[0] == 'name' and lex.peek(2)[0] == 'eol'):
            lex.next()
            name, addr = self.label_operand()
            self.check()
            self.cond_to_address(condition, name, addr)
            return
        otherwise = self.new_label()
        self.gen_cond(condition, otherwise, False)
        self.statements(('eol', 'else'))
        if lex.accept('kw', 'else'):
            done = self.new_label()
            self.jump_inner(None, done)
            self.place(otherwise)
            self.statements(('eol', 'else'))
            self.place(done)
        else:
            self.place(otherwise)

    def cond_to_address(self, condition, name, addr):
        """Jump to a label of the program if the condition is true."""
        if isinstance(condition, Cmp):
            flag = self.gen_cmp(condition)
            if flag == 'always':
                self.jump('jp', name, self.address_of(addr))
            elif flag != 'never':
                self.jump('jp ' + flag, name, self.address_of(addr))
            return
        skip = self.new_label()
        self.gen_cond(condition, skip, False)
        self.jump('jp', name, self.address_of(addr))
        self.place(skip)

    def st_elseif(self, position):
        block = self.block('if', position)
        if block.otherwise is None:
            self.lex.error(14, position)
        if block.done is None:
            block.done = self.new_label()
        self.jump_inner(None, block.done)
        self.place(block.otherwise)
        condition = self.number(self.expression(), position)
        self.lex.expect('kw', 'then')
        if not self.lex.at('eol'):
            self.lex.fail(1)
        block.otherwise = self.new_label()
        self.gen_cond(condition, block.otherwise, False)

    def st_else(self, position):
        block = self.block('if', position)
        if block.otherwise is None:
            self.lex.error(14, position)
        if block.done is None:
            block.done = self.new_label()
        self.jump_inner(None, block.done)
        self.place(block.otherwise)
        block.otherwise = None

    def st_endif(self, position):
        block = self.block('if', position)
        if block.otherwise is not None:
            self.place(block.otherwise)
        if block.done is not None:
            self.place(block.done)
        self.blocks.pop()

    # Loops.

    def st_while(self, position):
        top, done = self.new_label(), self.new_label()
        self.place(top)
        self.gen_cond(self.number(self.expression(), position), done, False)
        self.open_block('while', position, top=top, done=done)

    def st_wend(self, position):
        block = self.block('while', position)
        self.check()
        self.jump_inner(None, block.top)
        self.place(block.done)
        self.blocks.pop()

    def st_repeat(self, position):
        top, done = self.new_label(), self.new_label()
        self.place(top)
        self.open_block('repeat', position, top=top, done=done)

    def st_until(self, position):
        block = self.block('repeat', position)
        self.check()
        self.gen_cond(self.number(self.expression(), position), block.top, False)
        self.place(block.done)
        self.blocks.pop()

    def st_exit(self, position):
        kind = self.lex.next()
        if kind[0] != 'kw' or kind[1] not in ('for', 'while', 'repeat'):
            self.lex.error(1, kind[2])
        for block in reversed(self.blocks):
            if block.kind == kind[1]:
                self.jump_inner(None, block.done)
                return
        self.lex.error(16, position)

    def st_for(self, position):
        lex = self.lex
        variable = self.target()
        if isinstance(variable, StrVar) or not variable.direct or variable.symbol.dims is not None:
            lex.error(7, position)
        lex.expect('sym', '=')
        first = self.suited(variable, self.number(self.expression(), position), position)
        lex.expect('kw', 'to')
        last = self.suited(variable, self.number(self.expression(), position), position)
        step = FIXED_ONE if variable.fixed else 1
        if lex.accept('kw', 'step'):
            step_position = lex.peek()[2]
            step_node = self.expression()
            if not isinstance(step_node, Const) or (step_node.fixed and not variable.fixed):
                lex.error(9 if not isinstance(step_node, Const) else 7, step_position)
            step = self.suited(variable, step_node, step_position).value
            if step == 0:
                lex.error(20, step_position)
        byte = variable.kind == 'byte'
        if byte and (not -255 <= step <= 255 or (isinstance(last, Const) and not is_byte(last))):
            lex.error(8, position)
        if not isinstance(last, Const):             # worked out once, kept aside
            limit = self.hidden(variable.kind)
            kept = Mem(Addr('var', limit), variable.kind, limit)
            self.store(kept, last)
            last = kept
        # The first value goes to the variable and stays in HL (or A): the
        # test at NEXT starts from there.
        if byte:
            self.gen8(first)
            self.store_a(variable)
        else:
            self.gen16(first)
            self.emit('ld (%s),hl' % self.addr_text(variable.addr), 0x22,
                      *self.word(self.address_of(variable.addr)))
        body, entry, done = self.new_label(), self.new_label(), self.new_label()
        runs = (isinstance(first, Const) and isinstance(last, Const)
                and (first.value <= last.value if step > 0 else first.value >= last.value))
        if not runs:                                # the body may have to be skipped
            self.jump_inner(None, entry)
        self.place(body)
        self.open_block('for', position, variable=variable, last=last, step=step,
                        body=body, entry=entry, done=done)

    def st_next(self, position):
        lex = self.lex
        block = self.block('for', position)
        if lex.at('name'):
            _, name, name_position = lex.next()
            if self.variable(name, name_position, create=False) is not block.variable.symbol:
                lex.error(14, name_position, name)
        variable, last, step = block.variable, block.last, block.step
        self.check()
        address = self.word(self.address_of(variable.addr))
        text = self.addr_text(variable.addr)
        if variable.kind == 'byte':
            self.emit('ld a,(%s)' % text, 0x3A, *address)
            if step > 0:
                self.emit('add a,%d' % step, 0xC6, step)
            else:
                self.emit('sub %d' % -step, 0xD6, -step)
            self.emit('ld (%s),a' % text, 0x32, *address)
            self.jump_inner('c', block.done)        # past 255 or below 0: over
            self.place(block.entry)
            if isinstance(last, Const):
                if step > 0:
                    if last.value == 255:
                        self.jump_inner(None, block.body)
                    else:
                        self.emit('cp %d' % (last.value + 1), 0xFE, last.value + 1)
                        self.jump_inner('c', block.body)
                elif last.value == 0:
                    self.jump_inner(None, block.body)
                else:
                    self.emit('cp %d' % last.value, 0xFE, last.value)
                    self.jump_inner('nc', block.body)
            else:
                self.emit('ld hl,' + self.addr_text(last.addr), 0x21,
                          *self.word(self.address_of(last.addr)))
                self.emit('cp (hl)', 0xBE)
                if step > 0:
                    self.jump_inner('c', block.body)
                    self.jump_inner('z', block.body)
                else:
                    self.jump_inner('nc', block.body)
        else:
            self.emit('ld hl,(%s)' % text, 0x2A, *address)
            self.add_constant(step)
            self.emit('ld (%s),hl' % text, 0x22, *address)
            self.place(block.entry)
            if isinstance(last, Const):
                if step > 0:                        # on while v <= last: v < last + 1
                    if last.value == 32767:
                        self.jump_inner(None, block.body)
                    else:
                        self.jump_flag(self.hl_below_constant(last.value + 1), block.body)
                else:                               # on while v >= last
                    self.jump_flag(INVERSE[self.hl_below_constant(last.value)], block.body)
            else:
                if step > 0:                        # on unless last < v
                    self.emit('ex de,hl', 0xEB)
                    self.load('hl', last)
                else:                               # on unless v < last
                    self.load('de', last)
                self.signed_compare()
                self.jump_inner('nc', block.body)
        self.place(block.done)
        self.blocks.pop()

    # Declarations.

    def new_name(self):
        _, name, position = self.lex.expect('name')
        if self.new_key(name) in self.symbols:
            self.lex.error(10, position, name)
        return name, position

    def st_const(self, position):
        name, name_position = self.new_name()
        if name.endswith('$'):
            self.lex.error(7, name_position)
        self.lex.expect('sym', '=')
        value_position = self.lex.peek()[2]
        node = self.expression()
        if not isinstance(node, Const):
            self.lex.error(9, value_position)
        self.symbols[self.new_key(name)] = Symbol(name, 'const', value=node.value, fixed=node.fixed)

    def st_byte(self, position):
        while True:
            name, name_position = self.new_name()
            if name.endswith('$') or name.endswith('!'):
                self.lex.error(7, name_position)
            self.declare(name, 'byte', 1)
            if not self.lex.accept('sym', ','):
                return

    def st_dim(self, position):
        lex = self.lex
        byte = lex.accept('kw', 'byte')
        while True:
            name, name_position = self.new_name()
            kind = 'byte' if byte else 'fix' if name.endswith('!') else 'int'
            if byte and name.endswith('!'):
                lex.error(7, name_position)
            if name.endswith('$'):
                # A string with a capacity of its own, an array of strings,
                # or both: name$ * 20, name$(9), name$(9) * 20.
                if kind == 'byte':
                    lex.error(7, name_position)
                dims = None
                if lex.accept('sym', '('):
                    dims = (self.constant(),)
                    if lex.at('sym', ','):
                        lex.error(12, name_position, name)
                    lex.expect('sym', ')')
                    if dims[0] < 0:
                        lex.error(8, name_position)
                capacity = STRING_CAPACITY
                if lex.accept('sym', '*'):
                    capacity = self.constant()
                    if not 1 <= capacity <= 255:
                        lex.error(8, name_position)
                elif dims is None:
                    lex.fail(1)
                size = (capacity + 1) * (dims[0] + 1 if dims else 1)
                if size > 0xFFFF:
                    lex.error(22, name_position)
                self.declare(name, 'str', size, dims=dims, capacity=capacity)
            else:
                lex.expect('sym', '(')
                dims = [self.constant()]
                if lex.accept('sym', ','):
                    dims.append(self.constant())
                lex.expect('sym', ')')
                if any(d < 0 for d in dims):
                    lex.error(8, name_position)
                count = 1
                for d in dims:
                    count *= d + 1
                size = count * (1 if kind == 'byte' else 2)
                if size > 0xFFFF:
                    lex.error(22, name_position)
                self.declare(name, kind, size, dims=tuple(dims))
            if not lex.accept('sym', ','):
                return

    # Data.

    def st_data(self, position):
        lex = self.lex
        while True:
            if lex.at('str'):
                text = lex.next()[1]
                self.data_pool += bytes([len(text)]) + text
            else:
                self.data_pool += bytes(self.word(self.constant(allow_fixed=True)))
            if not lex.accept('sym', ','):
                return

    def st_read(self, position):
        while True:
            target = self.target()
            if isinstance(target, StrVar):
                self.string_target(target)
                self.call('SB_READ_STR')
                self.store_string(target)
            elif target.direct:
                self.call('SB_READ_INT')
                if target.kind != 'byte':
                    self.emit('ld (%s),hl' % self.addr_text(target.addr), 0x22,
                              *self.word(self.address_of(target.addr)))
                else:
                    self.emit('ld a,l', 0x7D)
                    self.store_a(target)
            else:
                self.gen16(target.addr)
                self.emit('push hl', 0xE5)
                self.call('SB_READ_INT')
                self.emit('ex de,hl', 0xEB)
                self.emit('pop hl', 0xE1)
                self.emit('ld (hl),e', 0x73)
                if target.kind != 'byte':
                    self.emit('inc hl', 0x23)
                    self.emit('ld (hl),d', 0x72)
            if not self.lex.accept('sym', ','):
                return

    def st_restore(self, position):
        offset = 0
        if self.lex.at('name') or self.lex.at('sym', '.'):
            name, name_position = self.label_name()
            self.use_label(name, name_position)
            offset = self.label_data.get(name, 0)
        self.load('hl', Addr('data', offset))
        self.emit('ld (rt_data_ptr),hl', 0x22, *self.word(RT_DATA_PTR))

    def st_bytes(self, position):
        data = bytearray()
        while True:
            value_position = self.lex.peek()[2]
            value = self.constant()
            if not -128 <= value <= 255:
                self.lex.error(8, value_position)
            data.append(value & 255)
            if not self.lex.accept('sym', ','):
                break
        self.raw(data, 'defb')

    st_inline = st_bytes

    def st_pixels(self, position, masked=False):
        """Rows of a picture written as pens: a digit for each pixel, a dot
        for pen 0 or, in a masked picture, for a hole."""
        lex = self.lex
        mode_position = lex.peek()[2]
        mode = self.constant()
        if mode not in PIXELS_IN_BYTE:
            lex.error(8, mode_position)
        per, pens = PIXELS_IN_BYTE[mode], 16 >> (2 * mode) if mode < 2 else 2
        while lex.accept('sym', ','):
            _, row, row_position = lex.expect('str')
            if not row or len(row) % per:
                lex.error(26, row_position, 'a row is a whole number of bytes')
            data = bytearray()
            for start in range(0, len(row), per):
                keep = put = 0
                for index, c in enumerate(row[start:start + per].decode('latin-1').upper()):
                    hole = c in '. '
                    pen = 0 if hole else int(c, 16) if c in '0123456789ABCDEF' else pens
                    if pen >= pens:
                        lex.error(26, row_position, 'no pen ' + c)
                    keep |= self.pixel_bits(mode, index, pens - 1 if hole else 0)
                    put |= self.pixel_bits(mode, index, pen)
                data += bytes([keep, put]) if masked else bytes([put])
            self.raw(data, 'defb')

    def st_pixelsm(self, position):
        self.st_pixels(position, masked=True)

    @staticmethod
    def pixel_bits(mode, index, pen):
        """The bits of pixel `index` of a byte, for a pen."""
        if mode == 0:
            return sum((pen >> pen_bit & 1) << (byte_bit - index)
                       for pen_bit, byte_bit in ((0, 7), (1, 3), (2, 5), (3, 1)))
        if mode == 1:
            return (pen & 1) << (7 - index) | (pen >> 1 & 1) << (3 - index)
        return (pen & 1) << (7 - index)

    def st_words(self, position):
        while True:
            value = self.constant(allow_address=True)
            if isinstance(value, Addr):
                self.emit('defw ' + self.addr_text(value), *self.word(self.address_of(value)))
            else:
                self.emit('defw %d' % value, *self.word(value))
            if not self.lex.accept('sym', ','):
                return

    def st_incbin(self, position):
        _, name, name_position = self.lex.expect('str')
        path = os.path.join(self.directory, name.decode('latin-1'))
        try:
            with open(path, 'rb') as f:
                data = f.read()
        except FileNotFoundError:
            self.lex.error(21, name_position, name.decode('latin-1'))
        except OSError:
            raise CompileError(29, self.line_number, 1, name.decode('latin-1')) from None
        self.raw(data, 'incbin')

    # Text, screen, memory.

    def st_print(self, position):
        lex = self.lex
        newline = True
        while not (lex.at('eol') or lex.at('sym', ':') or lex.at('kw', 'else')):
            if lex.accept('sym', ';'):
                newline = False
                continue
            node = self.expression()
            newline = True
            if isinstance(node, StrLit):
                self.call('SB_PRINT_LIT')
                self.raw(bytes([len(node.text)]) + node.text, 'defb')
            elif is_string(node):
                self.gen_string(node)
                self.call('SB_PRINT_STR')
            else:
                self.gen16(node)
                self.call('SB_PRINT_FIX' if node.fixed else 'SB_PRINT_INT')
            if not (lex.at('sym', ';') or lex.at('eol') or lex.at('sym', ':')
                    or lex.at('kw', 'else')):
                lex.fail(1)
        if newline:
            self.call('SB_NEWLINE')

    def command_arguments(self, position, name, fewest, most):
        lex = self.lex
        args = []
        if not (lex.at('eol') or lex.at('sym', ':') or lex.at('kw', 'else')):
            args.append(self.integer(self.expression(), position))
            while lex.accept('sym', ','):
                args.append(self.integer(self.expression(), position))
        if not fewest <= len(args) <= most:
            lex.error(13, position, name)
        return args

    def command(self, name, position):
        entry, fewest, most = COMMANDS[name]
        if name == 'flip':
            self.two_screens = True
        args = self.command_arguments(position, name, fewest, most)
        if name == 'sound' and len(args) == 3:      # no time given: until changed
            args.append(Const(0))
        self.arguments(args)
        if name == 'ink' and len(args) == 2:        # one colour: both the same
            self.emit('ld b,d', 0x42)
            self.emit('ld c,e', 0x4B)
        elif name == 'border' and len(args) == 1:
            self.emit('ld d,h', 0x54)
            self.emit('ld e,l', 0x5D)
        self.call(entry)

    def st_randomize(self, position):
        args = self.command_arguments(position, 'randomize', 0, 1)
        if args:
            self.gen16(args[0])
        else:
            self.call('SB_TIME')
        self.call('SB_RANDOMIZE')

    def st_poke(self, position):
        address, value = self.command_arguments(position, 'poke', 2, 2)
        if isinstance(address, Const):
            self.gen8(value)
            self.emit('ld (%d),a' % u16(address.value), 0x32, *self.word(address.value))
        else:
            self.gen16(address)
            if isinstance(value, Const):
                self.emit('ld (hl),%d' % (value.value & 255), 0x36, value.value & 255)
            elif is_simple8(value):
                self.load_a(value)
                self.emit('ld (hl),a', 0x77)
            else:
                self.emit('push hl', 0xE5)
                self.gen8(value)
                self.emit('pop hl', 0xE1)
                self.emit('ld (hl),a', 0x77)

    def st_dpoke(self, position):
        address, value = self.command_arguments(position, 'dpoke', 2, 2)
        if isinstance(address, Const):
            self.gen16(value)
            self.emit('ld (%d),hl' % u16(address.value), 0x22, *self.word(address.value))
        else:
            self.gen16(address)
            if is_simple(value):
                self.load('de', value)
            else:
                self.emit('push hl', 0xE5)
                self.gen16(value)
                self.emit('ex de,hl', 0xEB)
                self.emit('pop hl', 0xE1)
            self.emit('ld (hl),e', 0x73)
            self.emit('inc hl', 0x23)
            self.emit('ld (hl),d', 0x72)

    def st_call(self, position):
        address, = self.command_arguments(position, 'call', 1, 1)
        if isinstance(address, Const):
            self.emit('call %d' % u16(address.value), 0xCD, *self.word(address.value))
        elif isinstance(address, Addr):
            self.emit('call ' + self.addr_text(address), 0xCD, *self.word(self.address_of(address)))
        else:
            self.gen16(address)
            self.call('SB_JPHL')


def compile_source(text, entries, directory='.', debug=False):
    """text: the program as str. entries: SB_NAME -> address. debug: as the
    editor compiles a program it is to run. -> Program"""
    lines = []
    for number, line in enumerate(text.split('\n'), 1):
        try:
            lines.append(sbtokens.tokenize(line.rstrip('\r')))
        except sbtokens.TokenError as error:
            number_of = 3 if 'long' in str(error) else 2
            raise CompileError(number_of, number, 1) from None
    while lines and lines[-1] == sbtokens.tokenize(''):
        lines.pop()
    return Compiler(lines, entries, directory, debug).compile()
