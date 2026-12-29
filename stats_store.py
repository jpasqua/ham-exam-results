"""Privacy-conscious, process-safe statistics for successful report requests."""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path
import sys
import os
import tempfile

CLASSES = ("Technician", "General", "Amateur Extra")
OUTCOMES = ("Passed", "Failed")


@contextmanager
def lock(directory, exclusive=False):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / '.stats.lock').open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def append(directory, team, exams=(), now=None):
    """Increment daily totals without retaining individual report records."""
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    directory = Path(directory)
    path = directory / f'daily-{stamp:%Y-%m-%d}.json'
    with lock(directory, exclusive=True):
        data = read_daily(path)
        row = data.setdefault(team, {'reports': 0, 'exams': {}})
        row['reports'] += 1
        for exam_class, outcome in exams:
            if exam_class in CLASSES and outcome in OUTCOMES:
                key = f'{exam_class}|{outcome}'
                row['exams'][key] = row['exams'].get(key, 0) + 1
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile('w', dir=directory, encoding='utf-8',
                                             prefix='.daily-', delete=False) as handle:
                temp_name = handle.name
                json.dump(data, handle, separators=(',', ':'))
                handle.write('\n')
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, path)
            temp_name = None
        finally:
            if temp_name is not None:
                os.unlink(temp_name)


def read_daily(path):
    if not path.exists():
        return {}
    with path.open(encoding='utf-8') as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f'Invalid statistics file: {path}')
    for team, row in data.items():
        if (not isinstance(team, str) or not team or not isinstance(row, dict)
                or type(row.get('reports')) is not int or row['reports'] < 0
                or not isinstance(row.get('exams'), dict)):
            raise ValueError(f'Invalid statistics file: {path}')
        for key, count in row['exams'].items():
            if (key not in {f'{c}|{o}' for c in CLASSES for o in OUTCOMES}
                    or type(count) is not int or count < 0):
                raise ValueError(f'Invalid statistics file: {path}')
    return data


def snapshot(directory):
    reports, exams = Counter(), Counter()
    with lock(directory):
        for path in sorted(Path(directory).glob('daily-*.json')):
            try:
                day = datetime.strptime(path.name, 'daily-%Y-%m-%d.json').date().isoformat()
                for team, row in read_daily(path).items():
                    reports[(day, team)] += row['reports']
                    for key, count in row['exams'].items():
                        exam_class, outcome = key.split('|')
                        exams[(day, team, exam_class, outcome)] += count
            except ValueError as exc:
                raise ValueError(f'Cannot read statistics {path}: {exc}') from exc
        # Compatibility with logs created before daily aggregates were introduced.
        for path in sorted(Path(directory).glob('requests-*.jsonl')):
            with path.open(encoding='utf-8') as handle:
                for number, line in enumerate(handle, 1):
                    try:
                        event = json.loads(line)
                        stamp = datetime.fromisoformat(event['at'])
                        team = event['team']
                        if (type(event['v']) is not int or event['v'] != 1
                                or stamp.utcoffset() != timezone.utc.utcoffset(stamp)
                                or not isinstance(team, str) or not team.strip()):
                            raise ValueError('invalid event')
                        reports[(stamp.date().isoformat(), team)] += 1
                    except (ValueError, TypeError, KeyError, AttributeError):
                        print(f'Skipping invalid record in {path} line {number}', file=sys.stderr)
    return reports, exams
