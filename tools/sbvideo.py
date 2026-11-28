#!/usr/bin/env python3
"""A video of a SuperBasic program as it runs in the Z80 emulator of the
tests: every frame drawn from screen memory, and the sound made from what
the program gives the sound chip.

usage: sbvideo.py PROGRAM.sb OUT.mp4 [seconds]      (60 without)

It needs ffmpeg, Pillow and the built runtime (make). What it is and is
not:

- the picture is screen memory at each FRAME of the program, in mode 0
  only, with the inks the program set. It is the whole frame as it stands
  then: where the beam of a real screen is while things are drawn does
  not show (docs/CODEGEN.md, section 10);
- the firmware is not there, so text is drawn by this tool, with letters
  of its own and not the machine's;
- the sound is three square waves and noise at the periods and volumes
  the runtime writes to the chip, once a frame. It is close to what the
  chip does and not the same;
- a FRAME of the program is a frame of the video, however long the
  program took to come to it. A real machine shows a frame twice when a
  turn is longer than a frame: how many were is said at the end;
- nothing is pressed, unless a script holds the joystick as
  tools/stypeplay.py does;
- the last second fades out.
"""
import os
import random
import subprocess
import sys
import tempfile
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))

from PIL import Image

from common import FIRMWARE, Computer, runtime_entries
from sbcompiler import compile_source
from screen import encode

OFFSET = 0x40 + 43                      # rt_scr_offset
RATE = 44100
PER_FRAME = RATE // 50
LONG = 47000                            # T-states here that fill a frame of the machine (docs/CODEGEN.md)
LEVEL = [0] + [round(127 * 2 ** ((v - 15) / 2)) for v in range(1, 16)]

# Letters of this tool's own, 5 by 7 in a cell of 8 by 8.
FONT = {
    'A': '.###. #...# #...# ##### #...# #...# #...#', 'B': '####. #...# #...# ####. #...# #...# ####.',
    'C': '.#### #.... #.... #.... #.... #.... .####', 'D': '####. #...# #...# #...# #...# #...# ####.',
    'E': '##### #.... #.... ####. #.... #.... #####', 'F': '##### #.... #.... ####. #.... #.... #....',
    'G': '.#### #.... #.... #.### #...# #...# .####', 'H': '#...# #...# #...# ##### #...# #...# #...#',
    'I': '.###. ..#.. ..#.. ..#.. ..#.. ..#.. .###.', 'J': '..### ...#. ...#. ...#. ...#. #..#. .##..',
    'K': '#...# #..#. #.#.. ##... #.#.. #..#. #...#', 'L': '#.... #.... #.... #.... #.... #.... #####',
    'M': '#...# ##.## #.#.# #.#.# #...# #...# #...#', 'N': '#...# ##..# #.#.# #..## #...# #...# #...#',
    'O': '.###. #...# #...# #...# #...# #...# .###.', 'P': '####. #...# #...# ####. #.... #.... #....',
    'Q': '.###. #...# #...# #...# #.#.# #..#. .##.#', 'R': '####. #...# #...# ####. #.#.. #..#. #...#',
    'S': '.#### #.... #.... .###. ....# ....# ####.', 'T': '##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..',
    'U': '#...# #...# #...# #...# #...# #...# .###.', 'V': '#...# #...# #...# #...# #...# .#.#. ..#..',
    'W': '#...# #...# #...# #.#.# #.#.# ##.## #...#', 'X': '#...# #...# .#.#. ..#.. .#.#. #...# #...#',
    'Y': '#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..', 'Z': '##### ....# ...#. ..#.. .#... #.... #####',
    '0': '.###. #...# #..## #.#.# ##..# #...# .###.', '1': '..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.',
    '2': '.###. #...# ....# ..##. .#... #.... #####', '3': '####. ....# ....# .###. ....# ....# ####.',
    '4': '#..#. #..#. #..#. ##### ...#. ...#. ...#.', '5': '##### #.... ####. ....# ....# #...# .###.',
    '6': '.###. #.... #.... ####. #...# #...# .###.', '7': '##### ....# ...#. ..#.. ..#.. ..#.. ..#..',
    '8': '.###. #...# #...# .###. #...# #...# .###.', '9': '.###. #...# #...# .#### ....# ....# .###.',
    '-': '..... ..... ..... ##### ..... ..... .....', '.': '..... ..... ..... ..... ..... .##.. .##..',
    ':': '..... .##.. .##.. ..... .##.. .##.. .....', '!': '..#.. ..#.. ..#.. ..#.. ..#.. ..... ..#..',
    ' ': '..... ..... ..... ..... ..... ..... .....',
}
UNKNOWN = '##### #...# #...# #...# #...# #...# #####'


def colour(number):
    """A colour of the firmware, 0 to 26, as red, green, blue."""
    part = (0, 128, 255)
    return part[number // 3 % 3], part[number // 9], part[number % 3]


class Film:
    def __init__(self, source, seconds):
        self.program = compile_source(source, runtime_entries())
        self.computer = computer = Computer()
        self.seconds = seconds
        self.frames = seconds * 50
        self.inks = [1, 24, 20, 6, 26, 0, 2, 8, 10, 12, 14, 16, 18, 22, 1, 16]     # as the firmware starts
        self.column = self.row = 0
        self.pen = 1
        self.registers = [0] * 16
        self.at = 0                     # samples made
        self.phase = [0.0, 0.0, 0.0]    # where each channel is in its wave, in half waves
        self.before = 0
        self.long = 0                   # frames a real machine would take two for
        self.noise = [random.Random(1986).getrandbits(1) for i in range(1 << 16)]
        self.left = bytes(self.pen_of(byte, 0) for byte in range(256))
        self.right = bytes(self.pen_of(byte, 1) for byte in range(256))
        for name, handler in (('TXT_OUTPUT', self.output), ('TXT_SET_CURSOR', self.cursor),
                              ('TXT_SET_PEN', self.set_pen), ('SCR_SET_INK', self.ink),
                              ('SCR_SET_MODE', self.mode), ('MC_SOUND_REGISTER', self.sound)):
            computer.trap(FIRMWARE[name], handler)
        computer.on_frame = self.frame

    @staticmethod
    def pen_of(byte, pixel):
        return sum((byte >> (bit - pixel) & 1) << n for n, bit in enumerate((7, 3, 5, 1)))

    # What the firmware would do.

    def mode(self, cpu):
        if cpu.a != 0:
            sys.exit('sbvideo: mode 0 only')
        self.computer.poke(0xC000, bytes(0x4000))
        self.column = self.row = 0

    def ink(self, cpu):
        self.inks[cpu.a & 15] = cpu.bc >> 8

    def cursor(self, cpu):
        self.column, self.row = (cpu.hl >> 8) - 1, (cpu.hl & 255) - 1

    def set_pen(self, cpu):
        self.pen = cpu.a & 15

    def output(self, cpu):
        code = cpu.a
        if code == 13:
            self.column = 0
        elif code == 10:
            self.row += 1
        elif code >= 32:
            self.letter(chr(code))
            self.column += 1

    def letter(self, character):
        rows = ['.....'] + FONT.get(character.upper(), UNKNOWN).split()
        start = self.computer.word(OFFSET) + self.row * 80 + self.column * 4
        for line, dots in enumerate(rows):
            dots = (dots + '...')[:8]
            for byte in range(4):
                pens = [self.pen if dot == '#' else 0 for dot in dots[byte * 2:byte * 2 + 2]]
                self.computer.poke(0xC000 + line * 0x800 + ((start + byte) & 0x7FF), [encode(0, pens)])

    def sound(self, cpu):
        self.registers[cpu.a & 15] = cpu.bc & 255

    # A frame: its picture, and a fiftieth of a second of each channel.

    def frame(self, number):
        if number > self.frames:
            raise StopIteration
        if self.computer.elapsed - self.before > LONG:
            self.long += 1
        self.before = self.computer.elapsed
        self.picture()
        for channel in range(3):
            self.waves[channel].writeframesraw(self.fiftieth(channel))
        self.at += PER_FRAME

    def picture(self):
        computer = self.computer
        screen = bytes(computer.cpu.memory[0xC000:0x10000])
        offset = computer.word(OFFSET)
        if 'stepping' in self.program.variables:        # a step that the chip has not been told of yet
            offset -= 2 * computer.peek(self.program.variables['stepping'][0])[0]
        out = bytearray(160 * 200)
        line_of_pens = bytearray(160)
        for row in range(25):
            start = (offset + row * 80) & 0x7FF
            for line in range(8):
                block = line * 0x800
                data = screen[block + start:block + start + 80]
                if start + 80 > 0x800:
                    data = screen[block + start:block + 0x800] + screen[block:block + start + 80 - 0x800]
                line_of_pens[0::2] = data.translate(self.left)
                line_of_pens[1::2] = data.translate(self.right)
                at = (row * 8 + line) * 160
                out[at:at + 160] = line_of_pens
        image = Image.frombytes('P', (160, 200), bytes(out))
        image.putpalette([part for ink in self.inks for part in colour(ink)])
        self.video.stdin.write(image.convert('RGB').tobytes())

    def fiftieth(self, channel):
        registers = self.registers
        period = registers[channel * 2] | (registers[channel * 2 + 1] & 15) << 8
        level = LEVEL[registers[8 + channel] & 15]
        tone = not registers[7] >> channel & 1 and period > 0
        noise = not registers[7] >> (3 + channel) & 1
        hiss = max(1, registers[6] & 31)
        # The chip's clock is a megahertz: a tone is high for 8 * period of
        # them and low for as many, and the noise changes every 16 * hiss.
        step = 1250 / (441 * period) if tone else 0
        first = self.phase[channel]
        self.phase[channel] = (first + PER_FRAME * step) % 2
        if level == 0 or not (tone or noise):
            return bytes([128]) * PER_FRAME
        low, high = 128 - level, 128 + level
        table, at = self.noise, self.at
        if tone and noise:
            return bytes(high if int(first + i * step) & 1 and table[(at + i) * 625 // (441 * hiss) & 0xFFFF]
                         else low for i in range(PER_FRAME))
        if tone:
            return bytes(high if int(first + i * step) & 1 else low for i in range(PER_FRAME))
        return bytes(high if table[(at + i) * 625 // (441 * hiss) & 0xFFFF] else low for i in range(PER_FRAME))

    def make(self, path):
        folder = tempfile.mkdtemp(prefix='sbvideo')
        silent = os.path.join(folder, 'picture.mp4')
        names = [os.path.join(folder, 'channel%d.wav' % channel) for channel in range(3)]
        self.waves = []
        for name in names:
            out = wave.open(name, 'wb')
            out.setnchannels(1)
            out.setsampwidth(1)
            out.setframerate(RATE)
            self.waves.append(out)
        quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # A pixel of mode 0 is twice as wide as it is high.
        seconds = self.seconds
        self.video = subprocess.Popen(
            ['ffmpeg', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '160x200', '-r', '50', '-i', '-',
             '-vf', 'scale=640:400:flags=neighbor,pad=768:544:64:72:black,fade=t=out:st=%d:d=1' % (seconds - 1),
             '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', silent],
            stdin=subprocess.PIPE, **quiet)
        try:
            self.computer.run(self.program.code, max_ticks=self.frames * 80000)
        except StopIteration:
            pass
        self.video.stdin.close()
        self.video.wait()
        for out in self.waves:
            out.close()
        subprocess.run(['ffmpeg', '-y', '-i', silent] + [part for name in names for part in ('-i', name)]
                       + ['-filter_complex', '[1:a][2:a][3:a]amix=inputs=3:normalize=0,volume=0.3,'
                          'afade=t=out:st=%d:d=1[a]' % (seconds - 1),
                          '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k',
                          '-shortest', path], check=True, **quiet)
        for name in names + [silent]:
            os.remove(name)
        os.rmdir(folder)
        print('%d frames; %d of them took the program more than %d T-states' % (self.frames, self.long, LONG))


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    with open(sys.argv[1], encoding='latin-1') as f:
        source = f.read()
    Film(source, int(sys.argv[3]) if len(sys.argv) == 4 else 60).make(sys.argv[2])


if __name__ == '__main__':
    main()
