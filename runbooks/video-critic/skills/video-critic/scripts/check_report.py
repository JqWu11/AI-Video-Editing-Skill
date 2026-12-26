#!/usr/bin/env python3
"""Check a saved video critique against references/reports.md and rubric v1.

Usage: check_report.py REPORT.md   (prints ok, or one problem per line and exits 1)
"""
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

BRICKS = ['Topic', 'Angle', 'Hook', 'Story structure', 'Visual format', 'Key visuals', 'Audio']
TIME = re.compile(r'(?<![\d:])(\d{1,2}):([0-5]\d)(?::([0-5]\d))?(?:\.\d+)?(?![\d:])')


def seconds(m):
    a, b, c = m.group(1), m.group(2), m.group(3)
    return int(a) * 3600 + int(b) * 60 + int(c) if c else int(a) * 60 + int(b)


def overall(scores):
    """Rubric v1: nearest integer to 100 x sum / 70, halves up; N/A with coverage when any brick is N/A."""
    known = [s for s in scores if s is not None]
    if len(known) < len(scores):
        return f'N/A /100 ({len(known)} of 7 bricks scorable)'
    return f'{int((Decimal(100 * sum(known)) / 70).quantize(Decimal(1), ROUND_HALF_UP))} /100'


def tables(lines):
    """Each Markdown table whose first header cell is Brick, as (header cells, rows of cells)."""
    out, i = [], 0
    while i < len(lines):
        cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
        if lines[i].lstrip().startswith('|') and cells[0] == 'Brick':
            rows, i = [], i + 2
            while i < len(lines) and lines[i].lstrip().startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')])
                i += 1
            out.append((cells, rows))
        else:
            i += 1
    return out


def check(text):
    problems = []
    lines = text.splitlines()
    columns = {}
    for header, rows in tables(lines):
        names = [r[0].strip('* ') for r in rows]
        if names != BRICKS:
            problems.append(f'bricks must be {", ".join(BRICKS)} once each in that order; found {", ".join(names)}')
        for j, h in enumerate(header):
            m = re.fullmatch(r'Score(?: \((.+)\))?', h)
            if not m:
                continue
            label, scores = m.group(1) or '', []
            for name, row in zip(names, rows):
                cell = row[j] if j < len(row) else ''
                s = re.fullmatch(r'(\d+)\s*/\s*10', cell)
                if s and int(s.group(1)) <= 10:
                    scores.append(int(s.group(1)))
                elif re.match(r'N/A\b', cell) and (cell[3:].strip(' :-—') or any(c.strip() for c in row[j + 1:])):
                    scores.append(None)
                else:
                    problems.append(f'{name} {h}: "{cell}" is not N/10 (0 to 10) or N/A with the missing evidence')
                    scores.append(None)
            columns[label] = scores
    if not columns:
        problems.append('no scores table (a table whose first column is Brick and has a Score column)')
    for label, scores in columns.items():
        name = f'Overall ({label}):' if label else 'Overall:'
        found = [l.split(':', 1)[1].strip() for l in lines if l.strip().startswith(name)]
        want = overall(scores)
        if not found:
            problems.append(f'missing "{name} {want}"')
        elif found[0] != want:
            problems.append(f'{name} says "{found[0]}"; rubric v1 gives "{want}"')
    durations = [seconds(m) for l in lines if re.match(r'Duration( \(.+\))?:', l.strip()) for m in [TIME.search(l)] if m]
    if not durations:
        problems.append('missing a "Duration: MM:SS" header line')
    else:
        longest = max(durations)
        for n, l in enumerate(lines, 1):
            if re.match(r'(Date|Duration)\b', l.strip()):
                continue
            for m in TIME.finditer(l):
                if seconds(m) > longest:
                    problems.append(f'line {n}: {m.group(0)} is past the longest duration')
    return problems


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        raise SystemExit(__doc__.strip())
    problems = check(Path(argv[0]).read_text())
    print('\n'.join(problems) if problems else 'ok')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
