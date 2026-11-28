# Your first game

From an empty editor to a ship that the joystick moves, and to a file on
the disc that starts it. It takes half an hour, and you need to know
nothing of SuperBasic; a little of any BASIC helps.

Every program on this page was typed into the editor key by key and run in
Caprice32 as a CPC 6128: the pictures are from there. `make test` compiles
each of them with both compilers and flies the last one with a joystick in
the Z80 emulator ([tests/test_guide.py](../tests/test_guide.py)). Nothing
was run on a real CPC, and nobody but the author has followed the page yet.

## What you need

- A CPC 6128, or an emulator set up as one (128K).
- The disc `superbasic.dsk`. `make release` writes it to `build/`, and
  `make run-release` starts Caprice32 with it.

Put the disc in and type

```
RUN"SB
```

The editor comes up with an empty text. The bottom row is the status line:
the name of the file (none yet), the line and the column of the cursor, and
how much room is left.

The function keys are the ones of the numeric keypad, `f0` to `f9`. `f1`
shows all the keys at any time, and after them the whole language on a
few pages: what each statement takes, the names of the keys, the colours.

## 1. Two lines

Type this, with `RETURN` after the first line:

<!-- program -->
```basic
mode 1
print "Hello from SuperBasic"
```

Press `f5`. The editor compiles the program to machine code and runs it:

![The program of two lines, run](img/guide-hello.png)

When a program ends, its screen stays until you press a key; then you are
back in the editor, with the cursor where it was.

Two things you may have seen:

- When the cursor leaves a line, the line is tidied: keywords go to small
  letters, however you typed them.
- There are no line numbers. The editor is a full-screen one: move with the
  cursor keys, type anywhere, `DEL` deletes backwards and `CLR` forwards,
  `CTRL-D` deletes a line.

## 2. A picture

A game draws pictures, and a picture is written in the program as rows of
digits. Clear the text (`CTRL-N`, and `Y`: there is nothing to keep) and
type:

<!-- program -->
```basic
mode 0
border 0 : ink 0, 0 : ink 1, 26 : ink 2, 6
sprite 0, @ship, 72, 96
sprites
end

:ship bytes 8, 8
pixelsm 0, ".......11......."
pixelsm 0, "......1111......"
pixelsm 0, "......1221......"
pixelsm 0, ".....112211....."
pixelsm 0, "...1111111111..."
pixelsm 0, ".11111111111111."
pixelsm 0, "111..111111..111"
pixelsm 0, "11....2..2....11"
```

`f5`, and there is a ship in the middle of a black screen.

What the lines say:

- `mode 0` is the screen with 16 colours, 160 pixels across and 200 down.
  `ink 1, 26` makes pen 1 bright white, and `ink 2, 6` makes pen 2 bright
  red; `ink 0, 0` and `border 0` make the rest black.
- `:ship` is a **label**: a name for a place in the program. `@ship` is
  that place, given to a statement that wants to know where a picture is.
- A picture begins with its size: `bytes 8, 8` says 8 bytes of screen
  across and 8 lines down. In mode 0 a byte of screen is two pixels, so the
  ship is 16 pixels wide, and each row below has 16 characters.
- `pixelsm 0, "..."` is a row for mode 0: a digit is a pen, and a dot is a
  hole that the screen shows through. (Pens above 9 are the letters `A` to
  `F`.)
- `sprite 0, @ship, 72, 96` says that sprite number 0 is this picture, with
  its top left corner 72 pixels from the left and 96 from the top. Nothing
  is drawn yet. `sprites` draws every sprite there is; there can be
  sixteen.
- `end` stops the program before it runs into the picture, which is data
  and not statements.

## 3. It moves

A game goes round a loop fifty times a second. Change the program so that
the middle of it reads as follows; the picture stays as it is.

<!-- program -->
```basic
mode 0
border 0 : ink 0, 0 : ink 1, 26 : ink 2, 6
x = 72 : y = 96

:again
  frame
  sprites
  j = joy(0)
  if j and JOY_LEFT then x = x - 2
  if j and JOY_RIGHT then x = x + 2
  if j and JOY_UP then y = y - 2
  if j and JOY_DOWN then y = y + 2
  sprite 0, @ship, x, y
  goto again

:ship bytes 8, 8
pixelsm 0, ".......11......."
pixelsm 0, "......1111......"
pixelsm 0, "......1221......"
pixelsm 0, ".....112211....."
pixelsm 0, "...1111111111..."
pixelsm 0, ".11111111111111."
pixelsm 0, "111..111111..111"
pixelsm 0, "11....2..2....11"
```

`f5`, and the joystick moves the ship. `ESC` stops the program and brings
the editor back: this one never ends by itself.

- `:again` and `goto again` are the loop. After `RETURN` the cursor starts
  under the first character of the line above, so the lines of the loop
  stay two columns in once the first is; `DEL` takes you back out.
- `frame` waits until the screen has been shown once more. With one `frame`
  in it, the loop goes round 50 times a second, as long as the rest of it
  takes less than a fiftieth.
- `sprites` comes straight after `frame`: it takes each sprite off the
  screen and draws it where it now is. At that moment the beam that
  paints the screen is above it, so the ship is not caught half drawn.
- `joy(0)` is the first joystick, as a number with one bit for each
  direction and for fire. `j and JOY_LEFT` is not zero while the stick is
  held to the left.
- A variable needs no declaration: `x`, `y` and `j` are whole numbers from
  −32768 to 32767, and zero until something is put in them.

Hold the stick long enough and the ship leaves the screen: what is off the
screen is not drawn, and it is no error.

## 4. Edges, keys and a sound

The whole game. Four lines keep the ship on the screen, the cursor keys
work as the joystick does (for a machine with none), and fire, or the
space bar, makes a sound.

<!-- program -->
```basic
' My first game: a ship that the joystick moves.
' It is the program of docs/GUIDE.md, as that leaves it.

mode 0
border 0 : ink 0, 0 : ink 1, 26 : ink 2, 6
x = 72 : y = 96

:again
  frame
  sprites
  j = joy(0)
  if (j and JOY_LEFT) or key(KEY_LEFT) then x = x - 2
  if (j and JOY_RIGHT) or key(KEY_RIGHT) then x = x + 2
  if (j and JOY_UP) or key(KEY_UP) then y = y - 2
  if (j and JOY_DOWN) or key(KEY_DOWN) then y = y + 2
  if x < 0 then x = 0
  if x > 144 then x = 144
  if y < 0 then y = 0
  if y > 192 then y = 192
  if (j and JOY_FIRE) or key(KEY_SPACE) then sound 1, 120, 12, 5
  sprite 0, @ship, x, y
  goto again

:ship bytes 8, 8
pixelsm 0, ".......11......."
pixelsm 0, "......1111......"
pixelsm 0, "......1221......"
pixelsm 0, ".....112211....."
pixelsm 0, "...1111111111..."
pixelsm 0, ".11111111111111."
pixelsm 0, "111..111111..111"
pixelsm 0, "11....2..2....11"
```

![The program in the editor](img/guide-editor.png)

![The ship](img/guide-ship.png)

- A line that begins with `'` is a comment.
- `key(KEY_LEFT)` is true while that key is down. The keys with names are
  in the [command reference](REFERENCE.md); any other is `key(n)` with the
  number the CPC's manual gives the key.
- The ship is 16 pixels by 8, so its corner may go to 160 − 16 across and
  to 200 − 8 down.
- `sound 1, 120, 12, 5` is a tone on channel 1: pitch 62500 / 120 Hz,
  volume 12 of 15, for 5 frames.

This program is on the disc as `FIRST.SB`, if you would rather load it than
type it: `f3`, `first.sb`, `RETURN`.

## 5. When something is wrong

Change `goto again` to `goto agian` and press `f5`:

![A mistake, found](img/guide-error.png)

Nothing runs. The cursor is on the mistake, and the status line says what
it is. Correct it and press `f5` again. `f6` does the looking alone,
without running.

What a first program most often gets wrong:

| The status line says | It usually means |
|---|---|
| *Syntax error* | A word misspelt, or something missing in the line: a `then`, a comma, a bracket |
| *Unknown label* | A `goto`, a `gosub` or an `@name` with a name no line begins with |
| *Bad picture row* | A row of `pixelsm` that is not a whole number of bytes (an even number of characters in mode 0), or a pen the mode has not got |
| *Type mismatch* | A string where a number is wanted, or the other way round |

And what goes wrong without a message:

| What you see | It usually means |
|---|---|
| Nothing is drawn | `sprite` without a `sprites` after it |
| Rubbish on the screen, or the machine stops answering | The program ran into its pictures: there must be an `end`, a `goto` or a `return` before them |
| The ship leaves a trail | Something else drew over it; draw the background first, and the sprites after it |
| Everything goes at half speed | The loop takes more than a frame: print less, draw less ([LANGUAGE.md](LANGUAGE.md), *Speed*) |

A program run with `f5` is also checked as it runs: a subscript outside its
array, a division by zero, a `read` with no `data` left. It stops, the
cursor goes to the line, the status line says why, and `CTRL-W` then shows
what a variable held.

## 6. Keep it

`f2` saves the text. The name is asked for: type `first.sb` and `RETURN`.
(`f3` loads a text, `f4` shows what is on the disc.)

`f9` builds the game: it asks for a name (type `first`), compiles the
program without the checks, and writes it to the disc as one file with
everything it needs.

![Built](img/guide-built.png)

From then on the game starts from BASIC, with no editor: reset the machine
and type

```
RUN"FIRST
```

That one file is the whole game: it needs nothing else from this disc.

## Where next

- The other programs on the disc, to load with `f3` and read: `STARCAT.SB`
  and `GLIMMER.SB` are whole games, `PROCS.SB`, `SOUND.SB` and `SCROLL.SB`
  show one thing each.
- Something to catch: a second sprite, `sprite 1, @star, sx, sy`, and
  `if collide(0, 1) then ...`.
- [REFERENCE.md](REFERENCE.md): every statement and function, in the order
  of the alphabet.
- [MANUAL.md](MANUAL.md): the editor, files, building, and what to do when
  the machine says no.
- [LANGUAGE.md](LANGUAGE.md): the language exactly.
