"""Made-up records and windows, for screenshots and layout checks.

Everything here is invented. No real record is read.
"""
from datetime import datetime, timedelta
import random

from lib import (desktop_entry, config, store)

# Window identifier, name, icon.
APPS = (
    ("sample.kate", "Kate", "kate"),
    ("sample.konsole", "Konsole", "utilities-terminal"),
    ("sample.firefox", "Firefox", "firefox"),
    ("sample.dolphin", "Dolphin", "system-file-manager"),
    ("sample.okular", "Okular", "okular"),
    ("sample.chat", "Chat", "konversation"),
    ("sample.music", "Elisa", "elisa"),
    ("sample.game", "Space Quest", "applications-games"),
    ("sample.steam", "Steam", "steam"),
    ("sample.photos", "Gwenview", "gwenview"),
)

# App, title, typical minutes.
ACTIVITIES = {
    "work": (("Kate", "budget.py — household — Kate", 26), ("Konsole", "~/projects/household : python", 8),
             ("Firefox", "Python documentation — Mozilla Firefox", 11), ("Okular", "Tax guide 2026.pdf — Okular", 14),
             ("Dolphin", "Documents — Dolphin", 3), ("Chat", "# study-group — Chat", 6),
             ("Kate", "notes.md — Kate", 12)),
    "leisure": (("Space Quest", "Space Quest, level 12", 38), ("Firefox", "How to cook rice - YouTube — Mozilla Firefox", 17),
                ("Steam", "Steam Library", 5), ("Chat", "# general — Chat", 9),
                ("Firefox", "r/mechanicalkeyboards — Mozilla Firefox", 13), ("Gwenview", "Holiday photos — Gwenview", 6),
                ("Elisa", "Evening playlist — Elisa", 2)),
}


def desktop_entries():
    for identifier, name, icon in APPS:
        desktop_entry(identifier, name, icon)


def day_rows(day, now=None, seed=0):
    """Records of one day: work in the morning and afternoon, leisure at night."""
    chance = random.Random(day.toordinal() * 7 + seed)
    weekend = day.weekday() >= 5
    blocks = [("leisure" if weekend else "work", 9 + chance.random(), 12.2),
              ("leisure" if weekend else "work", 13.4, 17.2 + chance.random()),
              ("leisure", 19.6 + chance.random(), 23.1 + chance.random())]
    rows = []
    for kind, begin, end in blocks:
        clock = int(datetime(day.year, day.month, day.day).timestamp() + begin * 3600)
        until = int(datetime(day.year, day.month, day.day).timestamp() + end * 3600)
        while clock < until:
            app, title, minutes = chance.choice(ACTIVITIES[kind])
            seconds = max(20, int(minutes * 60 * chance.uniform(0.2, 1.5)))
            seconds = min(seconds, until - clock)
            if now is not None and clock + seconds > now:
                return rows
            others = sorted({a for a, _, _ in chance.sample(ACTIVITIES[kind], 3)} - {app})
            rows.append(store.Row(clock, clock + seconds, app, title, tuple(others),
                                  not (app == "Firefox" and "YouTube" in title and chance.random() < 0.4)))
            clock += seconds
    if day.toordinal() % 3 != 0:
        # A long break at lunch with no input, which counts as away.
        start = int(datetime(day.year, day.month, day.day).timestamp() + (12.3 + chance.random() * 0.2) * 3600)
        end = start + int((60 + chance.random() * 30) * 60)
        rows = [r for r in rows if r.end <= start or r.start >= end]
        rows.append(store.Row(start, end, "Kate", "budget.py — household — Kate", (), False))
        rows.sort(key=lambda r: r.start)
    return rows


def write(day, rows):
    config.ensure_private(config.data_dir())
    store.day_path(config.data_dir(), day).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))


def today_rows(today, now, hours=5):
    """Records up to a minute ago, for a first page with something to show."""
    chance = random.Random(today.toordinal())
    day_begins = int(datetime(today.year, today.month, today.day, 4).timestamp())
    clock = max(day_begins, int(now) - hours * 3600)
    rows = []
    until = int(now) - 60
    while clock < until:
        app, title, minutes = chance.choice(ACTIVITIES["work" if chance.random() < 0.65 else "leisure"])
        seconds = min(max(20, int(minutes * 60 * chance.uniform(0.2, 1.5))), until - clock)
        others = sorted({a for a, _, _ in chance.sample(ACTIVITIES["work"], 3)} - {app})
        rows.append(store.Row(clock, clock + seconds, app, title, tuple(others), chance.random() > 0.06))
        clock += seconds
    return rows


def history(today, days=75):
    """Records of the days before today, with a few days off."""
    for back in range(1, days):
        day = today - timedelta(days=back)
        if back % 9 != 5:
            write(day, day_rows(day))


# Extra rows that stretch a layout: many apps, long names and long titles.
LONG_APP = "Very Long Application Name Studio Professional Edition 2026"
LONG_TITLE = ("A very long window title that keeps going well past the width of any screen, with numbers 1234567890 "
              "and further words so that it has to be cut off somewhere sensible — Mozilla Firefox")


def stress_rows(day):
    clock = int(datetime(day.year, day.month, day.day, 5).timestamp())
    rows = []
    names = [LONG_APP] + [f"Utility {number}" for number in range(1, 22)] + ["文書エディター", "مستندات"]
    for index, name in enumerate(names):
        seconds = 4000 - index * 150
        title = LONG_TITLE if index % 3 == 0 else f"{name}: document {index} 🎵 — Ünïcode"
        rows.append(store.Row(clock, clock + seconds, name, title, (LONG_APP, "Utility 1", "Utility 2", "Utility 3"),
                              index % 5 != 0))
        clock += seconds
    return rows
