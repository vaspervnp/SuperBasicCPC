"""The documents: every link to a file of the project leads somewhere, and
the manual's list of the disc is what the Makefile puts on it."""
import glob
import os
import re
import unittest

from common import ROOT

PAGES = [os.path.join(ROOT, name) for name in ('README.md', 'MILESTONES.md')] \
    + sorted(glob.glob(os.path.join(ROOT, 'docs', '*.md')))


class Documents(unittest.TestCase):
    def test_links_lead_somewhere(self):
        missing = []
        for page in PAGES:
            with open(page) as f:
                text = f.read()
            for target in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)', text):
                if '://' in target:
                    continue
                if not os.path.exists(os.path.join(os.path.dirname(page), target)):
                    missing.append((os.path.relpath(page, ROOT), target))
        self.assertEqual(missing, [])

    def test_the_manual_lists_the_disc(self):
        with open(os.path.join(ROOT, 'Makefile')) as f:
            on_disc = set(re.findall(r'\$\(IDE_DISC\)/([A-Z0-9]+\.[A-Z]+)', f.read()))
        with open(os.path.join(ROOT, 'docs', 'MANUAL.md')) as f:
            text = f.read()
        table = text[text.index('| On the disc |'):text.index('To work on a disc of your own')]
        self.assertEqual(set(re.findall(r'`([A-Z0-9]+\.[A-Z]+)`', table)), on_disc)


if __name__ == '__main__':
    unittest.main()
