#!/usr/bin/env python3
"""What the editor does when the disc says no, tried in Caprice32.

usage: trouble.py            (make trouble: after make ide)

Makes discs from build/sbide.dsk: one with a kilobyte free, two with a
sector that cannot be read (in a text, and in a binary file), one without
the compiler. Then the editor is given keys on each (the loader with a
script of keys, as make shot-ide), and a screenshot of every case goes to
build/shots/trouble/. AMSDOS asks "Retry, Ignore or Cancel?" of the real
keyboard: the key Caprice32 is made to hold while it waits answers it.

docs/MANUAL.md, section 10, says what was seen.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, 'build', 'trouble')
SHOTS = os.path.join(ROOT, 'build', 'shots', 'trouble')
SOURCE = os.path.join(ROOT, 'build', 'sbide.dsk')
BLOCKS = 180                    # of 1K, on a disc of the DATA format

# name, disc, the key held while waiting, how long, the keys
CASES = (
    ('read-text-cancel', 'badtext', 'c', 700, 'F3 "starcat.sb" RETURN'),
    ('read-text-then-save', 'badtext', 'c', 700, 'F3 "starcat.sb" RETURN DOWN F2'),
    ('read-text-ignore', 'badtext', 'i', 900, 'F3 "starcat.sb" RETURN C-DOWN'),
    ('full-save', 'full', 'c', 900, 'F3 "starcat.sb" RETURN F2 DEL*10 "x.sb" RETURN'),
    ('full-save-catalogue', 'full', 'c', 1100, 'F3 "starcat.sb" RETURN F2 DEL*10 "x.sb" RETURN F4'),
    ('full-build', 'full', 'c', 1300, 'F3 "starcat.sb" RETURN F9 "big" RETURN'),
    ('full-program-saves', 'full', 'c', 900, 'F3 "write.sb" RETURN F5'),
    ('incbin-bad-sector', 'badbinary', 'c', 900, 'F3 "take.sb" RETURN F5'),
    ('load-bad-sector', 'badbinary', 'c', 900, 'F3 "read.sb" RETURN F5'),
    ('empty-drive', 'plain', 'c', 700, 'F3 "b:x.sb" RETURN'),
    ('no-compiler', 'nocompiler', 'c', 400, ''),
)
TEXTS = (
    ('TAKE.SB', 'print "taken"\r\nend\r\n:big incbin "big.bin"\r\n'),
    ('READ.SB', 'dim byte t(3999)\r\nprint "before"\r\nload "big.bin", @t(0)\r\nprint "after"; t(1); t(2999)\r\n'),
    ('WRITE.SB', 'print "before"\r\nsave "screen.bin", &C000, 16000\r\nprint "after"\r\n'),
)


def run(*command, **more):
    return subprocess.run(command, capture_output=True, text=True, **more)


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


def files(image):
    """-> {name: its blocks, in order}, of a DATA disc as an Extended DSK."""
    found = {}
    for sector in range(4):
        _, at = where(image, 0, 0xC1 + sector)
        for entry in range(at, at + 512, 32):
            x = image[entry:entry + 32]
            if x[0] < 16:
                name = bytes(c & 127 for c in x[1:12]).decode()
                name = name[:8].strip() + '.' + name[8:].strip()
                found.setdefault(name, []).extend((x[12], block) for block in x[16:32] if block)
    return {name: [block for _, block in sorted(blocks)] for name, blocks in found.items()}


def read(path):
    with open(path, 'rb') as f:
        return bytearray(f.read())


def add(disc, path, at=None):
    """A file onto a disc: a text, or a binary file loaded and entered at AT."""
    kind = ['-t', '1', '-c', at, '-e', at] if at else ['-t', '0']
    run('iDSK', disc, '-i', path, *kind)


def disc(name, source):
    path = os.path.join(WORK, name + '.dsk')
    run('cp', source, path, check=True)
    return path


def fill(path, leave):
    """Files of nothing, until only so many blocks are free."""
    number = 0
    while True:
        free = BLOCKS - 2 - sum(len(blocks) for blocks in files(read(path)).values())
        if free <= leave:
            break
        filler = os.path.join(WORK, 'FILL%d.BIN' % number)
        with open(filler, 'wb') as f:
            f.write(bytes(min(16, free - leave) * 1024 - 200))
        add(path, filler, '4000')
        number += 1
    run(sys.executable, '-I', os.path.join(ROOT, 'tools', 'dsk_ext.py'), '--fit', path, check=True)


def spoil(path, name, which):
    """Block WHICH of a file cannot be read: its first sector has a data
    error in the two status bytes of the disc controller."""
    image = read(path)
    block = files(image)[name][which]
    track, sector = divmod(block * 2, 9)
    entry, _ = where(image, track, 0xC1 + sector)
    image[entry + 4], image[entry + 5] = 0x20, 0x20
    with open(path, 'wb') as f:
        f.write(image)


def discs():
    os.makedirs(WORK, exist_ok=True)
    plain = disc('plain', SOURCE)
    big = os.path.join(WORK, 'BIG.BIN')
    with open(big, 'wb') as f:
        f.write(bytes(i & 255 for i in range(3000)))
    add(plain, big, '4000')
    for name, text in TEXTS:
        path = os.path.join(WORK, name)
        with open(path, 'wb') as f:
            f.write(text.encode() + b'\x1a')
        add(plain, path)
    run(sys.executable, '-I', os.path.join(ROOT, 'tools', 'dsk_ext.py'), '--fit', plain, check=True)
    fill(disc('full', plain), 2)            # the loader with the keys takes one of the two
    spoil(disc('badtext', plain), 'STARCAT.SB', 3)
    spoil(disc('badbinary', plain), 'BIG.BIN', 1)
    run('iDSK', disc('nocompiler', plain), '-r', 'SBCP.BIN')


def case(name, on, key, wait, keys):
    folder = os.path.join(ROOT, 'build', 'ide', 'keys')
    os.makedirs(folder, exist_ok=True)
    script = run(sys.executable, os.path.join(ROOT, 'tools', 'idekeys.py'), keys + ' HOLD', check=True).stdout
    with open(os.path.join(folder, 'keys.inc'), 'w') as f:
        f.write(script)
    run('rasm', 'src/ide/loader.asm', '-I', 'src', '-eo', '-ob', 'build/ide/SBT.BIN', '-os', 'build/ide/sbt.sym',
        '-s', '-I', 'build/ide/keys', '-DKEY_SCRIPT=1', cwd=ROOT, check=True)
    tried = disc('run', os.path.join(WORK, on + '.dsk'))
    add(tried, os.path.join(ROOT, 'build', 'ide', 'SBT.BIN'), '8000')
    shots = os.path.join(SHOTS, name)
    run('rm', '-rf', shots)
    # Caprice32 does not leave by itself after the disc was written to: the time limit ends it.
    run('snap', 'run', '--shell', 'caprice32.launcher', '-c',
        "SB_KEY=%s SB_TIMEOUT=60 SB_DSK=%s SB_TYPE='run\"sbt' SB_SHOTS=%s bash %s %d"
        % (key, tried, shots, os.path.join(ROOT, 'tools', 'cap32_shot.sh'), wait))
    made = os.listdir(shots) if os.path.isdir(shots) else []
    if made:
        os.rename(os.path.join(shots, made[0]), os.path.join(SHOTS, name + '.png'))
        os.rmdir(shots)
    print('%-22s %s' % (name, os.path.join(SHOTS, name + '.png') if made else 'no screenshot'))


def main():
    if not os.path.exists(SOURCE):
        sys.exit('trouble: make ide first')
    os.makedirs(SHOTS, exist_ok=True)
    discs()
    for each in CASES:
        if len(sys.argv) < 2 or each[0] in sys.argv[1:]:
            case(*each)


if __name__ == '__main__':
    main()
