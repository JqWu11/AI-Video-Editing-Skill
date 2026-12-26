#!/usr/bin/env python3
"""Tests for check_report.py and the links in the skill. Run: python3 -B test_check_report.py"""
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_report as C  # noqa: E402

GOOD = """# Sample · DEEP critique
Date: 2026-12-26 04:40
Mode: DEEP
Rubric: v1
Duration: 00:42

| Brick | Score | Best evidence |
| --- | --- | --- |
| Topic | 7/10 | 00:01–00:04 names the problem |
| Angle | 6/10 | 00:05 |
| Hook | 8/10 | 00:00–00:02 |
| Story structure | 5/10 | 00:20 |
| Visual format | 7/10 | 00:30 |
| Key visuals | 6/10 | 00:35 |
| Audio | 9/10 | 00:41 |

Overall: 69 /100
"""


class Check(unittest.TestCase):
    def test_good_report_passes(self):
        self.assertEqual(C.check(GOOD), [])

    def test_overall_rounds_to_nearest(self):
        self.assertEqual(C.overall([5] * 7), '50 /100')
        self.assertEqual(C.overall([1, 0, 0, 0, 0, 0, 0]), '1 /100')   # 1.43
        self.assertEqual(C.overall([10, 10, 10, 10, 10, 10, 9]), '99 /100')  # 98.57
        self.assertEqual(C.overall([7, 7, 7, 7, 7, 7, 6]), '69 /100')  # 68.57
        self.assertEqual(C.overall([None, 5, 5, 5, 5, 5, 5]), 'N/A /100 (6 of 7 bricks scorable)')

    def test_wrong_overall_is_caught(self):
        self.assertIn('rubric v1 gives "69 /100"', C.check(GOOD.replace('69 /100', '70 /100'))[0])

    def test_na_needs_a_reason_and_coverage(self):
        na = GOOD.replace('| Audio | 9/10 | 00:41 |', '| Audio | N/A | Mix not heard |')
        self.assertIn('N/A /100 (6 of 7 bricks scorable)', C.check(na)[0])
        fixed = na.replace('Overall: 69 /100', 'Overall: N/A /100 (6 of 7 bricks scorable)')
        self.assertEqual(C.check(fixed), [])
        for placeholder in ('', 'N/A', '—'):
            bare = fixed.replace('Mix not heard', placeholder)
            self.assertTrue(any('Audio Score' in p for p in C.check(bare)))

    def test_missing_or_reordered_brick_and_bad_score(self):
        self.assertTrue(any('bricks must be' in p for p in C.check(GOOD.replace('| Angle | 6/10 | 00:05 |\n', ''))))
        self.assertTrue(any('"11/10"' in p for p in C.check(GOOD.replace('8/10', '11/10'))))

    def test_timestamp_past_the_end_is_caught_but_not_the_date(self):
        self.assertEqual(C.check(GOOD.replace('00:41', '00:43')), ['line 15: 00:43 is past the longest duration'])

    def test_compare_columns_each_need_their_overall(self):
        rows = '\n'.join(f'| {b} | 7/10 | 5/10 | x |' for b in C.BRICKS)
        text = ('Duration (A): 00:30\nDuration (B): 01:00\n\n| Brick | Score (A) | Score (B) | Difference |\n'
                f'| --- | --- | --- | --- |\n{rows}\n\nOverall (A): 70 /100\n')
        self.assertEqual(C.check(text), ['missing "Overall (B): 50 /100"'])
        self.assertEqual(C.check(text + 'Overall (B): 50 /100\n'), [])

    def test_fractional_timestamp_boundaries(self):
        for limit in ('00:42', '01:00:42'):
            text = GOOD.replace('Duration: 00:42', f'Duration: {limit}.150').replace('00:41', f'{limit}.15')
            self.assertEqual(C.check(text), [])
            self.assertTrue(C.check(text.replace(f'{limit}.15 |', f'{limit}.151 |')))

    def test_duplicate_claims_cannot_hide_a_mismatch(self):
        for extra in ('Overall: 12 /100', 'Duration: 01:20', GOOD):
            with self.subTest(extra=extra):
                self.assertTrue(any('duplicate' in p for p in C.check(GOOD + extra)))

    def test_each_input_owns_its_time_and_coverage(self):
        rows = '\n'.join(f'| {b} | 7/10 | 5/10 | 00:20 | 00:50 |' for b in C.BRICKS)
        text = ('Duration (A): 00:30\nDuration (B): 01:00\n\n'
                '| Brick | Score (A) | Score (B) | Best evidence (A) | Best evidence (B) |\n'
                f'| --- | --- | --- | --- | --- |\n{rows}\n\nOverall (A): 70 /100\nOverall (B): 50 /100\n')
        self.assertEqual(C.check(text + 'Shared note at 00:55.'), [])
        self.assertTrue(C.check(text.replace('00:20', '00:30.001', 1)))
        self.assertTrue(C.check(text.replace('Duration (A): 00:30', '')))
        self.assertTrue(C.check(text.replace('Score (B)', 'Score (A)')))
        na = text.replace('7/10 | 5/10 | 00:20', 'N/A | 5/10 | ', 1).replace('70 /100', 'N/A /100 (6 of 7 bricks scorable)')
        self.assertTrue(any('Topic Score (A)' in p for p in C.check(na)))
        self.assertEqual(C.check(na.replace('N/A |', 'N/A: opening missing |')), [])
        self.assertEqual(C.check(na.replace('5/10 |  |', '5/10 | No opening available |')), [])

    def test_recheck_times_use_their_own_clip_even_outside_the_scores_table(self):
        rows = '\n'.join(f'| {b} | 7/10 | 5/10 | 00:10 | 00:45 |' for b in C.BRICKS)
        text = ('Duration (Old): 00:12.125\nDuration (New): 01:00\n\n'
                '| Brick | Score (Old) | Score (New) | Best evidence (Old) | Best evidence (New) |\n'
                f'| --- | --- | --- | --- | --- |\n{rows}\n\nOverall (Old): 70 /100\nOverall (New): 50 /100\n\n')
        # Only changed bricks appear in this matrix; it is not another score table.
        matrix = ('| Brick | Before (Old) | After (New) | Status |\n| --- | :--- | ---: | --- |\n'
                  '| Hook | 00:12.125 | 00:44 | fixed |\n')
        self.assertEqual(C.check(text + matrix), [])
        for table in (matrix, matrix.replace('Brick', 'Issue'), '\n'.join(s.strip('|') for s in matrix.splitlines())):
            with self.subTest(table=table):
                self.assertTrue(any('past duration (Old)' in p for p in C.check(text + table.replace('12.125', '12.126'))))
        self.assertTrue(C.check(text.replace('Best evidence (Old)', 'Best evidence (Typo)')))
        self.assertTrue(C.check(text.replace('00:10', '', 1)))

    def test_numeric_evidence_cannot_be_blank_or_shift_to_a_different_cell(self):
        for bad in ('', '—', 'N/A', '00:07 | 00:08'):
            with self.subTest(cell=bad):
                self.assertTrue(C.check(GOOD.replace('00:05', bad)))
        self.assertTrue(C.check(GOOD.replace(' | 00:05 |', ' |')))
        self.assertEqual(C.check(GOOD.replace('00:05', r'00:05 A \| B')), [])
        self.assertEqual(C.check(GOOD.replace('9/10 | 00:41 |', 'N/A: no audio ||')
                                .replace('69 /100', 'N/A /100 (6 of 7 bricks scorable)')), [])

    def test_cli(self):
        import tempfile
        with tempfile.NamedTemporaryFile('w', suffix='.md', delete=False) as f:
            f.write(GOOD)
        try:
            self.assertEqual(C.main([f.name]), 0)
        finally:
            Path(f.name).unlink()


class Links(unittest.TestCase):
    def test_every_reference_the_skill_links_exists(self):
        skill = HERE.parent
        for md in [skill / 'SKILL.md', *sorted((skill / 'references').glob('*.md'))]:
            for target in re.findall(r'\]\(([^)#\s:]+)\)', md.read_text()):
                self.assertTrue((md.parent / target).exists(), f'{md.name} links {target}')

    def test_reference_names_the_check_and_coverage_rule(self):
        text = (HERE.parent / 'references/reports.md').read_text()
        self.assertIn('scripts/check_report.py', text)
        self.assertIn('Overall: N/A /100 (n of 7 bricks scorable)', text)
        header, example = re.findall(r'```\n(.*?)```', text, re.S)[:2]
        self.assertEqual(C.check(header + '\n' + example), [])


if __name__ == '__main__':
    unittest.main()
