"""The sprite and map editor (sprites/sprites.sb) in the Z80 emulator, given
its keys as the tracker is (tests/tracker.py)."""
import os

from common import ROOT
from tracker import Keyed, frames  # noqa: F401
import sbspr

SOURCE = os.path.join(ROOT, 'sprites', 'sprites.sb')
UP, DOWN, LEFT, RIGHT = 240, 241, 242, 243
ROLL_UP, ROLL_DOWN, ROLL_LEFT, ROLL_RIGHT = 248, 249, 250, 251
RETURN, ESC, COPY, DEL, TAB, SPACE = 13, 252, 224, 127, 9, 32


class Editor(Keyed):
    SOURCE = SOURCE

    def sheet(self):
        """The pictures in the editor, as tools/sbspr.py has a sheet."""
        mode, across, height = self.value('md'), self.value('w'), self.value('h')
        store, _ = self.program.variables['pic']
        inks, _ = self.program.variables['ik']
        size = 2 + across * height
        sheet = sbspr.Sheet(mode, across * sbspr.PIXELS[mode], height, list(self.peek(inks, 16)), [])
        for number in range(self.value('cnt')):
            data = self.peek(store + number * size, size)
            assert data[0] == across and data[1] == height, 'picture %d has lost its sizes' % number
            sheet.pictures.append([[sbspr.pen_of(mode, i, data[2 + y * across + x])
                                    for x in range(across) for i in range(sbspr.PIXELS[mode])]
                                   for y in range(height)])
        return sheet

    def picture(self, number=None):
        """A picture as text, a row to a string: . is pen 0."""
        sheet = self.sheet()
        return [''.join(sbspr.DIGITS[pen] if pen else '.' for pen in row)
                for row in sheet.pictures[self.value('cur') if number is None else number]]

    def land(self):
        """The map in the editor."""
        columns, rows = self.value('mcols'), self.value('mrows')
        cells, _ = self.program.variables['mp']
        return sbspr.Map(columns, rows, [list(self.peek(cells + row * columns, columns)) for row in range(rows)])

    def screen(self, byte, line, count=1):
        """Bytes of the screen, from a screen byte of a line on."""
        return bytes(self.peek(0xC000 + (line // 8) * 80 + (line % 8) * 0x800 + byte, count))
