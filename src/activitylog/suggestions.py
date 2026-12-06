"""Apps and titles to choose from when excluding titles or adding a reminder."""
from datetime import timedelta

from . import history, store

DAYS = 30
MAX_APPS = 8
MAX_TITLES = 30


def build(root, today, open_windows=()):
    """Known apps and titles, from recent records and the windows open now.

    `open_windows` holds (app, title) pairs.
    """
    apps = {}
    titles = {}
    oldest = today - timedelta(days=DAYS - 1)

    def add(app, title, seconds, seen):
        apps[app] = apps.get(app, 0) + seconds
        if title:
            total, last = titles.get(title, (0, 0))
            titles[title] = (total + seconds, max(last, seen))

    latest = 0
    for day in store.list_days(root):
        if day < oldest:
            continue
        for row in history.read_day(root, day):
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
        named = ", ".join(apps[:3]) + (f" and {len(apps) - 3} more" if len(apps) > 3 else "")
        parts.append(f"{'app' if len(apps) == 1 else 'apps'} {named}")
    if count:
        parts.append(f"{count} {'title' if count == 1 else 'titles'}")
    text = "Matches " + " and ".join(parts) if parts else "No match"
    text += f" in the last {DAYS} days"
    return text + (" · In use now" if open_now else "")
