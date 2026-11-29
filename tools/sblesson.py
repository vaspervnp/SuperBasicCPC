#!/usr/bin/env python3
"""The game of lesson.md, a step at a time.

lesson/pip.steps is the whole game with a note on its lines of the steps of
the lesson each belongs to. This writes the program as it stands after
each step: STEP1.SB is what the lesson has typed by the end of step 1, and
the last of them is the game.

    python3 tools/sblesson.py lesson/pip.steps build/lesson     # step1.sb ... step9.sb
    python3 tools/sblesson.py lesson/pip.steps --new 5          # what step 5 adds and takes away

The notes:

    '@@ 4           on a line of its own: the lines that follow are there
                    from step 4 on
    '@@ 4-6         ... from step 4 to step 6, and not after
    ... '@7         at the end of a line: this line is there from step 7 on
    ... '@7-8       ... in steps 7 and 8 only

A line with no note of its own has that of the last '@@ above it.
"""
import argparse
import os
import re
import sys

SECTION = re.compile(r"^'@@ (\d+)(?:-(\d+))?\s*$")
OWN = re.compile(r"\s*'@(\d+)(?:-(\d+))?\s*$")
LAST = 99


def marked(text):
    """-> [(line, first step, last step)], the notes taken off."""
    lines = []
    first, last = 1, LAST
    for line in text.splitlines():
        section = SECTION.match(line)
        if section:
            first, last = int(section.group(1)), int(section.group(2) or LAST)
            continue
        own = OWN.search(line)
        if own:
            lines.append((line[:own.start()], int(own.group(1)), int(own.group(2) or LAST)))
        else:
            lines.append((line.rstrip(), first, last))
    return lines


def how_many(text):
    return max(first for _, first, _ in marked(text))


def step(text, number):
    """The program after a step, as lines."""
    lines = [line for line, first, last in marked(text) if first <= number <= last]
    # No two empty lines one after the other, and none at the ends.
    tidy = []
    for line in lines:
        if line or (tidy and tidy[-1]):
            tidy.append(line)
    while tidy and not tidy[-1]:
        tidy.pop()
    return tidy


def new(text, number):
    """-> (the lines a step adds, the lines it takes away)."""
    lines = marked(text)
    return ([line for line, first, last in lines if first == number],
            [line for line, first, last in lines if last == number - 1])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('steps')
    parser.add_argument('folder', nargs='?')
    parser.add_argument('--new', type=int, metavar='N', help='print what step N adds and takes away')
    args = parser.parse_args()
    with open(args.steps, encoding='latin-1') as f:
        text = f.read()
    if args.new:
        added, gone = new(text, args.new)
        print('\n'.join(added))
        if gone:
            print('\n--- taken away ---\n' + '\n'.join(gone))
        return 0
    if not args.folder:
        parser.error('where do the steps go?')
    os.makedirs(args.folder, exist_ok=True)
    for number in range(1, how_many(text) + 1):
        with open(os.path.join(args.folder, 'step%d.sb' % number), 'w', encoding='latin-1') as f:
            f.write('\n'.join(step(text, number)) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
