"""The game of lesson.md in the Z80 emulator, with somebody at the keys: a
player written here, who looks at where Pip is fifty times a second and
holds keys down, as a person would. route() is the whole game played from
the title to the star on the tree."""
import os

from common import ROOT
from tracker import Keyed, OutOfKeys
import sbmus
import sbspr

KEY_LEFT, KEY_RIGHT, KEY_JUMP = 34, 27, 47              # O, P and SPACE
LEFT, RIGHT = -1, 1
BUILD_LESSON = os.path.join(ROOT, 'build', 'lesson')
HOME, FIELD, TOWER, DEEP, CAVE, GROTTO = (0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1)


def read(*path):
    with open(os.path.join(ROOT, *path), 'rb') as f:
        return f.read()


def text(name):
    return read('lesson', name).decode('latin-1')


def files():
    """The four files the game loads, as the tools make them of the texts."""
    return {'LAND.TIL': sbspr.sheet_file(sbspr.from_text(text('land.txt')), sbspr.TILES),
            'PIP.SPR': sbspr.sheet_file(sbspr.from_text(text('pip.txt')), sbspr.SPRITES),
            'WORLD.MAP': sbspr.map_file(sbspr.from_text(text('world.txt'))),
            'SONG.MUS': sbmus.to_file(sbmus.from_text(text('song.txt')))}


class Stuck(Exception):
    pass


class Game(Keyed):
    """A step of the lesson (the last, if none is named) with a player."""

    def __init__(self, step=None, player=None):
        self.SOURCE = os.path.join(BUILD_LESSON, 'step%d.sb' % step) if step else os.path.join(ROOT, 'lesson', 'pip.sb')
        super().__init__(files())
        self.player = player(self) if player else None
        self.on_frame = self.a_frame
        self.log = []

    def a_frame(self, number):
        if self.player:
            try:
                next(self.player)
            except StopIteration:
                # The player has no more to do: the run ends here.
                self.player = None
                self.keys.clear()
                raise OutOfKeys

    # What the player sees.

    def value(self, name):
        """A variable of the game; 0 for one that an early step of the lesson has not got yet."""
        return super().value(name) if name in self.program.variables else 0

    def at(self):
        return self.value('x'), self.signed('yi')

    def signed(self, name):
        value = self.value(name)
        return value - 65536 if value > 32767 else value

    def where(self):
        return self.value('rx'), self.value('ry')

    def state(self):
        return 'room %s at %s ground %d hearts %d gifts %d frame %d' % (
            self.where(), self.at(), self.value('ground') & 1, self.value('hearts'), self.value('gifts'), self.frames)

    # What the player does. Each is a generator: a frame passes at every yield.

    def hold(self, *keys):
        self.keys.clear()
        self.keys.update(keys)

    def wait(self, frames):
        self.hold()
        for _ in range(frames):
            yield

    def landed(self, limit=200):
        """Until Pip stands on something."""
        for _ in range(limit):
            if self.value('ground'):
                return
            yield
        raise Stuck('never landed: ' + self.state())

    def walk(self, x, limit=400):
        """Walk to x, in this room."""
        for _ in range(limit):
            here = self.value('x')
            if here == x:
                self.hold()
                return
            self.hold(KEY_RIGHT if here < x else KEY_LEFT)
            yield
        raise Stuck('walking to %d: %s' % (x, self.state()))

    def leave(self, way, room, limit=400):
        """Walk one way until Pip is in another room."""
        for _ in range(limit):
            if self.where() == room:
                self.hold()
                return
            self.hold(KEY_RIGHT if way > 0 else KEY_LEFT)
            yield
        raise Stuck('going to %s: %s' % (room, self.state()))

    def jump(self, way=0, x=None, above=None, limit=200):
        """Jump, holding a direction until Pip is at x (or all the way, with
        no x), and come down. With `above`, he goes straight up first, and
        to the side only once his feet are above that line: the way onto a
        ledge that is too high to walk into."""
        yield from self.landed()
        side = [KEY_RIGHT] if way > 0 else [KEY_LEFT] if way < 0 else []
        self.hold(KEY_JUMP, *([] if above is not None else side))
        yield
        yield
        for _ in range(limit):
            here = self.value('x')
            done = x is not None and ((way > 0 and here >= x) or (way < 0 and here <= x))
            if above is not None and self.signed('yi') + 16 > above:
                done = True
            self.hold(*([] if done else side))
            if self.value('ground'):
                self.hold()
                return
            yield
        raise Stuck('jumping: ' + self.state())

    def stand(self, y):
        """Say where Pip should be standing now."""
        yield from self.landed()
        if self.signed('yi') != y:
            raise Stuck('should stand at line %d: %s' % (y, self.state()))
        self.log.append(self.state())

    def past_snowman(self, way, margin=12, limit=1200):
        """Wait, somewhere he cannot reach, until the room's snowman is
        behind a walk in that direction: he is half as fast as Pip, and
        will not catch up."""
        self.hold()
        for _ in range(limit):
            if not self.value('foe') or (self.value('fx') - self.value('x')) * way < -margin:
                return
            yield
        raise Stuck('the snowman never went: ' + self.state())

    def room(self, room, limit=300):
        """Until Pip is in that room."""
        for _ in range(limit):
            if self.where() == room:
                return
            yield
        raise Stuck('never came to %s: %s' % (room, self.state()))

    def hop(self, way, limit=1200):
        """Stand, let the snowman come, and jump over him."""
        self.hold()
        for _ in range(limit):
            mine, his, heading = self.value('x'), self.value('fx'), self.signed('fd')
            gap = (his - mine) * way - 8
            if not self.value('foe') or gap < -8:
                return
            if heading == -way and gap <= 9:
                break
            yield
        else:
            raise Stuck('the snowman never came: ' + self.state())
        yield from self.jump(way)

    def climb_out(self):
        """In the cave with the boots: from the floor up the ledges, and
        out through the roof into the field. Each ledge is two tiles above
        the last: Pip jumps beside it and is pushed against it until he is
        over it."""
        yield from self.walk(136)
        for over, y, x in ((126, 112, 120), (110, 80, 104), (94, 48, 88), (86, 16, 80), (76, 0, 76)):
            yield from self.jump(LEFT, over, above=y + 16)
            yield from self.stand(y)
            yield from self.walk(x)
        yield from self.jump(LEFT, 60)
        yield from self.room(FIELD)
        yield from self.stand(144)


def route(g):
    """The whole game, as somebody who knows it plays it: every present,
    the boots, the candle, the star, and home to the tree with all three
    hearts. A generator: a frame passes at every yield."""
    yield from g.wait(5)
    g.hold(KEY_JUMP); yield; yield
    yield from g.wait(3)
    yield from g.stand(144)
    # HOME: up the steps for the present
    yield from g.walk(86)
    yield from g.jump(RIGHT, 98); yield from g.stand(128)
    yield from g.jump(RIGHT, 112); yield from g.stand(112)
    yield from g.jump(RIGHT, 124); yield from g.stand(96)
    yield from g.walk(130)
    yield from g.leave(RIGHT, FIELD)
    # FIELD: a present, and down the hole
    yield from g.walk(72)
    yield from g.room(CAVE)
    # CAVE: down the stairs of ledges
    yield from g.stand(0)
    yield from g.walk(80); yield from g.stand(16)
    yield from g.walk(88); yield from g.stand(48)
    yield from g.walk(104); yield from g.stand(80)
    yield from g.walk(120); yield from g.stand(112)
    # and to the left, once the snowman has gone by to the right
    yield from g.past_snowman(LEFT)
    yield from g.walk(112); yield from g.stand(144)
    yield from g.leave(LEFT, DEEP)
    # DEEP: over the spikes, up the steps to the boots
    yield from g.walk(140)
    yield from g.jump(LEFT, 112); yield from g.stand(144)
    yield from g.walk(108)
    yield from g.jump(LEFT, 98); yield from g.stand(128)
    yield from g.jump(LEFT, 82); yield from g.stand(112)
    yield from g.jump(LEFT, 66); yield from g.stand(96)
    yield from g.jump(LEFT, 50); yield from g.stand(80)
    yield from g.jump(LEFT, 30); yield from g.stand(64)
    yield from g.walk(26); yield
    # back: down to the floor, over the spikes, to the cave
    yield from g.walk(106); yield from g.stand(144)
    yield from g.jump(RIGHT); yield from g.stand(144)
    yield from g.leave(RIGHT, CAVE)
    # CAVE, with the boots: over the snowman, and up the ledges to the field
    yield from g.walk(12)
    yield from g.hop(RIGHT); yield from g.stand(144)
    yield from g.climb_out()
    # FIELD, with the boots: over the hole, over the snowman, and up to the top of the wall
    yield from g.walk(62)
    yield from g.jump(RIGHT); yield from g.stand(144)
    yield from g.hop(RIGHT)
    if g.signed('yi') != 112:                   # not onto the ledge: then from the ground beside it
        yield from g.walk(118)
        yield from g.jump(RIGHT, 128, above=128)
    yield from g.stand(112)
    yield from g.walk(128)
    yield from g.jump(LEFT, 118, above=96); yield from g.stand(80)
    yield from g.walk(112)
    yield from g.jump(RIGHT, 132, above=64); yield from g.stand(48)
    yield from g.walk(140)
    yield from g.jump(RIGHT, 152, above=48); yield from g.stand(32)
    yield from g.leave(RIGHT, TOWER)
    # TOWER: across to the candle
    yield from g.stand(32)
    yield from g.walk(16)
    yield from g.jump(RIGHT, 58); yield from g.stand(48)
    yield from g.walk(72)
    g.hold(KEY_RIGHT)
    for _ in range(12): yield
    yield from g.stand(96)
    yield from g.walk(98); yield
    # down to the present behind the snowman's back, and out through the ice
    yield from g.past_snowman(LEFT, 36)
    yield from g.walk(112); yield from g.stand(144)
    yield from g.leave(LEFT, FIELD)
    # FIELD: over the snowman, a present, and down the hole
    yield from g.walk(148)
    yield from g.hop(LEFT)
    yield from g.walk(104); yield from g.stand(144)
    yield from g.walk(110)
    yield from g.walk(72)
    yield from g.room(CAVE)
    yield from g.stand(0)
    # CAVE: down the ledges, to the right behind the snowman, and through the ice
    yield from g.walk(80); yield from g.stand(16)
    yield from g.walk(88); yield from g.stand(48)
    yield from g.walk(104); yield from g.stand(80)
    yield from g.walk(120); yield from g.stand(112)
    yield from g.past_snowman(RIGHT, 24)
    yield from g.leave(RIGHT, GROTTO)
    # GROTTO: over the spikes, up three ledges to the star
    yield from g.walk(22)
    yield from g.jump(RIGHT); yield from g.stand(144)
    yield from g.walk(54)
    yield from g.jump(RIGHT, 64, above=128); yield from g.stand(112)
    yield from g.walk(72)
    yield from g.jump(RIGHT, 84, above=96); yield from g.stand(80)
    yield from g.walk(96)
    yield from g.jump(RIGHT, 116, above=80); yield from g.stand(64)
    yield from g.walk(126); yield
    # the last present, behind the snowman's back; then over him and over the spikes
    yield from g.past_snowman(RIGHT, 40)
    yield from g.walk(144); yield from g.stand(144)
    yield from g.hop(LEFT); yield from g.stand(144)
    yield from g.walk(50)
    yield from g.jump(LEFT); yield from g.stand(144)
    yield from g.leave(LEFT, CAVE)
    # CAVE: up and out
    yield from g.climb_out()
    # FIELD and HOME: to the tree
    yield from g.leave(LEFT, HOME)
    yield from g.walk(104)
    yield from g.jump(LEFT); yield from g.stand(144)
    yield from g.walk(40)
    for _ in range(10): yield
