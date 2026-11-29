# The tracker: tunes made on the CPC

SuperBasic's second disc, `build/sbtrack.dsk` (`make tracker`), has a
program on it for making music on the CPC itself, and what it saves is a
file that a SuperBasic program plays with two statements:

```basic
load "TUNE.MUS", @tune(0) : music @tune(0)
```

It is made for people who have never written a note. The letter keys play
the notes of one scale and no others, so whatever is typed fits what is
there already; one key gives a melody that is made up on the spot, one a
bass line under it, one a drum beat; and the tune is drawn beside its notes
as dots that go up when it goes up.

The tracker is a SuperBasic program, 716 lines
([tracker/tracker.sb](../tracker/tracker.sb)), built with the same compiler
as any other. Its text is on the disc as well, for the editor.

![The tracker playing the tune of its disc](img/tracker.png)

## A tune in two minutes

```
RUN"TRACKER
```

1. Press `ESC`, then `M`. The first bar of voice 1 has a melody. `RETURN`
   plays it, round and round; any key stops it. `ESC` `M` again makes
   another: keep the one you like.
2. Press `TAB` to go to voice 2 and `5` for the bass. `ESC` `M` now makes a
   bass line. `RETURN` again: the two go together, because both come from
   the same scale.
3. `TAB` to voice 3, then `ESC` `R`: a drum beat. `R` again is another one;
   there are four.
4. `ESC` `Y` copies the bar. `SHIFT` and cursor down goes to bar 2, and
   `ESC` `P` pastes it there. Move about with the cursor keys and type
   letters over some of its notes, so that bar 2 is not bar 1. Do the same
   for bars 3 and 4, or `ESC` `M` in each.
5. `COPY` plays the whole tune from its start.
6. `ESC` `S`, a name, `RETURN`: it is on the disc as `NAME.MUS`.

## The screen

A tune is three **voices** that sound together: the three columns. Time
goes down the screen in **steps**, sixteen to a **bar**, and one bar is
shown at a time; the tune is 4 bars long when the tracker starts and can be
from 1 to 32. A step of a voice is one of three things:

| Shown | |
|---|---|
| nothing | The step is empty: what sounds goes on sounding. |
| `C-4 Pia` | A note starts here: its name, its octave, and its sound. A drum shows its name alone. |
| `===` | A stop: the voice falls silent. |

So a long note is a note with empty steps under it, and the numbers 01, 05,
09 and 13 are in another colour because they are the four beats of the bar:
notes on those steps are the ones a foot taps to.

The top lines say which scale the keys have, which bar is shown and how
many there are, the speed, the octave, the sound that typed notes will
have, and the tune's name (with a `*` when it has changes that are not
saved). To the right of the voices is **the picture of the tune**: a dot
for each note, further right the higher it is. Under the bar, the middle
row of letter keys is written out with the note each gives now.

## Why whatever is typed fits

A scale is a choice of notes that go well with each other. The tracker's
letter keys are the notes of the chosen scale, in order, and nothing else:

| Row | |
|---|---|
| `A S D F G H J K L` | The scale, from its first note upwards. |
| `Q W E R T Y U I O P` | The same, an octave higher. |
| `Z X C V B N M` | The same, an octave lower. |

| Scale | Notes | |
|---|---|---|
| Easy | 5 | No two of its notes clash, in any order and on any two voices. Start here. |
| Happy | 7 | The major scale. |
| Sad | 7 | The minor scale. |
| Blues | 5 | |
| Desert | 7 | |
| All | 12 | Every note there is: the keys go up a semitone at a time. For people who know which ones they want. |

`ESC` `C` goes to the next scale, `ESC` `K` moves the scale's first note up
a semitone (C, C#, D, ...). They change what the keys give from then on;
the notes that are in the tune stay as they are.

## The keys

| Key | |
|---|---|
| Letters | A note, where the cursor is; it is heard, and the cursor goes down a step. |
| `SPACE` | A stop. |
| `DEL`, `CLR` | The step is emptied. |
| Cursor up, down | A step up or down; past the end of a bar, the next bar. |
| Cursor left, right, `TAB` | Another voice. |
| `SHIFT` + cursor up, down | The bar before, the bar after. |
| `CTRL` + cursor up, down | The first step of the first bar; the last bar. |
| `1` to `8` | The sound of the notes typed from now on; it is heard. |
| `,` `.` | The octave of the keys, down and up (2 to 6). |
| `-` `=` | The tune slower, faster. |
| `RETURN` | Play from the bar that is shown, round and round. |
| `COPY` | Play from the start. |
| any key | Stop playing (the key does nothing else). |
| `ESC` | The menu. |

While a tune plays, a `>` goes down the steps as they sound and the bars
turn by themselves.

## The eight sounds

| | Sound | |
|---|---|---|
| 1 | Beep | The plain tone of the chip. |
| 2 | Piano | Struck, then dying away to half. |
| 3 | Organ | Held at full for as long as the note lasts. |
| 4 | Flute | A soft start, and a slight waver. |
| 5 | Bass | Plucked, for the low octaves. |
| 6 | Sparkle | The note and its octave in turns, fifty times a second. |
| 7 | Kick | The low drum: a tone that falls. |
| 8 | Snare | The sharp drum: noise. |

A sound belongs to a note, not to a voice: one voice can play the kick on
one step and the snare on another, which is how the three voices are
enough for a melody, a bass and drums. With a drum chosen, every letter
key is a hit of it.

## The menu

`ESC`, then a letter. `ESC` again leaves it.

| | |
|---|---|
| `S` | Save: asks for a name of up to eight letters and digits (`DEL` rubs out; `ESC` gives up). The file is `NAME.MUS`. |
| `L` | Load a tune by its name. If the tune in memory has changes it asks first. |
| `D` | The catalogue of the disc. |
| `N` | A new, empty tune. |
| `C` | The next scale. |
| `K` | The scale's first note, a semitone up. |
| `B` | How many bars the tune has, 1 to 32. Bars beyond the end are kept in case they come back. |
| `X` | Empty this bar of this voice. |
| `M` | A melody for this bar of this voice, from the scale: it starts on the first step, wanders by small steps and comes home to the scale's first note. With the bass chosen (sound 5) it is a bass line; with a drum, a beat. Each press makes another. |
| `R` | A drum beat for this bar of this voice: the next of four. |
| `Y` | Copy this bar, all three voices. |
| `P` | Paste the copied bar here. |

When the disc says no, the tracker says so on the bottom line and the tune
in memory is as it was: `No such tune on the disc`, `That is not a tune`
(a file with no header, one of more than 8K, or bytes that are not notes),
`The disc could not be read`, `Not saved: the disc refused`.

## Playing a tune in a program

```basic
dim byte tune(8191)

load "DEMO.MUS", @tune(0)
music @tune(0)
' ... the game goes on; the tune plays in the frame interrupt ...
music 0                         ' silence
```

That is all of [tracker/playmus.sb](../tracker/playmus.sb), which is on
the disc both ways (`RUN"PLAYMUS`, and `PLAYMUS.SB` for the editor). A file
is never more than 8,192 bytes, and the catalogue shows how many K each one
is: the array need be no longer than the file. Three voices that play on
every other step of 32 bars, with drums, make 3.4K; the tune on the disc,
four bars, is 343 bytes.

A program that has its tune when it is written needs no `load`:

```basic
music @tune
...
:tune
  incbin "DEMO.MUS"
```

Things to know:

- **The tune brings its sounds with it.** Its first voice sets envelopes 1
  to 7 (sounds 2 to 8) each time it comes round, so a program's own `env`
  for those numbers does not last while such a tune plays. An effect
  (`sfx`) played over the tune can use them: `&91` is the Piano's
  envelope, `&96` the Kick's.
- `sfx` over the tune, `music 0` and a second `music` work as with any
  tune ([SOUND.md](SOUND.md)).
- The file can be loaded anywhere: nothing in it is an address.

## The file

A `.MUS` file is a tune as [SOUND.md](SOUND.md) describes one, with one
difference that lets it lie anywhere: its three words are not addresses
but distances from the file's first byte. `music` takes a word below
`&2400`, where no program can be, as such a distance.

| Bytes | |
|---|---|
| 3 words | Where the streams of voices 1, 2 and 3 start, counted from the first byte of the file. |
| stream 1 | `&A3` and the speed (frames to a step); `&A7 n, attack, decay, sustain, release` for each of the seven sounds that have an envelope; then the notes; then `&FE`. |
| streams 2, 3 | `&A3` and the speed; the notes; `&FE`. |
| 6 bytes | `"SBM"`, 1, the scale (0 to 5) and its first note (0 to 11): what the tracker goes back to when it loads the file. `music` never gets here. |

The notes of a voice are the stream's own: a note (1 to 96) or a rest (0)
and its length in steps. A note's length is the empty steps after it and
itself; a stop is a rest. Before the first note that has a sound other
than the one before it, the stream says the sound: its envelope (`&90` to
`&97`) and those of volume, noise, slide, arpeggio and vibrato that
differ. The first sound of a stream says all five, because the stream
goes round and what the voice was left with is the last note's.

The tracker reads this back into its steps; it does not keep the tune any
other way. A file of streams that was made otherwise loads too, as long as
it has nothing but notes, rests and the commands of [SOUND.md](SOUND.md),
and its words are distances.

### On a PC: tools/sbmus.py

[tools/sbmus.py](../tools/sbmus.py) is the same format in Python, to the
same bytes: the tests hold the tracker to it. It also reads and writes a
tune as text, a line for each bar of each voice:

```
speed 6
scale 0 key 0

a: e4@2 .  g4  .  a4  .  g4  .  e4  .  d4  .  c4  .  .   .
b: c2@5 .  .   .  c2  .  .   .  g2  .  .   .  c2  .  .   .
c: k    .  .   .  s   .  .   .  k   .  k   .  s   .  .   .
```

```
python3 tools/sbmus.py tune.txt TUNE.MUS        # a file for the disc (iDSK -t 1)
python3 tools/sbmus.py --text TUNE.MUS          # and back
```

A step is a note and its octave, `.` for an empty step, `=` for a stop,
`k` or `s` for the two drums; `@n` is the sound from there on. The tune on
the disc is [tracker/demo.txt](../tracker/demo.txt).

## The disc

| File | |
|---|---|
| `TRACKER.BIN` | The tracker: `RUN"TRACKER`. 16,070 bytes, of which 5K is the runtime it uses. |
| `DEMO.MUS` | A tune of four bars. In the tracker: `ESC` `L` `DEMO` `RETURN`, then `COPY`. |
| `PLAYMUS.BIN` | `RUN"PLAYMUS` plays `DEMO.MUS`. |
| `TRACKER.SB`, `PLAYMUS.SB` | The texts of the two, for the editor (they are on this disc, the editor on the other). |

The disc has 134K free, and a disc's directory holds 64 files: room for 59
tunes.

The tracker reaches the disc through three small routines of its own
([tracker/disc.asm](../tracker/disc.asm), 222 bytes, in the program as
`bytes`), because SuperBasic's `load` and `save` cannot tell a program
that the disc refused, nor how long a file is before it is in memory.

## What was measured, and what was not

- **In the Z80 emulator of the tests** (`make test`, 41 tests of the
  tracker): every key and every menu letter; that what is saved is, byte
  for byte, what `tools/sbmus.py` makes of the same steps; that a tune of
  32 bars with all eight sounds comes back as it was; that files that are
  not tunes are refused and nothing is lost; and that what the tracker
  sends to the sound chip while it plays is what `music` sends for the
  file it saves, frame for frame.
- **In Caprice32**: the tracker starts from the disc; typed letters appear
  as notes with their dots; a melody was made, saved, the tune emptied and
  the file loaded back; the catalogue is AMSDOS's own; the disc's tune was
  loaded and played, the mark going down the steps and the bar turning.
  Caprice32 can type letters into the machine by itself but not `ESC` or
  the cursor keys, so for these runs the tracker was built with one line
  changed to open the menu at `;` as well. `ESC` and the cursor keys were
  pressed only in the Z80 emulator, as the codes the firmware gives.
- **The sound, recorded.** `make hear` runs `PLAYMUS` in Caprice32 with
  the emulator's sound going to a file ([tools/sbhear.py](../tools/sbhear.py)),
  and measures the pitch of every note of voices 1 and 2 over one round of
  the tune: 43 of 43 are the notes of `tracker/demo.txt`, at the steps
  where they are written. The same measurement finds none of them when the
  tune is taken a semitone up, and 10 when it is taken half a bar late. It
  also writes `build/demo_tune.wav`.
- **Not measured: whether it sounds good.** The eight sounds were chosen
  as numbers (an attack of so many frames, a volume) and the melodies `M`
  makes follow rules, not taste. The recording is there to be listened to.
- **Nothing ran on a real CPC.** That the tune's envelopes can be set from
  the interrupt while a program runs was read in the code, not caught in
  the act: the Z80 emulator of the tests plays a frame between two
  statements, never inside one.
- How long the tracker takes to draw a bar was not timed, and nobody has
  typed at it with their own hands.

## Not there

- No undo. `ESC` `Y` before trying something keeps the bar.
- A bar is always sixteen steps: no waltz.
- The eight sounds cannot be changed in the tracker. A program can, after
  the fact: the tune's envelopes are in its first fifty bytes.
- The volume of a note cannot be set apart from its sound.
- One bar is copied at a time, and there is no list of bars to play in
  another order: a tune is its bars from the first to the last, again and
  again.
- A tune in which every step of every voice is a note with another sound
  than the one before can pass the 8K a file may have; the tracker then
  says `The tune is too long to save`.
