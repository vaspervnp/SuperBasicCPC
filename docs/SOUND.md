# Sound: envelopes, effects and music

What `sound`, `env`, `sfx` and `music` do, how a tune is written, and what
it all costs. [examples/sound.sb](../examples/sound.sb) plays a tune of three
channels with two effects over it; its notes are in
[examples/sound.txt](../examples/sound.txt). The second game,
[examples/glimmer.sb](../examples/glimmer.sb), has three tunes and two
effects, in [examples/glimmer.txt](../examples/glimmer.txt): one for its
title, one that goes round while the cave goes by, one for the end.

Everything here was tried in a Z80 emulator, where every byte given to the
sound chip is checked ([tests/test_sound.py](../tests/test_sound.py)), and
in **Caprice32 4.6.0**, where a program watched the chip's registers change
as the interrupt played. **Nobody has listened to it**: the emulator ran
without sound. Nothing was run on a real CPC.

## The statements

| Statement | |
|---|---|
| `sound channel, period, volume [, frames]` | A plain tone (section 6 of [LANGUAGE.md](LANGUAGE.md)). |
| `env n, attack, decay, sustain, release` | Sets envelope `n`, 1 to 7. |
| `sfx channel, address` | Channel 1, 2 or 3 plays the stream at `address`, over the music. `sfx channel, 0` stops it. |
| `music address` | Plays the tune at `address`, round and round. `music 0` stops it. |

```basic
env 1, 1, 6, 9, 8             ' a quick start, down to 9 of 15, held, and a tail
music @jingle
...
if hit then sfx 3, @boom
```

`address` is written `@label`: the label of the `bytes` of a stream, or of
the three `words` of a tune.

### Voices

There are six voices. Three play the music, one for each channel of the
chip. The other three are for effects, and for `sound`: while one of them
has something to play, its channel gives that, and the music goes on under
it, unheard, so that it is in the right place when the effect ends. A
`sound` with a period or a volume of 0 ends an effect at once.

All of it is played by the frame interrupt, fifty times a second, whatever
the program is doing: the tune keeps its time when a turn of the game takes
two frames, and a `sound` of 25 frames lasts half a second in a program that
never comes to a `frame`.

### Envelopes

An envelope shapes the volume of a note in four stages:

| | |
|---|---|
| `attack` | Frames from silence up to the full volume of the note. 0: at once. |
| `decay` | Frames from there down to the sustain level. 0: at once. |
| `sustain` | 0 to 15: how much of the full volume is held for the rest of the note. 0: the note dies away and ends. |
| `release` | Frames from the sustain level to silence when the note ends. 0: at once. |

The volume moves in sixteenths of a step and never slower than one
sixteenth a frame, so the longest attack is 240 frames. Envelope 0 is the
plain one and cannot be changed: full at once, silent at once. A note of
the volume `v` sounds at `v` times what the envelope gives, over 15.

`sound` always uses the plain envelope. A stream chooses its envelope.

## Streams

A stream is bytes: the notes of one voice, and what changes between them.

| Bytes | |
|---|---|
| `1`…`96`, *length* | A note. 1 is the C at 32.7 Hz, 13 the C above it, 46 the A at 440 Hz. |
| `0`, *length* | A rest: the note that sounds goes to its release. |
| `&80`…`&8F` | The volume, 0 to 15, of the notes that follow. |
| `&90`…`&97` | Their envelope. |
| `&A0`, *n* | Noise: bits 0 to 4 its period, 1 to 31 (0: none); bit 7 set: the noise alone, no tone. |
| `&A2`, *low*, *high* | A slide: so much is added to the period every frame of a note, from its second frame on. 0: none. |
| `&A3`, *n* | The tempo: `n` frames to a step. |
| `&FE` | From the start of the stream again. |
| `&FF` | The end: the voice has nothing more to play. |

A *length* is in steps, 1 to 255. A stream starts with 6 frames to a step,
volume 12, the plain envelope, no noise and no slide. The chip has one
noise generator: two voices that want noise get the period of the one on
the higher channel.

The period of a note is 62500 over its pitch, to the nearest whole number:
the twelve of the lowest octave are in the runtime (1911, 1804, 1703, 1607,
1517, 1432, 1351, 1276, 1204, 1136, 1073, 1012), and each octave above
halves them.

A **tune** is three words, the addresses of the streams of channels 1, 2
and 3, 0 for a channel with nothing to play:

```basic
:jingle
  words @jingle_a, @jingle_b, 0
:jingle_a
  bytes &A3, &06, &91, &25, &02, &29, &02, &FE
```

A stream that never comes to a note (a `&FE` straight after the start, a
byte that means nothing) is given up after sixteen bytes: it cannot hold
the machine.

## Writing a tune: tools/sbmusic.py

Nobody writes those bytes by hand.
[tools/sbmusic.py](../tools/sbmusic.py) turns a text file of notes into the
`words` and `bytes` lines, to be put in the program:

```
python3 tools/sbmusic.py examples/sound.txt
```

```
tune jingle
tempo 6
a: @1 v13 o4 l8  c e g > c < | g e c4
b: @2 v11 o2 l4  c g | c g

effect laser
a: t1 v15 s10 o6 c8.
```

| Line | |
|---|---|
| `tune name` | A tune follows. It plays round; with a line `once`, to its end only. |
| `effect name` | A sound effect follows: one stream, `a:`, played once. |
| `tempo n` | Frames in a sixteenth, for the channels that follow. 6 is 125 quarter notes a minute; 5 is 150, 7 is 107, 8 is 94. |
| `a:` `b:` `c:` | Notes for that channel; more lines go on from the last. |
| `' text` | A comment. |

| In the notes | |
|---|---|
| `c d e f g a b` | A note. `c#` or `c+` is a semitone up, `c-` one down. |
| `r` | A rest. |
| `c4` `c8.` `r2` | With its length: 1 a whole note, 2, 4, 8, 16; a dot makes it half as long again. |
| `l8` | The length of the notes that say none (4 at first). |
| `o4` `>` `<` | The octave, 1 to 8 (4 at first: its A is 440 Hz); one up; one down. |
| `v12` | The volume. |
| `@2` | The envelope. |
| `n5` `n0` | Noise of that period with the tone; none. |
| `x5` | Noise alone: a drum. |
| `s-4` `s0` | A slide; none. |
| `t6` | The tempo, from here on in this channel. |
| `\|` | Nothing: for the eye. |

There are no triplets and no notes shorter than a sixteenth; a note longer
than a whole one is written as two, and sounds as two. This is the
project's own way of writing music; the notes of a tune made in a tracker
can be turned into it.

## A tune from a tracker: tools/sbmod.py

[tools/sbmod.py](../tools/sbmod.py) reads a module, the `.MOD` of four
channels and 31 samples that ProTracker wrote on the Amiga and that
today's trackers still save, and writes the text above:

```
python3 tools/sbmod.py SONG.MOD --sample 2=@2 --sample 3=x7 > song.txt
python3 tools/sbmusic.py song.txt
```

```
' jig, from a module called "test tune": 24 rows of its channels 1, 2, 3.
'   sample 1 "lead": envelope 1
'   sample 2 "bass": envelope 2
'   sample 3 "snare": a drum, x7
tune jig
tempo 3
a: @1 v11 o4 c8 e8 g4 v7 o5 c8 r4. | t6 v11 o3 a8. o4 a#4 r16
b: @2 v15 o3 c2 g2 | t6 a2
c: r4 x7 v9 o4 c2 c4 | t6 r2
```

The text is there to be read and changed before `sbmusic.py` has it.

| Option | |
|---|---|
| `--name NAME` | The name of the tune; the file's, without this. |
| `--channels 1,2,4` | Which three (or fewer) channels of the module become `a`, `b` and `c`. 1, 2 and 3 without this. |
| `--octave N` | The octave the module's `C-2` becomes, and the others with it: 4 without this. |
| `--sample 3=@2` | Sample 3 is played with envelope 2. Every sample is envelope 1 without this. |
| `--sample 5=x7` | Sample 5 is a drum: noise of period 7, with no tone. |
| `--once` | The tune ends. Without this it goes round. |

The chip has three square waves and noise, and a module is made of
recorded sounds, so only a part of a module can be taken:

- **Taken:** the notes and the row each starts on (a row is a sixteenth);
  the speed and the tempo, as frames in a sixteenth, rounded; the order
  of the patterns, with jumps and breaks, to the end or to a row that was
  played before; the volume of a sample or of the effect `C`, as 0 to 15;
  a `C00` as the end of a note.
- **Left to the writer:** what each sample sounds like. A sample becomes
  an envelope (which the program sets with `env`) or a drum, by the
  `--sample` options. A note is written at the longest length that fits
  before the next thing in its channel, and the rest of the time is
  silence: how long a note sounds is the envelope's business.
- **Left out:** the fourth channel, the samples themselves, and every
  other effect: arpeggio, slides, vibrato, the volume slide, the fine
  tunings. A module with more channels (`6CHN`, `8CHN`) is read, three of
  its channels at a time; other formats (`.XM`, `.S3M`, `.IT`) are not.

It was tried on modules the tests put together byte by byte
([tests/test_sound.py](../tests/test_sound.py)), which are then played by
the runtime and the notes that reach the chip compared. No module saved by
a tracker has been through it, and nobody has heard the result.

## What it costs

T-states of the routine the interrupt calls, each frame, in the Z80
emulator; what the firmware takes to give the chip a register is not in
them (four registers a frame changed in the tune measured).

| | Least | Average | Most |
|---|---|---|---|
| Nothing playing | 28 | 28 | 28 |
| One `sound` | 3,305 | 3,305 | 3,305 |
| A tune of three channels with envelopes | 5,158 | 6,878 | 9,934 |
| The same with an effect over it | 5,783 | 7,453 | 10,455 |

The first figure is all the interrupt does when nothing sounds: it asks
whether a `scroll` is to be told to the display chip (29 of the 57, since
the second game) and whether anything plays. The others are of the sound
routine alone.

A frame is 79,872 T-states: music takes nine hundredths of it, and a frame
in which three notes start an eighth. Before M7 a tone was written to the
chip by `sound` itself and counted down by `frame`: that cost nothing when
nothing sounded, as now, and about 400 a frame otherwise.

The runtime grew by 872 bytes for the sound, to 5,177.

## How it is done

The firmware calls a routine of the runtime's at every frame flyback. That
routine is 18 bytes at the top of free memory, in the central 32K, because
the runtime itself lies under the lower ROM
([MEMORY.md](MEMORY.md)). It counts the frame, puts the lower ROM out of
the way (`KL L ROM DISABLE`), calls the routine down in the runtime
(`rt_flyback`: it tells the display chip of a `scroll`, if there was one,
and plays the sound), and puts the ROMs back as they were
(`KL ROM RESTORE`).

The statements never touch the chip. With the interrupts off, they change
a voice (17 bytes: its stream, its note, where its envelope is), and the
next frame plays it. Only the interrupt writes to the chip, and only the
registers that are not as it last left them.

## Not done

- **Nobody has heard it.** The numbers that go to the chip are right; how
  the envelopes, the example tune and the tunes of the second game sound
  is not known. Those tunes were written by the rules of harmony, not by
  ear.
- **A tracker's player.** The runtime plays its own streams; of a module
  `sbmod.py` takes the notes, and nothing of its samples or effects.
- The player is not fast: nine hundredths of a frame for three channels.
- No vibrato, no arpeggio, no hardware envelopes of the chip.
- What the firmware's `MC SOUND REGISTER` takes was not measured.
