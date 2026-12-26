#!/usr/bin/env python3
"""Check a saved video critique against references/reports.md and rubric v1.

Usage: check_report.py REPORT.md   (prints ok, or one problem per line and exits 1)
"""
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

BRICKS = ['Topic', 'Angle', 'Hook', 'Story structure', 'Visual format', 'Key visuals', 'Audio']
TIME = re.compile(r'(?<![\d:])(\d{1,2}):([0-5]\d)(?::([0-5]\d))?(\.\d+)?(?![\d:])')


def seconds(m):
    a, b, c = m.group(1), m.group(2), m.group(3)
    whole = int(a) * 3600 + int(b) * 60 + int(c) if c else int(a) * 60 + int(b)
    return whole + Decimal(m.group(4)) if m.group(4) else whole


def overall(scores):
    """Rubric v1: nearest integer to 100 x sum / 70, halves up; N/A with coverage when any brick is N/A."""
    known = [s for s in scores if s is not None]
    if len(known) < len(scores):
        return f'N/A /100 ({len(known)} of 7 bricks scorable)'
    return f'{int((Decimal(100 * sum(known)) / 70).quantize(Decimal(1), ROUND_HALF_UP))} /100'


def cells(line):
    # Remove at most one outer pipe: a blank edge cell still belongs to its column.
    parts = [c.strip() for c in re.split(r'(?<!\\)\|', line.strip())]
    if not parts[-1]:
        parts.pop()
    return parts[1:] if parts and not parts[0] else parts


def tables(lines):
    """Include status and beat tables: their labeled timestamps also belong to one input."""
    i = 0
    while i + 1 < len(lines):
        if '|' in lines[i] and '|' in lines[i + 1] and '-' in lines[i + 1]:
            header, rule = cells(lines[i]), cells(lines[i + 1])
            if len(header) == len(rule) >= 2 and all(re.fullmatch(r':?-+:?', c) for c in rule):
                i += 2
                rows = []
                while i < len(lines) and '|' in lines[i]:
                    rows.append((i + 1, cells(lines[i])))
                    i += 1
                yield header, rows
                continue
        i += 1


def headers(lines, problems):
    """Index once; don't let one clip or a duplicate header hide another's limit."""
    durations, totals = {}, {}
    for n, line in enumerate(lines, 1):
        m = re.fullmatch(r'(Duration|Overall)(?: \((.+?)\))?:\s*(.*)', line.strip())
        if not m:
            continue
        field, label, value = m[1], m[2] or '', m[3]
        dest = durations if field == 'Duration' else totals
        if label in dest:
            problems.append(f'line {n}: duplicate {field} for {label or "the video"}')
        elif field == 'Overall':
            dest[label] = value
        elif stamp := TIME.match(value):
            dest[label] = seconds(stamp)
        else:
            problems.append(f'line {n}: invalid duration')

    return durations, totals


def check(text):
    problems = []
    lines = text.splitlines()
    durations, totals = headers(lines, problems)
    columns, scoped = {}, {}
    for header, rows in tables(lines):
        labels = [m[1] if (m := re.search(r' \(([^()]+)\)$', h)) else '' for h in header]
        scoring = [j for j, h in enumerate(header)
                   if header[0] == 'Brick' and re.fullmatch(r'Score(?: \([^)]+\))?', h)]
        if not scoring and not any(label and label in durations for label in labels):
            continue
        for n, row in rows:
            if len(row) != len(header):
                problems.append(f'line {n}: expected {len(header)} columns, found {len(row)}; escape literal pipes')
            scoped[n] = (row, labels)
        if not scoring:
            continue  # a RECHECK status matrix may name only the bricks that changed
        names = [row[0].strip('* ') if row else '' for _, row in rows]
        if names != BRICKS:
            problems.append(f'bricks must be {", ".join(BRICKS)} once each in that order; found {", ".join(names)}')
        cited = [i for i, h in enumerate(header) if re.search(r'\bevidence\b', h.split(' (')[0], re.I)]
        if cited and sorted(labels[i] for i in cited) != sorted(labels[i] for i in scoring):
            problems.append('expected one matching evidence column per score')
        for j in scoring:
            h, label, scores = header[j], labels[j], []
            own = next((i for i in cited if labels[i] == label), None)
            if label in columns:
                problems.append(f'duplicate score column: {h}')
            # A neighboring clip's score or evidence cannot explain this clip's N/A.
            evidence = [i for i, title in enumerate(header) if labels[i] == label and
                        re.search(r'\b(evidence|reason|notes?)\b', title.split(' (')[0], re.I)]
            for name, (_, row) in zip(names, rows):
                cell = row[j] if j < len(row) else ''
                s = re.fullmatch(r'(\d+)\s*/\s*10', cell)
                if s and int(s.group(1)) <= 10:
                    if own is not None and (own >= len(row) or not re.search(r'\w', row[own]) or row[own].upper() == 'N/A'):
                        problems.append(f'{name} {h}: missing evidence for numeric score')
                    scores.append(int(s.group(1)))
                    continue
                note = re.sub(r'\bN/A\b', '', cell[3:] + ' '.join(row[i] for i in evidence if i < len(row)), flags=re.I)
                if not re.match(r'N/A\b', cell) or not any(c.isalpha() for c in note):
                    problems.append(f'{name} {h}: "{cell}" is not N/10 (0 to 10) or N/A with the missing evidence')
                scores.append(None)
            columns[label] = scores
    if not columns:
        problems.append('no scores table (a table whose first column is Brick and has a Score column)')
    for label in sorted((durations.keys() | totals.keys()) - columns.keys()):
        problems.append(f'missing score column for {label or "the video"}')
    for label, scores in columns.items():
        suffix = f' ({label})' if label else ''
        if label not in durations:
            problems.append(f'missing a "Duration{suffix}: MM:SS" header line')
        name = f'Overall{suffix}:'
        want = overall(scores)
        if label not in totals:
            problems.append(f'missing "{name} {want}"')
        elif totals[label] != want:
            problems.append(f'{name} says "{totals[label]}"; rubric v1 gives "{want}"')

    if durations:
        longest = max(durations.values())
        for n, line in enumerate(lines, 1):
            if ':' not in line or re.match(r'(Date|Duration)(?: \(.+?\))?:', line.strip()):
                continue
            row, labels = scoped.get(n, ([line], []))
            for i, cell in enumerate(row):
                label = labels[i] if i < len(labels) else ''
                limit = durations.get(label, longest)
                for m in TIME.finditer(cell):
                    if seconds(m) > limit:
                        where = f'duration ({label})' if label in durations and label else 'the longest duration'
                        problems.append(f'line {n}: {m.group(0)} is past {where}')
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
