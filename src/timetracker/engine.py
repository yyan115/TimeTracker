"""What the recorder writes and announces: rows from the windows, clean titles and reminders.
"""
from dataclasses import dataclass, replace
from datetime import datetime
import re
import unicodedata

from . import config
from .store import Row

# Window titles. The rules apply to every application.

MAX_LENGTH = 300
# Unread and notification counters at the start of a title, such as "(3) ".
COUNTER = re.compile(r"^[\(\[]\s*\d[\d,.]*\+?\s*[\)\]]\s*")
# The window manager appends " <2>" to windows with identical titles.
DUPLICATE_SUFFIX = re.compile(r"\s<\d+>$")
SPINNER_PUNCTUATION = "•·∙◦*"
# Variation selectors and the joiner left behind by a removed emoji.
INVISIBLE = "\ufe0e\ufe0f\u200d"
BRAILLE = range(0x2800, 0x2900)  # The Unicode block of braille patterns.


def _is_braille(character):
    return ord(character) in BRAILLE


def normalize_title(title):
    """Removes progress spinners, status symbols and counters."""
    text = "".join(" " if unicodedata.category(c) == "Cc" else c for c in str(title))
    # Braille patterns are used almost exclusively as terminal spinners.
    text = "".join(c for c in text if not _is_braille(c))
    while True:
        text = text.strip()
        if not text:
            break
        first = text[0]
        # "Other symbol" covers spinner glyphs and status icons. Characters such
        # as "~", "$" and "+" belong to paths and commands, so they stay.
        if unicodedata.category(first) == "So" or first in SPINNER_PUNCTUATION or first in INVISIBLE:
            text = text[1:]
            continue
        match = COUNTER.match(text)
        if match:
            text = text[match.end():]
            continue
        break
    text = DUPLICATE_SUFFIX.sub("", text)
    return " ".join(text.split())[:MAX_LENGTH]


# Separators that stand between a window title and the app's name at its end.
APP_SEPARATORS = (" \u2014 ", " \u2013 ", " - ")


def without_app(title, app):
    """A window title without the app's name at its end, for display.

    The result is empty for a title that only names the app.
    """
    name = app.casefold()
    if not title or not name:
        return title
    if title.casefold() == name:
        return ""
    for separator in APP_SEPARATORS:
        head, found, tail = title.rpartition(separator)
        last = tail.casefold().strip()
        words = last.split()
        # "Mozilla Firefox" names the app "Firefox" and the app "Firefox Web Browser".
        maker_and_app = len(words) > 1 and words[-1] == name.split()[0]
        if found and (last == name or last.endswith(" " + name) or maker_and_app):
            return head.rstrip()
    return title


def skeleton(title):
    """The letters of a title. Titles that differ only in numbers or symbols match."""
    return "".join(c for c in title.casefold() if c.isalpha())


def is_excluded(phrases, title, app, app_id=""):
    haystacks = (title.casefold(), app.casefold(), app_id.casefold())
    return any(phrase.casefold() in text for phrase in phrases if phrase for text in haystacks)


# Rows

DESKTOP = "Desktop"
# Title changes closer together than this are an animation, such as a timer.
ANIMATION_SECONDS = 3.0
# A longer pause between ticks means the computer was suspended or stalled.
GAP_SECONDS = 15.0
# A clock set back by more than this also ends the row.
BACKWARD_SECONDS = 2.0
CHECKPOINT_SECONDS = 5.0


@dataclass(frozen=True)
class Window:
    id: str
    app: str
    app_id: str
    title: str
    active: bool = False
    shell: bool = False
    listed: bool = True


class Engine:
    def __init__(self, writer, settings, paused=False):
        self.writer = writer
        self.settings = settings
        self.paused = paused
        self.locked = False
        self.sleeping = False
        self.idle = False
        self.windows = None
        self.current = None
        self.day = None
        self._window_id = ""
        self._title_changed = 0.0
        self._last_tick = None
        self._last_checkpoint = 0.0

    # Events

    def set_windows(self, now, windows):
        self.windows = list(windows)
        self.update(now)

    def set_paused(self, now, paused):
        self.paused = bool(paused)
        self.update(now)

    def set_locked(self, now, locked):
        if self.locked and not locked:
            self.idle = False  # Unlocking requires input.
        self.locked = bool(locked)
        self.update(now)

    def set_sleeping(self, now, sleeping):
        self.sleeping = bool(sleeping)
        if not sleeping:
            self.idle = False
        self.update(now)
        self._last_tick = now

    def set_settings(self, now, settings):
        self.settings = settings
        self.update(now)

    def set_idle(self, now, since):
        """No input since `since`."""
        self.update(now)
        self.idle = True
        if self.current is None:
            return
        since = int(since)
        before = self.current
        self.writer.put(self.day, before)
        live = self.writer.mark_no_input(since)
        if live is not None:
            self.current = replace(live, end=max(live.end, int(now)))
        self.update(now)

    def set_active(self, now):
        self.idle = False
        self.update(now)

    def tick(self, now):
        if self._last_tick is not None and not -BACKWARD_SECONDS <= now - self._last_tick <= GAP_SECONDS:
            self._close(self._last_tick)
        self._last_tick = now
        self.update(now)
        if self.current is not None and now - self._last_checkpoint >= CHECKPOINT_SECONDS:
            self.writer.put(self.day, self.current)
            self._last_checkpoint = now

    def close_row(self, now):
        """Completes the row being recorded. The next update starts a new one."""
        self._close(now)

    def drop_current(self):
        """Forgets the row being recorded, used before records are deleted."""
        self.current = None

    # State

    def state(self, now):
        if self.paused:
            return "paused"
        if self.sleeping:
            return "asleep"
        if self.locked:
            return "locked"
        if not config.is_recording_time(datetime.fromtimestamp(now), self.settings):
            return "off"
        if self.windows is None:
            return "waiting"
        return "recording"

    def describe(self, window):
        """The app and title to show or save for a window."""
        if window is None or window.shell:
            return DESKTOP, ""
        # With a damaged settings file no title is saved, as any of them may have been excluded.
        hidden = self.settings.get("damaged") or is_excluded(self.settings["excluded"], window.title, window.app,
                                                             window.app_id)
        if hidden or self.ignored(window):
            return window.app, ""
        return window.app, normalize_title(window.title)

    def ignored(self, window):
        """Whether nothing at all is recorded for a window."""
        return (window is not None and not window.shell
                and is_excluded(self.settings["ignored"], window.title, window.app, window.app_id))

    def focused(self):
        return next((w for w in self.windows or () if w.active), None)

    def _target(self, now):
        if self.state(now) != "recording":
            return None
        window = self.focused()
        if self.ignored(window):
            return None
        app, title = self.describe(window)
        also = {w.app for w in self.windows
                if w.listed and not w.active and not w.shell and w.app != app and not self.ignored(w)}
        row = Row(int(now), int(now), app, title, tuple(sorted(also, key=str.casefold)), not self.idle)
        return row, window.id if window else ""

    # Rows

    def update(self, now):
        target = self._target(now)
        if self.current is not None:
            day = config.logical_date(datetime.fromtimestamp(now), self.settings["dayStart"])
            if day != self.day:
                # Time moves into a new day at its start. A changed day start can
                # also move the present into the previous day, which applies now.
                boundary = int(config.day_boundary(day, self.settings["dayStart"]).timestamp()
                               if day > self.day else now)
                boundary = min(max(boundary, self.current.start), int(now))
                self._close(boundary)
                if target is not None:
                    self._open(boundary, target)
        if target is None:
            self._close(now)
            return
        if self.current is None:
            self._open(now, target)
            return
        row, window_id = target
        current = self.current
        seconds = max(int(now), current.start)
        title_changed = row.title != current.title
        if current.same_content(row):
            self.current = replace(current, end=seconds)
        elif (title_changed and window_id == self._window_id
                and now - self._title_changed < ANIMATION_SECONDS
                and (row.app, row.also, row.input) == (current.app, current.also, current.input)
                and skeleton(row.title) == skeleton(current.title)):
            self.current = replace(current, end=seconds, title=row.title)
            self._title_changed = now
        else:
            self._close(now)
            self._open(now, target)
            return
        self._window_id = window_id

    def _open(self, now, target):
        row, window_id = target
        row = replace(row, start=int(now), end=int(now))
        self.day = config.logical_date(datetime.fromtimestamp(now), self.settings["dayStart"])
        if window_id == self._window_id:
            self._title_changed = now
        else:
            self._title_changed = 0.0
        self._window_id = window_id
        previous = self.writer.reopen(self.day, row)
        if previous is not None:
            row = replace(previous, end=row.start)
        self.current = row
        self.writer.put(self.day, row)

    def _close(self, now):
        if self.current is None:
            return
        row = replace(self.current, end=max(int(now), self.current.start))
        self.current = None
        if row.seconds == 0:
            self.writer.discard(self.day)
            return
        self.writer.put(self.day, row)
        self.writer.finish(self.day)


# Daily time limits

def reminder_key(reminder):
    """Identifies a reminder. Changing its limit makes it a new one."""
    return f"{reminder['match'].casefold()}\n{reminder['minutes']}"


def reminder_matches(reminder, app, title):
    needle = reminder["match"].casefold()
    return needle in app.casefold() or needle in title.casefold()


def due_reminders(reminders, seconds_by_entry, shown):
    """Reminders whose limit is reached and that have not been shown today.

    `seconds_by_entry` maps (app, title) to the seconds it was in front today,
    including time without input, so that watching a video counts.
    """
    reached = []
    for reminder in reminders:
        if reminder_key(reminder) in shown:
            continue
        total = sum(seconds for (app, title), seconds in seconds_by_entry.items()
                    if reminder_matches(reminder, app, title))
        if total >= reminder["minutes"] * 60:
            reached.append(reminder)
    return reached


def reminder_message(reminder):
    """Notification summary and body. The body is markup, so it is escaped."""
    text = reminder["match"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    unit = "minute" if reminder["minutes"] == 1 else "minutes"
    return "Time limit reached", f"{text}: {reminder['minutes']} {unit} today"
