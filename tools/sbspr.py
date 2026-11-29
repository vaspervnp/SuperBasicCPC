#!/usr/bin/env python3
"""The files of the sprite and map editor (sprites/sprites.sb, docs/SPRITES.md),
over again in Python and to the same bytes: for the tests, for the pictures
on the editor's disc, and to write pictures and maps on a PC as text.

The editor has a sheet: up to 64 pictures of one size, in mode 0 or 1. It
saves the sheet three ways, each as a SuperBasic statement wants it:

    NAME.SPR    masked pictures, one after the other: SPRITE, BLITM, PRESHIFT.
                Pen 0 is the hole the screen shows through.
    NAME.PIC    plain pictures, one after the other: BLIT, BLITX.
    NAME.TIL    the rows alone, with no sizes in front: TILESET.

    load "SHIP.SPR", @ship(0) : sprite 0, @ship(0) + n * size, x, y

A picture with its sizes is two bytes (its width in screen bytes, its
height in lines) and its rows; a masked one has two bytes for each screen
byte, the bits of the screen to keep and the bits to put in. So `size` is
2 + w * h for a .PIC, 2 + 2 * w * h for a .SPR, and w * h for a .TIL.

After the pictures every one of the three has 25 bytes that no statement
reads, from which the editor knows the file again:

    "SBP", 1, the kind (0 .SPR, 1 .TIL, 2 .PIC), the mode, the width in
    screen bytes, the height, how many pictures, and the colour of each of
    the sixteen pens (the INK numbers, 0 to 26)

A map is a byte for each cell, row after row, as DRAWMAP takes it, and then
six bytes: "SBA", 1, the columns and the rows.

As text, a sheet is

    mode 0
    size 8 8                    ' pixels across, lines down
    inks 0 26 6 24 18 2 20 8 15 13 3 9 1 25 16 23
    picture
    ..1111..                    ' a pen as a hexadecimal digit; . is pen 0
    .166661.
    ...

and a map is `map 20 10` followed by its rows, a number for each cell.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sbtext  # noqa: E402

SPRITES, TILES, PICTURES = 0, 1, 2
KINDS = {'.SPR': SPRITES, '.TIL': TILES, '.PIC': PICTURES}
ENDINGS = {kind: ending for ending, kind in KINDS.items()}
SHEET_TAIL = b'SBP\x01'
MAP_TAIL = b'SBA\x01'
TAIL = len(SHEET_TAIL) + 5 + 16
STORE = 4096                    # the editor's room for its pictures, each with its two sizes
MOST = 64                       # pictures in a sheet
WIDE, HIGH = 8, 24              # the largest picture, in screen bytes and lines
CELLS = 2000                    # the cells of the largest map
INKS = [0, 26, 6, 24, 18, 2, 20, 8, 15, 13, 3, 9, 1, 25, 16, 23]
PIXELS = {0: 2, 1: 4}           # pixels in a screen byte


class SheetError(Exception):
    pass


def pixel_bits(mode, index, pen):
    """The bits of pixel `index` of a screen byte, for a pen."""
    if mode == 0:
        return sum((pen >> pen_bit & 1) << (byte_bit - index)
                   for pen_bit, byte_bit in ((0, 7), (1, 3), (2, 5), (3, 1)))
    return (pen & 1) << (7 - index) | (pen >> 1 & 1) << (3 - index)


def pen_of(mode, index, value):
    """The pen of pixel `index` of a screen byte."""
    pens = 16 if mode == 0 else 4
    return next(pen for pen in range(pens)
                if pixel_bits(mode, index, pen) == value & pixel_bits(mode, index, pens - 1))


class Sheet:
    """pictures[n][y][x] is a pen. Every picture is `width` pixels across
    (a whole number of screen bytes) and `height` lines down."""

    def __init__(self, mode=0, width=16, height=16, inks=None, pictures=None):
        self.mode, self.width, self.height = mode, width, height
        self.inks = list(inks or INKS)
        self.pictures = pictures if pictures is not None else [self.empty()]

    def empty(self):
        return [[0] * self.width for _ in range(self.height)]

    @property
    def across(self):
        """The width in screen bytes."""
        return self.width // PIXELS[self.mode]

    def check(self):
        if self.mode not in PIXELS:
            raise SheetError('mode 0 or 1')
        if self.width % PIXELS[self.mode] or not 1 <= self.across <= WIDE:
            raise SheetError('the width is 1 to %d screen bytes: %d pixels at most in mode %d'
                             % (WIDE, WIDE * PIXELS[self.mode], self.mode))
        if not 1 <= self.height <= HIGH:
            raise SheetError('the height is 1 to %d lines' % HIGH)
        if not 1 <= len(self.pictures) <= MOST or len(self.pictures) * (2 + self.across * self.height) > STORE:
            raise SheetError('too many pictures: %d of this size at most'
                             % min(MOST, STORE // (2 + self.across * self.height)))
        if len(self.inks) != 16 or not all(0 <= ink <= 26 for ink in self.inks):
            raise SheetError('sixteen inks, each 0 to 26')
        pens = 16 if self.mode == 0 else 4
        for picture in self.pictures:
            if len(picture) != self.height or any(len(row) != self.width for row in picture):
                raise SheetError('every picture is %d by %d' % (self.width, self.height))
            if any(not 0 <= pen < pens for row in picture for pen in row):
                raise SheetError('mode %d has pens 0 to %d' % (self.mode, pens - 1))

    def rows(self, number):
        """A picture as screen bytes, row after row."""
        per = PIXELS[self.mode]
        return bytes(sum(pixel_bits(self.mode, i, row[x + i]) for i in range(per))
                     for row in self.pictures[number] for x in range(0, self.width, per))

    def keep(self, number):
        """For each screen byte of a picture: the bits of its holes."""
        per = PIXELS[self.mode]
        full = 15 if self.mode == 0 else 3
        return bytes(sum(pixel_bits(self.mode, i, full) for i in range(per) if not row[x + i])
                     for row in self.pictures[number] for x in range(0, self.width, per))

    def same(self, other):
        return (self.mode, self.width, self.height, self.inks, self.pictures) == \
            (other.mode, other.width, other.height, other.inks, other.pictures)


def sheet_file(sheet, kind):
    """The bytes of a file of the editor's."""
    sheet.check()
    data = bytearray()
    for number in range(len(sheet.pictures)):
        rows = sheet.rows(number)
        if kind != TILES:
            data += bytes([sheet.across, sheet.height])
        if kind == SPRITES:
            for keep, put in zip(sheet.keep(number), rows):
                data += bytes([keep, put])
        else:
            data += rows
    return bytes(data) + SHEET_TAIL + bytes([kind, sheet.mode, sheet.across, sheet.height,
                                             len(sheet.pictures)]) + bytes(sheet.inks)


def picture_size(kind, across, height):
    return (0 if kind == TILES else 2) + across * height * (2 if kind == SPRITES else 1)


def sheet_of(data):
    """-> the sheet of a file's bytes, and its kind."""
    tail = data[-TAIL:]
    if len(data) < TAIL or tail[:4] != SHEET_TAIL:
        raise SheetError('not a file of pictures')
    kind, mode, across, height, count = tail[4:9]
    if kind > PICTURES or mode not in PIXELS or not 1 <= across <= WIDE or not 1 <= height <= HIGH \
            or not 1 <= count <= MOST or count * (2 + across * height) > STORE \
            or len(data) != count * picture_size(kind, across, height) + TAIL \
            or any(ink > 26 for ink in tail[9:]):
        raise SheetError('not a file of pictures')
    sheet = Sheet(mode, across * PIXELS[mode], height, list(tail[9:]), [])
    at = 0
    for _ in range(count):
        if kind != TILES:
            if data[at] != across or data[at + 1] != height:
                raise SheetError('not a file of pictures')
            at += 2
        step = 2 if kind == SPRITES else 1
        picture = []
        for _ in range(height):
            row = []
            for _ in range(across):
                value = data[at + step - 1]
                at += step
                row += [pen_of(mode, i, value) for i in range(PIXELS[mode])]
            picture.append(row)
        sheet.pictures.append(picture)
    return sheet, kind


class Map:
    """cells[row][column] is the number of a tile."""

    def __init__(self, columns=20, rows=10, cells=None):
        self.columns, self.rows = columns, rows
        self.cells = cells if cells is not None else [[0] * columns for _ in range(rows)]

    def check(self):
        if not (1 <= self.columns <= 255 and 1 <= self.rows <= 255 and self.columns * self.rows <= CELLS):
            raise SheetError('a map is 1 to 255 columns and rows, and %d cells at most' % CELLS)
        if len(self.cells) != self.rows or any(len(row) != self.columns for row in self.cells):
            raise SheetError('the map is %d by %d' % (self.columns, self.rows))
        if any(not 0 <= cell <= 255 for row in self.cells for cell in row):
            raise SheetError('a cell is a tile, 0 to 255')


def map_file(land):
    land.check()
    return bytes(cell for row in land.cells for cell in row) + MAP_TAIL + bytes([land.columns, land.rows])


def map_of(data):
    tail = data[-6:]
    if len(data) < 6 or tail[:4] != MAP_TAIL:
        raise SheetError('not a map')
    columns, rows = tail[4:]
    if not columns or not rows or columns * rows > CELLS or len(data) != columns * rows + 6:
        raise SheetError('not a map')
    return Map(columns, rows, [list(data[row * columns:(row + 1) * columns]) for row in range(rows)])


# --- as text

DIGITS = '0123456789ABCDEF'


def from_text(text):
    """-> a Sheet or a Map."""
    sheet, land, picture = Sheet(pictures=[]), None, None
    for number, line in enumerate(text.splitlines(), 1):
        words = line.split("'")[0].split()
        if not words:
            continue
        try:
            if words[0] == 'map':
                land = Map(int(words[1]), int(words[2]), [])
            elif land is not None:
                land.cells.append([int(word) for word in words])
            elif words[0] == 'mode':
                sheet.mode = int(words[1])
            elif words[0] == 'size':
                sheet.width, sheet.height = int(words[1]), int(words[2])
            elif words[0] == 'inks':
                sheet.inks = [int(word) for word in words[1:]]
                sheet.inks += INKS[len(sheet.inks):]
            elif words[0] == 'picture':
                picture = []
                sheet.pictures.append(picture)
            elif picture is None:
                raise ValueError('"picture" comes before its rows')
            else:
                picture.append([0 if c == '.' else DIGITS.index(c.upper()) for c in words[0]])
        except (ValueError, IndexError) as error:
            raise SheetError('line %d: %s' % (number, error))
    try:
        (land or sheet).check()
    except KeyError:
        raise SheetError('mode 0 or 1')
    return land or sheet


def to_text(thing):
    if isinstance(thing, Map):
        return 'map %d %d\n' % (thing.columns, thing.rows) \
            + ''.join(' '.join('%2d' % cell for cell in row) + '\n' for row in thing.cells)
    lines = ['mode %d' % thing.mode, 'size %d %d' % (thing.width, thing.height),
             'inks ' + ' '.join(map(str, thing.inks))]
    for picture in thing.pictures:
        lines.append('picture')
        lines += [''.join(DIGITS[pen] if pen else '.' for pen in row) for row in picture]
    return '\n'.join(lines) + '\n'


# --- as an image, to look at on a PC

def colour(ink):
    """The red, green and blue of one of the CPC's 27 colours."""
    level = (0, 128, 255)
    return level[ink // 3 % 3], level[ink // 9], level[ink % 3]


def png(rows):
    """A PNG file of rows of (r, g, b)."""
    import struct
    import zlib

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    raw = b''.join(b'\0' + bytes(value for pixel in row for value in pixel) for row in rows)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', len(rows[0]), len(rows), 8, 2, 0, 0, 0)) \
        + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')


def image_of(sheet, land=None, zoom=2, gap=None):
    """The pictures of a sheet side by side, or a map drawn with them, as
    rows of (r, g, b). A pixel is as wide as it is on the CPC: in mode 0
    twice its height."""
    wide = (4 if sheet.mode == 0 else 2) * zoom // 2
    if land is None:
        gap = 2 if gap is None else gap
        cells = [list(range(len(sheet.pictures)))]
    else:
        gap = 0
        cells = land.cells
    edge = colour(13) if gap else None
    rows = []
    for line in cells:
        for y in range(sheet.height):
            row = []
            for number in line:
                picture = sheet.pictures[number] if number < len(sheet.pictures) else sheet.empty()
                for pen in picture[y]:
                    row += [colour(sheet.inks[pen])] * wide
                row += [edge] * gap
            rows += [row] * zoom
        if gap:
            rows += [[edge] * len(rows[0])] * gap
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                     usage='sbspr.py TEXT.TXT OUT.SPR|.TIL|.PIC|.MAP\n'
                                           '       sbspr.py --text FILE\n'
                                           '       sbspr.py TEXT.TXT OUT.PNG --png [SHEET.TXT]')
    parser.add_argument('source')
    parser.add_argument('out', nargs='?')
    parser.add_argument('--text', action='store_true', help='a file of the editor\'s as text')
    parser.add_argument('--png', metavar='SHEET.TXT', nargs='?', const='',
                        help='write OUT as a PNG image of the pictures of TEXT; with a sheet named here, '
                             'TEXT is a map and the image is the map drawn with that sheet')
    parser.add_argument('--zoom', type=int, default=4, help='how large the image is (default 4)')
    args = parser.parse_args()
    try:
        if args.png is not None:
            with open(args.source, encoding='latin-1') as f:
                thing = from_text(f.read())
            land = None
            if args.png:
                land = thing
                with open(args.png, encoding='latin-1') as f:
                    thing = from_text(f.read())
            with open(args.out, 'wb') as f:
                f.write(png(image_of(thing, land, args.zoom)))
            return 0
        if args.text:
            with open(args.source, 'rb') as f:
                data = f.read()
            if sbtext.has_header(data):
                data = data[128:]
            sys.stdout.write(to_text(map_of(data) if data[-6:-2] == MAP_TAIL else sheet_of(data)[0]))
            return 0
        if not args.out:
            parser.error('where does it go?')
        with open(args.source, encoding='latin-1') as f:
            thing = from_text(f.read())
        ending = os.path.splitext(args.out)[1].upper()
        if isinstance(thing, Map):
            if ending != '.MAP':
                raise SheetError('a map goes to a .MAP file')
            data = map_file(thing)
        elif ending in KINDS:
            data = sheet_file(thing, KINDS[ending])
        else:
            raise SheetError('pictures go to a .SPR, a .TIL or a .PIC file')
        name = os.path.basename(args.out).upper()
        with open(args.out, 'wb') as f:
            f.write(sbtext.header(name, 0x4000, len(data)) + data)
        return 0
    except (SheetError, OSError) as error:
        sys.stderr.write('sbspr: %s\n' % error)
        return 1


if __name__ == '__main__':
    sys.exit(main())
