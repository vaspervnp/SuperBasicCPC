#!/usr/bin/env python3
"""A tune made in a tracker -> the text tools/sbmusic.py reads.

usage: sbmod.py SONG.MOD [options] > song.txt
       sbmusic.py song.txt > song.sb

SONG.MOD is a module of four channels with 31 samples, as ProTracker
wrote them on the Amiga and as today's trackers still save them
(OpenMPT, MilkyTracker: "save as .mod"). Three of its channels become the
three channels of a SuperBasic tune.

options:
  --name NAME           the name of the tune (the file's, without one)
  --channels 1,2,3      which channels of the module to take, in order: a, b, c
  --octave N            the octave its C-2 becomes (4: the C below the A of 440 Hz)
  --sample 3=@2         sample 3 plays with envelope 2 (every sample: @1 without this)
  --sample 5=x7         sample 5 is a drum: noise alone, of period 7
  --once                the tune ends; without it, it goes round

What is taken, and what is not:

- the notes, where they start and how long it is to the next thing in
  their channel. A row is a sixteenth. A note is written at the longest
  length the language has that fits, and what is left of its time is a
  rest: how a note dies away is the envelope's business here, not the
  sample's;
- the speed (F01 to F1F: frames in a row) and the tempo (F20 and up: 125
  is a frame for a tick), together as the frames in a sixteenth, rounded;
- the order of the patterns, with the jumps (B) and the breaks (D); the
  song is followed until it ends or comes to a row it has played;
- the volume: of the sample, or what C sets, as 0 to 15. A C00 with no
  note is the end of the note;
- an arpeggio (0xy) and a vibrato (4xy) that stand on the row of a note,
  for as long as that note lasts. The vibrato is as fast as the module's;
  how wide it is can only be near it, because the chip's is a part of the
  note's period: depth 1 is the narrowest of four, 2 and 3 the second, 4
  to 6 the third, more the widest;
- nothing else. The samples themselves cannot be played by the chip: a
  sample is an envelope, or a drum. An effect on a row with no note,
  slides, and all the other effects are left out.
"""
import math
import os
import re
import sys

ROWS = 64
LENGTHS = [(24, '1.'), (16, '1'), (12, '2.'), (8, '2'), (6, '4.'), (4, '4'), (3, '8.'), (2, '8'), (1, '16')]
NAMES = ['c', 'c#', 'd', 'd#', 'e', 'f', 'f#', 'g', 'g#', 'a', 'a#', 'b']
C_1 = 856                               # the period of the lowest C of a module


class ModError(Exception):
    pass


class Module:
    def __init__(self, data):
        if len(data) < 1084:
            raise ModError('too short to be a module')
        tag = data[1080:1084]
        if tag in (b'M.K.', b'M!K!', b'FLT4', b'4CHN'):
            self.channels = 4
        elif tag[1:] == b'CHN' and tag[:1].isdigit():
            self.channels = int(tag[:1])
        else:
            raise ModError('not a module of 31 samples (no M.K. in it)')
        self.title = data[:20].split(b'\0')[0].decode('latin-1').strip()
        self.samples = []               # (name, volume)
        for number in range(31):
            head = data[20 + number * 30:50 + number * 30]
            self.samples.append((head[:22].split(b'\0')[0].decode('latin-1').strip(), min(head[25], 64)))
        self.length = data[950]
        self.order = list(data[952:952 + 128])
        if not 1 <= self.length <= 128:
            raise ModError('a song of %d positions' % self.length)
        size = ROWS * self.channels * 4
        patterns = max(self.order) + 1
        if len(data) < 1084 + patterns * size:
            raise ModError('the file ends before its patterns do')
        self.patterns = [data[1084 + n * size:1084 + (n + 1) * size] for n in range(patterns)]

    def cell(self, pattern, row, channel):
        """-> period, sample, effect, parameter"""
        at = (row * self.channels + channel) * 4
        b = self.patterns[pattern][at:at + 4]
        return (b[0] & 15) << 8 | b[1], (b[0] & 0xF0) | b[2] >> 4, b[2] & 15, b[3]

    def rows(self):
        """The song as it is played: for each row, the frames it takes and
        its cells."""
        speed, tempo = 6, 125
        position = row = 0
        seen, out = set(), []
        while position < self.length and (position, row) not in seen:
            seen.add((position, row))
            pattern = self.order[position]
            cells = [self.cell(pattern, row, channel) for channel in range(self.channels)]
            jump = to_row = None
            for _, _, effect, value in cells:
                if effect == 0xF and value:
                    if value < 32:
                        speed = value
                    else:
                        tempo = value
                elif effect == 0xB:
                    jump = value
                elif effect == 0xD:
                    to_row = min((value >> 4) * 10 + (value & 15), ROWS - 1)
            out.append((max(1, min(255, round(speed * 125 / tempo))), cells))
            if jump is not None:
                position, row = jump, to_row or 0
            elif to_row is not None:
                position, row = position + 1, to_row
            else:
                row += 1
                if row == ROWS:
                    position, row = position + 1, 0
        return out


def note_of(period, octave):
    """-> the octave and the semitone of a period."""
    semitones = round(12 * math.log2(C_1 / period)) + (octave - 1) * 12
    return semitones // 12, semitones % 12


def convert(data, name, channels=(1, 2, 3), octave=4, sounds=None, once=False):
    """The bytes of a module -> the text of the tune."""
    module = Module(data)
    sounds = sounds or {}
    rows = module.rows()
    if not rows:
        raise ModError('a song with no rows')
    for channel in channels:
        if not 1 <= channel <= module.channels:
            raise ModError('the module has channels 1 to %d' % module.channels)
    used = sorted({cell[1] for _, cells in rows for n, cell in enumerate(cells)
                   if n + 1 in channels and cell[0] and cell[1]})
    lines = ["' %s, from a module%s: %d rows of its channels %s."
             % (name, ' called "%s"' % module.title if module.title else '', len(rows),
                ', '.join(str(channel) for channel in channels))]
    for sample in used:
        kind, value = sounds.get(sample, ('@', 1))
        lines.append("'   sample %d%s: %s" % (sample, ' "%s"' % module.samples[sample - 1][0]
                                                if module.samples[sample - 1][0] else '',
                                                'a drum, x%d' % value if kind == 'x' else 'envelope %d' % value))
    lines.append('tune ' + name)
    if once:
        lines.append('once')
    lines.append('tempo %d' % rows[0][0])
    for letter, channel in zip('abc', channels):
        lines += stream(module, rows, channel - 1, letter, octave, sounds)
    return '\n'.join(lines) + '\n'


def stream(module, rows, channel, letter, octave, sounds):
    """The lines of one channel."""
    # What starts at each row: a note (octave, semitone, sample, volume),
    # 'off', or nothing.
    starts, sample, fast, deep = [], 0, 0, 0
    for _, cells in rows:
        period, new, effect, value = cells[channel]
        sample = new or sample
        if period:
            if new or effect == 0xC:
                volume = value if effect == 0xC else module.samples[new - 1][1]
            else:
                volume = None           # as it was
            chord = '%02x' % value if effect == 0 and value else '0'
            wobble = '0'
            if effect == 4:             # a nibble that is 0 means: as the last vibrato had it
                fast, deep = value >> 4 or fast, value & 15 or deep
                if fast and deep:
                    wide = 1 if deep <= 1 else 2 if deep <= 3 else 3 if deep <= 6 else 4
                    wobble = '%x%d' % (max(1, fast // 2), wide)
            starts.append((note_of(period, octave), sample, volume, chord, wobble))
        elif effect == 0xC and value == 0:
            starts.append('off')
        else:
            starts.append(None)
    out, line, state = [], [], dict(tempo=rows[0][0], octave=None, sound=None, volume=None, drum=False,
                                    chord='0', wobble='0')

    def length(row, sounding):
        """The rows from this one to the next thing in the channel."""
        end = row + 1
        while end < len(rows) and starts[end] is None and rows[end][0] == rows[row][0] and end % ROWS:
            end += 1
        return end - row

    row = 0
    while row < len(rows):
        if row and row % ROWS == 0:
            out.append('%s: %s' % (letter, ' '.join(line)))
            line = []
        elif row and row % 16 == 0:
            line.append('|')
        if rows[row][0] != state['tempo']:
            state['tempo'] = rows[row][0]
            line.append('t%d' % state['tempo'])
        start = starts[row]
        gap = length(row, start)
        if start in (None, 'off'):
            what = 'r'
        else:
            (at, semitone), sample, volume, chord, wobble = start
            if not 1 <= at <= 8:
                raise ModError('a note outside the eight octaves: give --octave another number')
            kind, value = sounds.get(sample, ('@', 1))
            if (kind, value) != state['sound']:
                state['sound'] = (kind, value)
                if kind == 'x':
                    line.append('x%d' % value)
                    state['drum'] = True
                else:
                    if state['drum']:
                        line.append('n0')
                        state['drum'] = False
                    line.append('@%d' % value)
            if volume is not None and volume * 15 // 64 != state['volume']:
                state['volume'] = volume * 15 // 64
                line.append('v%d' % state['volume'])
            if chord != state['chord']:
                state['chord'] = chord
                line.append('p' + chord)
            if wobble != state['wobble']:
                state['wobble'] = wobble
                line.append('w' + wobble)
            if at != state['octave']:
                state['octave'] = at
                line.append('o%d' % at)
            what = NAMES[semitone]
        for rows_long, written in LENGTHS:
            if rows_long <= gap:
                line.append(what + written)
                gap -= rows_long
                row += rows_long
                break
        while gap:                      # the rest of its time: silence
            for rows_long, written in LENGTHS:
                if rows_long <= gap:
                    line.append('r' + written)
                    gap -= rows_long
                    row += rows_long
                    break
    out.append('%s: %s' % (letter, ' '.join(line)))
    return out


def main():
    arguments = sys.argv[1:]
    if not arguments or arguments[0].startswith('-'):
        sys.exit(__doc__)
    path, options = arguments[0], arguments[1:]
    name = re.sub(r'[^A-Za-z0-9_]', '_', os.path.splitext(os.path.basename(path))[0]).lower()
    if not name[:1].isalpha():
        name = 'tune_' + name
    channels, octave, sounds, once = (1, 2, 3), 4, {}, False
    try:
        while options:
            option = options.pop(0)
            if option == '--once':
                once = True
            elif option == '--name':
                name = options.pop(0)
            elif option == '--channels':
                channels = tuple(int(n) for n in options.pop(0).split(','))
                if not 1 <= len(channels) <= 3:
                    raise ValueError
            elif option == '--octave':
                octave = int(options.pop(0))
            elif option == '--sample':
                sample, how = options.pop(0).split('=')
                if how[:1] not in '@x' or not 1 <= int(sample) <= 31:
                    raise ValueError
                sounds[int(sample)] = (how[0], int(how[1:]))
            else:
                raise ValueError
    except (ValueError, IndexError):
        sys.exit(__doc__)
    try:
        with open(path, 'rb') as f:
            sys.stdout.write(convert(f.read(), name, channels, octave, sounds, once))
    except (OSError, ModError) as error:
        sys.exit('sbmod: %s' % error)


if __name__ == '__main__':
    main()
