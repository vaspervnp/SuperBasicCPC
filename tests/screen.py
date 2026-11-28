"""A model of the CPC's screen memory, to check the graphics routines against.

Screen memory is 200 lines of 80 bytes at #C000. A byte holds 2, 4 or 8
pixels in modes 0, 1 and 2, the bits of each pixel's pen spread through it.

It is eight blocks of 2K, one for each line of a row of characters, and
in a block the rows follow each other. The screen may start anywhere in
the blocks (SCROLL moves it), and a block goes round.
"""
SCREEN = 0xC000
LINES, BYTES = 200, 80
BLOCK = 0x800
PIXELS = {0: 2, 1: 4, 2: 8}             # in a byte
PENS = {0: 16, 1: 4, 2: 2}


def line_address(y):
    return SCREEN + (y // 8) * BYTES + (y % 8) * 0x800


def encode(mode, pens):
    """The byte for the pens of its pixels, leftmost first."""
    value = 0
    for index, pen in enumerate(pens):
        if mode == 0:
            for pen_bit, byte_bit in ((0, 7), (1, 3), (2, 5), (3, 1)):
                value |= (pen >> pen_bit & 1) << (byte_bit - index)
        elif mode == 1:
            value |= (pen & 1) << (7 - index) | (pen >> 1 & 1) << (3 - index)
        else:
            value |= (pen & 1) << (7 - index)
    return value


def decode(mode, value):
    """The pens of the pixels of a byte, leftmost first."""
    pens = []
    for index in range(PIXELS[mode]):
        if mode == 0:
            pens.append(sum((value >> (byte_bit - index) & 1) << pen_bit
                            for pen_bit, byte_bit in ((0, 7), (1, 3), (2, 5), (3, 1))))
        elif mode == 1:
            pens.append(value >> (7 - index) & 1 | (value >> (3 - index) & 1) << 1)
        else:
            pens.append(value >> (7 - index) & 1)
    return pens


class Row:
    """A line of the screen: row[x] is its byte x, wherever that lies."""

    def __init__(self, screen, y):
        self.block = screen.memory[y % 8]
        self.start = screen.offset + (y // 8) * BYTES

    def __getitem__(self, x):
        return self.block[(self.start + x) % BLOCK]

    def __setitem__(self, x, value):
        self.block[(self.start + x) % BLOCK] = value


class Rows:
    def __init__(self, screen):
        self.screen = screen

    def __getitem__(self, y):
        return Row(self.screen, y)


class Screen:
    """Screen memory, drawn on as the runtime should: rows[y][x] is byte x
    of line y of what is seen, memory the eight blocks, offset where in
    them the screen starts."""

    def __init__(self, mode, rows=None, memory=None, offset=0):
        self.mode = mode
        self.offset = offset
        self.memory = memory or [bytearray(BLOCK) for _ in range(8)]
        self.rows = Rows(self)
        for y, row in enumerate(rows or []):
            for x, value in enumerate(row):
                self.rows[y][x] = value

    @classmethod
    def of(cls, machine, mode, offset=0, base=SCREEN):
        """The screen in the machine's memory: the one at #C000, or the
        second one at #4000 that FLIP draws on."""
        return cls(mode, offset=offset,
                   memory=[bytearray(machine.peek(base + line * BLOCK, BLOCK)) for line in range(8)])

    def to(self, machine, base=SCREEN):
        for line, block in enumerate(self.memory):
            machine.poke(base + line * BLOCK, block)

    def copy(self):
        return Screen(self.mode, memory=[bytearray(block) for block in self.memory], offset=self.offset)

    def scroll(self, across, down):
        """As SCROLL: the screen starts so many characters and rows further on."""
        self.offset = (self.offset + 2 * across + BYTES * down) % BLOCK

    def __eq__(self, other):
        return not self.differences(other, 1)

    def differences(self, other, limit=5):
        if self.offset == other.offset and self.memory == other.memory:
            return []
        return [(x, y, self.rows[y][x], other.rows[y][x]) for y in range(LINES)
                for x in range(BYTES) if self.rows[y][x] != other.rows[y][x]][:limit]

    @property
    def width(self):
        return BYTES * PIXELS[self.mode]

    def plot(self, x, y, pen):
        if not (0 <= x < self.width and 0 <= y < LINES):
            return
        per = PIXELS[self.mode]
        pens = decode(self.mode, self.rows[y][x // per])
        pens[x % per] = pen % PENS[self.mode]
        self.rows[y][x // per] = encode(self.mode, pens)

    def text(self, string, column, row, pen, paper, shape):
        """Characters as the runtime draws them: eight pixels by eight
        lines each whatever the mode, COLUMN and ROW from 0; shape(code)
        gives a character's eight rows."""
        for at, code in enumerate(string.encode('latin-1')):
            for line, bits in enumerate(shape(code)):
                for pixel in range(8):
                    self.plot((column + at) * 8 + pixel, row * 8 + line, pen if bits & 0x80 >> pixel else paper)

    def fill(self, x, y, w, h, pen):
        for line in range(max(y, 0), min(y + h, LINES)):
            for column in range(max(x, 0), min(x + w, self.width)):
                self.plot(column, line, pen)

    def line(self, x0, y0, x1, y1, pen):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x1 > x0 else -1), (1 if y1 > y0 else -1)
        error = dx + dy
        while True:
            self.plot(x0, y0, pen)
            if (x0, y0) == (x1, y1):
                return
            twice = 2 * error
            if twice >= dy:
                error += dy
                x0 += sx
            if twice <= dx:
                error += dx
                y0 += sy

    def blit(self, picture, x, y, how='copy'):
        """picture: (width in bytes, height, rows of bytes); for how='mask'
        each row holds pairs: bits to keep, bits to put in."""
        width, height, rows = picture
        column = x >> {0: 1, 1: 2, 2: 3}[self.mode]
        for line in range(height):
            for byte in range(width):
                sx, sy = column + byte, y + line
                if not (0 <= sx < BYTES and 0 <= sy < LINES):
                    continue
                if how == 'copy':
                    self.rows[sy][sx] = rows[line][byte]
                elif how == 'xor':
                    self.rows[sy][sx] ^= rows[line][byte]
                else:
                    keep, put = rows[line][2 * byte], rows[line][2 * byte + 1]
                    self.rows[sy][sx] = self.rows[sy][sx] & keep | put


    def blit_to_the_pixel(self, picture, x, y):
        """A masked picture with its left edge at the pixel x, as one of
        a set made by PRESHIFT is drawn: what the picture keeps of the
        screen it keeps a pixel at a time."""
        width, height, rows = picture
        per = PIXELS[self.mode]
        for line in range(height):
            for byte in range(width):
                keep, put = decode(self.mode, rows[line][2 * byte]), decode(self.mode, rows[line][2 * byte + 1])
                for pixel in range(per):
                    if not keep[pixel]:
                        self.plot(x + byte * per + pixel, y + line, put[pixel])


def picture_bytes(picture):
    width, height, rows = picture
    return bytes([width, height]) + b''.join(bytes(row) for row in rows)


def random_picture(rng, mode, width, height, masked=False):
    """A picture of random pens; masked, with random holes in it."""
    per = PIXELS[mode]
    rows = []
    for _ in range(height):
        row = bytearray()
        for _ in range(width):
            pens = [rng.randrange(PENS[mode]) for _ in range(per)]
            if masked:
                holes = [rng.random() < 0.4 for _ in range(per)]
                keep = encode(mode, [PENS[mode] - 1 if hole else 0 for hole in holes])
                put = encode(mode, [0 if hole else pen for hole, pen in zip(holes, pens)])
                row += bytes([keep, put])
            else:
                row.append(encode(mode, pens))
        rows.append(row)
    return width, height, rows
