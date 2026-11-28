#!/usr/bin/env python3
"""S-Type played by this script, for a video (tools/sbvideo.py).

usage: stypeplay.py OUT.mp4 [seconds]               (300 without)

The game is examples/stype.sb as it is, and it is asked to play, not to
show itself. This script holds the joystick. On the title it waits four
seconds and presses fire. In the game, each time the game is about to ask
the joystick, it reads the game's variables, tries in a small model of the
game's rules what each way of going up and down brings over the next
turns, and takes the best. It holds fire for the beam while nothing is
there to shoot, and throws the orb at a warden.

It knows what is on the screen and the rules, and nothing of what is to
come. It counts better than a player, and it sees no better.
"""
import itertools
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sbvideo import ROOT, Film

GAME = os.path.join(ROOT, 'examples', 'stype.sb')
UP, DOWN, LEFT, RIGHT, FIRE2, FIRE = 1, 2, 4, 8, 16, 32
DRIFTER, DART, HUNTER, BURST, CRATE = 1, 2, 3, 4, 5
BOLT, BEAM, OUT, BACK = 1, 2, 3, 4
FULL = 64
AHEAD = 28                              # turns looked at
NEAR = 2                                # pixels kept clear round what hurts
WAYS = list(itertools.product((0, -2, 2), repeat=3))


def table(source, label):
    numbers = []
    for line in source[source.index('\n:%s\n' % label):].split('\n')[2:]:
        if not line.startswith('bytes'):
            break
        numbers += [int(n) for n in line[5:].split(',')]
    return numbers


class Model:
    """What the game holds, and a turn of it as the game's listing has it:
    STRIKE, TOUCH or GRAZE, STEER, SHOTS, FOES, SPARK_ON, GUARD."""
    def copy(self):
        other = Model()
        other.__dict__.update(self.__dict__)
        other.foes = [foe[:] for foe in self.foes]
        return other

    def hurt(self):
        self.hurts += 1
        if self.pod == 1:
            self.pod = 0
            self.safe = 30
            return -600
        self.safe = 60
        return -6000 if self.last else -2500

    def strike(self):
        tall = 5 if self.what >= OUT else 2
        if self.won and self.what != BACK:
            if self.sx + 6 > self.wx and -tall < self.sy - self.wy < 12:
                blow = {OUT: 2, BEAM: 3}.get(self.what, 1)
                self.what = BACK if self.what == OUT else 0
                self.blows += blow
                self.wlife -= blow
                return 60 * blow + (400 if self.wlife <= 0 else 0)
        worth = 0
        for foe in self.foes:
            if 1 <= foe[0] <= 3 and -14 < foe[1] - self.sx < 8 and -tall < self.sy - foe[2] < 7:
                worth += 60 + 10 * foe[0]
                self.kills += 1
                foe[0], foe[3] = BURST, 0
                if self.what == BOLT:
                    self.what = 0
                    break
        return worth

    def graze(self):
        x, y, wide = self.x, self.y, 12 if self.pod == 1 else 8
        if self.won:
            if x < self.wx + 12 + NEAR and self.wx < x + wide + NEAR \
                    and y < self.wy + 12 + NEAR and self.wy < y + 7 + NEAR:
                self.x = 8
                return self.hurt()
        else:
            for foe in self.foes:
                kind = foe[0]
                if kind == CRATE:
                    if x < foe[1] + 8 and foe[1] < x + wide and y < foe[2] + 7 and foe[2] < y + 7:
                        foe[0] = 0
                        if self.pod:
                            return 50
                        self.pod = 1
                        return 400
                elif kind and kind != BURST and x < foe[1] + 8 + NEAR and foe[1] < x + wide + NEAR \
                        and y < foe[2] + 7 + NEAR and foe[2] < y + 7 + NEAR:
                    foe[0], foe[3] = BURST, 0
                    return self.hurt()
        if self.zon and x < self.zx + 4 + NEAR and self.zx < x + wide + NEAR \
                and y < self.zy + 4 + NEAR and self.zy < y + 7 + NEAR:
            self.zon = 0
            return self.hurt()
        return 0

    def rock(self):
        first = (self.at - 39 + (self.x + 7) // 4) & 255
        for column in (first, (first - 1) & 255):
            if (self.y + 6) // 8 >= self.floor[column]:
                self.y = self.floor[column] * 8 - 28
                return self.hurt()
            if self.y // 8 < self.roof[column]:
                self.y = self.roof[column] * 8 + 22
                return self.hurt()
        return 0

    def turn(self, phase, dx, dy, send):
        """A turn. SEND is what leaves the ship in it, if anything can:
        BOLT as fire goes down, BEAM as a full charge is let go, OUT."""
        worth = 0
        held = self.rolling and phase == 0
        if held:
            self.at = (self.at + 1) & 255
        else:
            if self.what:
                worth += self.strike()
            if self.safe == 0 and phase >= 2:
                worth += self.graze()
                if phase == 2 and self.safe == 0:
                    worth += self.rock()
        self.x = min(96, max(8, self.x + dx))
        self.y = min(172, max(14, self.y + dy))
        if self.safe:
            self.safe -= 1
        if self.what == OUT:
            self.sx += 4
            if self.sx > 142:
                self.what = BACK
        elif self.what == BACK:
            if self.sx < self.x + 16:
                self.what, self.pod = 0, 1
            else:
                self.sx -= 4
                if self.sy < self.y:
                    self.sy += 2
                if self.sy > self.y + 1:
                    self.sy -= 2
        else:
            if self.what:
                if self.sx > 146:
                    self.what = 0
                else:
                    self.sx += 6
            nose = self.x + (12 if self.pod == 1 else 8)
            if send == OUT and self.pod == 1 and self.what == 0:
                self.pod, self.what, self.sx, self.sy = 2, OUT, nose - 4, self.y + 1
            elif send == BEAM or (send == BOLT and self.what == 0):
                self.what, self.sx, self.sy = send, nose, self.y + 3
        if not held:
            for foe in self.foes:
                kind = foe[0]
                if not kind:
                    continue
                foe[3] = time = (foe[3] + 1) & 255
                if kind == BURST:
                    if time > 6:
                        foe[0] = 0
                    continue
                if kind == DRIFTER:
                    foe[1] -= 2
                    foe[2] = foe[4] + (self.swing[time & 31] >> self.stage)
                elif kind == DART:
                    if time > 25:
                        foe[1] -= 4
                elif kind == HUNTER:
                    if time in (40, 100) and not self.zon and not (self.foes[0][0] and self.foes[1][0]):
                        self.zx, self.zy, self.zon = foe[1] - 4, foe[2] + 2, 1
                    foe[1] -= 1
                    if foe[2] < self.y and foe[2] < 118:
                        foe[2] += 1
                    if foe[2] > self.y and foe[2] > 14:
                        foe[2] -= 1
                else:
                    foe[1] -= 1
                if foe[1] < 8:
                    foe[0] = 0
            if self.zon:
                if self.zx < 11:
                    self.zon = 0
                else:
                    self.zx -= 3
        if self.won:
            self.wt = (self.wt + 1) & 255
            way = self.sway[(self.wt >> 1) & 63]
            self.wy = 34 + (way >> 1) + (way >> 2)
            if self.stage:
                self.wx = 140 - (self.sway[self.wt & 63] >> 1)
            if self.wt & 31 == 0 and not self.zon:
                self.zx, self.zy, self.zon = self.wx - 4, self.wy, 1
                if self.stage:
                    self.zy = self.y + 2
                elif self.wt & 32:
                    self.zy = self.wy + 8
        return worth

    def ahead(self, phase, moves, taps, first=None):
        """What MOVES, a (dx, dy) for each turn from one of PHASE on, are
        worth; FIRST leaves the ship in the first of them."""
        worth, weight = 0, 1.0
        for number, (dx, dy) in enumerate(moves):
            send = first if number == 0 else BOLT if taps and phase == 3 else None
            worth += weight * self.turn(phase, dx, dy, send)
            weight *= 0.985
            phase = (phase + 1) & 3
        return worth


class Player(Film):
    def __init__(self, source, seconds):
        super().__init__(source, seconds)
        Model.swing, Model.sway = table(source, 'swing'), table(source, 'sway')
        self.waited = 0                 # frames out of the game
        self.games = 0
        self.dx = self.dy = 0
        self.holds = False              # fire is held, for the beam
        self.fire = self.pull = 0
        self.rest = [(0, 0)] * AHEAD
        self.seen = None
        self.told = []

    def byte(self, name):
        return self.computer.peek(self.program.variables[name][0])[0]

    def array(self, name):
        return list(self.computer.peek(*self.program.variables[name]))

    def model(self):
        model = Model()
        for name in ('safe', 'pod', 'what', 'sx', 'sy', 'at', 'stage', 'won', 'wx', 'wy', 'wt', 'wlife',
                     'zon', 'zx', 'zy', 'rolling'):
            setattr(model, name, self.byte(name))
        model.x = self.computer.word(self.program.variables['x'][0])
        model.y = self.computer.word(self.program.variables['y'][0])
        model.last = self.byte('lives') == 1
        model.kills = model.blows = model.hurts = 0
        model.foes = [list(foe) for foe in zip(*(self.array(name) for name in ('ek', 'ex', 'ey', 'et', 'eb')))]
        Model.floor, Model.roof = self.array('floor'), self.array('roof')
        return model

    def frame(self, number):
        self.play(number)
        super().frame(number)

    def play(self, number):
        computer, labels = self.computer, self.program.labels
        back = computer.word(computer.cpu.sp)
        if not labels['turn'] <= back < labels['ended']:
            # The title, or the end and then the title: the title is seen for four seconds.
            self.waited += 1
            computer.joysticks[0] = FIRE if self.waited > (400 if self.games else 200) else 0
            return
        if self.waited:
            self.waited = 0
            self.games += 1
            self.told.append('%6.1fs  game %d' % (number / 50, self.games))
        now = self.byte('lives'), self.byte('level'), self.byte('stage'), self.byte('won'), self.byte('pod')
        if now != self.seen:
            self.seen = now
            self.told.append('%6.1fs  lives %d level %d stage %d warden %d orb %d  score %d'
                             % ((number / 50,) + now + (int(''.join(map(str, reversed(self.array('figure')[:5])))),)))
        phase = 0 if self.byte('stepping') else (self.byte('beat') + 1) & 3
        if phase == 1:
            self.hands()
        elif phase == 3:
            self.trigger()
        computer.joysticks[0] = ((UP if self.dy < 0 else DOWN if self.dy > 0 else 0)
                                 | (LEFT if self.dx < 0 else RIGHT if self.dx > 0 else 0)
                                 | (FIRE if self.fire else 0) | (FIRE2 if self.pull else 0))

    def hands(self):
        """The game asks the whole joystick: where to go for the four turns to come."""
        model = self.model()
        foes = [foe for foe in model.foes if 1 <= foe[0] <= 3]
        charge = self.byte('charge')
        if model.won:
            goal = 40 if model.stage else 72
        else:
            goal = 16
        self.dx = 2 if model.x < goal else -2 if model.x > goal else 0
        if model.won or (foes and charge < FULL and not (self.holds and FULL - charge < 24
                                                         and min(foe[1] for foe in foes) > model.x + 90)):
            self.holds = False
        elif not foes:
            self.holds = True
        taps = not self.holds or charge >= FULL
        column = (model.at - 39 + (model.x + 7) // 4) & 255
        home = (max(model.roof[column] * 8, 14) + model.floor[column] * 8 - 8) // 2
        best = None
        for way in WAYS:
            trial = model.copy()
            moves = [(self.dx if turn < 4 else 0, way[turn // 4] if turn < 12 else 0) for turn in range(AHEAD)]
            worth = trial.ahead(1, moves, taps) - 0.03 * abs(trial.y - home) - (0.5 if way[0] else 0)
            for foe in trial.foes:              # what is left, to be level with later
                if foe[0] == CRATE and not model.pod:
                    worth -= 0.4 * abs(foe[2] - trial.y)
                elif 1 <= foe[0] <= 3 and foe[1] > trial.x + 50:
                    worth -= 0.1 * abs(foe[2] - trial.y)
            if best is None or worth > best[0]:
                best = worth, way
        self.dy = best[1][0]
        self.rest = [(self.dx, self.dy)] * 4 + [(0, 0)] * (AHEAD - 4)
        self.pull = 0
        if model.pod == 1 and model.what == 0 and not self.holds:
            trial = model.copy()
            trial.ahead(1, self.rest, False, OUT)
            if not trial.hurts and (trial.blows if model.won else
                                    foes and trial.kills >= len(foes) and min(foe[1] for foe in foes) > model.x + 70):
                self.pull = 1
        self.fire = 1 if self.holds and not self.let_go(model, 1, foes, charge) else 0

    def trigger(self):
        """The game asks about fire alone."""
        if not self.holds:
            self.fire = 1
            return
        model = self.model()
        foes = [foe for foe in model.foes if 1 <= foe[0] <= 3]
        self.fire = 0 if self.let_go(model, 3, foes, self.byte('charge')) else 1

    def let_go(self, model, phase, foes, charge):
        """With fire held and something to shoot: is this the turn to let the beam go?"""
        if not foes or charge < FULL:
            return False
        trial = model.copy()
        trial.ahead(phase, self.rest[phase - 1:], False, BEAM)
        if trial.kills or min(foe[1] for foe in foes) < model.x + 50:
            self.holds = False
            return True
        return False

    def make(self, path):
        super().make(path)
        print('\n'.join(self.told))


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    with open(GAME, encoding='latin-1') as f:
        source = f.read()
    Player(source, int(sys.argv[2]) if len(sys.argv) == 3 else 300).make(sys.argv[1])


if __name__ == '__main__':
    main()
