"""History periods, totals, search and export. Read-only."""
from datetime import date, timedelta

from . import store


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
        rows.extend(r for r in store.read_day(root, day) if r.seconds > 0 and (not needle or matches(r, needle)))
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
