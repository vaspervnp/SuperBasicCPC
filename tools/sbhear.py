#!/usr/bin/env python3
"""What a tune sounds like in Caprice32, without loudspeakers: the emulator's
sound goes to a file, the file becomes a WAV to listen to, and the notes in
it are measured against the tune's text.

    python3 tools/sbhear.py build/sbtrack.dsk --tune tracker/demo.txt --wav build/demo_tune.wav

runs RUN"PLAYMUS on the disc (a program that plays DEMO.MUS: tracker/playmus.sb)
for as long as the tune goes round twice, and says how many of the notes of
voices 1 and 2 were found at their pitch.

How: SDL writes what it is given to play into a file when SDL_AUDIODRIVER
is "disk"; Caprice32 runs at the speed of a CPC meanwhile (it must: the
sound is made in step with the clock). The file is 16-bit stereo at 44,100
Hz. On a CPC channel A is on the left, C on the right and B on both, so
left minus right has voice 1 without voice 2, and the low notes of left
plus right are voice 2's. A note is "found" when, of the twelve semitones,
the one it is has the most energy while it sounds (the Goertzel sum, at
each octave of the range).

This measures pitch and time. Whether a sound is pleasant is for ears.
"""
import argparse
import array
import math
import os
import subprocess
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sbmus  # noqa: E402

RATE = 44100
FRAME = RATE / 50.08                    # samples in a frame of the CPC's screen
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def record(disc, line, seconds, raw):
    """Caprice32 on the disc with the line typed, for so long; its sound in raw."""
    open(raw, 'wb').close()
    inside = ('export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=disk SDL_DISKAUDIOFILE=%s; '
              'timeout %d "$SNAP/usr/bin/cap32" --cfg_file="$SNAP_USER_DATA/etc/cap32.cfg" '
              '-O system.limit_speed=1 -O system.model=2 -O system.ram_size=128 -O video.scr_fps=0 '
              "-a '%s\n' %s" % (raw, seconds, line, os.path.abspath(disc)))
    subprocess.run(['snap', 'run', '--shell', 'caprice32.launcher', '-c', inside],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with open(raw, 'rb') as f:
        data = f.read()
    samples = array.array('h')
    samples.frombytes(data[:len(data) // 4 * 4])
    return samples[0::2], samples[1::2]


def first_sound(left, right):
    """The sample at which the silence ends."""
    window = 441
    for at in range(0, len(left) - window, window):
        both = left[at:at + window] + right[at:at + window]
        if max(both) - min(both) > 2000:
            return at
    raise SystemExit('nothing was heard')


def goertzel(samples, frequency):
    c = 2 * math.cos(2 * math.pi * frequency / RATE)
    mean = sum(samples) / len(samples)
    s1 = s2 = 0.0
    for x in samples:
        s1, s2 = x - mean + c * s1 - s2, s1
    return s1 * s1 + s2 * s2 - c * s1 * s2


def semitone(samples, low, high):
    """Which of the twelve has the most energy in MIDI notes low..high-1."""
    energy = [0.0] * 12
    for note in range(low, high):
        energy[note % 12] += goertzel(samples, 440 * 2 ** ((note - 69) / 12))
    return energy.index(max(energy))


def measure(tune, left, right, start):
    """-> (found, looked for) for the notes of voices 1 and 2 in one round."""
    apart = array.array('i', (a - b for a, b in zip(left, right)))
    both = array.array('i', (a + b for a, b in zip(left, right)))
    step = tune.speed * FRAME
    found = looked = 0
    wrong = []
    for channel, samples, low, high in ((0, apart, 57, 93), (1, both, 28, 52)):
        for at in range(tune.steps):
            note, sound = tune.notes[channel][at], tune.sounds[channel][at]
            if not 0 < note < sbmus.STOP or sound >= sbmus.KICK:
                continue
            length = 1
            while at + length < tune.steps and not tune.notes[channel][at + length]:
                length += 1
            a = int(start + at * step + step / 4)
            b = int(start + (at + min(length, 2)) * step - step / 4)
            if b > len(samples):
                break
            looked += 1
            # Note 1 is C-1 here, MIDI 24.
            if semitone(samples[a:b], low, high) == (note - 1) % 12:
                found += 1
            else:
                wrong.append('voice %d step %d %s' % (channel + 1, at + 1, sbmus.note_name(note)))
    return found, looked, wrong


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('disc')
    parser.add_argument('--line', default='run"playmus', help='what is typed (default: run"playmus)')
    parser.add_argument('--tune', help='the text of the tune that is played (tools/sbmus.py), to measure against')
    parser.add_argument('--wav', help='where the sound goes, from its first note on')
    parser.add_argument('--seconds', type=int, default=0, help='how long to listen (default: two rounds of the tune)')
    args = parser.parse_args()
    tune = None
    if args.tune:
        with open(args.tune, encoding='latin-1') as f:
            tune = sbmus.from_text(f.read())
    round_ = tune.steps * tune.speed / 50.08 if tune else 15
    seconds = args.seconds or int(2 * round_ + 12)              # the CPC starts, the disc turns
    raw = os.path.join(ROOT, 'build', 'tmp', 'sbhear.raw')      # the snap writes below $HOME only
    os.makedirs(os.path.dirname(raw), exist_ok=True)
    left, right = record(args.disc, args.line, seconds, raw)
    start = first_sound(left, right)
    print('%.1f seconds recorded; the first sound after %.1f' % (len(left) / RATE, start / RATE))
    if args.wav:
        with wave.open(args.wav, 'wb') as out:
            out.setnchannels(2)
            out.setsampwidth(2)
            out.setframerate(RATE)
            both = array.array('h', [0]) * (2 * (len(left) - start))
            both[0::2], both[1::2] = left[start:], right[start:]
            out.writeframes(both.tobytes())
        print('written:', args.wav)
    os.remove(raw)
    if tune:
        found, looked, wrong = measure(tune, left, right, start)
        print('%d of %d notes of voices 1 and 2 at their pitch' % (found, looked))
        for line in wrong:
            print('  not found:', line)
        return 0 if found == looked and looked else 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
