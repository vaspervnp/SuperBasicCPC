#!/usr/bin/env python3
"""lesson.md filmed: build/film/lesson.mp4, with English subtitles that say
what is being done at each moment, and the sound the machine made (a voice
is to be put over it).

    python3 tools/lessonvideo.py            (make lesson-video)

A CPC 6128 is emulated by ~/cpcemu (floooh/chips: Z80, gate array, CRTC,
the disc drive and the machine's own ROMs), with build/film/libcpcfilm.so
in place of its library so that TAB, COPY and the cursor keys with SHIFT
and CTRL can be pressed (tools/cpcfilm.c). Every frame of the machine goes
to ffmpeg. The keys are those lesson.md gives, pressed by this script:
the pictures drawn and the map laid out in the sprite editor, the tune
typed into the tracker, the program typed into the SuperBasic editor a
step at a time and run with f5, and the game built with f9 and played
through by the player of the tests (tests/pip.py), which reads where Pip
is from the machine's memory.

Long stretches of typing are shown faster than they happened, and the
subtitle says so, and silent. Beside the video: build/film/lesson.srt (the
subtitles) and build/film/machine.wav (the sound the machine made, frame by
frame from its sound chip's registers, which is also the video's sound).
"""
import array
import difflib
import multiprocessing
import os
import re
import subprocess
import sys
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
sys.path.insert(0, os.environ.get('CPCEMU', os.path.expanduser('~/cpcemu')))

import ctypes  # noqa: E402

import cpc  # noqa: E402
from PIL import Image  # noqa: E402

import pip  # noqa: E402
import sblesson  # noqa: E402
import sbspr  # noqa: E402
from common import runtime_entries  # noqa: E402
from sbcompiler import compile_source  # noqa: E402

OUT = os.path.join(ROOT, 'build', 'film')
WORK_DISC = os.path.join(ROOT, 'build', 'sbwork.dsk')
LESSON_DISC = os.path.join(ROOT, 'build', 'sblesson.dsk')
FPS = 50
W, H = 768, 272                         # the machine's picture: a line of the screen is one of it

# --------------------------------------------------------------- the machine

_lib = cpc._bind(ctypes.CDLL(os.path.join(OUT, 'libcpcfilm.so')))
_lib.cpcemu_register_key.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
_lib.cpcemu_register_key.restype = None
_lib.cpcemu_change_disc.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
_lib.cpcemu_change_disc.restype = ctypes.c_bool
cpc._lib = _lib

UP, RIGHT, DOWN, LEFT = 0x0B, 0x09, 0x0A, 0x08
RETURN, ESC, DEL, SPACE = 0x0D, 0x03, 0x01, 0x20
TAB, COPY, SHIFT_KEY, CTRL_KEY = 0x04, 0x05, 0x07, 0x0E
S_UP, S_RIGHT, S_DOWN, S_LEFT = 0x10, 0x11, 0x12, 0x13
C_UP, C_RIGHT, C_DOWN, C_LEFT = 0x14, 0x15, 0x16, 0x17
F2, F3, F5, F9 = 0xF2, 0xF3, 0xF5, 0xF9
SHIFTED = ("    _(&$! "
           "  {=)'%#\" "
           "   |OURE  "
           "  }PIYTWQ "
           "   +LHGS  "
           "   *KJFDA "
           "  `?MNBC  "
           "   >< VXZ ")
KEYMAP = ("   ^08641 "
          "  [-97532 "
          "   @oure  "
          "  ]piytwq "
          "   ;lhgs  "
          "   :kjfda "
          "  \\/mnbc  "
          "   ., vxz ")
GAME_KEYS = {pip.KEY_LEFT: 'o', pip.KEY_RIGHT: 'p', pip.KEY_JUMP: ' '}


def ctrl(letter):
    return 0xC0 + ord(letter) - ord('a')


class Machine(cpc.CPC):
    def __init__(self):
        super().__init__()

        def key(code, column, line, modifiers=0):
            _lib.cpcemu_register_key(self._h, code, column, line, modifiers)
        shift, control = 1, 2
        key(TAB, 8, 4)
        key(COPY, 1, 1)
        # The function keys where the CPC has them (chips puts f4 to f9
        # on other keys): f0 to f9 are the keys of the number pad.
        for number, (column, line) in enumerate(((1, 7), (1, 5), (1, 6), (0, 5), (2, 4), (1, 4), (0, 4), (1, 2),
                                                  (1, 3), (0, 3))):
            key(0xFA if number == 0 else 0xF0 + number, column, line)
        key(SHIFT_KEY, 2, 5)
        key(CTRL_KEY, 2, 7)
        for code, (column, line), modifiers in (
                (S_UP, (0, 0), shift), (S_RIGHT, (0, 1), shift), (S_DOWN, (0, 2), shift), (S_LEFT, (1, 0), shift),
                (C_UP, (0, 0), control), (C_RIGHT, (0, 1), control), (C_DOWN, (0, 2), control),
                (C_LEFT, (1, 0), control)):
            key(code, column, line, modifiers)
        for index, character in enumerate(KEYMAP):
            if 'a' <= character <= 'z':
                key(ctrl(character), index % 10, index // 10, control)


class Variables:
    """The variables of a program the machine runs, where the compiler put them."""

    def __init__(self, machine, source, debug=False):
        self.machine = machine
        self.places = compile_source(source, runtime_entries(), debug=debug).variables

    def __call__(self, name):
        address, size = self.places[name]
        data = self.machine.read_ram(address, size)
        return data[0] | (data[1] << 8 if size == 2 else 0)

    def bytes(self, name, count):
        return bytes(self.machine.read_ram(self.places[name][0], count))

    def clear(self, name, count):
        self.machine.write_ram(self.places[name][0], bytes(count))


# ------------------------------------------------------------------ the film

class Film:
    def __init__(self):
        os.makedirs(OUT, exist_ok=True)
        self.m = Machine()
        self.ticks = 0                  # frames of the machine
        self.frames = 0                 # frames of the video
        self.speed = 1
        self.psg = []
        self.subs = []                  # [first frame, last frame, text]
        self.stills = []                # (picture, first frame, last frame)
        self.raw = os.path.join(OUT, 'lesson_raw.mkv')
        self.ff = subprocess.Popen(
            ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
             '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '0', self.raw],
            stdin=subprocess.PIPE)

    # time
    def run(self, count=1):
        for _ in range(count):
            if self.wanted != self.held:
                self.press()
            self.m.run_frames(1)
            self.ticks += 1
            if self.ticks % self.speed == 0:
                self.frame()

    def frame(self, image=None):
        if image is None:
            data = self.m.framebuffer()
            rows = b''.join(data[row * cpc.FB_WIDTH:row * cpc.FB_WIDTH + W] for row in range(H))
            image = Image.frombytes('P', (W, H), rows)
            image.putpalette(self.palette())
            image = image.convert('RGB')
        self.ff.stdin.write(image.tobytes())
        self.psg.append(bytes(self.m.psg_regs()) if self.speed == 1 else bytes(16))
        self.frames += 1

    def palette(self):
        return [part for colour in self.m.palette() for part in colour] + [0] * (768 - 3 * len(self.m.palette()))

    def secs(self, seconds):
        self.run(int(seconds * FPS))

    def until(self, test, seconds=60, step=5):
        for _ in range(int(seconds * FPS / step)):
            if test():
                return True
            self.run(step)
        self.m.screenshot(os.path.join(OUT, 'stuck.png'), aspect=True)
        raise RuntimeError('waited %d seconds in vain (build/film/stuck.png)' % seconds)

    def faster(self, speed):
        self.speed = speed

    def still(self, path, seconds):
        """A picture of the PC's, not of the machine: black frames, and the
        picture put over them, at the video's own size, at the end."""
        picture = Image.open(path).convert('RGB')
        scale = min(1760 / picture.width, 880 / picture.height)
        size = (int(picture.width * scale), int(picture.height * scale))
        canvas = Image.new('RGB', (1920, 1080), (0, 0, 0))
        canvas.paste(picture.resize(size, Image.NEAREST), ((1920 - size[0]) // 2, (980 - size[1]) // 2))
        name = os.path.join(OUT, 'still%d.png' % len(self.stills))
        canvas.save(name)
        self.stills.append((name, self.frames, self.frames + int(seconds * FPS)))
        black = Image.new('RGB', (W, H), (0, 0, 0))
        for _ in range(int(seconds * FPS)):
            self.frame(black)

    # subtitles
    def say(self, text, least=2.2):
        """A subtitle from now until the next one. The one before is given
        at least `least` seconds: the machine goes on running meanwhile."""
        self.hush(least)
        if self.speed > 1:
            text += ' [x%d]' % self.speed
        self.subs.append([self.frames, None, text])
        print('%6.1f s  %s' % (self.frames / FPS, text), flush=True)

    def hush(self, least=2.2):
        if self.subs and self.subs[-1][1] is None:
            short = int(least * FPS) - (self.frames - self.subs[-1][0])
            while short > 0:
                self.run(1)
                short = int(least * FPS) - (self.frames - self.subs[-1][0])
            self.subs[-1][1] = self.frames

    # keys
    def key(self, key, hold=3, gap=4):
        """A key, as fingers press it: SHIFT first and held round the key
        for a character on a shifted key."""
        modifier = None
        if isinstance(key, str) and key in SHIFTED and key != ' ':
            modifier, key = SHIFT_KEY, KEYMAP[SHIFTED.index(key)]
        elif isinstance(key, int) and 0xC0 <= key <= 0xD9:
            modifier, key = CTRL_KEY, chr(key - 0xC0 + ord('a'))
        elif key in (S_UP, S_RIGHT, S_DOWN, S_LEFT):
            modifier, key = SHIFT_KEY, (UP, RIGHT, DOWN, LEFT)[key - S_UP]
        elif key in (C_UP, C_RIGHT, C_DOWN, C_LEFT):
            modifier, key = CTRL_KEY, (UP, RIGHT, DOWN, LEFT)[key - C_UP]
        code = ord(key) if isinstance(key, str) else key
        if modifier is not None:
            self.m.key_down(modifier)
            self.run(1)
            self.m.key_down(code)
            self.run(hold)
            self.m.key_up(code)
            self.run(1)
            self.m.key_up(modifier)
            self.run(gap)
            return
        self.m.key_down(code)
        self.run(hold)
        self.m.key_up(code)
        self.run(gap)

    def keys(self, *keys):
        for key in keys:
            if isinstance(key, str):
                for character in key:
                    self.key(RETURN if character == '\n' else character)
            else:
                self.key(key)

    def hold(self, *letters):
        """Keys held down from the next frame on, the game's way
        (tests/pip.py). A key let go and taken again before a frame has
        passed stays down: the machine sees no change."""
        self.wanted = set(letters)

    held = set()
    wanted = set()

    def press(self):
        for letter in self.held - self.wanted:
            self.m.key_up(ord(letter))
        for letter in self.wanted - self.held:
            self.m.key_down(ord(letter))
        self.held = set(self.wanted)

    # the end
    def finish(self):
        self.hush()
        self.ff.stdin.close()
        self.ff.wait()
        self.make()

    def make(self):
        """The video, of the raw film and the subtitles and pictures kept
        beside it: `lessonvideo.py --again` makes it anew without filming."""
        import json
        with open(os.path.join(OUT, 'lesson.json'), 'w') as f:
            json.dump({'subs': self.subs, 'stills': self.stills, 'frames': self.frames}, f)
        srt = os.path.join(OUT, 'lesson.srt')
        with open(srt, 'w') as f:
            for number, (first, last, text) in enumerate(self.subs, 1):
                f.write('%d\n%s --> %s\n%s\n\n' % (number, stamp(first), stamp(last), text))
        if self.psg:
            write_audio(self.psg, os.path.join(OUT, 'machine.wav'))
        video = os.path.join(OUT, 'lesson.mp4')
        style = ('Alignment=2,MarginV=6,FontName=DejaVu Sans,FontSize=12,Bold=1,'
                 'PrimaryColour=&H00FFFFFF,BackColour=&H99000000,BorderStyle=3,Outline=3,Shadow=0')
        # A line of the machine's picture is four of the video's, a pixel two:
        # 1536 by 1088. The top border is cut to 68 lines of the video and
        # the bottom one left whole, with 112 lines of black under it: the
        # subtitles go there, under the screen.
        steps = ['[0:v]scale=1536:1088:flags=neighbor,crop=1536:968:0:120,pad=1920:1080:192:0:black[v0]']
        inputs = ['-i', self.raw]
        for number, (picture, first, last) in enumerate(self.stills, 1):
            inputs += ['-i', picture]
            steps.append("[v%d][%d:v]overlay=enable='between(n,%d,%d)'[v%d]" % (number - 1, number, first, last - 1,
                                                                                 number))
        steps.append("[v%d]subtitles=%s:force_style='%s'[out]" % (len(self.stills), srt, style))
        # The sound: machine.wav, a frame of the film to 882 of its samples.
        sound = os.path.join(OUT, 'machine.wav')
        audio = ['-an']
        if os.path.exists(sound):
            inputs += ['-i', sound]
            audio = ['-map', '%d:a' % (len(self.stills) + 1), '-c:a', 'aac', '-b:a', '128k', '-shortest']
        subprocess.run(
            ['ffmpeg', '-y', '-loglevel', 'error'] + inputs +
            ['-filter_complex', ';'.join(steps), '-map', '[out]',
             '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p'] + audio +
            ['-movflags', '+faststart', video], check=True)
        print('%s: %d frames, %.1f minutes' % (os.path.relpath(video, ROOT), self.frames, self.frames / FPS / 60))


def stamp(frame):
    ms = frame * 1000 // FPS
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


# ------------------------------------------------------------------- sound

CLOCK, RATE = 1_000_000, 44100
LEVEL = [0] + [2 ** ((v - 15) / 2) for v in range(1, 16)]


def synth(registers_of_frames):
    out = array.array('f')
    phase = [0.0, 0.0, 0.0]
    noise, state, noise_at = 1, 1, 0.0
    for r in registers_of_frames:
        hiss = CLOCK / (16 * max(1, r[6] & 31)) / RATE
        voices = []
        for channel in range(3):
            period = r[2 * channel] | (r[2 * channel + 1] & 15) << 8
            level = LEVEL[r[8 + channel] & 15]
            tone = not r[7] >> channel & 1 and period >= 5
            buzz = not r[7] >> (channel + 3) & 1
            if level and (tone or buzz):
                voices.append((channel, CLOCK / (16 * period) / RATE if tone else 0.0, buzz, level))
        for _ in range(RATE // FPS):
            noise_at += hiss
            while noise_at >= 1:
                noise_at -= 1
                state = (state >> 1) | (((state ^ (state >> 3)) & 1) << 16)
                noise = state & 1
            total = 0.0
            for channel, step, buzz, level in voices:
                high = True
                if step:
                    phase[channel] = (phase[channel] + step) % 1.0
                    high = phase[channel] < 0.5
                if buzz:
                    high = high and noise
                total += level if high else 0.0
            out.append(total)
    return out


def write_audio(psg, path):
    chunks = [psg[i:i + 1500] for i in range(0, len(psg), 1500)]
    with multiprocessing.Pool() as pool:
        parts = pool.map(synth, chunks)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        for part in parts:
            w.writeframes(array.array('h', (int(v * 9000) for v in part)).tobytes())


# --------------------------------------------------------- the BASIC prompt

def saved(film, name):
    """A file as the machine wrote it to its disc."""
    import dskread
    return dskread.content(bytes(film.m.disc_image()), name)


def change_disc(film, disc):
    with open(disc, 'rb') as f:
        data = f.read()
    if not _lib.cpcemu_change_disc(film.m._h, data, len(data)):
        raise RuntimeError('the disc %s did not go in' % disc)


def saving(film, name, seconds=30):
    """Until the file is on the machine's disc."""
    import dskread
    film.until(lambda: name in dskread.files(bytes(film.m.disc_image())), seconds)
    film.secs(1)


def boot(film, disc):
    film.m.reset()
    change_disc(film, disc)
    film.run(110)


def run_disc(film, choice):
    film.keys('run"disc\n')
    film.secs(2.5)
    film.keys(choice)


# ---------------------------------------------------------- the sprite editor

class Sprites:
    def __init__(self, film):
        self.film = film
        with open(os.path.join(ROOT, 'sprites', 'sprites.sb'), encoding='latin-1') as f:
            self.v = Variables(film.m, f.read())

    def pen(self, pen):
        film, v = self.film, self.v
        if pen <= 9:
            film.keys(str(pen))
            return
        for _ in range(20):
            if v('pn') == pen:
                return
            up = (pen - v('pn')) % 16
            film.keys('x' if up <= 8 else 'z')
        raise RuntimeError('pen %d never chosen: pn is %d' % (pen, v('pn')))

    def go(self, x, y):
        film, v = self.film, self.v
        for _ in range(100):
            if (v('cx'), v('cy')) == (x, y):
                return
            if v('cx') != x:
                film.key(RIGHT if v('cx') < x else LEFT)
            else:
                film.key(DOWN if v('cy') < y else UP)
        raise RuntimeError('the cursor never came to %d, %d: it is at %d, %d' % (x, y, v('cx'), v('cy')))

    def draw(self, picture, pens, fill=None):
        """The pixels of each pen in turn, row by row, back and forth."""
        if fill is not None:
            self.pen(fill)
            self.go(0, 0)
            self.film.keys('f')
            self.film.run(10)
        for pen in pens:
            self.pen(pen)
            dots = [(x, y) for y, row in enumerate(picture) for x, p in enumerate(row) if p == pen]
            dots.sort(key=lambda d: (d[1], d[0] if d[1] % 2 == 0 else -d[0]))
            for x, y in dots:
                self.go(x, y)
                self.film.key(SPACE)

    def tile(self, number):
        film, v = self.film, self.v
        for _ in range(20):
            if v('tl') == number:
                return
            up = (number - v('tl')) % 16
            film.keys('x' if up <= 8 else 'z')
        raise RuntimeError('tile %d never chosen: tl is %d' % (number, v('tl')))

    def cell(self, column, row):
        film, v = self.film, self.v
        for _ in range(200):
            if (v('mx'), v('my')) == (column, row):
                return
            if v('mx') != column:
                film.key(RIGHT if v('mx') < column else LEFT)
            else:
                film.key(DOWN if v('my') < row else UP)
        raise RuntimeError('the map cursor never came to %d, %d: it is at %d, %d' % (column, row, v('mx'), v('my')))

    def put(self, number, cells):
        self.tile(number)
        for column, row in cells:
            self.cell(column, row)
            self.film.key(SPACE)


# ------------------------------------------------------- the SuperBasic editor

def indent(line):
    return len(line) - len(line.lstrip(' '))


def symbol(name):
    with open(os.path.join(ROOT, 'build', 'ide', 'ide.sym')) as f:
        for line in f:
            words = line.split()
            if words and words[0] == name:
                return int(words[1].lstrip('#'), 16)
    raise KeyError(name)


class Editor:
    """Types into the editor what turns one text into another, and keeps
    the text as it should then be."""

    def __init__(self, film):
        self.film = film
        self.lines = ['']

    def text(self):
        """The text in the editor's memory, its lines as the editor would
        save them: the gap and the end of the text are words of the editor's
        page (bank 4 at &4000), the text is the 32K of banks 6 and 7, and
        the line the cursor is on is kept apart, at the gap."""
        import sbtokens

        def bank(number):
            return ctypes.string_at(_lib.cpcemu_ram_ptr(self.film.m._h, number), 0x4000)
        page = bank(4)
        gap, tail = (int.from_bytes(page[symbol(name) - 0x4000:][:2], 'little') for name in ('T_GAP', 'T_TAIL'))
        memory = bank(6) + bank(7)
        lines = []
        for place, end in ((0, gap), (tail, 0x8000)):
            while place < end:
                length = memory[place]
                lines.append(sbtokens.detokenize(memory[place:place + length]))
                place += length + 1
            if place == gap:
                # The line the cursor is on, at &2200 in its stored form.
                open_line = bytes(self.film.m.read_ram(0x2200, 256))
                lines.append(sbtokens.detokenize(open_line[:open_line[0]]))
        return lines

    def check(self):
        """What is in the editor is the text it should be: the cursor goes to
        the top first, so that the line it was on is in the text."""
        self.film.key(C_UP)
        got = None
        for _ in range(8):
            # Going to the top moves the whole text in memory: the editor
            # may still be at it.
            self.film.run(25)
            try:
                got = self.text()
            except Exception:
                continue
            if got == self.lines:
                return
        if got is None:
            raise RuntimeError('the text in the editor could not be read')
        if got != self.lines:
            difference = '\n'.join(difflib.unified_diff(self.lines, got, 'expected', 'typed', lineterm='', n=1))
            raise RuntimeError('the text typed is not the step:\n' + difference[:3000])

    def go(self, number):
        self.film.keys(ctrl('g'), str(number), RETURN)

    def write(self, lines, now):
        """Type lines, the first on the line the cursor is on (empty, `now` spaces in)."""
        film = self.film
        for index, line in enumerate(lines):
            if index:
                film.key(RETURN)
            if line:
                want = indent(line)
                if want > now:
                    film.keys(' ' * (want - now))
                for _ in range(now - want):
                    film.key(DEL)
                film.keys(line[want:])
                now = want

    def change(self, new, said):
        old = list(self.lines)
        if old == ['']:
            self.write(new, 0)
            self.lines = list(new)
            return
        offset = 0
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
            if tag == 'equal':
                continue
            at = i1 + offset
            if tag in ('delete', 'replace'):
                said(what(old[i1:i2], 'Taking out'))
                self.go(at + 1)
                for _ in range(i2 - i1):
                    self.film.key(ctrl('d'))
                offset -= i2 - i1
                del self.lines[at:at + i2 - i1]
            if tag in ('insert', 'replace'):
                said(what(new[j1:j2], 'Typing'))
                assert at > 0
                self.go(at)
                self.film.keys(S_RIGHT, RETURN)
                self.write(new[j1:j2], indent(self.lines[at - 1]))
                self.lines[at:at] = new[j1:j2]
                offset += j2 - j1
        assert self.lines == new


def what(lines, verb):
    """A subtitle for a block of lines."""
    body = [line.strip() for line in lines if line.strip()]
    names = []
    for line in body:
        if line.startswith('proc '):
            names.append(('procedure', line.split()[1].split('(')[0]))
        elif line.startswith(':') and not line.startswith(':.'):
            names.append(('subroutine', line[1:]))
    if names:
        kinds = set(kind for kind, _ in names)
        listed = [name for _, name in names]
        listed = listed[0] if len(listed) == 1 else ', '.join(listed[:-1]) + ' and ' + listed[-1]
        if len(kinds) > 1:
            return '%s %s' % (verb, listed)
        return '%s the %s%s %s' % (verb, kinds.pop(), 's' if len(names) > 1 else '', listed)
    if body and all(line.startswith('const ') for line in body):
        return '%s constants: %s' % (verb, ', '.join(line.split()[1] for line in body))
    if body and all(line.startswith(('dim ', 'byte ')) for line in body):
        return '%s arrays and variables' % verb
    code = [line for line in body if not line.startswith("'")]
    if len(code) == 1:
        return '%s a line: %s' % (verb, code[0][:60])
    if not code and body:
        return '%s a comment' % verb
    return '%s %d lines' % (verb, len(body))


# ------------------------------------------------------------- the player

class Player:
    """tests/pip.py's player, on the machine: it reads the game's variables
    from memory and holds the keys down."""

    def __init__(self, film, variables):
        self.film, self.v = film, variables
        self.log = []

    def value(self, name):
        return self.v(name) if name in self.v.places else 0

    keys = property(lambda self: set())
    frames = property(lambda self: self.film.ticks)

    def hold(self, *keys):
        """The keys the player wants down. A jump is held for five frames
        at least: the game must see it, and on a CPC keys are read once a
        frame, not when the game asks."""
        letters = [GAME_KEYS[key] for key in keys]
        if ' ' in letters and ' ' not in self.film.wanted:
            self.jumped = self.film.ticks
        elif ' ' not in letters and ' ' in self.film.wanted and self.film.ticks - self.jumped < 5:
            letters.append(' ')
        self.film.hold(*letters)

    jumped = 0

    def play(self, script, seconds=600):
        steps = script(self)
        for _ in range(seconds * FPS):
            try:
                next(steps)
            except StopIteration:
                break
            self.film.run(1)
        self.film.hold()


for name in ('wait', 'landed', 'leave', 'past_snowman', 'room', 'hop', 'climb_out',
             'at', 'signed', 'where', 'state'):
    setattr(Player, name, getattr(pip.Game, name))


def stand(self, y):
    """As in the tests, but a few frames on: here memory is read wherever
    the game is in its turn, and where Pip stands is known at its end."""
    for _ in range(3):
        yield
    yield from pip.Game.stand(self, y)


Player.stand = stand


def jump(self, way=0, x=None, above=None, limit=200):
    """As in the tests, but the side is held only once Pip has left the
    ground: here the game sees a key a frame or two after it goes down."""
    yield from self.landed()
    side = [pip.KEY_RIGHT] if way > 0 else [pip.KEY_LEFT] if way < 0 else []
    self.hold(pip.KEY_JUMP, *([] if above is not None else side))
    for _ in range(20):
        yield
        if self.signed('vy!') < 0:
            break
    else:
        raise pip.Stuck('the jump never left the ground: ' + self.state())
    for _ in range(limit):
        here = self.value('x')
        done = x is not None and ((way > 0 and here >= x) or (way < 0 and here <= x))
        if above is not None and self.signed('yi') + 16 > above:
            done = True
        self.hold(*([] if done else side))
        if self.value('ground') and self.signed('vy!') >= 0:
            self.hold()
            return
        yield
    raise pip.Stuck('jumping: ' + self.state())


Player.jump = jump


def walk(self, x, limit=600):
    """As in the tests, but the last pixels a step at a time, and the place
    looked at again: the game sees a key let go a frame or two late."""
    for _ in range(limit):
        here = self.value('x')
        if here == x:
            self.hold()
            for _ in range(3):
                yield
            if self.value('x') == x:
                return
            continue
        self.hold(pip.KEY_RIGHT if here < x else pip.KEY_LEFT)
        yield
        if abs(x - here) <= 3:
            self.hold()
            yield
            yield
    raise pip.Stuck('walking to %d: %s' % (x, self.state()))


Player.walk = walk


ROOMS = {pip.HOME: 'Home', pip.FIELD: 'The field', pip.TOWER: 'The tower', pip.DEEP: 'The deep',
         pip.CAVE: 'The cave', pip.GROTTO: 'The grotto'}


class Narrator:
    """Subtitles for what happens in the game, as it happens."""

    def __init__(self, film, player):
        self.film, self.g = film, player
        self.last = self.now()

    def now(self):
        g = self.g
        return {'room': g.where(), 'gifts': g.value('gifts'), 'boots': g.value('boots'),
                'candle': g.value('candle'), 'star': g.value('star'), 'hearts': g.value('hearts'),
                'over': g.value('over')}

    def __call__(self):
        now, last = self.now(), self.last
        news = []
        if now['room'] != last['room'] and now['room'] in ROOMS:
            news.append(ROOMS[now['room']])
        if now['gifts'] > last['gifts']:
            news.append('A present: %d of 7' % now['gifts'])
        if now['boots'] > last['boots']:
            news.append('The boots: he jumps nearly three tiles')
        if now['candle'] > last['candle']:
            news.append('The candle: now the ice melts')
        if now['star'] > last['star']:
            news.append('The star! Now home with it')
        if now['hearts'] < last['hearts'] and now['hearts'] < 4:
            news.append('A heart lost: back where he came in' if now['hearts'] else 'No hearts left')
        if now['over'] == 2 and last['over'] != 2:
            news.append('The star on the tree: Merry Christmas!')
        self.last = now
        if news:
            self.film.tell(' · '.join(news))


def tell(self, text):
    """A subtitle in the middle of play, when no frame may be added: one that
    has been up for less than a second and a half takes the new words on."""
    if self.subs and self.subs[-1][1] is None and self.frames - self.subs[-1][0] < 1.5 * FPS:
        self.subs[-1][2] += ' · ' + text
        return
    self.say(text, least=0)


Film.tell = tell


def play(film, player, script, narrate=True, seconds=600):
    narrator = Narrator(film, player) if narrate else None
    steps = script(player)
    for _ in range(seconds * FPS):
        try:
            next(steps)
        except StopIteration:
            break
        film.run(1)
        if narrator:
            narrator()
    film.hold()


_route = {}


def route_keys():
    """The game as the tests play it to the end (tests/pip.py, route), as
    the keys held in each turn: turn number -> keys."""
    if not _route:
        g = pip.Game(player=pip.route)
        started = [False]

        def a_frame(number, inner=g.a_frame):
            inner(number)
            if g.value('x') == 64 and g.value('turns') == 0:
                started[0] = True
            if started[0]:
                _route[g.value('turns')] = set(g.keys)
        g.on_frame = a_frame
        g.type()
        assert g.value('over') == 2
    return _route


def replay(film, v, until):
    """The tests' game again on the machine, a turn at a time: the keys of
    each turn go down the moment the turn before it ends (the machine is
    run half a millisecond at a time to see it end), so the game is the
    same turn for turn, however many frames a turn takes here."""
    keys = route_keys()
    g = Player(film, v)
    narrator = Narrator(film, g)
    last = v('turns')
    film.hold(*[GAME_KEYS[key] for key in keys.get(last, ())])
    film.press()
    for _ in range(600 * FPS):
        for _ in range(40):
            film.m.run_us(500)
            turn = v('turns')
            if turn != last:
                last = turn
                film.hold(*[GAME_KEYS[key] for key in keys.get(turn, ())])
                film.press()
        film.ticks += 1
        film.frame()
        narrator()
        if until():
            break
    film.hold()
    return g


def game_start(g, falls=True):
    """From the title: SPACE, and Pip on the snow (before step 5 nothing
    falls, and nothing stands)."""
    yield from g.wait(5)
    g.hold(pip.KEY_JUMP)
    yield
    yield
    yield from g.wait(3)
    if falls:
        yield from g.stand(144)
    else:
        yield from g.wait(20)


def over_the_steps(g):
    yield from g.walk(86)
    yield from g.jump(pip.RIGHT, 98)
    yield from g.stand(128)
    yield from g.jump(pip.RIGHT, 112)
    yield from g.stand(112)
    yield from g.jump(pip.RIGHT, 124)
    yield from g.stand(96)


def down_the_hole(g):
    """From home, by the present, to the floor of the cave."""
    yield from over_the_steps(g)
    yield from g.walk(130)
    yield from g.leave(pip.RIGHT, pip.FIELD)
    yield from g.walk(72)
    yield from g.room(pip.CAVE)
    yield from g.stand(0)
    for x, y in ((80, 16), (88, 48), (104, 80), (120, 112)):
        yield from g.walk(x)
        yield from g.stand(y)


def lesson_keys():
    """The keys of the tune, from lesson.md: one list for each voice."""
    with open(os.path.join(ROOT, 'lesson.md'), encoding='utf-8') as f:
        text = f.read()
    voices = []
    for block in re.findall(r'```\n(Bar 1 .*?)\n```', text, flags=re.S):
        keys = []
        for line in block.split('\n'):
            keys += [DOWN if word == '·' else SPACE if word == '_' else word.lower()
                     for word in line.split()[2:]]
        voices.append(keys)
    return voices


def step_titles():
    with open(os.path.join(ROOT, 'lesson.md'), encoding='utf-8') as f:
        return dict((int(n), title) for n, title in re.findall(r'^### Step (\d+)\. (.*)$', f.read(), flags=re.M))


# ----------------------------------------------------------------- the parts

def part0(film):
    """The game, played: the finished game from the lesson disc, for a minute."""
    boot(film, LESSON_DISC)
    film.say('Pip and the Star: a Christmas game made on an Amstrad CPC 6128 with SuperBasic')
    film.secs(3)
    film.say('The finished game, from the lesson disc: RUN"PIP')
    film.keys('run"pip\n')
    with open(os.path.join(ROOT, 'lesson', 'pip.sb'), encoding='latin-1') as f:
        v = Variables(film.m, f.read())
    film.until(lambda: v('total') == 7, 40)
    film.say('The title: it snows, and the tune plays')
    film.secs(4)
    film.say('SPACE, and Pip, a small elf, is home by the tree. The star has fallen off it')
    film.key(' ', hold=5)
    film.until(lambda: v('x') == 64, 10, step=1)
    replay(film, v, lambda: v('rx') == 1 and v('ry') == 1 and v('gifts') == 2 and v('ground') and v('yi') == 144)
    film.secs(2)
    film.say('In the next half hour we make all of it, from an empty disc')
    film.secs(4)
    film.hush()


def chain(*parts):
    for part in parts:
        yield from part


def part1(film):
    """The plan."""
    film.say('The plan: the whole world in one picture, six rooms of one screen each')
    film.still(os.path.join(ROOT, 'lesson', 'world.png'), 16)
    # the still's subtitles, laid over its frames
    film.subs[-1][1] = film.frames - 16 * FPS + 4 * FPS
    for at, text in ((4, 'Pip starts at the tree, top left. The star is at the bottom right'),
                     (8, 'Down the hole and left: the boots. With them he can climb out of the cave'),
                     (12, 'Up the wall in the field: the candle. It melts the ice, and behind the ice is the star')):
        film.subs.append([film.frames - 16 * FPS + at * FPS, film.frames - 16 * FPS + (at + 4) * FPS, text])
    film.say('Sixteen tiles, 8 pixels by 16 lines. Tiles 1 to 4 are the solid ones')
    film.still(os.path.join(ROOT, 'lesson', 'land.png'), 6)
    film.say('Eleven sprites: Pip looking right, the same looking left, a snowman and the star')
    film.still(os.path.join(ROOT, 'lesson', 'pip.png'), 6)
    film.hush(0)


def sheet(name):
    with open(os.path.join(ROOT, 'lesson', name), encoding='latin-1') as f:
        return sbspr.from_text(f.read())


def part2(film):
    """Pictures: the sprite editor."""
    boot(film, WORK_DISC)
    film.say('The work disc: the three programs, and room to work. RUN"DISC, then 3: the sprite editor')
    run_disc(film, '3')
    film.secs(5)
    s = Sprites(film)
    film.say('ESC N: a new sheet. Mode 0, 8 pixels wide, 16 lines high')
    film.keys(ESC, 'n')
    film.secs(0.5)
    film.keys('0', RETURN, '8', RETURN, '16', RETURN)
    film.secs(1)
    film.say('Pen 5, and I seven times: its colour is now ink 9, a dark green')
    film.keys('5', 'iiiiiii')
    film.say('Pen 7: ink 11, a blue for the ice')
    film.keys('7', 'iii')
    film.say('X to pen 11: ink 12, for the wood')
    film.keys('xxxx', 'iii')
    film.say('The first picture stays empty: tile 0 is nothing. N: the next picture, tile 1, the snow')
    film.keys('n')
    snow = sheet('land.txt').pictures[1]
    film.faster(3)
    film.say('Pen 12, and F fills the picture with dark blue')
    s.pen(12)
    s.go(0, 0)
    film.keys('f')
    film.run(9)
    film.say('Pen 1: the white of the snow, a dot at a time with SPACE')
    s.draw(snow, [1])
    film.say('Pen 15: the shadow where the snow ends')
    s.draw(snow, [15])
    film.say('Pen 7: lighter dots in the blue')
    s.draw(snow, [7])
    film.faster(1)
    film.say('The small picture at the top right is the tile as the game will show it')
    film.secs(2)
    film.say('ESC T: saved as tiles, with the name LAND')
    film.keys(ESC, 't')
    film.secs(0.5)
    film.keys(*[DEL] * 5, 'land', RETURN)
    saving(film, 'LAND.TIL')
    if sbspr.sheet_of(saved(film, 'LAND.TIL')[0])[0].pictures[1] != snow:
        raise RuntimeError('the snow is not the snow of land.txt')
    film.say('ESC N, and RETURN three times: a new sheet of the same size, for the sprites')
    film.keys(ESC, 'n')
    film.secs(0.5)
    film.keys(RETURN, RETURN, RETURN)
    film.secs(1)
    elf = sheet('pip.txt').pictures[0]
    film.faster(3)
    for pen, text in ((2, 'Pen 2: the red of his hat and his legs'), (1, 'Pen 1: the fur of the hat, and its bobble'),
                      (14, 'Pen 14: his face and his hands'), (12, 'Pen 12: his eyes'),
                      (4, 'Pen 4: his green coat'), (11, 'Pen 11: his belt'), (3, 'Pen 3: its buckle'),
                      (10, 'Pen 10: his shoes')):
        film.say(text)
        s.draw(elf, [pen])
    film.faster(1)
    film.say('Pip. ESC S: saved as sprites, with the name PIP')
    film.keys(ESC, 's')
    film.secs(0.5)
    film.keys(*[DEL] * 5, 'pip', RETURN)
    saving(film, 'PIP.SPR')
    if sbspr.sheet_of(saved(film, 'PIP.SPR')[0])[0].pictures[0] != elf:
        raise RuntimeError('Pip is not the Pip of pip.txt')
    film.say('The other pictures take an evening. The lesson disc has them all: changing discs')
    change_disc(film, LESSON_DISC)
    film.secs(2)
    film.say('ESC L PIP: the eleven sprites, four looking right, four looking left, a snowman and the star')
    film.keys(ESC, 'l')
    film.secs(0.5)
    film.keys('pip', RETURN)
    film.secs(3)
    film.say('RETURN: the pictures one after the other, as a game shows them')
    film.keys(RETURN)
    film.secs(6)
    film.keys(DOWN)
    film.say('ESC L LAND: the sixteen tiles. N goes from one to the next')
    film.keys(ESC, 'l')
    film.secs(0.5)
    film.keys('land', RETURN)
    film.secs(2)
    for _ in range(15):
        film.keys('n')
        film.secs(0.5)
    film.hush()


def part3(film):
    """The world: the map editor (straight after part 2, the sprite editor still running)."""
    s = Sprites(film)
    film.say('TAB: the map. A cell is a tile; a screen of 20 by 11 cells is one room')
    film.keys(TAB)
    film.secs(1.5)
    film.say('ESC N: a new map of 60 columns and 22 rows, three rooms across and two down')
    film.keys(ESC, 'n')
    film.secs(0.5)
    film.keys('60', RETURN, '22', RETURN)
    film.secs(1)
    world = sheet('world.txt').cells
    film.faster(3)
    film.say('X and Z choose the tile, SPACE puts it: tile 1, snow, along the bottom row')
    s.put(1, [(column, 10) for column in range(20)])
    film.say('Tile 2, bricks of ice, down the left edge')
    s.put(2, [(0, row) for row in range(10)])
    film.say('The tree is four tiles: 9 and 10, and under them 11 and 12')
    s.put(9, [(4, 8)])
    s.put(10, [(5, 8)])
    s.put(11, [(4, 9)])
    s.put(12, [(5, 9)])
    film.say('Wooden steps, tile 4, each a tile higher than the last, and a present above them')
    s.put(4, [(12, 9), (14, 8), (15, 7), (16, 7), (17, 7)])
    s.put(5, [(16, 6)])
    film.say('Snowflakes in the sky, tile 15')
    s.put(15, [(column, row) for row in range(11) for column in range(20) if world[row][column] == 15])
    film.faster(1)
    film.say('Home. The other five rooms are made the same way')
    film.secs(2.5)
    film.say('On the lesson disc the world is finished: ESC L WORLD')
    film.keys(ESC, 'l')
    film.secs(0.5)
    film.keys('world', RETURN)
    film.secs(3)
    film.faster(2)
    for (column, row), text in (((26, 5), 'The field: a hole in the floor, and a wall with ice at its foot'),
                                ((46, 5), 'The tower: the candle'),
                                ((46, 16), 'The grotto: the star, behind ice'),
                                ((26, 16), 'The cave: a stair of ledges under the hole, each two tiles above the last'),
                                ((6, 16), 'The deep: the boots'),
                                ((6, 5), 'Home again. Tile 13 marks where a room\'s snowman starts')):
        film.say(text)
        s.cell(column, row)
        film.run(30)
    film.faster(1)
    film.secs(1)
    film.hush()


def part4(film):
    """The tune: the tracker."""
    boot(film, LESSON_DISC)
    film.say('RUN"DISC, then 2: the tracker. Three voices, sixteen steps to a bar')
    run_disc(film, '2')
    film.secs(5)
    film.say('ESC C: the scale is Happy, the major scale. Every letter key is a note of it')
    film.keys(ESC, 'c')
    film.secs(1)
    film.say('ESC B 8: the tune has eight bars')
    film.keys(ESC, 'b')
    film.secs(0.5)
    film.keys('8', RETURN)
    film.secs(1)
    film.say('TAB TAB: voice 3. ESC R: a drum beat')
    film.keys(TAB, TAB, ESC, 'r')
    film.secs(1.5)
    film.say('ESC Y copies the bar. SHIFT and cursor down, ESC P: pasted into the next bar, seven times')
    film.keys(ESC, 'y')
    for _ in range(7):
        film.keys(S_DOWN, ESC, 'p')
    film.secs(1)
    film.say('CTRL and cursor up: back to the start. TAB: voice 1, the melody')
    film.keys(C_UP, TAB)
    melody, bass = lesson_keys()
    film.faster(3)
    film.say('The melody, a letter for a note, cursor down for an empty step')
    film.keys(*melody)
    film.faster(1)
    film.say('CTRL and cursor up, TAB: voice 2. 5 is the bass sound, the comma an octave lower')
    film.keys(C_UP, TAB, '5', ',')
    film.faster(3)
    film.say('The bass: the first note of each half bar')
    film.keys(*bass)
    film.faster(1)
    film.say('COPY: the whole tune from the start, three voices')
    film.keys(COPY)
    film.secs(15.5)
    film.keys(DOWN)
    film.say('ESC S: saved as SONG, 567 bytes. The game will load it and say MUSIC')
    film.keys(ESC, 's')
    film.secs(0.5)
    film.keys(*[DEL] * 4, 'song', RETURN)
    saving(film, 'SONG.BAK')
    if saved(film, 'SONG.MUS')[0] != pip.files()['SONG.MUS']:
        raise RuntimeError('the tune typed is not SONG.MUS')
    film.hush()


def text_of(step):
    with open(os.path.join(ROOT, 'lesson', 'pip.steps'), encoding='latin-1') as f:
        return sblesson.step(f.read(), step)


def f5(film, step, ready):
    """f5: compile and run the step, until `ready` says the program has come so far."""
    v = Variables(film.m, '\n'.join(text_of(step)) + '\n', debug=True)
    for name, count in (('x', 2), ('total', 2), ('flx', 40)):
        if name in v.places:
            v.clear(name, count)
    if 'world' in v.places:
        v.clear('world', 1326)
    if 'tiles' in v.places:
        v.clear('tiles', 1049)
    film.say('f5: the program is compiled, and runs', least=1.5)
    film.keys(F5)
    film.until(lambda: ready(v), 60)
    return v


def loaded(v):
    if 'world' in v.places:
        return v.bytes('world', 1326)[1320:1323] == b'SBA'
    return v.bytes('tiles', 1049)[1024:1027] == b'SBP'


def stop(film):
    """ESC, held: a program run with f5 looks at it once a frame, wherever it
    may go round again; a moment's press could be read by INKEY$ first."""
    film.key(ESC, hold=25)


def run_step(film, step):
    if step == 1:
        film.say('f5: the program is compiled, and runs')
        film.keys(F5)
        film.secs(5)
        film.say('The title. The program waits for a key')
        film.secs(2)
        film.keys(SPACE)
        film.secs(1)
        film.say('The program has ended. Its screen stays until a key')
        film.secs(1)
        film.keys(SPACE)
    elif step == 2:
        f5(film, 2, loaded)
        film.secs(1)
        film.say('A key: the title goes, and the tiles and sprites are shown, in the colours of the files')
        film.keys(SPACE)
        film.secs(5)
        film.keys(SPACE)
        film.secs(1)
        film.keys(SPACE)
    elif step == 3:
        f5(film, 3, loaded)
        film.secs(1)
        film.keys(SPACE)
        film.say('Home: a room of the world, copied out of WORLD.MAP and drawn by DRAWMAP')
        film.secs(3)
        film.say('The cursor keys go from room to room')
        for key in (RIGHT, RIGHT, DOWN, LEFT, LEFT, UP):
            film.keys(key)
            film.secs(1.5)
        film.say('ESC stops the program')
        stop(film)
        film.secs(1.5)
    else:
        v = f5(film, step, loaded if step < 7 else (lambda v: loaded(v) and v('total') == 7) if step < 9
               else (lambda v: loaded(v) and v('total') == 7 and v.bytes('flx', 40) != bytes(40)))
        film.secs(1)
        if step == 9:
            film.say('The title: snow falls, and the tune of the tracker plays')
            film.secs(6)
        g = Player(film, v)
        play(film, g, lambda g: (yield from chain(game_start(g, step >= 5), STEP_PLAY[step](film, g))), narrate=step >= 7)
        film.secs(1)
        film.say('ESC stops it')
        stop(film)
        film.secs(1.5)
    film.hush()


def play4(film, g):
    film.tell('P walks right, O walks left. He walks through the tree and the walls: nothing stops him yet')
    g.hold(pip.KEY_RIGHT)
    for _ in range(120):
        yield
    g.hold(pip.KEY_LEFT)
    for _ in range(200):
        yield
    g.hold()


def play5(film, g):
    film.tell('He stands on the snow. SPACE jumps: a tile and a half')
    yield from g.wait(20)
    yield from g.jump()
    yield from g.wait(20)
    film.tell('The bricks stop him')
    yield from g.walk(8)
    yield from g.wait(25)
    film.tell('Up the wooden steps, a jump for each')
    yield from over_the_steps(g)
    film.tell('The present is there, but he cannot take it yet')
    yield from g.walk(130)
    yield from g.wait(50)


def play6(film, g):
    film.tell('Off the right edge of the screen: the next room')
    yield from down_the_hole(g)
    film.tell('He fell into the cave, and came down its stair of ledges')
    yield from g.wait(40)
    film.tell('Back up? Each ledge is two tiles above the last: too high')
    yield from g.jump(pip.LEFT, 110, above=96)
    yield from g.landed()
    yield from g.wait(30)
    yield from g.walk(112)
    yield from g.stand(144)
    yield from g.leave(pip.LEFT, pip.DEEP)
    yield from g.wait(50)


def play7(film, g):
    yield from down_the_hole(g)
    yield from g.walk(112)
    yield from g.stand(144)
    yield from g.leave(pip.LEFT, pip.DEEP)
    yield from g.walk(140)
    yield from g.jump(pip.LEFT, 112)
    yield from g.stand(144)
    yield from g.walk(108)
    for x, y in ((98, 128), (82, 112), (66, 96), (50, 80), (30, 64)):
        yield from g.jump(pip.LEFT, x)
        yield from g.stand(y)
    yield from g.walk(26)
    yield from g.wait(60)
    film.tell('A jump with the boots')
    yield from g.walk(60)
    yield from g.jump()
    yield from g.wait(60)


def play8(film, g):
    yield from over_the_steps(g)
    yield from g.walk(130)
    yield from g.leave(pip.RIGHT, pip.FIELD)
    film.tell('The field has a snowman, beyond the hole')
    yield from g.landed()
    for hearts in (2, 1, 0):
        yield from g.walk(62)
        yield from g.jump(pip.RIGHT)
        g.hold(pip.KEY_RIGHT)
        for _ in range(600):
            if g.value('hearts') == hearts:
                break
            yield
        g.hold()
        for _ in range(110):
            if g.value('over'):
                break
            yield
    for _ in range(150):
        yield


def play9(film, g):
    film.tell('This is the game')
    yield from over_the_steps(g)
    yield from g.walk(130)
    yield from g.wait(30)


STEP_PLAY = {4: play4, 5: play5, 6: play6, 7: play7, 8: play8, 9: play9}


def part5(film, first=1, last=9):
    """The program, step by step."""
    boot(film, LESSON_DISC)
    film.say('RUN"DISC, then 1: the SuperBasic editor')
    run_disc(film, '1')
    film.secs(8)
    editor = Editor(film)
    if first > 1:
        film.keys(F3)
        film.secs(0.5)
        film.keys('step%d.sb' % (first - 1), RETURN)
        film.secs(6)
        editor.lines = text_of(first - 1)
    titles = step_titles()
    for step in range(first, last + 1):
        film.say('Step %d: %s' % (step, titles[step]), least=3)
        film.secs(2.5)
        film.faster(5)
        editor.change(text_of(step), film.say)
        film.faster(1)
        editor.check()
        film.secs(1.5)
        run_step(film, step)
    film.hush()


def part6(film):
    """Built with f9, and played through (straight after part 5)."""
    film.say('f2: the text saved, as PIP.SB')
    film.keys(F2)
    film.secs(0.5)
    film.keys(*[DEL] * 12, 'pip.sb', RETURN)
    film.secs(8)
    film.say('f9: the program built without the checks, as PIP.BIN')
    film.keys(F9)
    film.secs(0.5)
    film.keys(*[DEL] * 12, 'pip', RETURN)
    film.secs(20)
    boot(film, LESSON_DISC)
    film.say('The machine reset: RUN"PIP starts the game from BASIC, with no editor')
    film.keys('run"pip\n')
    with open(os.path.join(ROOT, 'lesson', 'pip.sb'), encoding='latin-1') as f:
        v = Variables(film.m, f.read())
    v.clear('total', 2)
    film.until(lambda: v('total') == 7, 60)
    film.secs(3)
    film.say('The whole game, played through: the keys of each turn are those of the player of the tests')
    film.key(' ', hold=5)
    film.until(lambda: v('x') == 64, 10, step=1)
    g = replay(film, v, lambda: v('over'))
    if (v('over'), v('gifts'), v('hearts')) != (2, 7, 3):
        raise RuntimeError('the game was not won as in the tests: ' + g.state())
    film.secs(5)
    film.say('Pip and the Star: pictures, map, tune and program, all made on the CPC')
    film.secs(5)
    film.hush()


PARTS = [part0, part1, part2, part3, part4, part5, part6]


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--parts', default='0123456', help='which parts, as digits (default all)')
    parser.add_argument('--steps', default='1-9', help='the steps of part 5, as FIRST-LAST')
    parser.add_argument('--again', action='store_true',
                        help='make the video again from the film of the last run (build/film/lesson_raw.mkv)')
    args = parser.parse_args()
    if args.again:
        import json
        film = Film.__new__(Film)
        film.raw = os.path.join(OUT, 'lesson_raw.mkv')
        film.psg = []
        with open(os.path.join(OUT, 'lesson.json')) as f:
            kept = json.load(f)
        film.subs, film.stills, film.frames = kept['subs'], [tuple(s) for s in kept['stills']], kept['frames']
        film.make()
        return
    film = Film()
    for digit in args.parts:
        if digit == '5':
            first, last = map(int, args.steps.split('-'))
            part5(film, first, last)
        else:
            PARTS[int(digit)](film)
    film.finish()


if __name__ == '__main__':
    main()
