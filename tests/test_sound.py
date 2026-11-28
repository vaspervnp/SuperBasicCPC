"""The sound: what goes to the chip, frame by frame.

In the Z80 emulator a frame passes at FRAME, and the routine the frame
interrupt calls on the CPC is called then.
"""
import os
import subprocess
import sys
import tempfile
import unittest

from common import ROOT, Computer, runtime_entries
import sbmusic
from sbcompiler import compile_source

START = [(7, 0x3F), (8, 0), (9, 0), (10, 0)]            # the runtime starting, and ending


def play(source):
    """-> [what was written to the chip in frame 1, in frame 2, ...]."""
    computer = Computer()
    marks = []
    computer.on_frame = lambda frame: marks.append(len(computer.sound))
    computer.run(compile_source(source, runtime_entries()).code)
    assert computer.sound[:4] == START and computer.sound[-4:] == START
    marks.append(len(computer.sound) - 4)
    return [computer.sound[a:b] for a, b in zip(marks, marks[1:])]


def frames(count):
    return 'for i = 1 to %d : frame : next\n' % count


class Sound(unittest.TestCase):
    def test_tones(self):
        writes = play('sound 1, 284, 12\nsound 2, &123, 15\nsound 3, 100, 31\n' + frames(1)
                      + 'sound 1, 0, 10\nsound 4, 100, 10\nsound 2, 80, 0\n' + frames(2))
        self.assertEqual(writes[0], [(0, 284 & 255), (1, 284 >> 8), (2, 0x23), (3, 1), (4, 100),
                                     (7, 0x38), (8, 12), (9, 15), (10, 15)])    # volume cut to 15
        self.assertEqual(writes[1], [(7, 0x3B), (8, 0), (9, 0)])    # no period, no volume: silence
        self.assertEqual(writes[2], [])

    def test_a_sound_for_some_frames(self):
        writes = play('sound 1, 200, 10, 3\nsound 2, 300, 9\n' + frames(6))
        self.assertEqual(writes[0], [(0, 200), (2, 300 & 255), (3, 1), (7, 0x3C), (8, 10), (9, 9)])
        self.assertEqual(writes[1:3], [[], []])
        self.assertEqual(writes[3], [(7, 0x3D), (8, 0)])    # after three frames; channel 2 goes on
        self.assertEqual(writes[4:], [[], []])

    def test_an_envelope(self):
        # Two frames up, four down to 8 of 15, three to silence.
        text = 'env 1, 2, 4, 8, 3\nsfx 1, @one\n' + frames(16) + 'end\n:one bytes &91, &8F, 46, 2, 0, 1, 255'
        volumes = [dict(frame).get(8) for frame in play(text)]
        self.assertEqual(volumes, [7, 15, 13, 11, 9, 8, None, None, None, None, None, None, 5, 2, 0, None])

    def test_an_envelope_at_a_lower_volume(self):
        text = 'env 2, 0, 3, 5, 0\nsfx 2, @one\n' + frames(5) + 'end\n:one bytes &92, &88, 46, 9, 255'
        volumes = [dict(frame).get(9) for frame in play(text)]
        self.assertEqual(volumes, [8, 6, 4, 3, None])       # 15, 11, 8, 5 of 15, at volume 8

    def test_notes(self):
        # Every C from the lowest, and the last note there is.
        text = 'sfx 1, @all\n' + frames(9) + 'end\n:all bytes &A3, 1, ' + ', '.join(
            '%d, 1' % note for note in (1, 13, 25, 37, 49, 61, 73, 85, 96)) + ', 255'
        periods = []
        now = 0
        for frame in play(text):
            for register, value in frame:
                if register == 0:
                    now = now & 0xF00 | value
                elif register == 1:
                    now = now & 0xFF | value << 8
            periods.append(now)
        self.assertEqual(periods, [1911, 956, 478, 239, 119, 60, 30, 15, 8])

    def test_a_slide_and_noise(self):
        text = ('sfx 3, @zap\n' + frames(7) + 'end\n'
                ':zap bytes &A3, 1, &A2, 8, 0, 61, 3, &A0, &85, &A2, 0, 0, 61, 2, &A0, 7, 61, 1, 255')
        writes = play(text)
        self.assertEqual(writes[0], [(4, 60), (7, 0x3B), (10, 12)])
        self.assertEqual(writes[1], [(4, 68)])
        self.assertEqual(writes[2], [(4, 76)])
        self.assertEqual(writes[3], [(6, 5), (7, 0x1F)])            # noise alone
        self.assertEqual(writes[4], [])
        self.assertEqual(writes[5], [(4, 60), (6, 7), (7, 0x1B)])   # noise and the tone
        self.assertEqual(writes[6], [(7, 0x3F), (10, 0)])

    def test_an_effect_over_the_music(self):
        text = ('music @tune\n' + frames(2) + 'sfx 1, @beep\n' + frames(4) + 'music 0\n' + frames(2)
                + 'end\n:tune words @a, 0, @c\n:a bytes &A3, 2, 37, 1, 39, 1, 254\n:c bytes 13, 40, 255\n'
                ':beep bytes &A3, 1, &8F, 61, 2, 255')
        writes = play(text)
        self.assertEqual(writes[0], [(0, 239), (4, 956 & 255), (5, 956 >> 8), (7, 0x3A), (8, 12), (10, 12)])
        self.assertEqual(writes[1], [])
        self.assertEqual(writes[2], [(0, 60), (8, 15)])     # the effect has the channel
        self.assertEqual(writes[3], [])
        self.assertEqual(writes[4], [(0, 239), (8, 12)])    # and the music has it back, where it now is
        self.assertEqual(writes[5], [])
        self.assertEqual(writes[6], [(7, 0x3F), (8, 0), (10, 0)])

    def test_a_tune_goes_round(self):
        text = 'music @tune\n' + frames(8) + 'end\n:tune words 0, @b, 0\n:b bytes &A3, 1, 37, 1, 49, 2, 0, 1, 254'
        low = [dict(frame).get(2) for frame in play(text)]
        self.assertEqual(low, [239, 119, None, None, 239, 119, None, None])

    def test_a_tune_whose_words_count_from_its_first_byte(self):
        """As a file has them (the tracker's: docs/TRACKER.md). A word below
        where a program can be is not an address: it is added to the tune's."""
        there = ('music @tune\n' + frames(8) + 'end\n:tune words @a, 0, @c\n'
                 ':a bytes &A3, 2, 37, 1, 39, 1, 254\n:c bytes 13, 40, 255')
        here = ('music @tune\n' + frames(8) + 'end\n:tune words 6, 0, 13\n'
                '  bytes &A3, 2, 37, 1, 39, 1, 254\n  bytes 13, 40, 255')
        self.assertEqual(play(here), play(there))
        self.assertEqual(play(here)[0], [(0, 239), (4, 956 & 255), (5, 956 >> 8), (7, 0x3A), (8, 12), (10, 12)])

    def test_an_envelope_that_a_stream_sets(self):
        """&A7 n, attack, decay, sustain, release is ENV, said by the tune."""
        by_env = 'env 1, 2, 4, 8, 3\nsfx 1, @one\n' + frames(16) + 'end\n:one bytes &91, &8F, 46, 2, 0, 1, 255'
        by_stream = 'sfx 1, @one\n' + frames(16) + 'end\n:one bytes &A7, 1, 2, 4, 8, 3, &91, &8F, 46, 2, 0, 1, 255'
        self.assertEqual(play(by_stream), play(by_env))
        volumes = [dict(frame).get(8) for frame in play(by_stream)]
        self.assertEqual(volumes, [7, 15, 13, 11, 9, 8, None, None, None, None, None, None, 5, 2, 0, None])
        # An envelope that is not one of the seven is left out, and the notes after it are played.
        wrong = 'sfx 1, @one\n' + frames(2) + 'end\n:one bytes &A7, 9, 1, 1, 1, 1, &A7, 0, 1, 1, 1, 1, &8C, 37, 1, 255'
        self.assertEqual(play(wrong)[0], [(0, 239), (7, 0x3E), (8, 12)])

    def test_streams_that_are_wrong_do_not_hang(self):
        play('sfx 1, @a : sfx 2, @b : sfx 3, @c : music @d\n' + frames(3)
             + 'end\n:a bytes 254\n:b bytes &8F, &8F, 254\n:c bytes 120\n:d words @a, @a, @a')

    def test_wrong_channels_and_envelopes(self):
        self.assertEqual(play('sound 0, 100, 10 : sfx 0, @a : sfx 4, @a : env 0, 9, 9, 9, 9 : env 8, 1, 1, 1, 1\n'
                              + frames(2) + 'end\n:a bytes 37, 1, 255'), [[], []])


class Tool(unittest.TestCase):
    def test_a_tune(self):
        pieces = sbmusic.convert("""
' a test
tune jig
tempo 2
a: o4 l8 v10 c d e4 | r8 > c16 c#16 < b-2.
b: o2 l4 @1 a a
effect zap
a: t1 v15 s-8 o6 c x3 r1 n0 s0 c2
""")
        self.assertEqual([piece[:3] for piece in pieces], [('jig', 'tune', False), ('zap', 'effect', True)])
        self.assertEqual(pieces[0][3]['a'], bytes([0xA3, 2, 0x8A, 37, 2, 39, 2, 41, 4, 0, 2,
                                                   49, 1, 50, 1, 47, 12, 0xFE]))
        self.assertEqual(pieces[0][3]['b'], bytes([0xA3, 2, 0x91, 22, 4, 22, 4, 0xFE]))
        self.assertEqual(pieces[1][3]['a'], bytes([0xA3, 1, 0x8F, 0xA2, 0xF8, 0xFF, 61, 4, 0xA0, 0x83,
                                                   0, 16, 0xA0, 0, 0xA2, 0, 0, 61, 8, 0xFF]))
        text = sbmusic.source(pieces)
        self.assertIn(':jig\n  words @jig_a, @jig_b, 0\n:jig_a\n  bytes &A3, &02, &8A', text)
        # What it writes compiles, and plays.
        writes = play('music @jig : sfx 3, @zap\n' + frames(4) + 'end\n' + text)
        self.assertEqual(writes[0][:4], [(0, 239), (2, 568 & 255), (3, 568 >> 8), (4, 60)])

    def test_wrong_texts(self):
        for text in ('a: c d e', 'tune', 'tune 9x', 'tune t\na: h', 'tune t\na: c3', 'tune t\na: c16.',
                     'tune t\na: o9 c', 'tune t\na: o8 b+', 'tune t\na: v16', 'tune t\na: r#',
                     'tune t', 'effect e\nb: c', 'tune t\ntempo 0', 'tune t\na: o1 < c', 'tune t\nd: c'):
            with self.subTest(text=text):
                with self.assertRaises(sbmusic.MusicError):
                    sbmusic.convert(text)

    def test_from_the_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'tune.txt')
            with open(path, 'w') as f:
                f.write('effect blip\na: o5 c16 g16\n')
            done = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'sbmusic.py'), path],
                                  capture_output=True, text=True)
            self.assertEqual(done.stdout, ':blip\n  bytes &31, &01, &38, &01, &FF\n')


PERIOD = {'C-1': 856, 'D-1': 762, 'E-1': 678, 'G-1': 570, 'A-1': 508, 'C-2': 428, 'D-2': 381, 'E-2': 339,
          'F-2': 320, 'G-2': 285, 'A-2': 254, 'C-3': 214, 'A#2': 240}


def tune(text, count):
    """A tune written as text, played for so many frames."""
    return play('music @t\n' + frames(count) + 'end\n' + sbmusic.source(sbmusic.convert(text)))


def tones(writes):
    """-> for each frame the period channel A was given, or None."""
    out, high = [], 0
    for written in writes:
        low = [value for register, value in written if register == 0]
        up = [value for register, value in written if register == 1]
        if up:
            high = up[-1]
        out.append(low[-1] | high << 8 if low else None)
    return out


class Effects(unittest.TestCase):
    """What a note does besides sounding: an arpeggio, a vibrato, the
    chip's own envelope."""

    def test_an_arpeggio_goes_round_three_notes(self):
        writes = tune('tune t\nonce\ntempo 3\na: p47 o4 c4 p0 c8\n', 20)
        c, e, g = 239, 190, 160
        self.assertEqual(tones(writes)[:13], [c, e, g] * 4 + [c])       # then the note itself, with no arpeggio
        self.assertEqual(tones(writes)[13:18], [None] * 5)
        self.assertEqual(writes[18], [(7, 63), (8, 0)])

    def test_an_arpeggio_starts_again_with_each_note_and_stops_at_the_top(self):
        writes = tune('tune t\nonce\ntempo 2\na: pc0 o4 c16 d16 o8 b16\n', 8)
        self.assertEqual(tones(writes)[:6], [239, 119, 213, 106, 8, None])       # an octave up; B8 has nothing above it

    def test_a_vibrato_goes_round_the_note(self):
        """Down in pitch, back, up, back: eight places, 32 over its speed
        frames to go round. As wide as a part of the period: here a 128th."""
        writes = tune('tune t\nonce\ntempo 4\na: w42 o2 c4 w0 c16\n', 22)
        note, wide = 956, 956 >> 7
        round_ = [note + wide // 2, note + wide, note + wide // 2, note,
                  note - wide // 2, note - wide, note - wide // 2, note]
        self.assertEqual(tones(writes)[:16], round_ * 2)
        self.assertEqual(tones(writes)[16:20], [None] * 4)              # the note with no vibrato: where it was

    def test_how_fast_and_how_wide(self):
        for fast, wide in ((1, 1), (2, 4), (8, 3), (15, 2)):
            writes = tune('tune t\nonce\ntempo 16\na: w%x%d o2 c1 c1\n' % (fast, wide), 64)
            heard, last = [], 956
            for tone in tones(writes):
                last = tone if tone is not None else last
                heard.append(last)
            most = 956 >> (9 - wide)
            self.assertEqual((max(heard) - 956, 956 - min(heard)), (most, most), (fast, wide))
            position, want = 0, []
            for _ in range(64):
                position = (position + fast) & 255
                place = position >> 2 & 7
                size = 0 if place & 3 == 0 else most if place & 3 == 2 else most // 2
                want.append(956 - size if place & 4 else 956 + size)
            self.assertEqual(heard, want, (fast, wide))

    def test_the_chips_own_envelope(self):
        """Its shape and period are given once; the volume register says
        that the envelope is to be used; the shape is written again with
        every note, which starts it again. A volume ends it."""
        writes = tune('tune t\nonce\ntempo 2\na: h10,400 o3 c8 c8 v9 c8 r8\n', 14)
        self.assertEqual(writes[0], [(0, 222), (1, 1), (7, 62), (8, 16), (11, 144), (12, 1), (13, 10)])
        self.assertEqual(writes[4], [(13, 10)])
        self.assertEqual(writes[8], [(8, 9)])
        self.assertEqual(writes[12], [(7, 63), (8, 0)])
        self.assertEqual([frame for number, frame in enumerate(writes) if number not in (0, 4, 8, 12)], [[]] * 10)

    def test_a_sound_and_an_effect_have_none_of_it(self):
        """SOUND after a tune with an arpeggio on the same voice of the
        effects, and an effect that follows one with a vibrato."""
        source = ('sfx 1, @one\n' + frames(4) + 'sound 1, 300, 10, 4\n' + frames(6)
                  + 'sfx 1, @two\n' + frames(4) + 'end\n'
                  + ':one\nbytes &A4, &47, &A5, &42, 37, 1, &FF\n:two\nbytes 37, 1, &FF\n')
        heard = tones(play(source))
        self.assertEqual(heard[4:10], [300, None, None, None, None, None])
        self.assertEqual([tone for tone in heard[10:] if tone], [239])

    def test_the_text(self):
        data = sbmusic.convert('effect e\na: p47 c p0 w42 c w0 wf1 c h0,65535 c h15,1 c\n')[0][3]['a']
        self.assertEqual(bytes(data), bytes([0xA4, 0x47, 37, 4, 0xA4, 0, 0xA5, 0x41, 37, 4, 0xA5, 0, 0xA5, 0xF0, 37, 4,
                                             0xA6, 0, 255, 255, 37, 4, 0xA6, 15, 1, 0, 37, 4, 0xFF]))
        for wrong in ('p4', 'w5', 'w05', 'w40', 'h16,1', 'h1,0', 'h1,65536', 'h1', 'pxy'):
            with self.assertRaises(sbmusic.MusicError, msg=wrong):
                sbmusic.convert('effect e\na: %s c\n' % wrong)


def module(patterns, order, title='test tune', samples=((b'lead', 48), (b'bass', 64), (b'snare', 40))):
    """The bytes of a module: patterns of {(row, channel): (note, sample, effect, value)}."""
    data = bytearray(title.encode().ljust(20, b'\0'))
    for number in range(31):
        name, volume = samples[number] if number < len(samples) else (b'', 0)
        data += name.ljust(22, b'\0') + bytes([0, 16, 0, volume, 0, 0, 0, 1])
    data += bytes([len(order), 127]) + bytes(order).ljust(128, b'\0') + b'M.K.'
    for pattern in patterns:
        for row in range(64):
            for channel in range(4):
                note, sample, effect, value = pattern.get((row, channel), (None, 0, 0, 0))
                period = PERIOD[note] if note else 0
                data += bytes([(sample & 0xF0) | period >> 8, period & 255, (sample & 15) << 4 | effect, value])
    return bytes(data)


class Tracker(unittest.TestCase):
    """tools/sbmod.py: the notes of a module, as a tune."""

    def song(self):
        first = {(0, 0): ('C-2', 1, 0xF, 3),        # three frames to a row
                 (2, 0): ('E-2', 1, 0, 0), (4, 0): ('G-2', 0, 0, 0), (8, 0): ('C-3', 1, 0xC, 32),
                 (10, 0): (None, 0, 0xC, 0),        # the end of that note
                 (0, 1): ('C-1', 2, 0, 0), (8, 1): ('G-1', 2, 0, 0),
                 (4, 2): ('C-2', 3, 0, 0), (12, 2): ('C-2', 3, 0, 0),
                 (0, 3): ('A-2', 1, 0, 0),          # the fourth channel is left out
                 (15, 1): (None, 0, 0xD, 0)}        # on to the next pattern
        second = {(0, 0): ('A-1', 1, 0, 0), (0, 1): ('A-1', 2, 0xF, 6), (3, 0): ('A#2', 1, 0, 0),
                  (7, 2): (None, 0, 0xB, 0)}        # and round again
        return module([first, second], [0, 1])

    def test_the_text(self):
        import sbmod
        text = sbmod.convert(self.song(), 'jig', sounds={2: ('@', 2), 3: ('x', 7)})
        lines = [line for line in text.split('\n') if line and not line.startswith("'")]
        self.assertEqual(lines[:2], ['tune jig', 'tempo 3'])
        self.assertEqual(lines[2], 'a: @1 v11 o4 c8 e8 g4 v7 o5 c8 r4. | t6 v11 o3 a8. o4 a#4 r16')
        self.assertEqual(lines[3], 'b: @2 v15 o3 c2 g2 | t6 a2')
        self.assertEqual(lines[4], 'c: r4 x7 v9 o4 c2 c4 | t6 r2')
        self.assertIn('sample 3 "snare": a drum, x7', text)
        self.assertIn('24 rows of its channels 1, 2, 3', text)

    def test_what_it_plays(self):
        """Through sbmusic.py and the runtime: the notes of the module at
        the frames the module has them."""
        import sbmod
        text = sbmod.convert(self.song(), 'jig', sounds={2: ('@', 2), 3: ('x', 7)})
        tune = sbmusic.source(sbmusic.convert(text))
        writes = play('music @jig\n' + frames(16 * 3 + 8 * 6 + 3) + 'end\n' + tune)
        tones = {}                                      # frame -> the period channel A was given
        for frame, written in enumerate(writes):
            low = [value for register, value in written if register == 0]
            high = [value for register, value in written if register == 1]
            if low:
                tones[frame] = low[-1] | (tones.get('high', 0) if not high else high[-1]) << 8
            if high:
                tones['high'] = high[-1]
        tones.pop('high', None)
        want = {0: 239, 6: 190, 12: 160, 24: 119,       # C4 E4 G4 at three frames a row, then C5
                48: 284, 66: 134,                       # A3, A#4 at six
                96: 239}                                # and round: C4 again
        self.assertEqual(tones, want)

    def test_an_arpeggio_and_a_vibrato_on_the_row_of_a_note(self):
        pattern = {(0, 0): ('C-2', 1, 0x0, 0x47), (4, 0): ('E-2', 1, 0x4, 0x82), (8, 0): ('G-2', 1, 0x4, 0x00),
                   (12, 0): ('C-3', 1, 0, 0), (14, 0): (None, 0, 0x0, 0x37),    # on a row with no note: left out
                   (16, 0): ('C-2', 1, 0x4, 0x8F), (63, 0): (None, 0, 0xB, 0)}
        import sbmod
        text = sbmod.convert(module([pattern], [0]), 'chord', channels=(1,))
        notes = text.split('a: ')[1].split()
        self.assertEqual(notes[:12], ['@1', 'v11', 'p47', 'o4', 'c4', 'p0', 'w42', 'e4', 'g4', 'w0', 'o5', 'c4'])
        self.assertIn('w44', notes)                             # as fast as before, as wide as the chip goes
        self.assertNotIn('p37', notes)
        tune_ = sbmusic.source(sbmusic.convert(text))
        heard = tones(play('env 1, 0, 0, 15, 0\nmusic @chord\n' + frames(40) + 'end\n' + tune_))
        self.assertEqual(heard[:3], [239, 190, 160])            # the chord of the first note, a frame each

    def test_options_and_wrong_files(self):
        import sbmod
        text = sbmod.convert(self.song(), 'jig', channels=(4, 2), octave=5, once=True)
        self.assertIn('once\n', text)
        self.assertIn('a: @1 v11 o5 a1 | t6 r2', text)
        self.assertIn('b: @1 v15 o4 c2 g2', text)
        self.assertNotIn('c:', text)
        sbmusic.convert(text)
        for data in (b'', b'x' * 2000, self.song()[:1500]):
            with self.assertRaises(sbmod.ModError):
                sbmod.convert(data, 'x')
        with self.assertRaises(sbmod.ModError):
            sbmod.convert(self.song(), 'x', channels=(5,))
        with self.assertRaises(sbmod.ModError):
            sbmod.convert(self.song(), 'x', octave=8)

    def test_from_the_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'My Tune.mod')
            with open(path, 'wb') as f:
                f.write(self.song())
            tool = os.path.join(ROOT, 'tools', 'sbmod.py')
            out = subprocess.run([sys.executable, tool, path, '--sample', '3=x7'], capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn('tune my_tune\n', out.stdout)
            self.assertIn('x7', out.stdout)
            bad = subprocess.run([sys.executable, tool, path, '--sample', '3'], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)


if __name__ == '__main__':
    unittest.main()
