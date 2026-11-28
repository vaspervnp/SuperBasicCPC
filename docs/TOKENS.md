# Stored lines and tokens

How a line of SuperBasic source is kept in memory. The editor stores every
line this way as the cursor leaves it, and both compilers read this form, not
text. On disc a program is these stored lines too, each with its length
again after it as in memory ([EDITOR.md](EDITOR.md), *Files*); a file whose
name ends in `.TXT` is plain text, and is tokenized when loaded.

[tools/sbtokens.py](../tools/sbtokens.py) is this document as a program, and
the reference for the editor's tokenizer in Z80
([src/ide/tokens.asm](../src/ide/tokens.asm)): `make test` holds the two to
the same bytes for every line of every program in the repository. The keyword table
below and the examples are written by it (`make tokens`) from
[src/tokens.def](../src/tokens.def); `make test` fails if they are out of date.

## A stored line

| Bytes | Contents |
|---|---|
| 1 | Length of the whole stored line, this byte included: 3 to 255 |
| 1 | Indent: the number of spaces the line starts with |
| 0 to 252 | The body |
| 1 | `&00`, the end of the line |

Lines follow each other with nothing between them. The length byte leads to the
next line; the end byte lets a parser stop without counting.

## The body

| Byte | Meaning |
|---|---|
| `&00` | End of the line. Never inside a body. |
| `&01`–`&1F` | Not used outside strings and comments. |
| `&20`–`&7E` | That ASCII character: a space, a digit, a letter of a name, punctuation, a one-character operator. |
| `&7F` | Not used outside strings and comments. |
| `&80`–`&FE` | A keyword; see the table. |
| `&FF` | Kept for two-byte tokens, should one byte ever run out. |

Inside a string and inside a comment every byte is a character, whatever its
value, so the CPC's characters above `&7F` can be used there.

Only keywords are turned into tokens. Names, numbers, strings and spaces stay
as they were typed. That keeps the tokenizer and its opposite small, makes the
text that comes back the text that went in, and costs the compiler little: it
looks names up and reads numbers once per pass.

## Tokenizing a line

1. Every tab becomes two spaces. Spaces at the end of the line are dropped.
2. The spaces at the start are counted into the indent byte and dropped.
3. The rest is read from left to right:
   - `"` starts a **string**, copied as it is up to and including the next `"`,
     or to the end of the line if there is none.
   - `'` starts a **comment**: it and the rest of the line are copied as they are.
   - `&` followed by hexadecimal digits, by `H` and hexadecimal digits, or by
     `X` and binary digits is a **number**, copied as it is. All the digits that
     follow are taken, so `&FFand` reads as `&FFa` and `nd`: write `&FF and`.
   - A letter starts a **name**: the letters, digits and `_` that follow, and
     then one of `$`, `%`, `!` if it is there. If the whole name, in lower case,
     is a keyword, its token is stored; if not, the name is copied as typed.
     After the token of `rem`, the rest of the line is copied as it is.
   - `<=`, `>=`, `<>`, `<<`, `>>` are stored as their tokens.
   - Any other character from `&20` to `&7E` is copied.
   - Anything else is the error *Bad character*.
4. If the stored line would be longer than 255 bytes, the error is *Line too long*.

A keyword is recognised only as a whole name: `fori` is a name, not `for` and
`i`. A name next to a number needs no space (`1to5` is `1`, then the name
`to5`), but one next to a keyword does.

The label at the start of a line gets no token of its own: `:mainloop` is the
character `:` and a name. The parser knows a label by where it stands.

## Back to text

Write as many spaces as the indent byte says, then go through the body:

- inside a string (from a `"` to the next) and inside a comment (after a `'`
  outside a string, or after the token of `rem`) write every byte as a character;
- elsewhere write a byte below `&80` as a character and a token as its keyword.

The text that comes back is the text that went in, except that keywords are in
one case (the editor chooses which to show), tabs have become spaces, and
spaces at the end of the line are gone. Tokenizing it again gives the same bytes.

## Examples

<!-- examples:begin -->
| Source line | Stored bytes |
|---|---|
| `x = x + 1` | `0C 00 78 20 3D 20 78 20 2B 20 31 00` |
| `:mainloop` | `0C 00 3A 6D 61 69 6E 6C 6F 6F 70 00` |
| `  if j and JOY_LEFT then x = x - SPEED` | `21 02 89 20 6A 20 F0 20 4A 4F 59 5F 4C 45 46 54 20 8A 20 78 20 3D 20 78 20 2D 20 53 50 45 45 44 00` |
| `  goto mainloop    ' again` | `18 02 85 20 6D 61 69 6E 6C 6F 6F 70 20 20 20 20 27 20 61 67 61 69 6E 00` |
| `print "Score: "; score; chr$(7)` | `1B 00 9F 20 22 53 63 6F 72 65 3A 20 22 3B 20 73 63 6F 72 65 3B 20 E2 28 37 29 00` |
| `for i = 1 to &FF step 2 : poke &C000 + i, i >> 1 : next` | `2D 00 92 20 69 20 3D 20 31 20 93 20 26 46 46 20 94 20 32 20 3A 20 A9 20 26 43 30 30 30 20 2B 20 69 2C 20 69 20 F9 20 31 20 3A 20 95 00` |
| `rem  Anything at all: goto, "quotes", :labels` | `2E 00 80 20 20 41 6E 79 74 68 69 6E 67 20 61 74 20 61 6C 6C 3A 20 67 6F 74 6F 2C 20 22 71 75 6F 74 65 73 22 2C 20 3A 6C 61 62 65 6C 73 00` |
| (an empty line) | `03 00 00` |
<!-- examples:end -->

## Keywords

"From" is the milestone that implements the keyword. All of them are reserved
from the start, so that a program written now does not break later.

<!-- table:begin -->
| Value | Keyword | Class | From |
|---|---|---|---|
| `&80` | `rem` | statement | M2 |
| `&81` | `let` | statement | M2 |
| `&82` | `const` | statement | M2 |
| `&83` | `byte` | statement | M2 |
| `&84` | `dim` | statement | M2 |
| `&85` | `goto` | statement | M2 |
| `&86` | `gosub` | statement | M2 |
| `&87` | `return` | statement | M2 |
| `&88` | `on` | statement | M2 |
| `&89` | `if` | statement | M2 |
| `&8A` | `then` | statement | M2 |
| `&8B` | `else` | statement | M2 |
| `&8C` | `elseif` | statement | M2 |
| `&8D` | `endif` | statement | M2 |
| `&8E` | `while` | statement | M2 |
| `&8F` | `wend` | statement | M2 |
| `&90` | `repeat` | statement | M2 |
| `&91` | `until` | statement | M2 |
| `&92` | `for` | statement | M2 |
| `&93` | `to` | statement | M2 |
| `&94` | `step` | statement | M2 |
| `&95` | `next` | statement | M2 |
| `&96` | `exit` | statement | M2 |
| `&97` | `end` | statement | M2 |
| `&98` | `data` | statement | M2 |
| `&99` | `read` | statement | M2 |
| `&9A` | `restore` | statement | M2 |
| `&9B` | `bytes` | statement | M2 |
| `&9C` | `words` | statement | M2 |
| `&9D` | `incbin` | statement | M2 |
| `&9E` | `inline` | statement | M2 |
| `&9F` | `print` | statement | M2 |
| `&A0` | `mode` | statement | M2 |
| `&A1` | `cls` | statement | M2 |
| `&A2` | `locate` | statement | M2 |
| `&A3` | `pen` | statement | M2 |
| `&A4` | `paper` | statement | M2 |
| `&A5` | `ink` | statement | M2 |
| `&A6` | `border` | statement | M2 |
| `&A7` | `frame` | statement | M2 |
| `&A8` | `pause` | statement | M2 |
| `&A9` | `poke` | statement | M2 |
| `&AA` | `dpoke` | statement | M2 |
| `&AB` | `call` | statement | M2 |
| `&AC` | `randomize` | statement | M2 |
| `&AD` | `plot` | statement | M3 |
| `&AE` | `line` | statement | M3 |
| `&AF` | `fill` | statement | M3 |
| `&B0` | `blit` | statement | M3 |
| `&B1` | `blitm` | statement | M3 |
| `&B2` | `blitx` | statement | M3 |
| `&B3` | `sprite` | statement | M3 |
| `&B4` | `spriteoff` | statement | M3 |
| `&B5` | `sprites` | statement | M3 |
| `&B6` | `tileset` | statement | M3 |
| `&B7` | `tile` | statement | M3 |
| `&B8` | `drawmap` | statement | M3 |
| `&B9` | `sound` | statement | M3 |
| `&BA` | `env` | statement | M7 |
| `&BB` | `sfx` | statement | M7 |
| `&BC` | `load` | statement | M7 |
| `&BD` | `save` | statement | M7 |
| `&BE` | `proc` | statement | M7 |
| `&BF` | `endproc` | statement | M7 |
| `&C0` | `local` | statement | M7 |
| `&C1` | `every` | statement | M7 |
| `&C2` | `after` | statement | M7 |
| `&C3` | `bank` | statement | M7 |
| `&C4` | `include` | statement | M7 |
| `&C5` | `music` | statement | M7 |
| `&C6` | `pixels` | statement | M3 |
| `&C7` | `pixelsm` | statement | M3 |
| `&C8` | `scroll` | statement | M7 |
| `&C9` | `preshift` | statement | M7 |
| `&CA` | `flip` | statement | M7 |
| `&D0` | `abs` | function | M2 |
| `&D1` | `sgn` | function | M2 |
| `&D2` | `min` | function | M2 |
| `&D3` | `max` | function | M2 |
| `&D4` | `rnd` | function | M2 |
| `&D5` | `int` | function | M3 |
| `&D6` | `peek` | function | M2 |
| `&D7` | `dpeek` | function | M2 |
| `&D8` | `sin` | function | M3 |
| `&D9` | `cos` | function | M3 |
| `&DA` | `key` | function | M3 |
| `&DB` | `joy` | function | M3 |
| `&DC` | `time` | function | M2 |
| `&DD` | `collide` | function | M3 |
| `&DE` | `mapget` | function | M3 |
| `&DF` | `len` | function | M2 |
| `&E0` | `asc` | function | M2 |
| `&E1` | `val` | function | M7 |
| `&E2` | `chr$` | function | M2 |
| `&E3` | `str$` | function | M2 |
| `&E4` | `hex$` | function | M2 |
| `&E5` | `inkey$` | function | M3 |
| `&E6` | `left$` | function | M7 |
| `&E7` | `right$` | function | M7 |
| `&E8` | `mid$` | function | M7 |
| `&F0` | `and` | operator | M2 |
| `&F1` | `or` | operator | M2 |
| `&F2` | `xor` | operator | M2 |
| `&F3` | `not` | operator | M2 |
| `&F4` | `mod` | operator | M2 |
| `&F5` | `<=` | operator | M2 |
| `&F6` | `>=` | operator | M2 |
| `&F7` | `<>` | operator | M2 |
| `&F8` | `<<` | operator | M2 |
| `&F9` | `>>` | operator | M2 |
<!-- table:end -->

Free values: `&C8`–`&CF` for statements, `&E9`–`&EF` for functions,
`&FA`–`&FE` for operators.
