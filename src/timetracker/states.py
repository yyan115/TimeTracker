"""Active, idle and away time.

Every record says whether there was mouse or keyboard input. Records without
input that follow each other form a run, counted from the last input. A run that
lasts at least the away limit is Away: no app is credited for it. A shorter run is
Idle: it counts for its app and is shown faded. A mark, which the user sets for a
time range, overrides both.

The state is worked out when time is shown. The record files are not changed.
"""
from dataclasses import dataclass
from datetime import timedelta

from . import store

ACTIVE, IDLE, AWAY = "active", "idle", "away"
DEFAULT_AWAY_SECONDS = 3600
# Records that start no further than this after the previous one ended follow each other.
JOIN_SECONDS = 2


@dataclass(frozen=True)
class Piece(store.Row):
    """A record, or the part of one that lies in a single state."""

    state: str = ACTIVE
    # The start of the record in the day file, which identifies it when deleted.
    origin: int = 0


def _follows(previous, row):
    return -JOIN_SECONDS <= row.start - previous.end <= JOIN_SECONDS


def _leading(neighbours, first):
    """The records after a day that continue its first record without input."""
    kept = []
    for row in neighbours:
        if row.seconds <= 0:
            continue
        if row.input or not _follows(kept[-1] if kept else first, row):
            break
        kept.append(row)
    return kept


def _trailing(neighbours, first):
    """The records before a day that lead up to its first record without input."""
    kept = []
    following = first
    for row in reversed(neighbours):
        if row.seconds <= 0:
            continue
        if row.input or not _follows(row, following):
            break
        kept.append(row)
        following = row
    kept.reverse()
    return kept


def _with_marks(row, state, marks):
    relevant = [m for m in marks if m.end > row.start and m.start < row.end]
    fields = (row.app, row.title, row.also, row.input)
    if not relevant:
        return [Piece(row.start, row.end, *fields, state, row.start)]
    cuts = {row.start, row.end}
    for mark in relevant:
        cuts.update(t for t in (mark.start, mark.end) if row.start < t < row.end)
    points = sorted(cuts)
    pieces = []
    for start, end in zip(points, points[1:]):
        chosen = state
        for mark in relevant:  # A later mark wins.
            if mark.start <= start and end <= mark.end:
                chosen = ACTIVE if mark.kind == "here" else AWAY
        pieces.append(Piece(start, end, *fields, chosen, row.start))
    return pieces


def classify(rows, away_seconds, marks=(), before=(), after=()):
    """The records as pieces with a state.

    `before` and `after` are the records of the neighbouring days. They only
    lengthen a run that crosses the start or the end of the day.
    """
    rows = [row for row in rows if row.seconds > 0]
    if not rows:
        return []
    ahead = _trailing(before, rows[0]) if before else []
    behind = _leading(after, rows[-1]) if after else []
    sequence = [*ahead, *rows, *behind]
    states = [ACTIVE] * len(sequence)
    index = 0
    while index < len(sequence):
        if sequence[index].input:
            index += 1
            continue
        last = index
        while (last + 1 < len(sequence) and not sequence[last + 1].input
               and _follows(sequence[last], sequence[last + 1])):
            last += 1
        length = sequence[last].end - sequence[index].start
        state = AWAY if away_seconds and length >= away_seconds else IDLE
        for member in range(index, last + 1):
            states[member] = state
        index = last + 1
    pieces = []
    for position, row in enumerate(rows, start=len(ahead)):
        pieces.extend(_with_marks(row, states[position], marks))
    return pieces


def day_pieces(root, day, read, away_seconds, marks=()):
    """The pieces of one day. `read(root, day)` gives the records of a day."""
    return classify(read(root, day), away_seconds, marks,
                    before=read(root, day - timedelta(days=1)), after=read(root, day + timedelta(days=1)))


def credited(pieces):
    """The pieces that count for an app."""
    return [piece for piece in pieces if piece.state != AWAY]
