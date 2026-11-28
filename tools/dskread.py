#!/usr/bin/env python3
"""Read the files of a disc image: an Extended DSK of the DATA format.

usage: dskread.py file.dsk          its files, their sizes and what is free

As a module: files() for the blocks of each file, content() for what is in
one, free() for the blocks no file has.
"""
import sys

BLOCKS = 180                    # of 1K, on the 40 tracks of a real disc
DIRECTORY = 2                   # the blocks the directory takes


def where(image, track, sector):
    """-> (where a sector's entry is in its track's list, where its bytes are)."""
    base = 0x100 + sum(image[0x34 + t] * 256 for t in range(track))
    at = base + 0x100
    for index in range(image[base + 0x15]):
        entry = base + 0x18 + index * 8
        if image[entry + 2] == sector:
            return entry, at
        at += image[entry + 6] | image[entry + 7] << 8
    raise KeyError(sector)


def entries(image):
    """The directory's entries that belong to a file: 32 bytes each."""
    for sector in range(4):
        _, at = where(image, 0, 0xC1 + sector)
        for entry in range(at, at + 512, 32):
            if image[entry] < 16:
                yield image[entry:entry + 32]


def name_of(entry):
    name = bytes(c & 127 for c in entry[1:12]).decode()
    return name[:8].strip() + '.' + name[8:].strip()


def files(image):
    """-> {name: its blocks, in order}."""
    found = {}
    for x in entries(image):
        found.setdefault(name_of(x), []).extend((x[12], block) for block in x[16:32] if block)
    return {name: [block for _, block in sorted(blocks)] for name, blocks in found.items()}


def block(image, number):
    """The kilobyte of a block: two sectors."""
    out = b''
    for index in (2 * number, 2 * number + 1):
        _, at = where(image, index // 9, 0xC1 + index % 9)
        out += bytes(image[at:at + 512])
    return out


def content(image, name):
    """-> (the bytes of a file, where it loads, where it is entered).

    A file with AMSDOS's header has its length there; one without is as
    long as its records, or ends at the first #1A. The two addresses are
    None for a file without a header."""
    records = sum(x[15] for x in entries(image) if name_of(x) == name)
    data = b''.join(block(image, number) for number in files(image)[name])[:records * 128]
    header = data[:128]
    if len(header) == 128 and sum(header[:67]) == header[67] | header[68] << 8 and any(header):
        length = header[64] | header[65] << 8 | header[66] << 16
        return data[128:128 + length], header[21] | header[22] << 8, header[26] | header[27] << 8
    end = data.find(b'\x1a')
    return (data if end < 0 else data[:end + 1]), None, None


def free(image):
    """The blocks of a real disc that no file has."""
    used = {number for blocks in files(image).values() for number in blocks}
    return BLOCKS - DIRECTORY - len(used)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    with open(sys.argv[1], 'rb') as f:
        image = f.read()
    for name, blocks in files(image).items():
        data, load, entry = content(image, name)
        at = '' if load is None else '  loads at &%04X, entered at &%04X' % (load, entry)
        print('%-12s %6d bytes, %2dK on the disc%s' % (name, len(data), len(blocks), at))
    print('%dK free of %d' % (free(image), BLOCKS - DIRECTORY))


if __name__ == '__main__':
    main()
