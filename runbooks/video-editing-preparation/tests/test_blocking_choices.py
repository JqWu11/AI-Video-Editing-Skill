#!/usr/bin/env python3
"""Check that the editing guidance raises install and access choices before the edit waits on them.

An edit once lost 30 of its 46 minutes because captions needed a word-timing runtime that an earlier
task had installed in a temporary environment, and the install choice reached the user only when
they asked whether the edit was blocked. These checks keep the two rules that prevent that.

Run: python3 -B test_blocking_choices.py
"""
import re
import unittest
from pathlib import Path

RUNBOOKS = Path(__file__).resolve().parents[2]
PREFLIGHT = RUNBOOKS / 'video-editing-preparation/skills/editing-preflight/SKILL.md'
EDIT = RUNBOOKS / 'full-video-edit/skills/full-video-edit/SKILL.md'


def section(text, heading):
    m = re.search(rf'^## {re.escape(heading)}\n(.*?)(?=^## |\Z)', text, re.S | re.M)
    assert m, heading
    return m.group(1)


class Preflight(unittest.TestCase):
    text = PREFLIGHT.read_text()

    def test_technical_checklist_runs_word_timing_every_time(self):
        env = section(self.text, 'PHASE 6 — TECHNICAL ENVIRONMENT')
        item = next(line for line in env.splitlines() if line.startswith('- [ ] Word timing'))
        self.assertIn('run the word-timing', item)
        self.assertIn('every time', item)
        self.assertIn('under D as a decision', item)

    def test_decisions_section_still_collects_user_choices(self):
        self.assertIn('### D. Ambiguities\nList decisions requiring user input.', self.text)

    def test_preflight_still_installs_nothing(self):
        self.assertIn('Do not reinstall, replace, or modify working dependencies during preflight.', self.text)
        self.assertIn('- Modify project dependencies.', section(self.text, 'PHASE 9 — WAIT FOR EXPLICIT CONFIRMATION'))


class Edit(unittest.TestCase):
    def test_blocking_choice_is_reported_at_once(self):
        start = section(EDIT.read_text(), 'Start only from confirmed inputs')
        self.assertIn('When a missing tool, install, sign-in or consent blocks any part of your assignment, '
                      'report it to the first mate at once', start)
        self.assertIn('Keep building the parts that do not depend on it.', start)


if __name__ == '__main__':
    unittest.main()
