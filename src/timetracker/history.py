"""Reading the records: active, idle and away time, periods, totals, search and export.

Every record says whether there was mouse or keyboard input. Records without input
that follow each other form a run, counted from the last input. A run that lasts at
least the away limit is Away: no app is credited for it. A shorter run is Idle: it
counts for its app and is shown faded, unless idle time is switched off. A mark, which
the user sets for a time range, overrides both. The state is worked out when
time is shown, and the files stay as they are.
"""
from dataclasses import dataclass
from datetime import date, timedelta
import itertools
import os

from . import config, store

# Active, idle and away

ACTIVE, IDLE, AWAY = "active", "idle", "away"
MINUTE_SECONDS = 60
HOUR_SECONDS = 60 * MINUTE_SECONDS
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
    for start, end in itertools.pairwise(points):
        chosen = state
        for mark in relevant:  # A later mark wins.
            if mark.start <= start and end <= mark.end:
                chosen = ACTIVE if mark.kind == "here" else AWAY
        pieces.append(Piece(start, end, *fields, chosen, row.start))
    return pieces


def classify(rows, away_seconds, marks=(), before=(), after=(), *, idle=True):
    """The records as pieces with a state.

    `before` and `after` are the records of the neighboring days. They only
    lengthen a run that crosses the start or the end of the day. Without `idle`, a
    run shorter than the away limit counts as active.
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
        state = AWAY if away_seconds and length >= away_seconds else IDLE if idle else ACTIVE
        for member in range(index, last + 1):
            states[member] = state
        index = last + 1
    pieces = []
    for position, row in enumerate(rows, start=len(ahead)):
        pieces.extend(_with_marks(row, states[position], marks))
    return pieces


def day_pieces(root, day, read, away_seconds, marks=(), *, idle=True):
    """The pieces of one day. `read(root, day)` gives the records of a day."""
    return classify(read(root, day), away_seconds, marks,
                    before=read(root, day - timedelta(days=1)), after=read(root, day + timedelta(days=1)), idle=idle)


def credited(pieces):
    """The pieces that count for an app."""
    return [piece for piece in pieces if piece.state != AWAY]


# Periods, totals and export

# Shown in place of the app for time without anyone at the computer.
AWAY_LABEL = "Away"

# Parsed rows of day files, so that a file is read again only after it changed.
# Past days change rarely, and the window asks for them often.
CACHED_DAYS = 100
_cache = {}


def read_day(root, day):
    """The rows of a day, as store.read_day gives them. The list is shared."""
    path = store.day_path(root, day)
    try:
        status = os.stat(path)
    except FileNotFoundError:
        _cache.pop(path, None)
        return []
    signature = (status.st_mtime_ns, status.st_size, status.st_ino)
    known = _cache.pop(path, None)
    rows = known[1] if known and known[0] == signature else store.read_day(root, day)
    _cache[path] = (signature, rows)  # Most recently used last.
    while len(_cache) > CACHED_DAYS:
        del _cache[next(iter(_cache))]
    return rows


def format_duration(seconds):
    seconds = int(seconds)
    if seconds >= HOUR_SECONDS:
        return f"{seconds // HOUR_SECONDS}h {seconds % HOUR_SECONDS // MINUTE_SECONDS:02d}m"
    if seconds >= MINUTE_SECONDS:
        return f"{seconds // MINUTE_SECONDS}m {seconds % MINUTE_SECONDS:02d}s"
    return f"{seconds}s"


def day_label(day):
    return f"{day:%a} {day.day} {day:%b %Y}"


def periods(root, today, expanded=()):
    """The history sidebar: fixed periods, then one entry per month with records."""
    items = [
        {"key": "today", "label": "Today", "level": 0, "expandable": False, "expanded": False},
        {"key": "yesterday", "label": "Yesterday", "level": 0, "expandable": False, "expanded": False},
        {"key": "week", "label": "Last 7 days", "level": 0, "expandable": False, "expanded": False},
        {"key": "custom", "label": "Custom range…", "level": 0, "expandable": False, "expanded": False},
    ]
    days = store.list_days(root)
    months = sorted({(d.year, d.month) for d in days} | {(today.year, today.month)}, reverse=True)
    for year, month in months:
        key = f"month:{year:04d}-{month:02d}"
        current = (year, month) == (today.year, today.month)
        month_days = [d for d in days if (d.year, d.month) == (year, month)]
        items.append({"key": key, "label": "This month" if current else f"{date(year, month, 1):%B %Y}",
                      "level": 0, "expandable": bool(month_days), "expanded": key in expanded})
        if key in expanded:
            for day in reversed(month_days):
                items.append({"key": f"day:{day.isoformat()}", "label": day_label(day), "level": 1,
                              "expandable": False, "expanded": False})
    return items


def parse_date(text):
    """A date written as YYYY-MM-DD, or None."""
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        return None


def _short_date(day, with_year):
    return f"{day.day} {day:%b %Y}" if with_year else f"{day.day} {day:%b}"


def range_label(first, last):
    same_year = first.year == last.year
    return f"{_short_date(first, not same_year)} to {_short_date(last, True)}"


def range_key(first, last):
    """The key of a period between two dates. One date is a single day."""
    return f"day:{first.isoformat()}" if first == last else f"range:{first.isoformat()}:{last.isoformat()}"


def _range_dates(value):
    first, _, last = value.partition(":")
    return parse_date(first), parse_date(last)


def period_days(root, key, today):
    """The recorded days that belong to a period."""
    days = store.list_days(root)
    kind, _, value = key.partition(":")
    if kind == "month":
        return [d for d in days if d.isoformat()[:7] == value]
    if kind == "day":
        return [d for d in days if d.isoformat() == value]
    yesterday = today - timedelta(days=1)
    spans = {"today": (today, today), "yesterday": (yesterday, yesterday), "week": (today - timedelta(days=6), today)}
    first, last = _range_dates(value) if kind == "range" else spans.get(key, (None, None))
    return [d for d in days if first and last and first <= d <= last]


def matches(row, needle):
    return needle in row.app.casefold() or needle in row.title.casefold()


class View:
    """What decides the state of a record: the away limit, the marks and whether idle
    time is shown.
    """

    def __init__(self, away_seconds=config.DEFAULT_AWAY_SECONDS, marks=(), idle=True):
        self.away_seconds = away_seconds
        self.marks = list(marks)
        self.idle = idle


def current_view(root):
    """The view with the saved settings and the marks on disk."""
    settings = config.load()
    return View(settings["awaySeconds"], store.load_marks(root), settings["idleSeconds"] > 0)


def pieces(root, day, view=None):
    """The records of a day as pieces with a state, oldest first."""
    view = view or current_view(root)
    return day_pieces(root, day, read_day, view.away_seconds, view.marks, idle=view.idle)


def load(root, key, today, search="", view=None):
    """The pieces of a period, oldest first."""
    needle = search.strip().casefold()
    view = view or current_view(root)
    result = []
    for day in period_days(root, key, today):
        result.extend(p for p in pieces(root, day, view) if not needle or matches(p, needle))
    return result


def state_of(row):
    """The state of a piece. A plain record has input or is idle."""
    return getattr(row, "state", None) or (ACTIVE if row.input else IDLE)


def summarize(rows):
    """Totals per app, with the titles inside each app.

    `focused` is time in front, and `idle` is the part of it without mouse or
    keyboard input. Time away is credited to no app and counted apart.
    """
    apps = {}
    total = idle = away = 0

    for row in rows:
        state = state_of(row)
        if state == AWAY:
            away += row.seconds
            continue
        item = apps.setdefault(row.app, {"app": row.app, "focused": 0, "idle": 0, "titles": {}})
        title = item["titles"].setdefault(row.title, {"title": row.title, "focused": 0, "idle": 0})
        item["focused"] += row.seconds
        title["focused"] += row.seconds
        total += row.seconds
        if state == IDLE:
            item["idle"] += row.seconds
            title["idle"] += row.seconds
            idle += row.seconds
    ordered = sorted(apps.values(), key=lambda a: (-a["focused"], a["app"].casefold()))
    for item in ordered:
        item["titles"] = sorted(item["titles"].values(), key=lambda t: (-t["focused"], t["title"].casefold()))
    return {"total": total, "idle": idle, "away": away, "apps": ordered}


def segments(rows, day_begins):
    """The stretches of one day, for drawing it as a strip.

    `at` is in seconds after the start of the day. Rows of the same app and
    state that follow each other become one stretch. Time away is one stretch
    whatever app was in front.
    """
    result = []
    for row in rows:
        at = row.start - day_begins
        state = state_of(row)
        app = AWAY_LABEL if state == AWAY else row.app
        previous = result[-1] if result else None
        if (previous and previous["app"] == app and previous["state"] == state
                and 0 <= at - previous["at"] - previous["seconds"] <= store.ADJACENT_SECONDS):
            previous["seconds"] = at + row.seconds - previous["at"]
        elif row.seconds > 0:
            result.append({"at": at, "seconds": row.seconds, "app": app, "state": state,
                           "input": state == ACTIVE})
    return result


def chart_days(root, key, today):
    """The calendar days a chart of a period covers, including days without records."""
    kind, _, value = key.partition(":")
    if key == "week":
        return [today - timedelta(days=back) for back in range(6, -1, -1)]
    if kind == "month":
        year, month = (int(part) for part in value.split("-"))
        day = date(year, month, 1)
        result = []
        while day.month == month and day <= today:
            result.append(day)
            day += timedelta(days=1)
        return result
    if kind == "range":
        first, last = _range_dates(value)
        last = min(last, today) if last else None
        if not first or not last or first > last:
            return []
        return [first + timedelta(days=offset) for offset in range((last - first).days + 1)]
    return period_days(root, key, today)


def daily_totals(root, days, search="", view=None):
    """Seconds per day, split by app.

    `total` is the time credited to apps. `apps` holds the active time of each
    app and `idle_apps` its idle time. `away` is the time credited to none.
    """
    needle = search.strip().casefold()
    view = view or current_view(root)
    result = []
    for day in days:
        apps, idle_apps = {}, {}
        away = 0
        for piece in pieces(root, day, view):
            if needle and not matches(piece, needle):
                continue
            state = state_of(piece)
            if state == AWAY:
                away += piece.seconds
            elif state == IDLE:
                idle_apps[piece.app] = idle_apps.get(piece.app, 0) + piece.seconds
            else:
                apps[piece.app] = apps.get(piece.app, 0) + piece.seconds
        idle = sum(idle_apps.values())
        result.append({"day": day, "total": sum(apps.values()) + idle, "idle": idle, "away": away,
                       "apps": apps, "idle_apps": idle_apps})
    return result


def export_name(key, today):
    """The suggested file name for an export, naming the dates it covers."""
    kind, _, value = key.partition(":")
    if kind in ("month", "day"):
        return f"time-tracker-{value}.csv"
    if kind == "range":
        return f"time-tracker-{value.replace(':', '_to_')}.csv"
    spans = {"today": [today], "yesterday": [today - timedelta(days=1)], "week": [today - timedelta(days=6), today]}
    return "time-tracker-" + "_to_".join(d.isoformat() for d in spans.get(key, [today])) + ".csv"


def export(rows, destination):
    """Writes the pieces to a CSV file that only the user can read."""
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        os.fchmod(handle.fileno(), 0o600)
        handle.write(store.header(("State",)))
        for row in rows:
            handle.write(store.encode(row, (state_of(row).capitalize(),)))
    return len(rows)


def expired_days(root, today, keep_days):
    if keep_days <= 0:
        return []
    oldest_kept = today - timedelta(days=keep_days - 1)
    return [d for d in store.list_days(root) if d < oldest_kept]


# Apps and titles offered for exclusions and reminders

CHOICE_DAYS = 30
NAMED_APPS = 3  # The text of a match names this many apps and counts the others.
MAX_APPS = 8
MAX_TITLES = 30


def known_choices(root, today, open_windows=()):
    """Known apps and titles, from recent records and the windows open now.

    `open_windows` holds (app, title) pairs.
    """
    apps = {}
    titles = {}
    oldest = today - timedelta(days=CHOICE_DAYS - 1)

    def add(app, title, seconds, seen):
        apps[app] = apps.get(app, 0) + seconds
        if title:
            total, last = titles.get(title, (0, 0))
            titles[title] = (total + seconds, max(last, seen))

    latest = 0
    for day in store.list_days(root):
        if day < oldest:
            continue
        for row in read_day(root, day):
            add(row.app, row.title, row.seconds, row.end)
            latest = max(latest, row.end)
    for app, title in open_windows:
        add(app, title, 0, latest + 1)
    return {"apps": apps, "titles": titles}


def suggest(known, query):
    """Apps by time used, then titles by how recently they were seen."""
    needle = query.strip().casefold()
    apps = sorted((a for a in known["apps"] if needle in a.casefold()),
                  key=lambda a: (-known["apps"][a], a.casefold()))
    titles = sorted((t for t in known["titles"] if needle in t.casefold()),
                    key=lambda t: (-known["titles"][t][1], t.casefold()))
    return ([{"text": a, "kind": "App"} for a in apps[:MAX_APPS]]
            + [{"text": t, "kind": "Title"} for t in titles[:MAX_TITLES]])


def describe_match(known, phrase, open_now=False):
    """What a phrase would match, shown before it is added."""
    needle = phrase.strip().casefold()
    if not needle:
        return ""
    apps = sorted((a for a in known["apps"] if needle in a.casefold()), key=str.casefold)
    count = sum(needle in title.casefold() for title in known["titles"])
    parts = []
    if apps:
        others = len(apps) - NAMED_APPS
        named = ", ".join(apps[:NAMED_APPS]) + (f" and {others} more" if others > 0 else "")
        parts.append(f"{'app' if len(apps) == 1 else 'apps'} {named}")
    if count:
        parts.append(f"{count} {'title' if count == 1 else 'titles'}")
    text = "Matches " + " and ".join(parts) if parts else "No match"
    text += f" in the last {CHOICE_DAYS} days"
    return text + (" · In use now" if open_now else "")
