#!/usr/bin/env python3
"""A tune as the tracker saves it (tracker/tracker.sb, docs/TRACKER.md):
the file a SuperBasic program plays with

    load "TUNE.MUS", @room(0) : music @room(0)

and this is that file's format over again in Python, to the same bytes:
for the tests, for the tune on the tracker's disc, and to write a tune on
a PC as a grid of steps.

A tune is three channels of steps, sixteen to a bar. A step of a channel
is empty (what sounds goes on), a note with one of eight sounds, or a
stop. The file:

    three words   where the notes of channels 1, 2 and 3 start, counted
                  from the file's first byte (MUSIC takes that: SOUND.md)
    three streams the tempo first; in the first one the envelopes of the
                  seven sounds that have one; then notes, each with its
                  length in steps; then "from the start again"
    six bytes     "SBM", 1, the scale and the key the tune was written in

The text form, for writing one by hand:

    ' a comment
    speed 6                 frames to a step
    scale 0 key 0           what the tracker starts with (see SCALES, 0 = C)
    a: c4@1 . . . e4 . g4 . c5 . . . = . . .
    b: c2@4 . . . . . . . g2 . . . . . . .
    c: k . . . s . . . k . k . s . . .

a line for each channel of a bar, sixteen steps on it, and the next a:
starts the next bar. A step is . (empty), = (a stop), a note (c4, f#3),
k (the kick) or s (the snare); @n chooses the sound, 1 to 8, from there
on in that channel.

usage: sbmus.py TUNE.TXT TUNE.MUS       the text to the file (with the 128
                                        bytes AMSDOS has before a file)
       sbmus.py --text TUNE.MUS         the file as text
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sbtext

CHANNELS = 3
BAR = 16
BARS_MOST = 32
STOP = 255
ROOM = 8192                     # what the tracker has for a file: less than &2400, as the words must be

# A sound: its name, the three letters a step shows, its envelope (attack,
# decay, sustain, release; none for the first, which has the plain one),
# volume, noise, slide, arpeggio, vibrato. Its number is its envelope's.
SOUNDS = [
    ('Beep', 'Bep', None, 11, 0, 0, 0, 0),
    ('Piano', 'Pia', (0, 10, 5, 8), 13, 0, 0, 0, 0),
    ('Organ', 'Org', (2, 0, 15, 4), 11, 0, 0, 0, 0),
    ('Flute', 'Flu', (5, 3, 12, 10), 12, 0, 0, 0, 0x42),
    ('Bass', 'Bas', (0, 6, 9, 4), 15, 0, 0, 0, 0),
    ('Sparkle', 'Spk', (0, 8, 7, 10), 11, 0, 0, 0xC0, 0),
    ('Kick', 'Kick', (0, 6, 0, 0), 15, 0, 60, 0, 0),
    ('Snare', 'Snar', (0, 5, 0, 0), 13, 0x87, 0, 0, 0),
]
KICK, SNARE = 6, 7
DRUM_NOTE = 25                  # the note a drum is stored with

# A scale: its name, and the semitones above the key that belong to it.
SCALES = [
    ('Easy', (0, 2, 4, 7, 9)),
    ('Happy', (0, 2, 4, 5, 7, 9, 11)),
    ('Sad', (0, 2, 3, 5, 7, 8, 10)),
    ('Blues', (0, 3, 5, 7, 10)),
    ('Desert', (0, 1, 4, 5, 7, 8, 10)),
    ('All', tuple(range(12))),
]
NAMES = ['C-', 'C#', 'D-', 'D#', 'E-', 'F-', 'F#', 'G-', 'G#', 'A-', 'A#', 'B-']
TAIL = b'SBM\x01'


class TuneError(Exception):
    pass


class Tune:
    """notes[channel][step] is 0, a note (1 to 96) or STOP; sounds[channel][step]
    the sound of a note."""

    def __init__(self, bars=1, speed=6, scale=0, key=0):
        self.bars, self.speed, self.scale, self.key = bars, speed, scale, key
        self.notes = [[0] * (BAR * BARS_MOST) for _ in range(CHANNELS)]
        self.sounds = [[0] * (BAR * BARS_MOST) for _ in range(CHANNELS)]

    @property
    def steps(self):
        return self.bars * BAR

    def put(self, channel, step, note, sound=0):
        self.notes[channel][step], self.sounds[channel][step] = note, sound

    def same(self, other):
        return (self.bars, self.speed, self.scale, self.key) == (other.bars, other.speed, other.scale, other.key) \
            and all(self.notes[c][:self.steps] == other.notes[c][:self.steps] and
                    all(self.sounds[c][s] == other.sounds[c][s] for s in range(self.steps) if 0 < self.notes[c][s] < STOP)
                    for c in range(CHANNELS))


def sound_bytes(number, state):
    """What a stream has when a note has another sound than the one before:
    its envelope, and whatever else is not as it stands. state is the
    volume, noise, slide, arpeggio and vibrato as they stand (None: not
    known), and is changed."""
    _, _, _, volume, noise, slide, arp, vibrato = SOUNDS[number]
    out = [0x90 + number]
    if volume != state[0]:
        out.append(0x80 + volume)
    if noise != state[1]:
        out += [0xA0, noise]
    if slide != state[2]:
        out += [0xA2, slide & 255, slide >> 8]
    if arp != state[3]:
        out += [0xA4, arp]
    if vibrato != state[4]:
        out += [0xA5, vibrato]
    state[:] = [volume, noise, slide, arp, vibrato]
    return out


def lengths(steps):
    """A length in steps, as the lengths a stream can say: 255 at most each."""
    while steps > 255:
        yield 255
        steps -= 255
    yield steps


def stream(tune, channel, first=0):
    """The bytes of one channel, from the step first on."""
    out = [0xA3, tune.speed]
    if channel == 0:
        for number, sound in enumerate(SOUNDS):
            if sound[2]:
                out += [0xA7, number, *sound[2]]
    # A stream that goes round finds everything as its last note left it:
    # the first sound says all five, whatever they are.
    state, now = [None] * 5, -1
    step = first
    while step < tune.steps:
        end = step + 1
        while end < tune.steps and not tune.notes[channel][end]:
            end += 1
        note, pieces = tune.notes[channel][step], list(lengths(end - step))
        if 0 < note < STOP:
            if tune.sounds[channel][step] != now:
                now = tune.sounds[channel][step]
                out += sound_bytes(now, state)
            out += [note, pieces.pop(0)]
        for piece in pieces:
            out += [0, piece]
        step = end
    return bytes(out + [0xFE])


def to_file(tune, first=0):
    """The bytes of the file (without AMSDOS's header)."""
    streams = [stream(tune, channel, first) for channel in range(CHANNELS)]
    at, words = 2 * CHANNELS, b''
    for one in streams:
        words += at.to_bytes(2, 'little')
        at += len(one)
    data = words + b''.join(streams) + TAIL + bytes([tune.scale, tune.key])
    if len(data) > ROOM:
        raise TuneError('the tune is %d bytes: the tracker has room for %d' % (len(data), ROOM))
    return data


SKIP = {0xA0: 1, 0xA2: 2, 0xA3: 1, 0xA4: 1, 0xA5: 1, 0xA6: 3, 0xA7: 5}


def from_file(data):
    """The tune of a file's bytes, as the tracker reads it."""
    tune = Tune()
    most = 0
    if len(data) < 2 * CHANNELS:
        raise TuneError('not a tune')
    for channel in range(CHANNELS):
        at = int.from_bytes(data[2 * channel:2 * channel + 2], 'little')
        if not at:
            continue
        if not 2 * CHANNELS <= at < len(data):
            raise TuneError('not a tune')
        step, now, silent = 0, 0, True
        while at < len(data) and data[at] < 0xFE:
            code = data[at]
            at += 1
            if code <= 96:
                if at >= len(data):
                    raise TuneError('not a tune')
                if step >= BAR * BARS_MOST:
                    raise TuneError('the tune is longer than %d bars' % BARS_MOST)
                if code:
                    tune.put(channel, step, code, now)
                elif not silent:
                    tune.put(channel, step, STOP)
                silent = not code
                step += data[at]
                at += 1
            elif 0x90 <= code <= 0x97:
                now = code - 0x90
            elif code == 0xA3 and channel == 0:
                tune.speed = data[at]
                at += 1
            elif code in SKIP:
                at += SKIP[code]
            elif not 0x80 <= code <= 0x8F:
                raise TuneError('not a tune')
        if step > BAR * BARS_MOST:
            raise TuneError('the tune is longer than %d bars' % BARS_MOST)
        most = max(most, step)
    tune.bars = max(1, (most + BAR - 1) // BAR)
    tail = data.rfind(TAIL)
    if tail >= 0 and tail + len(TAIL) + 2 <= len(data):
        tune.scale = min(data[tail + len(TAIL)], len(SCALES) - 1)
        tune.key = data[tail + len(TAIL) + 1] % 12
    return tune


def note_name(note):
    return NAMES[(note - 1) % 12] + str((note - 1) // 12 + 1)


def cell(note, sound):
    """The seven characters the tracker shows for a step."""
    if not note:
        return '       '
    if note == STOP:
        return '===    '
    if sound >= KICK:
        return SOUNDS[sound][1].ljust(7)
    return '%s %s' % (note_name(note), SOUNDS[sound][1])


def from_text(text):
    tune = Tune(bars=0)
    now = [0] * CHANNELS
    for number, line in enumerate(text.splitlines(), 1):
        words = line.split("'")[0].split()
        if not words:
            continue
        try:
            if words[0] in ('speed', 'scale', 'key'):
                for name, value in zip(words[::2], words[1::2]):
                    if name not in ('speed', 'scale', 'key'):
                        raise ValueError(name)
                    setattr(tune, name, int(value))
                continue
            channel = 'abc'.index(words[0].rstrip(':'))
            if not words[0].endswith(':') or len(words) != BAR + 1:
                raise ValueError('a channel and sixteen steps')
            if channel == 0 or not tune.bars:
                tune.bars += 1
            if tune.bars > BARS_MOST:
                raise ValueError('more than %d bars' % BARS_MOST)
            for step, word in enumerate(words[1:], (tune.bars - 1) * BAR):
                word, _, sound = word.lower().partition('@')
                if sound:
                    now[channel] = int(sound) - 1
                    if not 0 <= now[channel] < len(SOUNDS):
                        raise ValueError('sound ' + sound)
                if word == '=':
                    tune.put(channel, step, STOP)
                elif word in ('k', 's'):
                    tune.put(channel, step, DRUM_NOTE, KICK if word == 'k' else SNARE)
                elif word != '.':
                    name, octave = word[:-1], int(word[-1])
                    semitone = [n.lower().rstrip('-') for n in NAMES].index(name)
                    note = 12 * (octave - 1) + semitone + 1
                    if not 1 <= note <= 96:
                        raise ValueError(word)
                    tune.put(channel, step, note, now[channel])
        except (ValueError, IndexError) as error:
            raise TuneError('line %d: %s' % (number, error))
    if not tune.bars:
        raise TuneError('no notes')
    if not (1 <= tune.speed <= 20 and 0 <= tune.scale < len(SCALES) and 0 <= tune.key < 12):
        raise TuneError('speed, scale or key out of range')
    return tune


def to_text(tune):
    out = ['speed %d' % tune.speed, 'scale %d key %d' % (tune.scale, tune.key)]
    for bar in range(tune.bars):
        out.append('')
        for channel in range(CHANNELS):
            words, now = [], None
            for step in range(bar * BAR, (bar + 1) * BAR):
                note, sound = tune.notes[channel][step], tune.sounds[channel][step]
                if not note:
                    words.append('.')
                elif note == STOP:
                    words.append('=')
                elif sound >= KICK:
                    words.append('k' if sound == KICK else 's')
                else:
                    word = note_name(note).replace('-', '').lower()
                    words.append(word if sound == now else '%s@%d' % (word, sound + 1))
                    now = sound
            out.append('%s: %s' % ('abc'[channel], ' '.join(words)))
    return '\n'.join(out) + '\n'


def main():
    args = sys.argv[1:]
    try:
        if len(args) == 2 and args[0] == '--text':
            with open(args[1], 'rb') as f:
                data = f.read()
            if sbtext.has_header(data):
                data = data[128:128 + int.from_bytes(data[24:26], 'little')]
            sys.stdout.write(to_text(from_file(data)))
        elif len(args) == 2:
            with open(args[0], encoding='latin-1') as f:
                data = to_file(from_text(f.read()))
            with open(args[1], 'wb') as f:
                f.write(sbtext.header(args[1], 0x4000, len(data)) + data)
        else:
            sys.exit(__doc__)
    except (OSError, TuneError) as error:
        sys.exit('sbmus: %s' % error)


if __name__ == '__main__':
    main()
