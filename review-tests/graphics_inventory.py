"""Maintain the visual review queue without dropping earlier decisions.

Run from the repo with python3 review-tests/graphics_inventory.py [--write].
The default checks for missing, duplicate or stale rows. The CSV is the record
of progress. Edit only its last three fields, using a CSV-aware editor.
"""
import argparse
from collections import Counter
import csv
import io
from pathlib import Path
from urllib.parse import urlsplit

import adventure_art
import quest_art
import story_art

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / 'docs/graphics-inventory.csv'
FIELDS = ['game', 'character', 'area', 'key', 'label', 'relative_url', 'status', 'pr', 'notes']
STATES = ('open', 'needs-work', 'updated', 'verified', 'blocked')


def identity(row):
    return row['game'], row['area'], row['key']


def targets():
    seen = set()
    paths = set()
    for source in (story_art, adventure_art, quest_art):
        for values in source.items(ROOT):
            row = dict(zip(FIELDS[:6], values, strict=True))
            uid = identity(row)
            if uid in seen or not all(uid) or not row['label']:
                raise ValueError(f'Duplicate or incomplete source entry {uid}')
            seen.add(uid)
            link = urlsplit(row['relative_url'])
            if link.netloc or link.scheme or not link.path or '..' in Path(link.path).parts:
                raise ValueError(f'Invalid path for {uid}')
            if link.path not in paths:
                path = (ROOT / link.path).resolve()
                if path.is_dir():
                    path /= 'index.html'
                if not path.is_relative_to(ROOT) or not path.is_file():
                    raise ValueError(f'No local page for {uid} at {link.path}')
                paths.add(link.path)
            yield row


def check_progress(row):
    uid = identity(row)
    if row['status'] not in STATES:
        raise ValueError(f'Unknown status {uid}')
    if row['status'] in ('updated', 'verified') and not row['pr'].isdigit():
        raise ValueError(f'Add a PR number to {uid}')
    if row['status'] != 'open' and not row['notes'].strip():
        raise ValueError(f'Missing evidence or reason for {uid}')
    for value in row.values():
        if not isinstance(value, str) or value.lstrip().startswith(('=', '+', '-', '@')) or any(c in value for c in '\n\r\t'):
            raise ValueError(f'Invalid spreadsheet cell in {uid}')


def build(previous):
    seen = {}
    if previous:
        reader = csv.DictReader(io.StringIO(previous))
        if reader.fieldnames != FIELDS:
            raise ValueError('Unexpected columns')
        for row in reader:
            check_progress(row)
            uid = identity(row)
            if uid in seen:
                raise ValueError(f'Duplicate CSV entry {uid}')
            seen[uid] = row
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator='\n')
    writer.writeheader()
    counts = Counter()
    for row in targets():
        old = seen.pop(identity(row), None)
        if old:
            if old['status'] != 'open' and any(row[k] != old[k] for k in FIELDS[:6]):
                raise ValueError(f'Review changed source and adjust CSV before refreshing {identity(row)}')
            row.update({k: old[k] for k in FIELDS[6:]})
        else:
            row.update(status='open', pr='', notes='')
        check_progress(row)
        counts[row['status']] += 1
        writer.writerow(row)
    if seen:
        raise ValueError(f'Reconcile {len(seen)} retired keys before refreshing, e.g. {next(iter(seen))}')
    return output.getvalue(), counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='add targets and refresh unchanged decisions')
    args = parser.parse_args()
    old = CSV.read_text(encoding='utf-8') if CSV.exists() else ''
    new, counts = build(old)
    if new != old:
        if not args.write:
            raise SystemExit('Inventory differs from sources. Inspect changes, then run with --write.')
        CSV.write_text(new, encoding='utf-8')
    print(sum(counts.values()), 'review entries', dict(counts))


if __name__ == '__main__':
    main()
