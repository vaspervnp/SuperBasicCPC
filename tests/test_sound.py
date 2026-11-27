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


if __name__ == '__main__':
    unittest.main()
