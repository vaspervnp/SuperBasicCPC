"""The tracker (tracker/tracker.sb, docs/TRACKER.md), its file (tools/sbmus.py)
and its disc (build/sbtrack.dsk).

The tracker runs in the Z80 emulator and is given keys (tests/tracker.py).
What it saves is held to tools/sbmus.py byte for byte, and what it plays to
what MUSIC plays of the file it saves.
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest

from common import ROOT, Computer, runtime_entries
from tracker import (BAR_ON, COPY, DEL, DOWN, ESC, FIRST_BAR, LAST_BAR, LEFT, RETURN, SPACE, TAB, UP,
                     Tracker, frames)
import dskread
import sbmus
import sbtext
import sbtokens
from sbcompiler import compile_source
from test_sound import play

BUILD = os.path.join(ROOT, 'build')
C4 = 37                                 # the note the key A gives as the tracker starts
PIANO, BASS, KICK, SNARE = 1, 4, 6, 7


def read(*path):
    with open(os.path.join(ROOT, *path), 'rb') as f:
        return f.read()


def demo():
    return sbmus.from_text(read('tracker', 'demo.txt').decode('latin-1'))


def typed(*keys, files=None):
    tracker = Tracker(files)
    tracker.type(*keys)
    return tracker


def scale_notes(scale, key=0, count=9, base=C4):
    steps = sbmus.SCALES[scale][1]
    return [base + key + steps[i % len(steps)] + 12 * (i // len(steps)) for i in range(count)]


class Keys(unittest.TestCase):
    def test_the_middle_row_is_the_scale_from_its_first_note_up(self):
        tracker = typed('asdfghjkl')
        tune = tracker.tune()
        self.assertEqual(tune.notes[0][:10], scale_notes(0) + [0])
        self.assertEqual(tune.sounds[0][:9], [PIANO] * 9)
        self.assertEqual(tune.notes[1][:16] + tune.notes[2][:16], [0] * 32)
        self.assertEqual((tracker.value('cr'), tracker.value('changed')), (9, 1))

    def test_the_row_below_is_an_octave_down_and_the_row_above_one_up(self):
        tune = typed('zxcvbnm', 'qwertyuiop').tune()
        self.assertEqual(tune.notes[0][:7], scale_notes(0, count=7, base=C4 - 12))
        self.assertEqual(tune.notes[0][7:17], scale_notes(0, count=10, base=C4 + 12))

    def test_capitals_are_the_same_keys(self):
        self.assertEqual(typed('ASD').tune().notes[0][:3], scale_notes(0, count=3))

    def test_a_stop_and_rubbing_out(self):
        tracker = typed('a', SPACE, 's', UP, DEL)
        self.assertEqual(tracker.tune().notes[0][:4], [C4, sbmus.STOP, 0, 0])
        self.assertEqual(tracker.value('cr'), 3)

    def test_the_cursor(self):
        tracker = typed(DOWN, DOWN, 'a', TAB, 's', LEFT, UP, 'd', UP, UP, UP, UP, UP)
        tune = tracker.tune()
        self.assertEqual(tune.notes[0][:5], [0, 0, C4, C4 + 4, 0])
        self.assertEqual(tune.notes[1][:5], [0, 0, 0, C4 + 2, 0])
        self.assertEqual((tracker.value('cr'), tracker.value('cc')), (0, 0))

    def test_the_digits_choose_the_sound_and_a_drum_takes_any_letter(self):
        tune = typed('3a', '5s', '7q', '8z').tune()
        self.assertEqual(tune.notes[0][:4], [C4, C4 + 2, sbmus.DRUM_NOTE, sbmus.DRUM_NOTE])
        self.assertEqual(tune.sounds[0][:4], [2, BASS, KICK, SNARE])

    def test_the_octave_and_the_speed(self):
        tracker = typed('.a', ',,a', ',,,,,,a', '--=', '.' * 9)
        self.assertEqual(tracker.tune().notes[0][:3], [C4 + 12, C4 - 12, C4 - 24])
        self.assertEqual((tracker.value('speed'), tracker.value('oct')), (7, 6))

    def test_typing_past_a_bar_turns_to_the_next_and_stops_at_the_end(self):
        tracker = typed(ESC, 'b1', RETURN, 'a' * 20)
        self.assertEqual((tracker.value('bars'), tracker.value('cr'), tracker.value('bar')), (1, 15, 0))
        tracker = typed('a' * 18)
        self.assertEqual((tracker.value('cr'), tracker.value('bar'), tracker.value('top')), (18, 1, 16))
        self.assertEqual(tracker.tune().notes[0][:19], [C4] * 18 + [0])

    def test_the_bars(self):
        tracker = typed(BAR_ON, 'a', LAST_BAR, 's', BAR_ON)
        tune = tracker.tune()
        self.assertEqual((tune.notes[0][16], tune.notes[0][49]), (C4, C4 + 2))     # the same step of the last bar
        self.assertEqual(tracker.value('bar'), 3)
        tracker.type(FIRST_BAR, 'd')                                # and the first step of the first
        self.assertEqual((tracker.tune().notes[0][0], tracker.value('bar'), tracker.value('cr')), (C4 + 4, 0, 1))

    def test_what_is_on_the_screen(self):
        tracker = Tracker()
        text = tracker.type('a', SPACE)
        for words in ('TRACKER', 'Scale Easy in C ', 'Bar 1 of 4  Speed 6  Octave 4', '2 Piano',
                      'Voice 1', ' A  S  D  F  G  H  J  K  L   keys', ' C  D  E  G  A  C  D  E  G    notes',
                      'ESC menu', 'C-4 Pia', '===    '):
            self.assertIn(words, text, words)
        text = tracker.type('7')
        self.assertIn('7 Kick', text)
        self.assertIn('any letter is a hit of the drum', text)


class Menu(unittest.TestCase):
    def test_the_scale_and_the_key(self):
        tracker = Tracker()
        text = tracker.type(ESC, 'c', ESC, 'k', ESC, 'k', 'asdfghjk')
        tune = tracker.tune()
        self.assertEqual((tune.scale, tune.key), (1, 2))
        self.assertEqual(tune.notes[0][:8], scale_notes(1, key=2, count=8))
        self.assertIn('Scale Happy in D ', text)
        self.assertIn('The scale now starts on D ', text)

    def test_every_scale_is_what_the_file_tool_has(self):
        tracker = Tracker()
        for scale in range(len(sbmus.SCALES)):
            tracker.type('asdfghjkl', *[UP] * 9)
            self.assertEqual(tracker.tune().notes[0][:9], scale_notes(scale), scale)
            tracker.type(ESC, 'c')

    def test_a_melody_is_made_of_the_scale_and_ends_on_its_first_note(self):
        for key_presses in (0, 3):
            tracker = typed(*[ESC, 'k'] * key_presses, ESC, 'c', ESC, 'm')
            tune = tracker.tune()
            notes = [note for note in tune.notes[0][:16] if note]
            allowed = {(key_presses + step) % 12 for step in sbmus.SCALES[1][1]}
            self.assertGreaterEqual(len(notes), 3)
            self.assertTrue(all((note - 1) % 12 in allowed for note in notes), notes)
            self.assertEqual((notes[-1] - 1) % 12, key_presses)
            self.assertEqual(tune.notes[0][0], notes[0])            # it starts on the first step
            self.assertFalse(any(tune.notes[0][16:]))               # and is this bar alone
            self.assertFalse(any(tune.notes[1] + tune.notes[2]))

    def test_another_melody_each_time(self):
        tracker = Tracker()
        seen = set()
        for _ in range(4):
            tracker.type(ESC, 'm', frames(7))
            seen.add(tuple(tracker.tune().notes[0][:16]))
        self.assertGreater(len(seen), 1)

    def test_with_the_bass_it_is_a_bass_line(self):
        tracker = typed('5', TAB, ESC, 'm')
        tune = tracker.tune()
        # The scale's first note, low, on the beats, and once the note seven semitones up.
        self.assertEqual(tune.notes[1][:16], [13, 0, 0, 0, 13, 0, 0, 0, 20, 0, 0, 0, 13, 0, 0, 0])
        self.assertEqual([tune.sounds[1][i] for i in (0, 4, 8, 12)], [BASS] * 4)
        tracker.type(ESC, 'm')
        self.assertEqual(tracker.tune().notes[1][:16], [13, 0, 0, 0, 13, 0, 0, 0, 20, 0, 0, 0, 13, 0, 20, 0])
        tracker.type(ESC, 'm')
        self.assertEqual(tracker.tune().notes[1][:16], [13, 0, 0, 0] * 4)
        self.assertFalse(any(tracker.tune().notes[0]))

    def test_with_a_drum_it_is_a_beat_and_so_is_R(self):
        for keys in (('7', ESC, 'm'), (ESC, 'r')):
            tracker = typed(TAB, TAB, *keys)
            tune = tracker.tune()
            hits = [i for i in range(16) if tune.notes[2][i]]
            self.assertGreaterEqual(len(hits), 4)
            self.assertEqual(hits[0], 0)
            self.assertTrue(all(tune.notes[2][i] == sbmus.DRUM_NOTE and tune.sounds[2][i] in (KICK, SNARE)
                                for i in hits))
            self.assertIn(SNARE, [tune.sounds[2][i] for i in hits])
            first = tune.notes[2][:16], tune.sounds[2][:16]
            tracker.type(ESC, 'r')
            tune = tracker.tune()
            self.assertNotEqual((tune.notes[2][:16], tune.sounds[2][:16]), first)

    def test_a_bar_is_copied_and_pasted(self):
        tracker = Tracker()
        text = tracker.type(ESC, 'p')
        self.assertIn('Y copies a bar first', text)
        tracker.type('as', TAB, '5d', ESC, 'y', BAR_ON, BAR_ON, ESC, 'p')
        tune = tracker.tune()
        for channel in range(3):
            self.assertEqual(tune.notes[channel][32:48], tune.notes[channel][:16])
            self.assertEqual(tune.sounds[channel][32:34], tune.sounds[channel][:2])
        self.assertEqual(tune.notes[0][:2] + tune.notes[1][:3], [C4, C4 + 2, 0, 0, C4 + 4])
        self.assertEqual(tune.notes[0][16:32], [0] * 16)

    def test_a_bar_of_a_voice_is_emptied(self):
        tune = typed('as', TAB, 'd', ESC, 'x').tune()
        self.assertEqual(tune.notes[1][:16], [0] * 16)
        self.assertEqual(tune.notes[0][:2], [C4, C4 + 2])

    def test_how_many_bars(self):
        tracker = Tracker()
        tracker.type(LAST_BAR, 'a', ESC, 'b2', RETURN)
        self.assertEqual((tracker.value('bars'), tracker.value('steps'), tracker.value('bar')), (2, 32, 0))
        text = tracker.type(ESC, 'b33', RETURN)
        self.assertIn('From 1 to 32', text)
        tracker.type(ESC, 'b32', RETURN, LAST_BAR)
        self.assertEqual((tracker.value('bars'), tracker.value('bar'), tracker.value('top')), (32, 31, 496))
        tracker.type(ESC, 'b', ESC)                                 # ESC: nothing is changed
        self.assertEqual(tracker.value('bars'), 32)

    def test_a_new_tune_asks_before_it_loses_one(self):
        tracker = Tracker()
        text = tracker.type('a', ESC, 'n', 'x')
        self.assertIn('The tune has changes. Lose them? Y', text)
        self.assertEqual(tracker.tune().notes[0][0], C4)
        tracker.type(ESC, 'n', 'y')
        self.assertEqual(tracker.tune().notes[0][0], 0)
        self.assertEqual(tracker.value('changed'), 0)


class Files(unittest.TestCase):
    def test_what_is_saved_is_the_file_of_the_tool(self):
        tracker = Tracker()
        text = tracker.type('a', SPACE, '3d', TAB, '5z.', DOWN, '7k', TAB, '8l', '--', ESC, 'c',
                            ESC, 's', '2', RETURN)
        self.assertIn('Saved as TUNE2.MUS', text)
        self.assertEqual(tracker.files['TUNE2.MUS'], sbmus.to_file(tracker.tune()))
        self.assertIn('TUNE2.MUS', tracker.headers)
        self.assertEqual((tracker.value('changed'), tracker.string('fname$')), (0, 'TUNE2'))
        self.assertEqual(tracker.closed, ['out'])
        again = sbmus.from_file(tracker.files['TUNE2.MUS'])
        self.assertTrue(again.same(tracker.tune()))
        self.assertEqual((again.speed, again.scale), (8, 1))

    def test_a_name_is_eight_letters_and_digits_and_can_be_left(self):
        tracker = Tracker()
        tracker.type('a', ESC, 's', DEL, DEL, DEL, DEL, DEL, 'my song-1 and more', RETURN)
        self.assertEqual(list(tracker.files), ['MYSONG1A.MUS'])
        tracker.type(ESC, 's', ESC)
        tracker.type(ESC, 's', *[DEL] * 8, RETURN)                  # no name: nothing is saved
        self.assertEqual(list(tracker.files), ['MYSONG1A.MUS'])

    def test_the_tune_of_the_disc_is_loaded_as_it_was_written(self):
        tune = demo()
        tracker = Tracker({'DEMO.MUS': sbmus.to_file(tune)})
        text = tracker.type(ESC, 'l', 'demo', RETURN)
        self.assertIn('Loaded', text)
        self.assertTrue(tracker.tune().same(tune))
        self.assertEqual((tracker.value('bars'), tracker.value('speed'), tracker.string('fname$')),
                         (tune.bars, tune.speed, 'DEMO'))
        self.assertEqual(tracker.value('changed'), 0)
        for words in ('E-4 Pia', 'C-2 Bas', 'Kick   ', 'Snar   ', 'DEMO '):
            self.assertIn(words, text, words)
        tracker.type(ESC, 's', RETURN)                              # and saved again it is the same file
        self.assertEqual(tracker.files['DEMO.MUS'], sbmus.to_file(tune))

    def test_every_sound_every_scale_and_32_bars_come_back(self):
        tune = sbmus.Tune(bars=32, speed=3, scale=4, key=11)
        for step in range(tune.steps):
            for channel in range(3):
                kind = (step * 7 + channel * 3) % 11
                if kind < 6:
                    sound = (step + channel) % 8
                    tune.put(channel, step, sbmus.DRUM_NOTE if sound >= KICK else 13 + (step * 5 + channel) % 60,
                             sound)
                elif kind == 6 and step and 0 < tune.notes[channel][step - 1] < sbmus.STOP:
                    tune.put(channel, step, sbmus.STOP)
        data = sbmus.to_file(tune)
        self.assertLessEqual(len(data), sbmus.ROOM)
        tracker = typed(ESC, 'l', 'big', RETURN, files={'BIG.MUS': data})
        self.assertTrue(tracker.tune().same(tune))
        self.assertEqual((tracker.value('scale'), tracker.value('root')), (4, 11))
        tracker.type(ESC, 's', RETURN)
        self.assertEqual(tracker.files['BIG.MUS'], data)

    def test_what_is_not_a_tune_is_refused_and_the_tune_is_kept(self):
        good = sbmus.to_file(demo())
        files = {'TEXT.MUS': b'hello', 'LONG.MUS': bytes(sbmus.ROOM + 1), 'SHORT.MUS': good[:2],
                 'WORDS.MUS': b'A letter to a friend is not a tune at all', 'PLAIN.MUS': good,
                 'OTHER.MUS': good[:50] + b"\xB0" + good[51:]}
        tracker = Tracker(files)
        tracker.headers.discard('PLAIN.MUS')
        tracker.type('a')
        for name, said in (('none', 'No such tune on the disc'), ('text', 'That is not a tune'),
                           ('long', 'That is not a tune'), ('short', 'That is not a tune'),
                           ('words', 'That is not a tune'), ('other', 'That is not a tune'),
                           ('plain', 'That is not a tune')):
            text = tracker.type(ESC, 'l', 'y', name, RETURN)
            self.assertIn(said, text, name)
            self.assertEqual(tracker.tune().notes[0][:2], [C4, 0], name)
            self.assertEqual((tracker.string('fname$'), tracker.value('bars')), ('TUNE', 4), name)
        self.assertEqual(len(tracker.closed), len(files))           # none of them was left open
        self.assertEqual(tracker.closed.count('in abandoned'), 2)   # the two that were never read
        self.assertEqual(set(tracker.files), set(files))

    def test_loading_asks_before_it_loses_a_tune(self):
        tracker = Tracker({'DEMO.MUS': sbmus.to_file(demo())})
        text = tracker.type('a', ESC, 'l', 'n')
        self.assertIn('Lose them? Y', text)
        tracker.type('s')
        self.assertEqual(tracker.tune().notes[0][:2], [C4, C4 + 2])

    def test_the_catalogue_is_the_firmwares_with_a_line_under_it(self):
        tracker = Tracker()
        tracker.type('a')
        tracker.firm.clear()
        tracker.type(ESC, 'd')
        self.assertEqual([call[0] for call in tracker.calls if call[0].startswith('CAS')], ['CAS_CATALOG'])
        self.assertEqual(bytes(tracker.firm).decode('latin-1'), '\r\nTunes end in .MUS. Now press a key.')
        text = tracker.type('x', 's')
        self.assertIn('TRACKER', text)
        self.assertEqual(tracker.tune().notes[0][:2], [C4, C4 + 2])


class Playing(unittest.TestCase):
    def test_it_plays_what_MUSIC_plays_of_the_file(self):
        tune = demo()
        data = sbmus.to_file(tune)
        tracker = Tracker({'DEMO.MUS': data})
        text = tracker.type(ESC, 'l', 'demo', RETURN, COPY, frames(400))
        self.assertIn('Playing. Any key stops', text)
        self.assertEqual(tracker.value('playing'), 1)
        lines = ''.join('  bytes %s\n' % ', '.join(map(str, data[i:i + 16])) for i in range(0, len(data), 16))
        program = 'music @tune\nfor i = 1 to 400 : frame : next\nend\n:tune\n' + lines
        self.assertEqual(tracker.played()[-400:], play(program)[:400])
        # The mark is on the step that sounds: 400 frames at 6 to a step.
        self.assertEqual((tracker.value('prow'), tracker.value('bar')), (400 // 6 % 64, 400 // 6 % 64 // 16))
        text = tracker.type('q', frames(2))                         # any key stops it, and is no note
        self.assertEqual(tracker.value('playing'), 0)
        last = dict(tracker.sound)
        self.assertEqual([last[8], last[9], last[10]], [0, 0, 0])
        self.assertTrue(tracker.tune().same(tune))

    def test_RETURN_plays_from_the_bar_that_is_shown(self):
        tune = demo()
        tracker = Tracker({'DEMO.MUS': sbmus.to_file(tune)})
        tracker.type(ESC, 'l', 'demo', RETURN, BAR_ON, BAR_ON, RETURN, frames(200))
        self.assertEqual(tracker.value('pfirst'), 32)
        data = sbmus.to_file(tune, first=32)
        lines = ''.join('  bytes %s\n' % ', '.join(map(str, data[i:i + 16])) for i in range(0, len(data), 16))
        program = 'music @tune\nfor i = 1 to 200 : frame : next\nend\n:tune\n' + lines
        self.assertEqual(tracker.played()[-200:], play(program)[:200])

    def test_a_note_is_heard_as_it_is_typed(self):
        tracker = Tracker()
        tracker.type('a', frames(3))
        registers = dict(tracker.sound)
        self.assertEqual(registers[0] | registers.get(1, 0) << 8, 239)      # C-4: 62500 / 261.6 Hz
        self.assertGreater(max(value for register, value in tracker.sound if register == 8), 8)

    def test_an_empty_tune_plays_as_silence(self):
        tracker = Tracker()
        tracker.type(COPY, frames(50), SPACE)
        self.assertTrue(all(value == 0 for register, value in tracker.sound if register in (8, 9, 10)))
        self.assertEqual(tracker.tune().notes[0][0], 0)             # the key that stopped it was no stop


class Format(unittest.TestCase):
    """tools/sbmus.py on its own."""

    def test_the_text_and_the_file_come_back(self):
        tune = demo()
        self.assertEqual((tune.bars, tune.speed, tune.scale, tune.key), (4, 6, 0, 0))
        self.assertTrue(sbmus.from_text(sbmus.to_text(tune)).same(tune))
        data = sbmus.to_file(tune)
        self.assertTrue(sbmus.from_file(data).same(tune))
        self.assertEqual(data[-6:], b'SBM\x01\x00\x00')
        # Three offsets from the file's start, each below where a program can be.
        offsets = [data[i] | data[i + 1] << 8 for i in (0, 2, 4)]
        self.assertEqual(offsets[0], 6)
        self.assertTrue(all(6 <= offset < len(data) for offset in offsets))
        self.assertEqual(data[6:8], bytes([0xA3, 6]))
        self.assertEqual(data[8], 0xA7)                             # the sounds' envelopes go with the tune

    def test_wrong_files_and_texts(self):
        data = sbmus.to_file(demo())
        for wrong in (b'', data[:5], b'A letter to a friend is not a tune at all', data[:50] + b"\xB0" + data[51:],
                      bytes([6, 0, 0, 0, 0, 0]) + bytes([37, 255, 0, 255, 0, 3, 37, 1, 0xFE])):   # 513 steps
            with self.assertRaises(sbmus.TuneError):
                sbmus.from_file(wrong)
        # A file of streams with nothing after them is a tune, in the first scale.
        self.assertTrue(sbmus.from_file(data[:-6]).same(demo()))
        for wrong in ('', 'a: c4', 'speed 0\na: ' + '. ' * 16, 'a: h4 ' + '. ' * 15, 'd: ' + '. ' * 16,
                      'a: c4@9 ' + '. ' * 15, 'tempo 6'):
            with self.assertRaises(sbmus.TuneError):
                sbmus.from_text(wrong)

    def test_from_the_command_line(self):
        tool = os.path.join(ROOT, 'tools', 'sbmus.py')
        with tempfile.TemporaryDirectory() as folder:
            out = os.path.join(folder, 'DEMO.MUS')
            subprocess.run([sys.executable, tool, os.path.join(ROOT, 'tracker', 'demo.txt'), out], check=True)
            with open(out, 'rb') as f:
                data = f.read()
            self.assertTrue(sbtext.has_header(data))
            self.assertEqual(data[128:], sbmus.to_file(demo()))
            back = subprocess.run([sys.executable, tool, '--text', out], check=True, capture_output=True, text=True)
            self.assertTrue(sbmus.from_text(back.stdout).same(demo()))
            wrong = os.path.join(folder, 'wrong.txt')
            with open(wrong, 'w') as f:
                f.write('a: c4\n')
            failed = subprocess.run([sys.executable, tool, wrong, out], capture_output=True, text=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn('line 1', failed.stderr)


class Programs(unittest.TestCase):
    """A SuperBasic program with a tune of the tracker's."""

    def test_a_loaded_tune_plays_as_one_that_is_in_the_program(self):
        data = sbmus.to_file(demo())
        loaded = Computer()
        loaded.files['DEMO.MUS'] = data
        loaded.headers.add('DEMO.MUS')
        marks = []
        loaded.on_frame = lambda frame: marks.append(len(loaded.sound))
        source = ('dim byte tune(8191)\nload "DEMO.MUS", @tune(0)\nmusic @tune(0)\n'
                  'for i = 1 to 300 : frame : next\n')
        loaded.run(compile_source(source, runtime_entries()).code)
        marks.append(len(loaded.sound) - 4)
        heard = [loaded.sound[a:b] for a, b in zip(marks, marks[1:])]
        lines = ''.join('  bytes %s\n' % ', '.join(map(str, data[i:i + 16])) for i in range(0, len(data), 16))
        self.assertEqual(heard, play('music @tune\nfor i = 1 to 300 : frame : next\nend\n:tune\n' + lines))
        self.assertTrue(any(value for frame in heard for register, value in frame if register == 8))

    def test_the_example_is_a_program(self):
        source = read('tracker', 'playmus.sb').decode('latin-1')
        self.assertIn('load "DEMO.MUS", @tune(0)', source)
        compile_source(source, runtime_entries())


class Disc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.image = read('build', 'sbtrack.dsk')
        cls.files = dskread.files(cls.image)

    def test_what_is_on_it(self):
        self.assertEqual(set(self.files), {'TRACKER.BIN', 'PLAYMUS.BIN', 'DEMO.MUS', 'TRACKER.SB', 'PLAYMUS.SB'})

    def test_the_tune(self):
        data, load, entry = dskread.content(self.image, 'DEMO.MUS')
        self.assertEqual(data, sbmus.to_file(demo()))

    def test_the_programs_are_what_the_sources_make(self):
        for name in ('TRACKER', 'PLAYMUS'):
            data, load, entry = dskread.content(self.image, name + '.BIN')
            self.assertEqual(data, read('build', 'tracker', 'disc', name + '.BIN')[128:], name)
            self.assertEqual(load, 0x0100, name)
            text, at, _ = dskread.content(self.image, name + '.SB')
            source = read('tracker', name.lower() + '.sb').decode('latin-1').splitlines()
            self.assertEqual(sbtext.lines_of(sbtext.from_file(text, at)),
                             [sbtokens.detokenize(sbtokens.tokenize(line)) for line in source], name)

    def test_there_is_room_for_tunes(self):
        blocks = [number for used in self.files.values() for number in used]
        self.assertEqual(len(blocks), len(set(blocks)))
        self.assertTrue(all(dskread.DIRECTORY <= number < dskread.BLOCKS for number in blocks))
        self.assertGreaterEqual(dskread.free(self.image), 120)
        self.assertIn('%dK free' % dskread.free(self.image), read('docs', 'TRACKER.md').decode())

    def test_the_disc_routines_are_what_the_assembler_makes(self):
        binary = read('build', 'tracker', 'disc.bin')
        symbols = {}
        for line in read('build', 'tracker', 'disc.sym').decode().splitlines():
            words = line.split()
            symbols[words[0].lower()] = int(words[1].lstrip('#'), 16)
        source = read('tracker', 'tracker.sb').decode('latin-1')
        for label, routine in (('disc_load', 'tk_load'), ('disc_save', 'tk_save'), ('disc_catalogue', 'tk_catalogue')):
            lines = re.search(r'^:%s\n((?:  bytes .*\n)+)' % label, source, re.M).group(1)
            written = bytes(int(value, 16) for value in re.findall(r'&([0-9A-F]{2})', lines))
            self.assertEqual(written, binary[symbols[routine]:symbols[routine + '_end']], label)
            # Each starts PUSH IX : LD IX,nn, and the program writes nn.
            self.assertEqual(written[:6], bytes([0xDD, 0xE5, 0xDD, 0x21, 0, 0]), label)
            self.assertIn('dpoke @%s + 4, @pb(0)' % label, source)


if __name__ == '__main__':
    unittest.main()
