"""Turns desktop events into rows. Holds no Qt or D-Bus code.

Every method takes the current time as epoch seconds.
"""
from dataclasses import dataclass, replace
from datetime import datetime

from . import schedule, titles
from .store import Row

DESKTOP = "Desktop"
# Title changes closer together than this are an animation, such as a timer.
ANIMATION_SECONDS = 3.0
# A longer pause between ticks means the computer was suspended or stalled.
GAP_SECONDS = 15.0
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
    def __init__(self, writer, settings, paused=False, on_final=None, on_reopen=None):
        self.writer = writer
        self.settings = settings
        self.paused = paused
        self.locked = False
        self.sleeping = False
        self.idle = False
        self.windows = None
        self.current = None
        self.day = None
        self.on_final = on_final or (lambda day, row: None)
        self.on_reopen = on_reopen or (lambda day, row: None)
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
            if live.start > before.start:  # The row was split.
                self.on_final(self.day, replace(before, end=live.start))
            self.current = replace(live, end=max(live.end, int(now)))
        self.update(now)

    def set_active(self, now):
        self.idle = False
        self.update(now)

    def tick(self, now):
        if self._last_tick is not None and (now - self._last_tick > GAP_SECONDS or now < self._last_tick - 2):
            self._close(self._last_tick)
        self._last_tick = now
        self.update(now)
        if self.current is not None and now - self._last_checkpoint >= CHECKPOINT_SECONDS:
            self.writer.put(self.day, self.current)
            self._last_checkpoint = now

    def close_row(self, now):
        """Completes the row being recorded. The next update starts a new one."""
        self._close(now)

    def shutdown(self, now):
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
        if not schedule.is_recording_time(datetime.fromtimestamp(now), self.settings):
            return "off"
        if self.windows is None:
            return "waiting"
        return "recording"

    def describe(self, window):
        """The app and title to show or save for a window."""
        if window is None or window.shell:
            return DESKTOP, ""
        if titles.is_excluded(self.settings["excluded"], window.title, window.app, window.app_id):
            return window.app, ""
        return window.app, titles.normalize(window.title)

    def focused(self):
        return next((w for w in self.windows or () if w.active), None)

    def _target(self, now):
        if self.state(now) != "recording":
            return None
        window = self.focused()
        app, title = self.describe(window)
        also = {w.app for w in self.windows if w.listed and not w.active and not w.shell and w.app != app}
        row = Row(int(now), int(now), app, title, tuple(sorted(also, key=str.casefold)), not self.idle)
        return row, window.id if window else ""

    # Rows

    def update(self, now):
        target = self._target(now)
        if self.current is not None:
            day = schedule.logical_date(datetime.fromtimestamp(now), self.settings["dayStart"])
            if day != self.day:
                # Time moves into a new day at its start. A changed day start can
                # also move the present into the previous day, which applies now.
                boundary = int(schedule.day_boundary(day, self.settings["dayStart"]).timestamp()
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
                and titles.skeleton(row.title) == titles.skeleton(current.title)):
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
        self.day = schedule.logical_date(datetime.fromtimestamp(now), self.settings["dayStart"])
        if window_id == self._window_id:
            self._title_changed = now
        else:
            self._title_changed = 0.0
        self._window_id = window_id
        previous = self.writer.reopen(self.day, row)
        if previous is not None:
            self.on_reopen(self.day, previous)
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
        self.on_final(self.day, row)
