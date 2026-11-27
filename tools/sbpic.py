#!/usr/bin/env python3
"""Turn an image into a SuperBasic picture.

usage: sbpic.py IMAGE [-m MODE] [--masked] [--name LABEL] [--tiles W H]
                [--inks LIST] [-o OUT]

IMAGE is anything Pillow reads (PNG, GIF, BMP...). One image pixel is one
screen pixel of the mode (default 0), so a mode 0 sprite 16 pixels across
is drawn 16 pixels across, however wide those pixels are on a CPC.

What comes out is SuperBasic text, on the standard output or in OUT:

    :ship bytes 8, 16
    pixelsm 0, ".......11......."
    ...

for BLIT, BLITX (without --masked), BLITM and SPRITE (with it). With
--tiles W H the image is cut into tiles of W by H pixels, row by row, and
they come out one after the other with no sizes in front, as TILESET
wants them. If OUT ends in .bin the same bytes are written as a file for
INCBIN instead; a picture wider than 240 pixels can only go that way.

Pens. With --inks 0,26,24,6 pen 0 is firmware colour 0, pen 1 is colour
26 and so on, and every pixel takes the pen of the nearest of them.
Without it, every pixel is first taken to the nearest of the 27 colours
of the CPC; the colours found get pens in the order they appear, black
(if there is any) being pen 0; the INK statements for them are written
as the first line. A pixel that is more than half transparent is a hole
in a masked picture, and pen 0 in a plain one.

A width that is not a whole number of screen bytes is filled out at the
right, with holes or with pen 0.
"""
import argparse
import os
import sys

PIXELS_IN_BYTE = {0: 2, 1: 4, 2: 8}
PENS = {0: 16, 1: 4, 2: 2}
TEXT_WIDTH = 240                # pixels: the longest row a source line holds
HOLE = None


class PictureError(Exception):
    pass


def colour_rgb(colour):
    """Firmware colour 0 to 26 -> (r, g, b)."""
    level = (0, 128, 255)
    return level[colour // 3 % 3], level[colour // 9], level[colour % 3]


def nearest(rgb, colours):
    """The one of `colours` (firmware numbers) nearest to rgb."""
    def distance(colour):
        return sum((a - b) ** 2 for a, b in zip(rgb, colour_rgb(colour)))
    return min(colours, key=distance)


def pixel_bits(mode, index, pen):
    """The bits of pixel `index` of a screen byte, for a pen."""
    if mode == 0:
        return sum((pen >> pen_bit & 1) << (byte_bit - index)
                   for pen_bit, byte_bit in ((0, 7), (1, 3), (2, 5), (3, 1)))
    if mode == 1:
        return (pen & 1) << (7 - index) | (pen >> 1 & 1) << (3 - index)
    return (pen & 1) << (7 - index)


def read_image(path):
    """-> rows of (r, g, b, a)."""
    try:
        from PIL import Image
    except ImportError:
        raise PictureError('this needs Pillow: pip install Pillow')
    try:
        image = Image.open(path).convert('RGBA')
    except OSError as error:
        raise PictureError('cannot read %s: %s' % (path, error))
    width, height = image.size
    data = list(image.getdata())
    return [data[y * width:(y + 1) * width] for y in range(height)]


def to_pens(rows, mode, inks=None):
    """Rows of (r, g, b, a) -> (rows of pens, HOLE where transparent; the
    firmware colour of each pen)."""
    pens = PENS[mode]
    if inks is not None:
        if not 1 <= len(inks) <= pens:
            raise PictureError('mode %d has pens 0 to %d' % (mode, pens - 1))
        def pen_of(rgb):
            return inks.index(nearest(rgb, inks))
        found = list(inks)
    else:
        found = []
        seen = [nearest(pixel[:3], range(27)) for row in rows for pixel in row if pixel[3] >= 128]
        for colour in seen:
            if colour not in found:
                found.append(colour)
        if 0 in found:
            found.remove(0)
            found.insert(0, 0)
        if len(found) > pens:
            raise PictureError('%d colours, and mode %d has %d pens: use fewer, or --inks'
                               % (len(found), mode, pens))

        def pen_of(rgb):
            return found.index(nearest(rgb, range(27)))
    cache = {}
    result = []
    for row in rows:
        line = []
        for r, g, b, a in row:
            if a < 128:
                line.append(HOLE)
            else:
                if (r, g, b) not in cache:
                    cache[(r, g, b)] = pen_of((r, g, b))
                line.append(cache[(r, g, b)])
        result.append(line)
    return result, found


def padded(rows, mode):
    """Rows of pens, each filled out to a whole number of screen bytes."""
    per = PIXELS_IN_BYTE[mode]
    return [row + [HOLE] * (-len(row) % per) for row in rows]


def row_text(row):
    return ''.join('.' if pen is HOLE or pen == 0 else '%X' % pen for pen in row)


def row_bytes(row, mode, masked):
    per, pens = PIXELS_IN_BYTE[mode], PENS[mode]
    data = bytearray()
    for start in range(0, len(row), per):
        keep = put = 0
        for index, pen in enumerate(row[start:start + per]):
            if pen is HOLE:
                keep |= pixel_bits(mode, index, pens - 1 if masked else 0)
            else:
                put |= pixel_bits(mode, index, pen)
        data += bytes([keep, put]) if masked else bytes([put])
    return bytes(data)


def tiles_of(rows, mode, width, height):
    """Cut rows of pens into tiles of width by height pixels, row by row."""
    per = PIXELS_IN_BYTE[mode]
    if width % per:
        raise PictureError('a tile is a whole number of screen bytes across: %d pixels in mode %d'
                           % (per, mode))
    if not rows or len(rows) % height or len(rows[0]) % width:
        raise PictureError('the image is not a whole number of tiles of %d by %d' % (width, height))
    return [[row[x:x + width] for row in rows[y:y + height]]
            for y in range(0, len(rows), height) for x in range(0, len(rows[0]), width)]


def check_size(rows, mode):
    per = PIXELS_IN_BYTE[mode]
    if not rows or not rows[0]:
        raise PictureError('an empty image')
    if len(rows[0]) // per > 80 or len(rows) > 200:
        raise PictureError('a picture is at most the screen: %d by 200 pixels in mode %d'
                           % (80 * per, mode))


def as_text(rows, mode, masked=False, name='picture', tile=None, inks=None, source=''):
    """The SuperBasic text of a picture, or of tiles (tile = (width, height))."""
    rows = padded(rows, mode)
    statement = 'pixelsm' if masked else 'pixels'
    lines = []
    if source:
        lines.append("' %s: %d by %d pixels, mode %d" % (source, len(rows[0]), len(rows), mode))
    if inks:
        lines.append("' " + ' : '.join('ink %d,%d' % pair for pair in enumerate(inks)))
    if len(rows[0]) > TEXT_WIDTH and not tile:
        raise PictureError('wider than %d pixels: write a .bin file for INCBIN' % TEXT_WIDTH)
    if tile:
        lines.append(':%s' % name)
        for number, cut in enumerate(tiles_of(rows, mode, *tile)):
            lines.append("' tile %d" % number)
            lines += ['%s %d, "%s"' % (statement, mode, row_text(row)) for row in cut]
    else:
        check_size(rows, mode)
        lines.append(':%s bytes %d, %d' % (name, len(rows[0]) // PIXELS_IN_BYTE[mode], len(rows)))
        lines += ['%s %d, "%s"' % (statement, mode, row_text(row)) for row in rows]
    return '\n'.join(lines) + '\n'


def as_bytes(rows, mode, masked=False, tile=None):
    """The bytes of a picture, or of tiles, as the text would compile to."""
    rows = padded(rows, mode)
    if tile:
        return b''.join(row_bytes(row, mode, masked)
                        for cut in tiles_of(rows, mode, *tile) for row in cut)
    check_size(rows, mode)
    head = bytes([len(rows[0]) // PIXELS_IN_BYTE[mode], len(rows)])
    return head + b''.join(row_bytes(row, mode, masked) for row in rows)


def main(arguments=None):
    parser = argparse.ArgumentParser(description='Turn an image into a SuperBasic picture.')
    parser.add_argument('image')
    parser.add_argument('-m', '--mode', type=int, choices=(0, 1, 2), default=0)
    parser.add_argument('--masked', action='store_true', help='for BLITM and SPRITE')
    parser.add_argument('--name', help='the label (default: the name of the image)')
    parser.add_argument('--tiles', type=int, nargs=2, metavar=('W', 'H'),
                        help='cut into tiles of W by H pixels')
    parser.add_argument('--inks', help='the firmware colour of each pen, as 0,26,24')
    parser.add_argument('-o', '--output', help='a .sb file, or a .bin file for INCBIN')
    args = parser.parse_args(arguments)
    try:
        inks = None
        if args.inks:
            try:
                inks = [int(colour) for colour in args.inks.split(',')]
            except ValueError:
                raise PictureError('--inks takes numbers with commas between: 0,26,24')
            if any(not 0 <= colour <= 26 for colour in inks):
                raise PictureError('firmware colours are 0 to 26')
        rows, found = to_pens(read_image(args.image), args.mode, inks)
        base = os.path.splitext(os.path.basename(args.image))[0]
        name = args.name or ''.join(c if c.isalnum() else '_' for c in base).lower()
        if not name[:1].isalpha():
            name = 'p' + name                   # a label starts with a letter
        tile = tuple(args.tiles) if args.tiles else None
        if args.output and args.output.lower().endswith('.bin'):
            with open(args.output, 'wb') as f:
                f.write(as_bytes(rows, args.mode, args.masked, tile))
            print(' : '.join('ink %d,%d' % pair for pair in enumerate(found)))
        else:
            text = as_text(rows, args.mode, args.masked, name, tile, found,
                           os.path.basename(args.image))
            if args.output:
                with open(args.output, 'w', encoding='latin-1') as f:
                    f.write(text)
            else:
                sys.stdout.write(text)
    except PictureError as error:
        sys.exit('sbpic: %s' % error)


if __name__ == '__main__':
    main()
