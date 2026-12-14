"""The files: one CSV file of records per day, and the marks beside them.

While the recorder runs, only it writes the day files. The row being recorded is the last line of
its file and is rewritten in place as it grows. The recorder never writes the marks.
"""
import contextlib
import csv
from dataclasses import dataclass, replace
from datetime import date, datetime
import io
import os
import re

from . import config

COLUMNS = ("Start", "End", "Seconds", "App", "Title", "Also open", "Input")
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
ALSO_SEPARATOR = ", "
# Rows this close follow one another without a gap.
ADJACENT_SECONDS = 1
FILE_NAME = re.compile(r"(\d{4}-\d{2}-\d{2})\.csv")
# Spreadsheet programs run cells that start with these characters as formulas.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


@dataclass(frozen=True)
class Row:
    start: int
    end: int
    app: str
    title: str
    also: tuple = ()
    input: bool = True

    @property
    def seconds(self):
        return max(0, self.end - self.start)

    def same_content(self, other):
        return (self.app, self.title, self.also, self.input) == (other.app, other.title, other.also, other.input)


# An apostrophe keeps a cell from being run as a formula. Text that already starts
# with apostrophes and such a character gets one more, so that reading removes only it.
def _guard(text):
    return "'" + text if text.lstrip("'").startswith(FORMULA_PREFIXES) else text


def _unguard(text):
    return text[1:] if text.startswith("'") and text[1:].lstrip("'").startswith(FORMULA_PREFIXES) else text


def time_text(moment):
    """A moment as local time. In the hour that a clock change repeats, the UTC offset follows."""
    local = datetime.fromtimestamp(moment)
    if local.replace(fold=1 - local.fold).timestamp() != local.timestamp():
        return local.astimezone().isoformat(sep=" ")
    return local.strftime(TIME_FORMAT)


def _line(fields):
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerow(fields)
    return buffer.getvalue().encode("utf-8", "replace")


def header(extra=()):
    return _line(COLUMNS + tuple(extra))


def encode(row, extra=()):
    return _line((
        time_text(row.start),
        time_text(row.end),
        row.seconds,
        _guard(row.app),
        _guard(row.title),
        _guard(ALSO_SEPARATOR.join(row.also)),
        "Yes" if row.input else "No",
        *extra,
    ))


def decode(fields):
    if len(fields) != len(COLUMNS) or fields[6] not in ("Yes", "No"):
        return None
    try:
        start = int(datetime.fromisoformat(fields[0]).timestamp())
        seconds = int(fields[2])
    except (ValueError, OverflowError):
        return None
    also = _unguard(fields[5])
    return Row(start, start + max(0, seconds), _unguard(fields[3]), _unguard(fields[4]),
               tuple(also.split(ALSO_SEPARATOR)) if also else (), fields[6] == "Yes")


def day_path(root, day):
    return root / f"{day.isoformat()}.csv"


def list_days(root):
    days = []
    try:
        names = os.listdir(root)
    except FileNotFoundError:
        return days
    for name in names:
        match = FILE_NAME.fullmatch(name)
        if match:
            with contextlib.suppress(ValueError):
                days.append(date.fromisoformat(match.group(1)))
    return sorted(days)


def _parse(line):
    try:
        return decode(next(csv.reader([line])))
    except (csv.Error, StopIteration):
        return None


def read_day(root, day):
    """Rows of one day. Damaged lines, such as after a power cut, are skipped."""
    try:
        with open(day_path(root, day), encoding="utf-8", errors="replace", newline="") as handle:
            lines = handle.read().split("\n")
    except FileNotFoundError:
        return []
    rows = []
    for line in lines[1:]:
        row = _parse(line) if line else None
        if row:
            rows.append(row)
    return rows


class Reader:
    """The rows of one day file, reading again only the part that can still change.

    The recorder revises rows that ended shortly before the last one. Older rows
    stay as they are until the file is replaced.
    """

    def __init__(self, path):
        self.path = path
        self.generation = 0  # Changes when the file is read from the start again.
        self._reset()

    def _reset(self):
        self.rows = []
        self.ends = []  # The position in the file after the line of each row.
        self.signature = None
        self.inode = None
        self.generation += 1

    def settled(self, reach):
        """How many of the first rows ended more than `reach` seconds before the last one."""
        count = len(self.rows)
        if count:
            limit = self.rows[-1].end - reach
            while count and self.rows[count - 1].end >= limit:
                count -= 1
        return count

    def read(self, reach):
        """All rows of the file. `reach` is how far back, in seconds, a row may still change."""
        try:
            status = os.stat(self.path)
        except FileNotFoundError:
            if self.signature is not None:
                self._reset()
            return self.rows
        signature = (status.st_mtime_ns, status.st_size, status.st_ino)
        if signature == self.signature:
            return self.rows
        keep = self.settled(reach) if status.st_ino == self.inode else 0
        position = self.ends[keep - 1] if keep else 0
        if status.st_size < position:
            keep, position = 0, 0
        if not keep:
            self._reset()
        del self.rows[keep:]
        del self.ends[keep:]
        with open(self.path, "rb") as handle:
            handle.seek(position)
            for line in handle:
                position += len(line)
                row = _parse(line.decode("utf-8", "replace").rstrip("\n"))
                if row:
                    self.rows.append(row)
                    self.ends.append(position)
        self.signature, self.inode = signature, status.st_ino
        return self.rows


def find_row(root, start, app, title):
    """The day file that holds an entry, or None."""
    about = date.fromtimestamp(start)
    for day in list_days(root):
        near = abs((day - about).days) <= 1
        if near and any((r.start, r.app, r.title) == (start, app, title) for r in read_day(root, day)):
            return day
    return None


def delete_row(root, day, start, app, title):
    """Removes one entry from a day file. Every other line is kept as it is."""
    path = day_path(root, day)
    try:
        lines = path.read_bytes().split(b"\n")
    except FileNotFoundError:
        return False
    for index in range(1, len(lines)):
        row = _parse(lines[index].decode("utf-8", "replace")) if lines[index] else None
        if row and (row.start, row.app, row.title) == (start, app, title):
            del lines[index]
            config.write_atomic(path, b"\n".join(lines))
            return True
    return False


class _DayFile:
    def __init__(self, path):
        self.path = path
        self.entries = []  # [offset, Row] for rows written by this process
        self.live = False  # whether the last entry is still being recorded
        self.size = 0
        self._prepare()

    def _prepare(self):
        descriptor = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        with os.fdopen(descriptor, "r+b") as handle:
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(header())
            else:
                handle.seek(-1, os.SEEK_END)
                if handle.read(1) != b"\n":
                    handle.write(b"\n")
            self.size = handle.tell()

    def changed_outside(self):
        try:
            return self.path.stat().st_size != self.size
        except FileNotFoundError:
            return True

    def rewrite(self, index, rows, live):
        """Replaces all entries from index onward with rows."""
        offset = self.entries[index][0] if index < len(self.entries) else self.size
        del self.entries[index:]
        with open(self.path, "r+b") as handle:
            handle.seek(offset)
            handle.truncate()
            for row in rows:
                self.entries.append([handle.tell(), row])
                handle.write(encode(row))
            self.size = handle.tell()
        self.live = live and bool(rows)


class Writer:
    """Appends and updates rows. One instance per recorder."""

    KEEP_SECONDS = 2 * config.MAX_IDLE_SECONDS

    def __init__(self, root):
        self.root = root
        self.files = {}

    def forget(self, days):
        """Drops what is known about files that were changed or removed.

        Files of other days keep their state, so the row being recorded in one
        of them is not written twice.
        """
        for day in days:
            self.files.pop(day, None)

    def _file(self, day):
        handle = self.files.get(day)
        if handle is None or handle.changed_outside():
            config.ensure_private(self.root)
            handle = self.files[day] = _DayFile(day_path(self.root, day))
            for old in sorted(self.files)[:-2]:
                del self.files[old]
        return handle

    def put(self, day, row):
        """Writes the row being recorded, replacing its earlier version."""
        handle = self._file(day)
        index = len(handle.entries) - 1 if handle.live else len(handle.entries)
        # A longer idle period can only reach back this far.
        while len(handle.entries) > 1 and index > 0 and handle.entries[0][1].end < row.end - self.KEEP_SECONDS:
            handle.entries.pop(0)
            index -= 1
        handle.rewrite(index, [row], live=True)

    def finish(self, day):
        handle = self.files.get(day)
        if handle:
            handle.live = False

    def discard(self, day):
        """Removes the row being recorded."""
        handle = self.files.get(day)
        if handle and handle.live and not handle.changed_outside():
            handle.rewrite(len(handle.entries) - 1, [], live=False)

    def reopen(self, day, row):
        """Continues the previous row if it matches and ends where this one starts.

        Returns the continued row, or None.
        """
        handle = self.files.get(day)
        if not handle or handle.live or not handle.entries or handle.changed_outside():
            return None
        previous = handle.entries[-1][1]
        if previous.same_content(row) and 0 <= row.start - previous.end <= ADJACENT_SECONDS:
            handle.live = True
            return previous
        return None

    def mark_no_input(self, since):
        """Marks all recorded time from `since` as without input.

        Returns the row being recorded after the change, or None.
        """
        live_row = None
        for day in sorted(self.files):
            handle = self.files[day]
            if handle.changed_outside():
                continue
            first = next((i for i, (_, row) in enumerate(handle.entries)
                          if row.end > since or row.start >= since), None)
            if first is not None:
                rows = []
                for _, row in handle.entries[first:]:
                    if row.start < since < row.end:
                        rows.append(replace(row, end=since))
                        rows.append(replace(row, start=since, input=False))
                    else:
                        rows.append(replace(row, input=False))
                handle.rewrite(first, rows, live=handle.live)
            if handle.live:
                live_row = handle.entries[-1][1]
        return live_row


def delete_days(root, days):
    removed = 0
    for day in days:
        try:
            day_path(root, day).unlink()
            removed += 1
        except FileNotFoundError:
            pass
    return removed


# Time ranges that the user marked as present or away. A later mark wins where two overlap.

MARKS_FILE = "marks.csv"
MARK_COLUMNS = ("Start", "End", "Mark")
KINDS = {"here": "Here", "away": "Away"}
MAX_MARKS = 5000

_marks_cache = {}


@dataclass(frozen=True)
class Mark:
    start: int
    end: int
    kind: str  # "here" or "away"


def marks_path(root):
    return root / MARKS_FILE


def _encode_marks(items):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(MARK_COLUMNS)
    for item in items:
        writer.writerow((time_text(item.start), time_text(item.end), KINDS[item.kind]))
    return buffer.getvalue()


def _decode_mark(fields):
    kinds = {name: key for key, name in KINDS.items()}
    if len(fields) != len(MARK_COLUMNS) or fields[2] not in kinds:
        return None
    try:
        start = int(datetime.fromisoformat(fields[0]).timestamp())
        end = int(datetime.fromisoformat(fields[1]).timestamp())
    except (ValueError, OverflowError):
        return None
    return Mark(start, end, kinds[fields[2]]) if end > start else None


def load_marks(root):
    """All marks, oldest first. Damaged lines are skipped."""
    target = marks_path(root)
    try:
        status = os.stat(target)
    except FileNotFoundError:
        _marks_cache.pop(target, None)
        return []
    signature = (status.st_mtime_ns, status.st_size, status.st_ino)
    known = _marks_cache.get(target)
    if known and known[0] == signature:
        return list(known[1])
    items = []
    try:
        with open(target, encoding="utf-8", errors="replace", newline="") as handle:
            for fields in list(csv.reader(handle))[1:]:
                item = _decode_mark(fields)
                if item:
                    items.append(item)
    except (OSError, csv.Error):
        return []
    items = items[-MAX_MARKS:]
    _marks_cache[target] = (signature, items)
    return list(items)


def _save_marks(root, items):
    config.ensure_private(root)
    config.write_atomic(marks_path(root), _encode_marks(items))


def add_mark(root, start, end, kind):
    """Adds a mark. Marks that the new one covers completely are replaced."""
    if kind not in KINDS or end <= start:
        raise ValueError("A mark needs a start before its end and a known kind.")
    kept = [m for m in load_marks(root) if not (start <= m.start and m.end <= end)]
    kept.append(Mark(int(start), int(end), kind))
    _save_marks(root, kept[-MAX_MARKS:])
    return load_marks(root)


def remove_mark(root, start, end, kind):
    """Removes the mark with these values. Returns whether there was one."""
    items = load_marks(root)
    kept = [m for m in items if (m.start, m.end, m.kind) != (start, end, kind)]
    if len(kept) == len(items):
        return False
    _save_marks(root, kept)
    return True


UNDO_STEPS = 100


class MarkHistory:
    """The changes to marks made in one window, so that they can be undone and redone."""

    def __init__(self, root):
        self.root = root
        self._done = []
        self._undone = []

    def change(self, action, what):
        """Runs `action`, which changes the marks, and keeps what it changed. `what`
        describes the change and is given back by `undo` and `redo`.
        """
        before = load_marks(self.root)
        action()
        after = load_marks(self.root)
        if after != before:
            self._done.append((before, after, what))
            del self._done[:-UNDO_STEPS]
            self._undone.clear()

    def undo(self):
        """Takes back the last change. Returns what it was, or None if there is none."""
        return self._step(self._done, self._undone, backwards=True)

    def redo(self):
        """Makes the last undone change again. Returns what it was, or None."""
        return self._step(self._undone, self._done, backwards=False)

    def _step(self, source, target, *, backwards):
        if not source:
            return None
        before, after, what = source[-1]
        old, new = (after, before) if backwards else (before, after)
        current = load_marks(self.root)
        if current != old:  # Marks of deleted records are gone. The rest of the change still applies.
            kept = [m for m in current if m not in old or m in new]
            new = kept + [m for m in new if m not in old and m not in kept]
        _save_marks(self.root, new)
        target.append(source.pop())
        return what


def prune_marks(root):
    """Removes the marks of days that have no records any more."""
    items = load_marks(root)
    days = list_days(root)
    kept = [m for m in items
            if any(abs((day - datetime.fromtimestamp(m.start).date()).days) <= 1 for day in days)]
    if len(kept) != len(items):
        _save_marks(root, kept)
    return len(items) - len(kept)


def marks_around(root, start, end):
    """The marks that touch a time range."""
    return [m for m in load_marks(root) if m.end > start and m.start < end]
