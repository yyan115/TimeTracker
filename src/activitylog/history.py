"""History periods, totals, search and export. Read-only."""
from datetime import date, timedelta
import os

from . import store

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
    return []


def matches(row, needle):
    return needle in row.app.casefold() or needle in row.title.casefold()


def load(root, key, today, search=""):
    """Rows of a period, oldest first."""
    needle = search.strip().casefold()
    rows = []
    for day in period_days(root, key, today):
        rows.extend(r for r in read_day(root, day) if r.seconds > 0 and (not needle or matches(r, needle)))
    return rows


def summarize(rows, search=""):
    """Totals per app, with the titles inside each app.

    `focused` is time in front, `idle` is the part of it without mouse or
    keyboard input, and `background` is time open behind another app. With a
    search, background time is not counted because the rows are filtered.
    """
    apps = {}
    total = idle = 0

    def entry(name):
        return apps.setdefault(name, {"app": name, "focused": 0, "idle": 0, "background": 0, "titles": {}})

    for row in rows:
        item = entry(row.app)
        title = item["titles"].setdefault(row.title, {"title": row.title, "focused": 0, "idle": 0})
        item["focused"] += row.seconds
        title["focused"] += row.seconds
        total += row.seconds
        if not row.input:
            item["idle"] += row.seconds
            title["idle"] += row.seconds
            idle += row.seconds
        if not search.strip():
            for name in row.also:
                entry(name)["background"] += row.seconds
    ordered = sorted(apps.values(), key=lambda a: (-a["focused"], -a["background"], a["app"].casefold()))
    for item in ordered:
        item["titles"] = sorted(item["titles"].values(), key=lambda t: (-t["focused"], t["title"].casefold()))
    return {"total": total, "idle": idle, "apps": ordered}


def segments(rows, day_begins):
    """The stretches of one day, for drawing it as a strip.

    `at` is in seconds after the start of the day. Rows of the same app that
    follow each other become one stretch.
    """
    result = []
    for row in rows:
        at = row.start - day_begins
        previous = result[-1] if result else None
        if (previous and previous["app"] == row.app and previous["input"] == row.input
                and 0 <= at - previous["at"] - previous["seconds"] <= 1):
            previous["seconds"] = at + row.seconds - previous["at"]
        elif row.seconds > 0:
            result.append({"at": at, "seconds": row.seconds, "app": row.app, "input": row.input})
    return result


def longest_stretch(stretches):
    """The longest time one app stayed in front with input, or None."""
    active = [s for s in stretches if s["input"]]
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
    return period_days(root, key, today)


def daily_totals(root, days, search=""):
    """Focused and idle seconds per day, split by app."""
    needle = search.strip().casefold()
    result = []
    for day in days:
        apps = {}
        idle = 0
        for row in read_day(root, day):
            if row.seconds > 0 and (not needle or matches(row, needle)):
                apps[row.app] = apps.get(row.app, 0) + row.seconds
                if not row.input:
                    idle += row.seconds
        result.append({"day": day, "total": sum(apps.values()), "idle": idle, "apps": apps})
    return result


def export_name(key, today):
    """The suggested file name for an export, naming the dates it covers."""
    kind, _, value = key.partition(":")
    if kind in ("month", "day"):
        return f"activity-{value}.csv"
    spans = {"today": [today], "yesterday": [today - timedelta(days=1)], "week": [today - timedelta(days=6), today]}
    return "activity-" + "_to_".join(d.isoformat() for d in spans.get(key, [today])) + ".csv"


def export(rows, destination):
    with open(destination, "wb") as handle:
        handle.write(store.header())
        for row in rows:
            handle.write(store.encode(row))
    return len(rows)


def expired_days(root, today, keep_days):
    if keep_days <= 0:
        return []
    oldest_kept = today - timedelta(days=keep_days - 1)
    return [d for d in store.list_days(root) if d < oldest_kept]
