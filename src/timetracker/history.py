"""History periods, totals, search and export. Read-only."""
from datetime import date, timedelta
import os

from . import config, marks, states, store

# Shown in place of the app for time without anyone at the computer.
AWAY_LABEL = "Away"

# Parsed rows of day files, so that a file is read again only after it changed.
# Past days never change, and the window asks for them often.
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
    if seconds >= 3600:
        return f"{seconds // 3600}h {seconds % 3600 // 60:02d}m"
    if seconds >= 60:
        return f"{seconds // 60}m {seconds % 60:02d}s"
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
    if key == "today":
        return [d for d in days if d == today]
    if key == "yesterday":
        return [d for d in days if d == today - timedelta(days=1)]
    if key == "week":
        return [d for d in days if today - timedelta(days=6) <= d <= today]
    kind, _, value = key.partition(":")
    if kind == "month":
        return [d for d in days if d.isoformat()[:7] == value]
    if kind == "day":
        return [d for d in days if d.isoformat() == value]
    if kind == "range":
        first, last = _range_dates(value)
        return [d for d in days if first and last and first <= d <= last]
    return []


def matches(row, needle):
    return needle in row.app.casefold() or needle in row.title.casefold()


class View:
    """What decides the state of a record: the away limit and the marks."""

    def __init__(self, away_seconds=states.DEFAULT_AWAY_SECONDS, marks=()):
        self.away_seconds = away_seconds
        self.marks = list(marks)


def current_view(root):
    """The view with the saved away limit and the marks on disk."""
    return View(config.load()["awaySeconds"], marks.load(root))


def pieces(root, day, view=None):
    """The records of a day as pieces with a state, oldest first."""
    view = view or current_view(root)
    return states.day_pieces(root, day, read_day, view.away_seconds, view.marks)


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
    return getattr(row, "state", None) or (states.ACTIVE if row.input else states.IDLE)


def summarize(rows, search=""):
    """Totals per app, with the titles inside each app.

    `focused` is time in front, `idle` is the part of it without mouse or
    keyboard input, and `background` is time open behind another app. Time
    away is credited to no app and counted apart. With a search, background
    time is not counted because the rows are filtered.
    """
    apps = {}
    total = idle = away = 0

    def entry(name):
        return apps.setdefault(name, {"app": name, "focused": 0, "idle": 0, "background": 0, "titles": {}})

    for row in rows:
        state = state_of(row)
        if state == states.AWAY:
            away += row.seconds
            continue
        item = entry(row.app)
        title = item["titles"].setdefault(row.title, {"title": row.title, "focused": 0, "idle": 0})
        item["focused"] += row.seconds
        title["focused"] += row.seconds
        total += row.seconds
        if state == states.IDLE:
            item["idle"] += row.seconds
            title["idle"] += row.seconds
            idle += row.seconds
        if not search.strip():
            for name in row.also:
                entry(name)["background"] += row.seconds
    ordered = sorted(apps.values(), key=lambda a: (-a["focused"], -a["background"], a["app"].casefold()))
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
        app = AWAY_LABEL if state == states.AWAY else row.app
        previous = result[-1] if result else None
        if (previous and previous["app"] == app and previous["state"] == state
                and 0 <= at - previous["at"] - previous["seconds"] <= 1):
            previous["seconds"] = at + row.seconds - previous["at"]
        elif row.seconds > 0:
            result.append({"at": at, "seconds": row.seconds, "app": app, "state": state,
                           "input": state == states.ACTIVE})
    return result


def longest_stretch(stretches):
    """The longest time one app stayed in front with input, or None."""
    active = [s for s in stretches if s["state"] == states.ACTIVE]
    return max(active, key=lambda s: s["seconds"], default=None)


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
            if state == states.AWAY:
                away += piece.seconds
            elif state == states.IDLE:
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
