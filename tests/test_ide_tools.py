"""The editor's files, blocks, finding and replacing, labels."""
import os
import re
import unittest

from common import ROOT
from ide import (CLR, COPY, CTRL_DOWN, CTRL_UP, DEL, DOWN, ESC, F0, F1, F2, F3, F4, F5, F6, F7, F8, LEFT, LOOK, RETURN,
                 RIGHT, SHIFT_RIGHT, UP, Ide, ctrl)

import sbcompiler
import sbhelp
import sbtext
import sbtokens

STATUS = 24


def kept(text):
    return sbtokens.detokenize(sbtokens.tokenize(text))


class ToolCase(unittest.TestCase):
    def setUp(self):
        self.m = Ide()
        self.m.start()

    def text(self):
        """Every line of the text, the open one where it belongs."""
        m = self.m
        lines = [sbtokens.detokenize(line) for line in m.lines()]
        lines.insert(m.word('T_LINE') - 1, bytes(m.peek('E_BUF', m.peek('E_LEN')[0])).decode('latin-1'))
        self.assertEqual(len(lines), m.word('T_LINES'))
        return lines

    def write(self, *lines):
        """Type lines into an empty text; the cursor ends on the last."""
        keys = []
        for line in lines[:-1]:
            keys += [line, RETURN]
        self.m.type(*keys, lines[-1])

    def where(self):
        return self.m.word('T_LINE'), self.m.peek('E_COL')[0]

    def status(self):
        return self.m.row(STATUS)


class Files(ToolCase):
    def test_the_game_is_loaded_changed_and_saved_with_nothing_lost(self):
        m = self.m
        with open(os.path.join(ROOT, 'examples', 'starcatch.sb'), 'rb') as f:
            source = f.read()
        lines = source.decode('latin-1').splitlines()
        m.files['STARCAT.SB'] = source
        m.type(F3, 'starcat.sb', RETURN)
        self.assertEqual(m.lines()[0:], [sbtokens.tokenize(line) for line in lines[1:]])
        self.assertEqual(self.text(), [kept(line) for line in lines])
        self.assertEqual(self.where(), (1, 0))
        self.assertEqual(m.rows(0, 23), [kept(line)[:80].rstrip() for line in lines[:24]])
        self.assertIn('Loaded.', self.status())
        m.type(DOWN)
        self.assertIn(' STARCAT.SB   2:1', self.status().upper())
        # A change in the middle, and one at the end.
        m.type(ctrl('G'), '100', RETURN, SHIFT_RIGHT, " ' changed", CTRL_DOWN, RETURN, "' the end")
        self.assertIn('*', self.status())
        m.type(F2, DEL, DEL, 'bk', RETURN)
        self.assertIn('Saved.', self.status())
        lines[99] = kept(lines[99]) + " ' changed"
        lines.append("' the end")
        wanted = ''.join(kept(line) + '\r\n' for line in lines)
        self.assertEqual(m.text_file('STARCAT.BK'), [kept(line) for line in lines])     # as it is stored,
        self.assertEqual(self.text(), [kept(line) for line in lines])
        m.type(DOWN)
        self.assertNotIn('*', self.status())
        self.assertIn('STARCAT.BK', self.status().upper())
        m.type(F2, DEL, DEL, 'txt', RETURN)                                             # and as plain text
        self.assertEqual(m.files['STARCAT.TXT'].decode('latin-1'), wanted)
        self.assertNotIn('STARCAT.TXT', m.headers)
        # What was saved compiles to the program the file it came from does.
        from common import runtime_entries
        from sbcompiler import compile_source
        entries = runtime_entries()
        self.assertEqual(compile_source(wanted, entries).code,
                         compile_source(source.decode('latin-1'), entries).code)

    def test_line_ends_and_the_end_of_a_file(self):
        m = self.m
        for name, data, wanted in (
                ('LF', b'a\nb\n', ['a', 'b']),
                ('CRLF', b'a\r\nb\r\n', ['a', 'b']),
                ('CR', b'a\rb\r', ['a', 'b']),
                ('NOEND', b'a\nb', ['a', 'b']),
                ('BLANKS', b'a\n\n\r\n\nb\n', ['a', '', '', '', 'b']),
                ('SOFT', b'a\r\nb\r\n\x1a\x1a\x1a', ['a', 'b']),
                ('EMPTY', b'', ['']),
                ('TABS', b'\tx\ty\n', ['  x  y'])):
            m.files[name] = data
            m.type(F3, CLR, name.lower(), RETURN)
            self.assertEqual(self.text(), wanted, name)
            self.assertEqual(self.where(), (1, 0), name)

    def test_what_cannot_be_stored_is_changed_and_said(self):
        m = self.m
        m.files['ODD'] = b'x = \xa3 + \x01\n' + b'y' * 300 + b'\nok\n'
        m.type(F3, 'odd', RETURN)
        self.assertEqual(self.text(), ['x = ? + ?', 'y' * 252, 'ok'])
        self.assertIn('not all of it', self.status())
        # What is in memory is not the file: it has not got the file's name,
        # and a save with no name typed writes nothing over the file.
        m.type(DOWN)
        self.assertIn('(no name)', self.status())
        m.type(F2, RETURN)
        self.assertEqual(m.files['ODD'][:4], b'x = ')
        self.assertEqual(len(m.files), 1)

    def test_no_such_file(self):
        m = self.m
        self.write('keep', 'this')
        m.type(UP, F3, 'y', 'nothere', RETURN)
        self.assertIn('No such file', self.status())
        self.assertEqual(self.text(), ['keep', 'this'])
        self.assertEqual(m.rows(0, 2), ['keep', 'this', ''])

    def test_a_question_before_changes_are_lost(self):
        m = self.m
        m.files['F'] = b'new\n'
        self.write('typed')
        m.type(F3, 'n')
        self.assertEqual(self.text(), ['typed'])
        m.type(F3, 'y', 'f', RETURN)
        self.assertEqual(self.text(), ['new'])
        m.type('x', ctrl('N'), 'n')
        self.assertEqual(self.text(), ['xnew'])
        m.type(ctrl('N'), 'Y')
        self.assertEqual(self.text(), [''])
        self.assertIn('(no name)', self.status())

    def test_escape_leaves_a_question(self):
        m = self.m
        self.write('typed')
        m.type(F2, 'name', ESC)
        self.assertEqual(m.files, {})
        m.type(F2, RETURN)                              # no name: nothing
        self.assertEqual(m.files, {})
        self.assertEqual(self.text(), ['typed'])

    def test_a_disc_that_refuses(self):
        m = self.m
        self.write('typed')
        m.disc_full = True
        m.type(F2, 'x', RETURN)
        self.assertIn('Not saved', self.status())
        self.assertEqual(self.text(), ['typed'])
        m.type(DOWN)
        self.assertIn('*', self.status())

    def test_a_disc_that_cannot_be_read(self):
        """A sector that cannot be read in the middle of a file: AMSDOS says
        so, and is told to cancel. That is not the end of the file."""
        m = self.m
        m.files['GAME.SB'] = b'one\r\ntwo\r\nthree\r\nfour\r\n'
        m.bad_after = 12
        m.printed()
        m.type(F3, 'game.sb', RETURN, LOOK)
        self.assertIn('read fail', m.printed())
        self.assertIn('Read error', m.looks[-1][STATUS])
        self.assertEqual(self.text(), ['one', 'two', 'th'])
        self.assertEqual([row.rstrip() for row in m.looks[-1][:4]], ['one', 'two', 'th', ''])
        self.assertEqual(m.closed, ['in'])
        m.type(DOWN)
        self.assertIn('(no name)', self.status())
        # A save does not offer the file's name: the whole file is not written over by a part.
        m.bad_after = None
        m.type(F2, RETURN)
        self.assertEqual(m.files['GAME.SB'], b'one\r\ntwo\r\nthree\r\nfour\r\n')
        m.type(F3, 'game.sb', RETURN)
        self.assertEqual(self.text(), ['one', 'two', 'three', 'four'])
        m.type(DOWN)
        self.assertIn('GAME.SB', self.status().upper())

    def test_a_disc_that_fills_up(self):
        """No room for all of the text: nothing is saved, the file that was
        there is as it was, and the text is still in memory, not saved."""
        m = self.m
        m.files['KEEP.SB'] = b'old\r\n'
        m.type(F3, 'keep.sb', RETURN, 'new and longer ')
        m.room = 6
        m.type(F2, RETURN)
        self.assertIn('Not saved', self.status())
        self.assertEqual(m.files, {'KEEP.SB': b'old\r\n'})
        self.assertEqual(m.closed[-1], 'out abandoned')
        self.assertEqual(self.text(), ['new and longer old'])
        m.type(DOWN)
        self.assertIn('*', self.status())
        # Another disc, with room: the same keys save it.
        m.room = None
        m.type(F2, RETURN)
        self.assertIn('Saved', self.status())
        self.assertEqual(m.text_file('KEEP.SB'), ['new and longer old'])

    def test_a_directory_that_is_full(self):
        """The disc takes the text and then cannot close the file."""
        m = self.m
        self.write('typed')
        m.close_fails = True
        m.type(F2, 'x', RETURN)
        self.assertIn('Not saved', self.status())
        self.assertEqual(m.files, {})
        self.assertEqual(m.closed[-1], 'out abandoned')
        m.type(DOWN)
        self.assertIn('*', self.status())
        self.assertEqual(self.text(), ['typed'])

    def test_catalogue(self):
        m = self.m
        m.files['A.SB'] = b''
        self.write('typed', 'text')
        m.printed()
        m.type(F4, 'x')
        self.assertIn('CATALOGUE A.SB', m.printed())
        self.assertEqual(m.rows(0, 2), ['typed', 'text', ''])



class Whole(ToolCase):
    """A text is written as it is stored, in a file with a header, and
    read back in one go."""

    def example(self, name):
        with open(os.path.join(ROOT, 'examples', name + '.sb'), encoding='latin-1') as f:
            return f.read().splitlines()

    def test_the_games_come_back_as_they_were_written(self):
        for name, opens in (('starcatch', [0x2400]), ('glimmer', [0x2400]),
                            ('stype', [0x2400, 0x1E00])):       # 31.5K: AMSDOS has its 2K lower for it
            self.setUp()
            m = self.m
            lines = self.example(name)
            m.put_file('GAME.SB', lines)
            m.type(F3, 'game.sb', RETURN, LOOK)
            self.assertEqual(self.text(), [kept(line) for line in lines], name)
            self.assertEqual(self.where(), (1, 0), name)
            self.assertIn('Loaded.', m.looks[-1][STATUS], name)
            self.assertEqual([row.rstrip() for row in m.looks[-1][:24]],
                             [kept(line)[:80].rstrip() for line in lines[:24]], name)
            self.assertEqual([room for _, room in m.opened], opens, name)
            self.assertEqual(m.closed[-1], 'in', name)
            # Saved from the middle of it, under another name: the same file.
            m.type(ctrl('G'), '100', RETURN, F2, DEL, DEL, 'x', RETURN, LOOK)
            self.assertIn('Saved.', m.looks[-1][STATUS], name)
            self.assertEqual((m.files['GAME.X'], m.loads['GAME.X']), (m.files['GAME.SB'], m.loads['GAME.SB']), name)
            self.assertEqual(self.where()[0], 100, name)
            self.assertEqual(self.text(), [kept(line) for line in lines], name)

    def test_how_a_file_lies_in_memory(self):
        """Up to 16K it is the first page of the text; up to 9.5K more
        follows that; what is more than that is first in the file, which
        loads so much lower."""
        for size, load in ((1000, 0x4000), (0x4000, 0x4000), (0x4001, 0x4000), (0x6600, 0x4000),
                           (0x6601, 0x3FFF), (0x7DF0, 0x2810)):
            lines, left = [], size
            while left:
                take = left if left <= 60 else 40 if left > 120 else left - 40
                lines.append("'" + 'x' * (take - 5))            # a line takes its characters and five bytes
                left -= take
            self.setUp()
            m = self.m
            m.put_file('T.SB', lines)
            self.assertEqual((len(m.files['T.SB']), m.loads['T.SB']), (size, load))
            m.type(F3, 't.sb', RETURN)
            self.assertEqual(self.text(), lines, size)
            m.type(CTRL_DOWN, F2, DEL, DEL, 'x', RETURN)
            self.assertEqual((m.files['T.X'], m.loads['T.X']), (m.files['T.SB'], load), size)
            self.assertEqual(self.text(), lines, size)
            self.assertEqual(self.where()[0], len(lines), size)

    def test_what_is_not_a_text(self):
        m = self.m
        good = sbtext.stored(['one', 'two'])
        for name, data, load in (('GARBAGE', bytes(range(40, 240)), 0x4000),
                                 ('SHORT', good[:-1], 0x4000),          # its last byte is missing
                                 ('LONG', good + b'\x05', 0x4000),
                                 ('NOLEN', good[:-1] + b'\x09', 0x4000),
                                 ('EMPTY', b'', 0x4000),
                                 ('LOW', good, 0x3F00)):                 # bytes below the window, and none above
            self.setUp()
            m = self.m
            self.write('mine')
            m.type(UP)
            m.files[name], m.loads[name] = data, load
            m.headers.add(name)
            m.type(F3, 'y', name.lower(), RETURN, LOOK)
            if name == 'LOW':                                   # it is not taken for one: read as plain text
                self.assertNotIn('Not a text', m.looks[-1][STATUS], name)
                continue
            self.assertIn('Not a text', m.looks[-1][STATUS], name)
            self.assertEqual(self.text(), [''], name)
            m.type(DOWN)
            self.assertIn('(no name)', self.status(), name)

    def test_a_binary_file_from_somewhere_else_is_read_as_text(self):
        m = self.m
        m.files['CODE.BIN'], m.loads['CODE.BIN'] = b'AB\r\nCD', 0x8000
        m.headers.add('CODE.BIN')
        m.type(F3, 'code.bin', RETURN)
        self.assertEqual(self.text(), ['AB', 'CD'])

    def test_a_disc_that_cannot_be_read(self):
        m = self.m
        m.put_file('GAME.SB', ['one', 'two', 'three'])
        m.bad_after = 5
        m.printed()
        m.type(F3, 'game.sb', RETURN, LOOK)
        self.assertIn('read fail', m.printed())
        self.assertIn('cannot be read', m.looks[-1][STATUS])
        self.assertEqual(self.text(), [''])
        m.bad_after = None
        m.type(F3, 'game.sb', RETURN)
        self.assertEqual(self.text(), ['one', 'two', 'three'])

    def test_a_disc_that_fills_up(self):
        m = self.m
        self.write('one', 'two', 'three')
        m.type(UP)
        m.room = 6
        m.type(F2, 'x.sb', RETURN, LOOK)
        self.assertIn('Not saved', m.looks[-1][STATUS])
        self.assertEqual(m.files, {})
        self.assertEqual(m.closed[-1], 'out abandoned')
        self.assertEqual(self.text(), ['one', 'two', 'three'])
        self.assertEqual(self.where()[0], 2)

    def test_a_machine_with_little_room_above_the_window(self):
        """Expansion ROMs that take more than 1K: the stack is where a
        whole text may reach, so texts are written as plain text, and one
        that needs the room above the window is not read whole."""
        m = Ide()
        m.start(top=0xA7F0)
        self.m = m
        self.write('one', 'two')
        m.type(F2, 'x.sb', RETURN)
        self.assertEqual(m.files['X.SB'], b'one\r\ntwo\r\n')
        self.assertNotIn('X.SB', m.headers)
        m.put_file('SMALL.SB', ['a', 'b'])
        m.type(F3, *[DEL] * 4, 'small.sb', RETURN)
        self.assertEqual(self.text(), ['a', 'b'])
        m.put_file('BIG.SB', ["'" + 'x' * 60] * 300)            # 19.5K
        m.type(F3, *[DEL] * 8, 'big.sb', RETURN, LOOK)
        self.assertIn('Not a text', m.looks[-1][STATUS])
        self.assertEqual(self.text(), [''])


class Help(ToolCase):
    """f1: the cards of src/ide/help.txt, two side by side in 80 columns
    and one in 40."""

    def screens(self, count, *first_keys):
        """Go through the help with a key; -> the screens it showed."""
        m = self.m
        m.looks.clear()
        m.type(*first_keys, F1, *[LOOK, ' '] * count, LOOK)
        self.assertTrue(all('A key: more. ESC: out.' in screen[STATUS] for screen in m.looks[:-1]))
        self.assertNotIn('A key: more. ESC: out.', m.looks[-1][STATUS])      # and it has ended
        return m.looks[:-1]

    def test_every_card_in_80_columns(self):
        cards = sbhelp.cards()
        self.write('typed')
        seen = self.screens((len(cards) + 1) // 2)
        self.assertEqual(len(seen), (len(cards) + 1) // 2)
        for number, screen in enumerate(seen):
            left = cards[2 * number]
            right = cards[2 * number + 1] if 2 * number + 1 < len(cards) else []
            for row in range(24):
                want = (left[row] if row < len(left) else '').ljust(40)
                want += right[row] if row < len(right) else ''
                self.assertEqual(screen[row].rstrip(), want.rstrip(), (number, row))
        self.assertEqual(self.m.rows(0, 2), ['typed', '', ''])     # the text is back
        self.m.type('!')
        self.assertEqual(self.text(), ['typed!'])

    def test_every_card_in_40_columns(self):
        cards = sbhelp.cards()
        self.write('typed')
        seen = self.screens(len(cards), F0)
        self.assertEqual(len(seen), len(cards))
        for card, screen in zip(cards, seen):
            for row in range(24):
                self.assertEqual(screen[row].rstrip(), card[row] if row < len(card) else '', row)
        self.assertEqual(self.m.rows(0, 2), ['typed', '', ''])

    def test_back_and_out(self):
        m = self.m
        cards = sbhelp.cards()
        self.write('typed')
        m.type(F1, ' ', ' ', LOOK, UP, LOOK, LEFT, LOOK, UP, UP, UP, LOOK, ' ', LOOK, ESC, LOOK, 'x')
        tops = [screen[0][:40].strip() for screen in m.looks]
        self.assertEqual(tops, [cards[n][0].strip() for n in (4, 2, 0, 0, 2)] + ['typed'])
        self.assertEqual(self.text(), ['typedx'])

    def test_an_odd_card_has_nothing_beside_it(self):
        """What the screen before it had at the right is gone."""
        m = self.m
        cards = sbhelp.cards()
        if len(cards) % 2 == 0:
            self.skipTest('the cards are in pairs')
        m.type(F1, *[' '] * (len(cards) // 2), LOOK, ESC)
        self.assertTrue(all(len(row.rstrip()) <= 40 for row in m.looks[-1][:24]))

    def test_the_cards(self):
        """Every keyword of the language is on a card, and every name it
        provides; the stored help is what the tool says it is."""
        cards = sbhelp.cards()
        text = '\n'.join('\n'.join(card) for card in cards[2:])
        for keyword in sbtokens.KEYWORDS:
            self.assertRegex(text, r'(?<![a-z])' + re.escape(keyword) + r'(?![a-z$])', keyword)
        for name in sbcompiler.PREDEFINED:
            self.assertIn(name if name in ('true', 'false') else name.upper(), text)
        plain = sbhelp.stream(cards)
        data, pairs = sbhelp.pack(plain)
        self.assertEqual(sbhelp.unpack(data, pairs), cards)
        m = self.m
        self.assertEqual(list(m.peek('HP_TEXT', len(data))), data)
        self.assertEqual(list(m.peek('HP_PAIRS', 2 * len(pairs))), [code for pair in pairs for code in pair])
        self.assertLessEqual(sbhelp.depth(pairs), 16)           # four bytes of stack for each
        where = sbhelp.where(cards)
        self.assertNotIn(sbhelp.NO_CARD, [where[token - 0x80] for token in sbtokens.KEYWORDS.values()])
        where += [sbhelp.NO_CARD] * (len(where) % 2)
        self.assertEqual(list(m.peek('HP_WHERE', len(where) // 2)),
                         [where[i] | where[i + 1] << 4 for i in range(0, len(where), 2)])

    def test_at_a_keyword_the_help_starts_at_its_card(self):
        """The word the cursor is in, or stands just after."""
        cards = sbhelp.cards()
        where = sbhelp.where(cards)

        def card(word):
            return where[sbtokens.KEYWORDS[word] - 0x80]

        cases = (('flip', 0, 'flip'),                           # just after the word
                 ('x = left$(a$, 2)', 8, 'left$'),              # on its $
                 ('x = left$(a$, 2)', 11, 'left$'),             # in the middle of it
                 ('x = left$(a$, 2)', 12, 'left$'),             # on its first letter
                 ('print 1', 7, 'print'),                       # at the start of the line
                 ('if a then sound 1, 2, 3', 9, 'sound'),
                 ('  bank 0, 1, 2, 3, 4', 16, 'bank'),
                 ('total = 5', 4, None),                        # a name of the program's
                 ('x = 1 + 2', 3, None),
                 ('', 0, None))
        for wide in (True, False):
            for line, back, word in cases:
                m = self.m
                m.type(CTRL_DOWN, RETURN)
                if line:
                    m.type(line)
                m.type(*[LEFT] * back, F1, LOOK, ESC)
                want = card(word) if word else 0
                if wide:
                    want &= ~1
                self.assertEqual(m.looks[-1][0][:40].strip(), cards[want][0].strip(), (line, back, wide))
            self.m.type(F0)                                     # and again in 40 columns: one card, any number
        self.assertNotEqual(card('sound') % 2, card('flip') % 2)        # both kinds were tried


class Undo(ToolCase):
    """CTRL-Z: what was typed on the cursor's line goes; if nothing was,
    the last step is taken back, and the one before it, as far as the
    notes go."""

    LINES = ['one', 'two = 2', 'three', 'four']

    def given(self, *keys):
        """The four lines, then the keys. CTRL-UP leaves the last line, so
        the text as it is then is a step that can be come back to."""
        self.write(*self.LINES)
        self.m.type(CTRL_UP, *keys)

    def back(self, *texts):
        """Each CTRL-Z gives the next of these texts, and the screen shows it."""
        m = self.m
        for number, wanted in enumerate(texts):
            m.type(ctrl('Z'), LOOK)
            self.assertEqual(self.text(), wanted, number)
            self.assertEqual([row.rstrip() for row in m.looks[-1][:len(wanted)]], wanted, number)
            self.assertNotIn('Nothing to undo.', m.looks[-1][STATUS])

    def test_what_was_typed_on_a_line(self):
        m = self.m
        self.given(DOWN, 'abc', DEL, LEFT, CLR)
        self.assertEqual(self.text()[1], 'atwo = 2')
        self.back(self.LINES)
        self.assertEqual(self.where()[0], 2)
        m.type('!')
        self.assertEqual(self.text()[1].count('!'), 1)          # the line goes on being edited
        self.back(self.LINES)
        m.type('y', DOWN, UP, 'z')                              # a line that was left, and typed on again:
        self.back(['one', 'twyo = 2', 'three', 'four'],         # first what was typed since,
                  self.LINES)                                   # then what was typed before

    def test_all_the_way_back_to_nothing(self):
        m = self.m
        self.given()
        self.back(['one', 'two = 2', 'three', ''], ['one', 'two = 2', 'three'],
                  ['one', 'two = 2', ''], ['one', 'two = 2'], ['one', ''], ['one'], [''])
        m.type(ctrl('Z'), LOOK)
        self.assertIn('Nothing to undo.', m.looks[-1][STATUS])
        self.assertEqual(self.text(), [''])
        m.type('a new start')
        self.assertEqual(self.text(), ['a new start'])

    def test_return(self):
        self.given(DOWN, RIGHT, RIGHT, 'xx', RETURN)
        self.assertEqual(self.text(), ['one', 'twxx', 'o = 2', 'three', 'four'])
        self.back(['one', 'twxxo = 2', 'three', 'four'],        # the line is whole again, with what was typed;
                  self.LINES)                                   # then that goes too
        self.assertEqual(self.where()[0], 2)

    def test_return_and_what_was_typed_after_it(self):
        self.given(DOWN, RIGHT, RIGHT, RETURN, 'zz')
        self.back(['one', 'tw', 'o = 2', 'three', 'four'], self.LINES)

    def test_lines_joined(self):
        self.given(DOWN, 'q', LEFT, DEL)                        # DEL at the start of a line
        self.assertEqual(self.text(), ['oneqtwo = 2', 'three', 'four'])
        self.back(['one', 'qtwo = 2', 'three', 'four'], self.LINES)
        self.assertEqual(self.where()[0], 2)
        self.setUp()
        self.given(DOWN, *[RIGHT] * 7, CLR, 'x')                # CLR at the end of one
        self.assertEqual(self.text(), ['one', 'two = 2xthree', 'four'])
        self.back(['one', 'two = 2three', 'four'], self.LINES)
        self.assertEqual(self.where()[0], 2)

    def test_a_line_deleted(self):
        for line in (1, 2, 3, 4):                               # the first, two in the middle, the last
            self.setUp()
            m = self.m
            self.given(*[DOWN] * (line - 1), ctrl('D'))
            self.assertEqual(self.text(), self.LINES[:line - 1] + self.LINES[line:], line)
            self.back(self.LINES)
            self.assertEqual(self.where()[0], line)
        self.setUp()
        self.given(DOWN, 'zzz', ctrl('D'))                      # one that was typed on comes back as it was typed,
        self.back(['one', 'zzztwo = 2', 'three', 'four'], self.LINES)   # and then as it was before
        self.setUp()
        self.write('only')
        self.m.type(ctrl('D'))                                  # the only line is emptied
        self.back(['only'])

    def test_several_deleted_come_back_one_by_one(self):
        m = self.m
        self.given(ctrl('D'), DOWN, ctrl('D'), ctrl('D'))
        self.assertEqual(self.text(), ['two = 2'])
        self.back(['two = 2', 'four'], ['two = 2', 'three', 'four'], self.LINES)

    def test_blocks(self):
        self.given(DOWN, COPY, DOWN, ctrl('X'))
        self.assertEqual(self.text(), ['one', 'four'])
        self.back(self.LINES)
        self.assertEqual(self.where()[0], 2)
        self.m.type(CTRL_DOWN, ctrl('V'), ctrl('V'))
        self.assertEqual(self.text(), ['one', 'two = 2', 'three', 'two = 2', 'three', 'two = 2', 'three', 'four'])
        self.back(['one', 'two = 2', 'three', 'two = 2', 'three', 'four'], self.LINES)
        self.setUp()
        self.given(COPY, CTRL_DOWN, ctrl('X'))                  # all of it: an empty line is left
        self.assertEqual(self.text(), [''])
        self.back(self.LINES)

    def test_replace_all_is_one_step(self):
        self.given(F8, 'o', RETURN, ctrl('A'), '0', RETURN, CTRL_UP)
        self.assertEqual(self.text(), ['0ne', 'tw0 = 2', 'three', 'f0ur'])
        self.back(['0ne', 'tw0 = 2', 'three', 'four'],          # (the last line it changed was still open:
                  self.LINES)                                   # leaving it was a step)

    def test_a_long_history_loses_its_oldest_steps_only(self):
        """4K of notes: when they are full the older half goes, and the
        newer can still be taken back, step by step."""
        m = self.m
        self.write('start')
        texts = []
        for number in range(150):                               # 150 lines of 40 characters, typed and left
            texts.append(self.text())
            m.type('%03d %s' % (number, 'x' * 36), RETURN)
        final = self.text()
        self.assertEqual(len(final), 151)
        steps = 0
        while True:
            m.type(ctrl('Z'), LOOK)
            if 'Nothing to undo.' in m.looks[-1][STATUS]:
                break
            steps += 1
            self.assertLess(steps, 400)
        left = self.text()
        self.assertGreater(steps, 40)                           # at least half the room was in use,
        self.assertGreater(len(left), 1)                        # and the oldest steps are gone:
        self.assertEqual(left[:-1], final[:len(left) - 1])      # what is left is the text as it was at some step
        self.assertIn(left, texts)

    def test_a_step_larger_than_the_notes_cannot_be_taken_back(self):
        m = self.m
        lines = ['print "line number %04d of a long block"' % number for number in range(140)]
        self.write(*lines)
        m.type(CTRL_UP, COPY, CTRL_DOWN, ctrl('X'))             # 5.6K: it is in the clipboard,
        self.assertEqual(self.text(), [''])
        m.type(ctrl('Z'), LOOK)                                 # and CTRL-Z has nothing, not a part of it
        self.assertIn('Nothing to undo.', m.looks[-1][STATUS])
        self.assertEqual(self.text(), [''])
        m.type(ctrl('V'))
        self.assertEqual(self.text(), [kept(line) for line in lines] + [''])
        self.back([''])                                         # the paste is a step again

    def test_not_after_the_text_was_replaced_or_compiled(self):
        from native import Native
        m = self.m = Native()                                   # the editor with the compiler in its page
        self.write('one', 'two', 'three')
        m.type(UP, ctrl('D'), ctrl('N'), 'Y', ctrl('Z'), LOOK)
        self.assertIn('Nothing to undo.', m.looks[-1][STATUS])
        self.assertEqual(self.text(), [''])
        self.write('x = 1', 'y = 2')
        m.type(F6)                                              # looking for errors writes no program:
        self.back(['x = 1', ''])                                # the steps are still there
        m.type('y = 2', F5, ' ', ctrl('Z'), LOOK)               # a program was compiled where the notes were
        self.assertIn('Nothing to undo.', m.looks[-1][STATUS])
        self.assertEqual(self.text(), ['x = 1', 'y = 2'])

    def test_a_save_keeps_the_steps(self):
        m = self.m
        self.given(DOWN, ctrl('D'))
        m.type(F2, 'x.sb', RETURN)
        self.back(self.LINES)


class Blocks(ToolCase):
    def test_copy_and_paste(self):
        m = self.m
        self.write('one', 'two', 'three', 'four', 'five')
        m.type(UP, UP, UP, COPY)                        # mark from 'two'
        self.assertEqual(m.inverse(1), [c for c in range(80) if c != 3])        # the cursor is at column 3
        m.type(DOWN, DOWN)
        self.assertEqual([bool(m.inverse(row)) for row in range(6)], [False, True, True, True, False, False])
        m.type(UP)
        self.assertEqual([bool(m.inverse(row)) for row in range(6)], [False, True, True, False, False, False])
        m.type(DOWN, COPY)
        self.assertEqual(self.text(), ['one', 'two', 'three', 'four', 'five'])
        self.assertEqual(self.where()[0], 4)
        self.assertEqual([m.inverse(row) for row in range(3)], [[], [], []])
        m.type(CTRL_UP, ctrl('V'))
        self.assertEqual(self.text(), ['two', 'three', 'four', 'one', 'two', 'three', 'four', 'five'])
        self.assertEqual(self.where()[0], 4)
        m.type(CTRL_DOWN, ctrl('V'), ctrl('V'))
        self.assertEqual(self.text()[-8:], ['four', 'two', 'three', 'four', 'two', 'three', 'four', 'five'])
        self.assertEqual(m.rows(0, 13), self.text())

    def test_marking_upwards(self):
        m = self.m
        self.write('one', 'two', 'three', 'four')
        m.type(COPY, UP, UP)
        self.assertEqual([bool(m.inverse(row)) for row in range(4)], [False, True, True, True])
        m.type(ctrl('X'))
        self.assertEqual(self.text(), ['one'])
        m.type(ctrl('V'))
        self.assertEqual(self.text(), ['two', 'three', 'four', 'one'])

    def test_cut(self):
        m = self.m
        self.write('one', 'two', 'three', 'four', 'five')
        m.type(UP, UP, ctrl('X'))                       # no marking: the cursor's line
        self.assertEqual(self.text(), ['one', 'two', 'four', 'five'])
        self.assertEqual(self.where()[0], 3)
        m.type(CTRL_UP, COPY, CTRL_DOWN, ctrl('X'))     # everything
        self.assertEqual(self.text(), [''])
        self.assertEqual(m.rows(0, 3), ['', '', '', ''])
        m.type(ctrl('V'))
        self.assertEqual(self.text(), ['one', 'two', 'four', 'five', ''])
        m.type(UP, COPY, UP, ctrl('X'))                 # the last lines but one
        self.assertEqual(self.text(), ['one', 'two', ''])
        self.assertEqual(self.where()[0], 3)

    def test_a_large_block(self):
        """The clipboard is 12K of base memory under the window, where the
        editor itself is seen. (It was written to as if it could be seen,
        and from 5K on a block went over the editor.)"""
        m = self.m
        lines = ['print "line number %04d of a long block"' % number for number in range(260)]      # 9.6K
        self.write(*lines)
        m.type(CTRL_UP, COPY, CTRL_DOWN, COPY, LOOK)
        self.assertIn('In the clipboard', m.looks[-1][STATUS])
        m.type(ctrl('V'))
        stored = [kept(line) for line in lines]
        self.assertEqual(self.text(), stored[:-1] + stored + stored[-1:])
        # More than it holds: what fits is taken, and the rest stays in the text.
        m.type(ctrl('N'), 'y')
        self.write(*lines, *lines)
        m.type(CTRL_UP, COPY, CTRL_DOWN, ctrl('X'), LOOK)
        self.assertIn('The clipboard is full', m.looks[-1][STATUS])
        taken = 2 * len(lines) - len(self.text())
        size = len(sbtokens.tokenize(lines[0]))
        self.assertTrue((taken - 1) * size < 0x2F00 <= taken * size)       # lines are taken until 256 bytes are left
        self.assertEqual(self.text(), (stored + stored)[taken:])
        m.type(ctrl('V'))
        self.assertEqual(self.text(), stored + stored)

    def test_escape_ends_the_marking(self):
        m = self.m
        self.write('one', 'two')
        m.type(COPY, UP, ESC)
        self.assertEqual([m.inverse(row) for row in range(2)], [[3], []])       # only the cursor
        m.type(ctrl('V'))                               # nothing was copied
        self.assertEqual(self.text(), ['one', 'two'])

    def test_a_line_typed_in_a_block_is_stored_as_it_goes(self):
        m = self.m
        self.write('one', 'two')
        m.type(COPY, ' GOTO x', UP, DOWN, COPY, ctrl('V'))
        self.assertEqual(self.text(), ['one', 'two goto x', 'two goto x'])


class Finding(ToolCase):
    def setUp(self):
        super().setUp()
        self.write('alpha beta', 'gamma', 'Beta and beta', 'x' * 100 + 'BETA', 'omega')
        self.m.type(CTRL_UP)

    def test_find_and_find_again(self):
        m = self.m
        m.type(F8, 'beta', RETURN)
        self.assertEqual(self.where(), (1, 6))
        found = []
        for _ in range(4):
            m.type(ctrl('L'))
            found.append(self.where())
        self.assertEqual(found, [(3, 0), (3, 9), (4, 100), (4, 100)])
        self.assertIn('Not found', self.status())
        self.assertGreater(m.peek('V_LEFT')[0], 20)     # the long line was brought into view

    def test_replace_one_at_a_time(self):
        m = self.m
        m.type(F8, 'beta', RETURN, ctrl('R'), 'B', RETURN)
        self.assertEqual(self.text()[0], 'alpha B')
        self.assertEqual(self.where(), (3, 0))
        m.type(ctrl('L'), ctrl('R'), RETURN)            # skip one, replace the next with the same
        self.assertEqual(self.text()[2], 'Beta and B')
        self.assertEqual(self.where(), (4, 100))

    def test_replace_all(self):
        m = self.m
        m.type(F8, 'beta', RETURN, ctrl('A'), 'betamax', RETURN)
        self.assertEqual(self.text(), ['alpha betamax', 'gamma', 'betamax and betamax', 'x' * 100 + 'betamax',
                                       'omega'])
        self.assertIn('4 replaced.', self.status())

    def test_replace_with_nothing_and_from_the_cursor_on(self):
        m = self.m
        m.type(DOWN, DOWN, F8, 'beta', RETURN, ctrl('A'), RETURN)
        self.assertEqual(self.text(), ['alpha beta', 'gamma', ' and', 'x' * 100, 'omega'])
        self.assertIn('3 replaced.', self.status())

    def test_go_to_a_line(self):
        m = self.m
        m.type(ctrl('G'), '4', RETURN)
        self.assertEqual(self.where(), (4, 0))
        m.type(ctrl('G'), '999', RETURN)
        self.assertEqual(self.where()[0], 5)
        m.type(ctrl('G'), '2x', RETURN)
        self.assertEqual(self.where()[0], 5)
        m.type(ctrl('G'), '0', RETURN)
        self.assertEqual(self.where()[0], 5)


class Labels(ToolCase):
    def test_the_list_and_going_to_one(self):
        m = self.m
        lines = ['x = 1', ':first', '  y = 2', ':second gosub first', '  :third', 'end']
        lines += ['z = %d' % n for n in range(60)] + [':last', 'return']
        m.files['P'] = '\n'.join(lines).encode()
        m.type(F3, 'p', RETURN, DOWN, DOWN, DOWN, F7, LOOK, DOWN, DOWN, LOOK, DOWN, RETURN)
        first, second = m.looks
        self.assertEqual(first[:5], [':first', ':second gosub first', '  :third', ':last', ''])
        self.assertIn('Labels', first[24])
        self.assertEqual(self.where(), (67, 0))
        self.assertEqual(m.rows(0, 2), [':last', 'return', ''])
        self.assertEqual([bool(m.inverse(row)) for row in range(3)], [True, False, False])
        m.type(F7, UP, UP, UP, UP, ESC)
        self.assertEqual(self.where(), (67, 0))
        self.assertEqual(self.text(), lines)
        m.type(F7, UP, RETURN)
        self.assertEqual(self.where(), (5, 0))

    def test_no_labels(self):
        m = self.m
        self.write('x = 1')
        m.type(F7)
        self.assertIn('No labels', self.status())
        self.assertEqual(self.text(), ['x = 1'])


class Room(ToolCase):
    def test_a_text_that_fills_the_memory(self):
        m = self.m
        line = "' " + 'f' * 70
        m.files['BIG'] = ((line + '\n') * 600).encode()         # 600 * 76 bytes: more than there is
        m.type(F3, 'big', RETURN)
        count = m.word('T_LINES')
        self.assertEqual(count, (32768 - 520) // 76 + 1)
        self.assertIn('not all of it', self.status())
        self.assertEqual(self.text(), [line] * count)
        # The last line is open, and so not counted: one more line goes in.
        m.type(CTRL_DOWN, RETURN, RETURN)
        self.assertIn('Memory full', self.status())
        self.assertEqual(m.word('T_LINES'), count + 1)
        # Lines can still be changed, and room made.
        m.type('x', UP, *[ctrl('D')] * 7, RETURN)
        self.assertEqual(m.word('T_LINES'), count - 5)
        # Going through all of it finds every line as it was.
        m.type(CTRL_UP, CTRL_DOWN)
        text = self.text()
        self.assertEqual(text[:count - 7], [line] * (count - 7))
        self.assertEqual(text[-2:], ['', line])


if __name__ == '__main__':
    unittest.main()
