#!/usr/bin/env python3
"""Tunes and sound effects written as text -> the bytes MUSIC and SFX play,
as SuperBasic source (docs/SOUND.md).

usage: sbmusic.py tune.txt > tune.sb

The text is lines:

    ' a comment
    tune name       a tune of up to three channels follows; it plays round
    once            ...or, with this, to its end only
    tempo 6         frames in a sixteenth, for all the channels that follow
                    (6 without it: 125 quarter notes a minute)
    effect name     a sound effect follows: one stream, played once
    a: notes        notes for channel A of the tune (b:, c:), or for the
                    effect (a:); more lines of a channel go on from the last

Notes, with spaces wherever wanted:

    c d e f g a b   a note; c# or c+ a semitone up, c- one down
    r               a rest
    c4 c8. r2       with its length: 1 a whole note, 2, 4, 8, 16; a dot
                    makes it half as long again
    l8              the length of the notes that say none (at first 4)
    o4  > <         the octave, 1 to 8 (at first 4: its A is 440 Hz); up; down
    v12             the volume, 0 to 15
    @2              the envelope, 0 to 7 (ENV sets them)
    n5  n0          noise of period 1 to 31 with the tone; none
    x5              noise alone
    s-4  s0         the period changes by so much every frame; no longer
    p47  p0         an arpeggio: the note, 4 semitones up, 7 up, a frame
                    each, round and round (two digits, 0 to f); none
    w42  w0         a vibrato: how fast (1 to f: 4 is six times a second)
                    and how wide (1 to 4); none
    h10,400         the chip's own envelope gives the volume: its shape
                    (0 to 15) and its period (1 to 65535). It starts again
                    with every note. A volume (v12) ends it
    t6              frames in a sixteenth, from here on in this channel
    |               nothing: for the eye
"""
import re
import sys

STEPS = {1: 16, 2: 8, 4: 4, 8: 2, 16: 1}
SEMITONE = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}
TOKEN = re.compile(r'\s*(?:([a-gr])([#+-]?)(\d*)(\.?)|([lov@nxt])(\d+)|s([+-]?\d+)|([<>|])'
                   r'|p([0-9a-f]{1,2})|w([0-9a-f]{1,2})|h(\d+),(\d+))')


class MusicError(Exception):
    pass


class Channel:
    def __init__(self, tempo=None):
        self.data = bytearray([0xA3, tempo] if tempo else [])
        self.octave, self.length = 4, 4

    def steps(self, number, dot, where):
        number = int(number) if number else self.length
        if number not in STEPS:
            raise MusicError('%s: no such length: %d' % (where, number))
        steps = STEPS[number]
        if dot:
            if steps % 2:
                raise MusicError('%s: a sixteenth cannot have a dot' % where)
            steps += steps // 2
        return steps

    def add(self, text, where):
        at = 0
        text = text.lower().rstrip()
        while at < len(text):
            match = TOKEN.match(text, at)
            if not match:
                raise MusicError('%s: cannot read: %s' % (where, text[at:].strip()[:12]))
            at = match.end()
            note, shift, number, dot, command, value, slide, sign, chord, wobble, shape, period = match.groups()
            if note == 'r':
                if shift:
                    raise MusicError('%s: a rest is neither sharp nor flat' % where)
                self.data += bytes([0, self.steps(number, dot, where)])
            elif note:
                pitch = (self.octave - 1) * 12 + SEMITONE[note] + {'': 0, '-': -1}.get(shift, 1) + 1
                if not 1 <= pitch <= 96:
                    raise MusicError('%s: a note outside the eight octaves' % where)
                self.data += bytes([pitch, self.steps(number, dot, where)])
            elif command:
                value = int(value)
                low, high, code = {'l': (1, 16, None), 'o': (1, 8, None), 'v': (0, 15, 0x80),
                                   '@': (0, 7, 0x90), 'n': (0, 31, 0xA0), 'x': (1, 31, 0xA0),
                                   't': (1, 255, 0xA3)}[command]
                if not low <= value <= high:
                    raise MusicError('%s: %s%d: from %d to %d' % (where, command, value, low, high))
                if command == 'l':
                    self.steps(value, '', where)
                    self.length = value
                elif command == 'o':
                    self.octave = value
                elif command in 'v@':
                    self.data.append(code + value)
                elif command == 'x':
                    self.data += bytes([code, 0x80 + value])
                else:
                    self.data += bytes([code, value])
            elif slide is not None:
                value = int(slide)
                if not -2048 <= value <= 2047:
                    raise MusicError('%s: a slide from -2048 to 2047' % where)
                self.data += bytes([0xA2, value & 255, (value >> 8) & 255])
            elif chord is not None:
                if len(chord) == 1 and chord != '0':
                    raise MusicError('%s: an arpeggio has two digits: p47' % where)
                self.data += bytes([0xA4, int(chord, 16)])
            elif wobble is not None:
                if wobble in ('0', '00'):
                    self.data += bytes([0xA5, 0])
                else:
                    fast, wide = (int(digit, 16) for digit in wobble.rjust(2, '0'))
                    if not fast or not 1 <= wide <= 4:
                        raise MusicError('%s: a vibrato is how fast, 1 to f, and how wide, 1 to 4: w42' % where)
                    self.data += bytes([0xA5, fast << 4 | wide - 1])
            elif shape is not None:
                shape, period = int(shape), int(period)
                if shape > 15 or not 1 <= period <= 65535:
                    raise MusicError('%s: an envelope of the chip: a shape from 0 to 15, a period from 1 to 65535'
                                     % where)
                self.data += bytes([0xA6, shape, period & 255, period >> 8])
            elif sign in '<>':
                self.octave += 1 if sign == '>' else -1
                if not 1 <= self.octave <= 8:
                    raise MusicError('%s: an octave from 1 to 8' % where)


def convert(text):
    """-> [(name, kind, once, {'a': bytes, ...})], kind 'tune' or 'effect'."""
    pieces = []
    for number, line in enumerate(text.splitlines(), 1):
        where = 'line %d' % number
        line = line.split("'")[0].strip()
        if not line:
            continue
        words = line.split()
        if words[0].lower() in ('tune', 'effect'):
            if len(words) != 2 or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', words[1]):
                raise MusicError('%s: %s and a name' % (where, words[0].lower()))
            pieces.append([words[1], words[0].lower(), words[0].lower() == 'effect', {}, None])
        elif not pieces:
            raise MusicError('%s: first "tune name" or "effect name"' % where)
        elif line.lower() == 'once':
            pieces[-1][2] = True
        elif words[0].lower() == 'tempo':
            if len(words) != 2 or not words[1].isdigit() or not 1 <= int(words[1]) <= 255:
                raise MusicError('%s: tempo and a number from 1 to 255' % where)
            pieces[-1][4] = int(words[1])
        elif line[:2].lower() in ('a:', 'b:', 'c:'):
            channel = line[0].lower()
            if pieces[-1][1] == 'effect' and channel != 'a':
                raise MusicError('%s: an effect has only a:' % where)
            if channel not in pieces[-1][3]:
                pieces[-1][3][channel] = Channel(pieces[-1][4])
            pieces[-1][3][channel].add(line[2:], where)
        else:
            raise MusicError('%s: cannot read: %s' % (where, line[:12]))
    result = []
    for name, kind, once, channels, _ in pieces:
        if not channels:
            raise MusicError('%s %s has no notes' % (kind, name))
        end = 0xFF if once else 0xFE
        result.append((name, kind, once,
                       {key: bytes(channel.data) + bytes([end]) for key, channel in channels.items()}))
    return result


def source(pieces):
    """SuperBasic lines: labels, WORDS and BYTES."""
    lines = []

    def stream(label, data):
        lines.append(':' + label)
        for at in range(0, len(data), 12):
            lines.append('  bytes ' + ', '.join('&%02X' % b for b in data[at:at + 12]))

    for name, kind, once, channels in pieces:
        if kind == 'effect':
            stream(name, channels['a'])
            continue
        lines.append(':' + name)
        lines.append('  words ' + ', '.join('@%s_%s' % (name, key) if key in channels else '0'
                                              for key in 'abc'))
        for key in sorted(channels):
            stream('%s_%s' % (name, key), channels[key])
    return '\n'.join(lines) + '\n'


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        with open(sys.argv[1], encoding='latin-1') as f:
            sys.stdout.write(source(convert(f.read())))
    except (OSError, MusicError) as error:
        sys.exit('sbmusic: %s' % error)


if __name__ == '__main__':
    main()
