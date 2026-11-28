"""The IDE in a Z80 emulator: a CPC's memory pages, and as much of the
firmware as the editor asks for."""
import os

from common import ROOT, Runtime, glyph  # noqa: F401

IDE = os.path.join(ROOT, 'build', 'ide', 'ide')
IDE_START = 0x4000
WINDOW, PAGE = 0x4000, 0x4000
XBUF = 0x2300
ROM_MATRICES = 0x3800
ROWS, COLS, SPARE = 25, 80, 48

FIRMWARE = {
    'KM_WAIT_KEY': 0xBB18,
    'TXT_INITIALISE': 0xBB4E,
    'GRA_INITIALISE': 0xBBBA,
    'SCR_INITIALISE': 0xBBFF,
    'SCR_SET_OFFSET': 0xBC05,
    'SCR_GET_LOCATION': 0xBC0B,
    'SCR_SET_MODE': 0xBC0E,
    'SCR_SET_INK': 0xBC32,
    'SCR_SET_BORDER': 0xBC38,
    'KL_L_ROM_ENABLE': 0xB906,
    'KL_ROM_RESTORE': 0xB90C,
    'MC_WAIT_FLYBACK': 0xBD19,
    'TXT_OUTPUT': 0xBB5A,
    'TXT_SET_CURSOR': 0xBB75,
    'CAS_IN_OPEN': 0xBC77,
    'CAS_IN_CLOSE': 0xBC7A,
    'CAS_IN_ABANDON': 0xBC7D,
    'CAS_IN_CHAR': 0xBC80,
    'CAS_IN_DIRECT': 0xBC83,
    'CAS_OUT_OPEN': 0xBC8C,
    'CAS_OUT_CLOSE': 0xBC8F,
    'CAS_OUT_ABANDON': 0xBC92,
    'CAS_OUT_CHAR': 0xBC95,
    'CAS_OUT_DIRECT': 0xBC98,
    'CAS_CATALOG': 0xBC9B,
}

# Keys as KM WAIT KEY gives them.
UP, DOWN, LEFT, RIGHT = 0xF0, 0xF1, 0xF2, 0xF3
SHIFT_UP, SHIFT_DOWN, SHIFT_LEFT, SHIFT_RIGHT = 0xF4, 0xF5, 0xF6, 0xF7
CTRL_UP, CTRL_DOWN, CTRL_LEFT, CTRL_RIGHT = 0xF8, 0xF9, 0xFA, 0xFB
COPY, ESC, DEL, CLR, RETURN, TAB = 0xE0, 0xFC, 0x7F, 0x10, 0x0D, 0x09
F0, F1, F2, F3, F4, F5, F6, F7, F8, F9 = range(0x80, 0x8A)
LOOK = -1               # not a key: the screen as it is when the next key is waited for


def ctrl(letter):
    return ord(letter.upper()) - 64


class Ide(Runtime):
    """self.keys: what KM WAIT KEY will give, in turn; a call into the
    editor comes back when they have run out. self.files: the disc, name
    -> bytes."""

    def __init__(self):
        super().__init__()
        self.pages = {page: bytearray(PAGE) for page in (0xC0, 0xC4, 0xC5, 0xC6, 0xC7)}
        self.page = 0xC0
        self.cpu.set_output_callback(self._out)
        with open(IDE + '.bin', 'rb') as f:
            code = f.read()
        self.pages[0xC4][:len(code)] = code
        from z80test import read_symbols
        self.symbols.update(read_symbols(IDE + '.sym'))
        self.select(0xC4)
        self.offset = 0
        self.mode = 1                                   # as the firmware starts
        self.keys = []
        self.looks = []                                 # the screens LOOK asked for: 25 rows each
        self.down = set()                               # the numbers of the keys held down
        self.on_frame = None                            # called at each FRAME of a running program
        self.trap(self.address('RT_FRAME'), self._frame)
        self.files = {}
        self.headers = set()                            # the files that have a header
        self.loads = {}                                 # and where each says it loads
        self.reading = None
        self.writing = None
        self.closed = []                                # how each file was left
        self.opened = []                                # each file read: its name, and the 2K it was given
        self.flybacks = 0
        self.glyphs = {glyph(code): code for code in range(32, 256)}
        for name, address in FIRMWARE.items():
            self.trap(address, getattr(self, '_' + name.lower(), None))

    # --- memory pages

    def select(self, page):
        memory = self.cpu.memory
        self.pages[self.page][:] = memory[WINDOW:WINDOW + PAGE]
        self.cpu.set_memory_block(WINDOW, bytes(self.pages[page]))
        self.page = page

    def _out(self, address, value):
        if address >> 8 == 0x7F and value & 0xC0 == 0xC0:
            self.select(value)

    def text_memory(self):
        """The 32K of the text."""
        self.select(self.page)                          # write the window back
        return bytes(self.pages[0xC6] + self.pages[0xC7])

    # --- firmware

    def _test_key(self, cpu):
        cpu.f = 0x00 if cpu.a in self.down else 0x40    # Z unless it is down

    def _frame(self, cpu):
        """FRAME in a program run from the editor: the frame passes at once."""
        counter = self.word(0x0042)                     # rt_time_ptr
        value = (self.word(counter) + 1) & 0xFFFF
        self.poke(counter, [value & 255, value >> 8])
        if self.on_frame:
            self.on_frame()
        return self.address('RT_FRAME_PASSED')

    def _km_wait_key(self, cpu):
        while self.keys and self.keys[0] == LOOK:
            self.keys.pop(0)
            self.looks.append(self.rows(0, ROWS - 1))
        if not self.keys:
            from z80test import DONE
            return DONE                                 # the call into the editor ends
        cpu.a = self.keys.pop(0)

    def _scr_set_offset(self, cpu):
        self.offset = cpu.hl & 0x7FE

    def _scr_get_location(self, cpu):
        cpu.hl = self.offset
        cpu.a = 0xC0

    def _scr_set_mode(self, cpu):
        self.mode = cpu.a
        self.offset = 0
        self.fw_cursor = [1, 1]
        self.cpu.set_memory_block(0xC000, bytes(0x4000))

    def _mc_wait_flyback(self, cpu):
        self.flybacks += 1

    def _name(self, cpu):
        return bytes(self.peek(cpu.hl, cpu.bc >> 8)).decode('latin-1').upper()

    def _cas_in_open(self, cpu):
        name = self._name(cpu)
        room = cpu.de
        if name in self.files:
            self.reading = list(self.files[name])
            cpu.f = 0x01
            if name in self.headers:            # a binary file: its length is known
                cpu.a, cpu.bc = 0x02, len(self.reading)
                cpu.de = self.loads.get(name, 0)
            else:
                cpu.a, cpu.bc = 0x16, 0
            self.opened.append((name, room))
        else:
            cpu.f = 0x00

    def _cas_in_direct(self, cpu):
        """The whole of a file with a header, to HL, with what is in the
        window."""
        if self.bad_after is not None and self.bad_after < len(self.reading):
            self.text += list(b'Drive A: read fail')
            cpu.a, cpu.f = self.READ_FAIL, 0x00
            return
        self.cpu.set_memory_block(cpu.hl, bytes(self.reading))
        self.reading = []
        cpu.f = 0x01

    def _cas_in_char(self, cpu):
        if self.bad_after is not None and self.bad_after <= 0:
            self.text += list(b'Drive A: read fail')        # AMSDOS says so itself
            cpu.a, cpu.f = self.READ_FAIL, 0x00
        elif self.reading:
            cpu.a = self.reading.pop(0)
            cpu.f = 0x01 if cpu.a != 0x1A else 0x00         # the end of a text: handed over, and passed
            if self.bad_after is not None:
                self.bad_after -= 1
        else:
            cpu.a = 0x0F
            cpu.f = 0x00

    def _cas_in_close(self, cpu):
        self.reading = None
        self.closed.append('in')
        cpu.f = 0x01

    def _cas_in_abandon(self, cpu):
        self.reading = None
        self.closed.append('in abandoned')

    def _cas_out_open(self, cpu):
        if self.disc_full:
            cpu.f = 0x00
            return
        self.writing = (self._name(cpu), bytearray())
        cpu.f = 0x01

    def _cas_out_char(self, cpu):
        if self.room is not None and len(self.writing[1]) >= self.room:
            cpu.a, cpu.f = 0x94, 0x00                       # the disc is full, and AMSDOS has said so
            return
        self.writing[1].append(cpu.a)
        cpu.f = 0x01

    def _cas_out_direct(self, cpu):
        """A binary file: the memory as it is, with what is in the window."""
        if self.room is not None and cpu.de > self.room:
            cpu.a, cpu.f = 0x94, 0x00
            return
        self.writing[1][:] = self.peek(cpu.hl, cpu.de)
        self.headers.add(self.writing[0])
        self.loads[self.writing[0]] = cpu.hl
        self.entry = cpu.bc
        cpu.f = 0x01

    def _cas_out_close(self, cpu):
        if self.close_fails:                                # no room in the directory
            cpu.a, cpu.f = 0x93, 0x00
            return
        name, data = self.writing
        self.files[name] = bytes(data)
        self.writing = None
        self.closed.append('out')
        cpu.f = 0x01

    def _cas_out_abandon(self, cpu):
        self.writing = None
        self.closed.append('out abandoned')

    # What can go wrong with the disc. bad_after: a sector cannot be read
    # after so many bytes of a file (AMSDOS says "read fail", is told to
    # cancel, and gives an error of the controller that it has reported).
    # room: the bytes a file may have before the disc is full.
    bad_after = None
    READ_FAIL = 0xC8
    room = None
    close_fails = False

    def _cas_catalog(self, cpu):
        self.text += list(('CATALOGUE ' + ' '.join(sorted(self.files))).encode('latin-1'))
        cpu.f = 0x01

    disc_full = False

    # --- the screen

    @property
    def cols(self):
        return 40 if self.mode == 1 else COLS

    def look(self, row, column):
        """-> (character, how it is drawn) at a cell: 0 plainly, 'inverse',
        or in mode 1 'keyword' (pen 2) or 'quoted' (pen 3). The character
        is None if what is there is not one."""
        memory = self.cpu.memory
        if self.mode != 1:
            place = (self.offset + row * COLS + column) & 0x7FF
            lines = bytes(memory[0xC000 + line * 0x800 + place] for line in range(8))
            if lines in self.glyphs:
                return chr(self.glyphs[lines]), 0
            turned = bytes(b ^ 255 for b in lines)
            if turned in self.glyphs:
                return chr(self.glyphs[turned]), 'inverse'
            return None, 0
        place = (self.offset + row * COLS + column * 2) & 0x7FF
        pairs = [(memory[0xC000 + line * 0x800 + place], memory[0xC000 + line * 0x800 + place + 1])
                 for line in range(8)]
        if not any(left or right for left, right in pairs):
            return ' ', 0
        ways = (
            (0, lambda l, r: l & 0xF0 | r >> 4 if not (l | r) & 0x0F else None),
            ('keyword', lambda l, r: (l << 4 | r) & 0xFF if not (l | r) & 0xF0 else None),
            ('quoted', lambda l, r: l & 0xF0 | r & 0x0F if l >> 4 == l & 15 and r >> 4 == r & 15 else None),
            ('inverse', lambda l, r: (l & 0xF0 | r >> 4) ^ 0xFF if not (l | r) & 0x0F else None))
        for cursor in (False, True):
            for way, matrix in ways:
                lines = [matrix(left, right) for left, right in pairs]
                if None not in lines and bytes(lines) in self.glyphs:
                    return chr(self.glyphs[bytes(lines)]), 'inverse' if cursor else way
            # The cursor on a coloured character turns the bits of pen 1 over.
            pairs = [(left ^ 0xF0, right ^ 0xF0) for left, right in pairs]
        return None, 0

    def cell(self, row, column):
        """-> (character, whether in inverse)."""
        character, way = self.look(row, column)
        return character, way == 'inverse'

    def row(self, row):
        """The text of a row, with spaces at the end dropped; a cell that
        holds no character shows as \\x00."""
        return ''.join(self.cell(row, column)[0] or '\x00' for column in range(self.cols)).rstrip(' ')

    def inverse(self, row):
        """The columns of a row that are in inverse."""
        return [column for column in range(self.cols) if self.cell(row, column)[1]]

    def ways(self, row):
        """How each character of a row is drawn, spaces left out: a string
        of . (plainly), k (keyword), q (quoted), i (inverse)."""
        letters = {0: '.', 'keyword': 'k', 'quoted': 'q', 'inverse': 'i'}
        return ''.join(letters[way] for character, way in
                       (self.look(row, column) for column in range(self.cols)) if character != ' ')

    def rows(self, first=0, last=ROWS - 2):
        return [self.row(row) for row in range(first, last + 1)]

    def spare_is_blank(self):
        places = [(self.offset + ROWS * COLS + i) & 0x7FF for i in range(SPARE)]
        return all(self.cpu.memory[0xC000 + line * 0x800 + place] == 0
                   for place in places for line in range(8))

    # --- the editor

    def put_file(self, name, lines):
        """A text on the disc as the editor writes it: its stored lines,
        in a file with a header."""
        import sbtext
        self.files[name], self.loads[name] = sbtext.to_file(sbtext.stored(lines))
        self.headers.add(name)

    def text_file(self, name):
        """The lines of such a file."""
        import sbtext
        return sbtext.lines_of(sbtext.from_file(self.files[name], self.loads[name]))

    def start(self, top=0xABFB):
        self.call('IDE_COLD', max_ticks=50_000_000, hl=top)

    def type(self, *keys):
        """Give the editor keys: strings and key codes."""
        for key in keys:
            self.keys += list(key.encode('latin-1')) if isinstance(key, str) else [key]
        self.call('IDE_KEYS', max_ticks=2_000_000_000)
        assert not self.keys

    def lines(self):
        """The stored lines of the text, from the first to the last, with
        the editor's open line left out if there is one."""
        memory = self.text_memory()
        gap, tail = self.word('T_GAP'), self.word('T_TAIL')
        found = []
        for place, end in ((0, gap), (tail, 0x8000)):
            while place < end:
                length = memory[place]
                assert memory[place + length] == length, 'no length after the line at %d' % place
                found.append(memory[place:place + length])
                place += length + 1
            assert place == end
        return found
