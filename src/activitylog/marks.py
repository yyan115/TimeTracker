"""Time ranges that the user marked as present or away.

The marks are kept in one small file next to the records. The recorder never
writes it, and the record files keep their form. A later mark wins over an
earlier one where they overlap.
"""
import csv
from dataclasses import dataclass
from datetime import datetime
import io
import os

from . import paths, store

FILE_NAME = "marks.csv"
COLUMNS = ("Start", "End", "Mark")
KINDS = {"here": "Here", "away": "Away"}
MAX_MARKS = 5000

_cache = {}


@dataclass(frozen=True)
class Mark:
    start: int
    end: int
    kind: str  # "here" or "away"


def path(root):
    return root / FILE_NAME


def _encode(items):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(COLUMNS)
    for item in items:
        writer.writerow((datetime.fromtimestamp(item.start).strftime(store.TIME_FORMAT),
                         datetime.fromtimestamp(item.end).strftime(store.TIME_FORMAT), KINDS[item.kind]))
    return buffer.getvalue()


def _decode(fields):
    kinds = {name: key for key, name in KINDS.items()}
    if len(fields) != len(COLUMNS) or fields[2] not in kinds:
        return None
    try:
        start = int(datetime.fromisoformat(fields[0]).timestamp())
        end = int(datetime.fromisoformat(fields[1]).timestamp())
    except (ValueError, OverflowError):
        return None
    return Mark(start, end, kinds[fields[2]]) if end > start else None


def load(root):
    """All marks, oldest first. Damaged lines are skipped."""
    target = path(root)
    try:
        status = os.stat(target)
    except FileNotFoundError:
        _cache.pop(target, None)
        return []
    signature = (status.st_mtime_ns, status.st_size, status.st_ino)
    known = _cache.get(target)
    if known and known[0] == signature:
        return list(known[1])
    items = []
    try:
        with open(target, encoding="utf-8", errors="replace", newline="") as handle:
            for fields in list(csv.reader(handle))[1:]:
                item = _decode(fields)
                if item:
                    items.append(item)
    except (OSError, csv.Error):
        return []
    items = items[-MAX_MARKS:]
    _cache[target] = (signature, items)
    return list(items)


def _save(root, items):
    paths.ensure_private(root)
    paths.write_atomic(path(root), _encode(items))


def add(root, start, end, kind):
    """Adds a mark. Marks that the new one covers completely are replaced."""
    if kind not in KINDS or end <= start:
        raise ValueError("A mark needs a start before its end and a known kind.")
    kept = [m for m in load(root) if not (start <= m.start and m.end <= end)]
    kept.append(Mark(int(start), int(end), kind))
    _save(root, kept[-MAX_MARKS:])
    return load(root)


def remove(root, start, end, kind):
    """Removes the mark with these values. Returns whether there was one."""
    items = load(root)
    kept = [m for m in items if (m.start, m.end, m.kind) != (start, end, kind)]
    if len(kept) == len(items):
        return False
    _save(root, kept)
    return True


def prune(root):
    """Removes the marks of days that have no records any more."""
    items = load(root)
    days = store.list_days(root)
    kept = [m for m in items
            if any(abs((day - datetime.fromtimestamp(m.start).date()).days) <= 1 for day in days)]
    if len(kept) != len(items):
        _save(root, kept)
    return len(items) - len(kept)


def around(root, start, end):
    """The marks that touch a time range."""
    return [m for m in load(root) if m.end > start and m.start < end]

