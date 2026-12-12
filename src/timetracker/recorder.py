"""The background recorder. The only process that writes records."""
from dataclasses import replace
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import signal
import sys
import time

from PySide6.QtCore import ClassInfo, QCoreApplication, QObject, QProcess, QSocketNotifier, QTimer, SLOT, Slot
from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage

from . import (APP_NAME, DESKTOP_ID, RECORDER_PATH, RECORDER_SERVICE, VERSION, clock, config, history, integration,
               marks, paths, reminders, schedule, states, store, titles, wayland)
from .appnames import AppNames
from .engine import DESKTOP, Engine, Window

KWIN_SCRIPT_NAME = "time-tracker-windows"
# Read at startup. When the login system stops the program, the AppImage's files
# can disappear before the recorder has finished, so nothing is read from them later.
REPORTER = (Path(__file__).parent / "kwin" / "windows.js").read_text(encoding="utf-8")
# The reporter sends the window list as soon as it starts.
REPORT_TIMEOUT = 5.0
MAX_REPORT = 2_000_000
STATUS_SECONDS = 10.0
REMINDER_SECONDS = 5.0
MATCH_SECONDS = 10.0
MATCH_SAVE_SECONDS = 30.0


class Totals:
    """Time credited to each app and entry on a day.

    The day files are the source. The row being recorded comes from the engine,
    because the file holds an older copy of it. Time away is credited to no app.

    The window asks for totals every second, so rows that can no longer change
    are counted once. A row with input among them ends every run before it, which
    leaves the rows after it to be worked out on their own.
    """

    def __init__(self, root):
        self.root = root
        self.invalidate()

    def invalidate(self):
        """Forgets what was counted, after records were removed or settings changed."""
        self._previous = None
        self._reader = None
        self._counted = None  # (key, number of rows, apps, entries)

    @staticmethod
    def _add(rows, view, apps, entries, before=()):
        for piece in states.credited(states.classify(rows, view.away_seconds, view.marks, before=before)):
            apps[piece.app] = apps.get(piece.app, 0) + piece.seconds
            entry = (piece.app, piece.title)
            entries[entry] = entries.get(entry, 0) + piece.seconds

    def credit(self, day, view, current=None, now=0, reach=3600):
        """Seconds credited to each app, and to each (app, title), on a day.

        `reach` is how far back, in seconds, the recorder may still revise a row.
        """
        path = store.day_path(self.root, day)
        if self._reader is None or self._reader.path != path:
            self._reader, self._counted = store.Reader(path), None
        rows = self._reader.read(reach)
        key = (path, self._reader.generation, view.away_seconds, tuple(view.marks))
        if self._counted is None or self._counted[0] != key:
            self._counted = (key, 0, {}, {})
        _, counted, apps, entries = self._counted
        settled = self._reader.settled(reach)
        while settled > counted and not rows[settled - 1].input:
            settled -= 1
        earlier = () if counted else history.read_day(self.root, day - timedelta(days=1))
        if settled > counted:
            self._add(rows[counted:settled], view, apps, entries, before=earlier)
            counted, earlier = settled, ()
            self._counted = (key, counted, apps, entries)
        rest = rows[counted:]
        if current is not None:
            rest = [r for r in rest if r.start != current.start]
            rest.append(replace(current, end=max(int(now), current.start)))
        apps, entries = dict(apps), dict(entries)
        self._add(rest, view, apps, entries, before=earlier)
        return apps, entries

    def latest_before(self, day, view):
        """Totals of the most recent earlier day with records."""
        key = (day, view.away_seconds, tuple(view.marks))
        if self._previous is None or self._previous[0] != key:
            result = (key, None, {})
            for earlier in reversed(store.list_days(self.root)):
                if earlier >= day:
                    continue
                apps = {}
                for piece in states.credited(history.pieces(self.root, earlier, view)):
                    apps[piece.app] = apps.get(piece.app, 0) + piece.seconds
                if any(apps.values()):
                    result = (key, earlier, apps)
                    break
            self._previous = result
        return self._previous[1], self._previous[2]


@ClassInfo(**{"D-Bus Interface": RECORDER_SERVICE})
class Recorder(QObject):
    def __init__(self, application):
        super().__init__()
        self.application = application
        self.bus = QDBusConnection.sessionBus()
        self.data = paths.ensure_private(paths.data_dir())
        self.runtime = paths.ensure_private(paths.runtime_dir())
        self.settings = config.load()
        self.writer = store.Writer(self.data)
        self.totals = Totals(self.data)
        self.engine = Engine(self.writer, self.settings, paused=config.load_paused())
        self.names = AppNames()
        self.report = None
        self.raw_report = ""
        self.idle = None
        self.notifier = None
        self.problems = {}
        self.script_attached = False
        self.awaiting_report = None
        self.last_script_check = 0.0
        self.last_screen_check = 0.0
        self.last_idle_attempt = 0.0
        self.last_status = ""
        self.last_status_time = 0.0
        self.retention_day = None
        self.last_reminder_check = 0.0
        self.timer = None
        self.stopping = False
        # When each excluded phrase last matched an open window. No titles are kept.
        matched = config.load_state().get("matched")
        self.matched = dict(matched) if isinstance(matched, dict) else {}
        self.matched_changed = False
        self.last_match_check = 0.0
        self.last_match_save = 0.0

    # Setup

    def start(self):
        if not self.bus.isConnected():
            raise RuntimeError("The session bus is unavailable.")
        if not self.bus.registerObject(RECORDER_PATH, self, QDBusConnection.RegisterOption.ExportAllSlots):
            raise RuntimeError("The recorder interface could not be registered.")
        if not self.bus.registerService(RECORDER_SERVICE):
            raise RuntimeError("The recorder is already running.")
        self.bus.connect("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver",
                         "ActiveChanged", self, SLOT("onScreenLock(bool)"))
        system = QDBusConnection.systemBus()
        if not system.connect("org.freedesktop.login1", "/org/freedesktop/login1",
                              "org.freedesktop.login1.Manager", "PrepareForSleep",
                              self, SLOT("onSleep(bool)")):
            self.problems["sleep"] = "Suspend notifications are unavailable."
        self.check_screen()
        self.start_idle()
        self.apply_retention()
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.tick)
        self.timer.start()
        QTimer.singleShot(0, self.tick)

    def call(self, service, path, interface, method, *arguments):
        message = QDBusMessage.createMethodCall(service, path, interface, method)
        message.setArguments(list(arguments))
        reply = self.bus.call(message, QDBus.CallMode.Block, 2000)
        if reply.type() == QDBusMessage.MessageType.ErrorMessage:
            return None
        return reply.arguments()

    def attach_script(self):
        """Loads the window reporter into KWin, again if KWin restarted."""
        loaded = self.call("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "isScriptLoaded", KWIN_SCRIPT_NAME)
        if loaded is None:
            self.script_attached = False
            self.awaiting_report = None
            self.engine.windows = None
            self.problems["kwin"] = "KWin is not available."
            return
        unanswered = self.awaiting_report is not None and time.monotonic() - self.awaiting_report >= REPORT_TIMEOUT
        if self.script_attached and loaded[0] and not unanswered:
            return
        if unanswered:
            self.problems["kwin"] = "KWin has not reported any windows."
        # Removes a copy left by a recorder that did not exit cleanly.
        self.call("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "unloadScript", KWIN_SCRIPT_NAME)
        script = self.runtime / "windows.js"
        paths.write_atomic(script, REPORTER)
        result = self.call("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "loadScript",
                           str(script), KWIN_SCRIPT_NAME)
        # "start" runs every loaded script that is not running. Running one by its
        # number is unreliable: KWin can give two scripts the same number.
        if not result or result[0] < 0 or self.call(
                "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "start") is None:
            self.script_attached = False
            self.awaiting_report = None
            self.problems["kwin"] = "KWin did not accept the window reporter."
            return
        self.script_attached = True
        self.awaiting_report = time.monotonic()

    def start_idle(self):
        self.stop_idle()
        self.last_idle_attempt = time.monotonic()
        try:
            self.idle = wayland.IdleWatcher(self.settings["idleSeconds"], self.input_idle, self.input_resumed)
        except (OSError, ConnectionError, KeyError) as error:
            self.problems["idle"] = f"Idle detection is unavailable: {error}"
            return
        self.problems.pop("idle", None)
        self.notifier = QSocketNotifier(self.idle.fileno(), QSocketNotifier.Type.Read, self)
        self.notifier.activated.connect(self.read_idle)

    def stop_idle(self):
        if self.notifier:
            self.notifier.setEnabled(False)
            self.notifier.deleteLater()
            self.notifier = None
        if self.idle:
            self.idle.close()
            self.idle = None

    def read_idle(self, *_):
        try:
            self.idle.dispatch()
        except (OSError, ConnectionError) as error:
            self.problems["idle"] = f"Idle detection stopped: {error}"
            self.stop_idle()

    def input_idle(self):
        now = time.time()
        self.engine.set_idle(now, now - self.settings["idleSeconds"])
        self.publish(True)

    def input_resumed(self):
        self.engine.set_active(time.time())
        self.publish(True)

    # Desktop events

    def check_screen(self):
        self.last_screen_check = time.monotonic()
        active = self.call("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver", "GetActive")
        if active is None:
            self.problems["lock"] = "Screen lock state is unavailable."
            return
        self.problems.pop("lock", None)
        if bool(active[0]) != self.engine.locked:
            self.engine.set_locked(time.time(), bool(active[0]))

    @Slot(bool)
    def onScreenLock(self, locked):
        self.engine.set_locked(time.time(), locked)
        self.publish(True)

    @Slot(bool)
    def onSleep(self, sleeping):
        self.engine.set_sleeping(time.time(), sleeping)
        self.publish(True)

    @Slot(str)
    def Windows(self, report):
        if len(report) > MAX_REPORT:
            return
        self.awaiting_report = None
        self.problems.pop("kwin", None)
        self.raw_report = report
        self.apply_report()

    def apply_report(self):
        try:
            items = json.loads(self.raw_report)
            windows = [self.window(item) for item in items]
        except (ValueError, TypeError, KeyError):
            return
        before = self.engine.current
        self.engine.set_windows(time.time(), windows)
        self.note_matches(time.time())
        current = self.engine.current
        changed = (before is None) != (current is None) or (current is not None and not current.same_content(before))
        self.publish(changed)

    def window(self, item):
        title = str(item["title"])
        desktop_file, resource_class = str(item["desktopFile"]), str(item["resourceClass"])
        draft = Window("", "", f"{desktop_file} {resource_class}", title)
        # An excluded title must not become part of the app name.
        shown = "" if self.engine.describe(draft)[1] == "" else title
        return Window(str(item["id"]), self.names.name(desktop_file, resource_class, shown),
                      draft.app_id, title, bool(item["active"]), bool(item["shell"]), bool(item["listed"]))

    # Excluded titles

    def is_open(self, phrase):
        """Whether a window open now has a title or app name containing the phrase."""
        return any(titles.is_excluded([phrase], w.title, w.app, w.app_id)
                   for w in self.engine.windows or () if not w.shell)

    def note_matches(self, now):
        for phrase in self.settings["excluded"]:
            if self.is_open(phrase):
                self.matched[phrase.casefold()] = int(now)
                self.matched_changed = True

    def save_matches(self):
        if not self.matched_changed:
            return
        current = {phrase.casefold() for phrase in self.settings["excluded"]}
        self.matched = {key: value for key, value in self.matched.items() if key in current}
        config.update_state(matched=self.matched)
        self.matched_changed = False

    @Slot(str, result=str)
    def ExclusionState(self, text):
        """For each phrase, whether it matches now and when it last did."""
        try:
            phrases = [str(p) for p in json.loads(text)]
        except (ValueError, TypeError):
            return "{}"
        return json.dumps({p: {"open": self.is_open(p), "last": self.matched.get(p.casefold())} for p in phrases})

    def tick(self):
        if self.stopping:
            return
        now = time.time()
        monotonic = time.monotonic()
        waiting = not self.script_attached or self.awaiting_report is not None
        if monotonic - self.last_script_check >= (2 if waiting else 10):
            self.last_script_check = monotonic
            self.attach_script()
        if monotonic - self.last_screen_check >= 10:
            self.check_screen()
        if self.idle is None and monotonic - self.last_idle_attempt >= 30:
            self.start_idle()
        self.engine.tick(now)
        day = self.today(now)
        if day != self.retention_day:
            self.apply_retention()
        if monotonic - self.last_match_check >= MATCH_SECONDS:
            self.last_match_check = monotonic
            self.note_matches(now)  # A window can stay open without changing.
        if monotonic - self.last_match_save >= MATCH_SAVE_SECONDS:
            self.last_match_save = monotonic
            self.save_matches()
        if monotonic - self.last_reminder_check >= REMINDER_SECONDS:
            self.last_reminder_check = monotonic
            self.check_reminders(now)
        self.publish(False)

    # Reminders

    def check_reminders(self, now):
        if not self.settings["reminders"] or self.engine.state(now) != "recording":
            return
        today = self.today(now)
        current = self.engine.current if self.engine.day == today else None
        _, seconds = self.totals.credit(today, self.view(), current, now, self.reach())
        state = config.load_state().get("reminded")
        state = state if isinstance(state, dict) and state.get("day") == today.isoformat() else {}
        shown = set(state.get("keys", []))
        reached = reminders.due(self.settings["reminders"], seconds, shown)
        for reminder in reached:
            self.notify(*reminders.message(reminder))
            shown.add(reminders.key(reminder))
        if reached:
            config.update_state(reminded={"day": today.isoformat(), "keys": sorted(shown)})

    def notify(self, summary, body):
        # A file path works even before the desktop has noticed the installed icon.
        icon = integration.icon_file()
        started = QProcess.startDetached("notify-send", [
            f"--app-name={APP_NAME}", f"--icon={icon if icon.exists() else DESKTOP_ID}",
            f"--hint=string:desktop-entry:{DESKTOP_ID}", "--", summary, body])
        if started[0] if isinstance(started, tuple) else started:
            self.problems.pop("notify", None)
        else:
            self.problems["notify"] = "Reminders need notify-send, which could not be started."

    def reach(self):
        """How far back a row may still be revised: the idle limit, with a margin."""
        return self.settings["idleSeconds"] + 120

    def view(self):
        """The away limit and the marks that decide the state of the records."""
        return history.View(self.settings["awaySeconds"], marks.load(self.data))

    def today(self, now=None):
        return schedule.logical_date(datetime.fromtimestamp(now or time.time()), self.settings["dayStart"])

    def apply_retention(self):
        today = self.retention_day = self.today()
        expired = history.expired_days(self.data, today, self.settings["autoDeleteDays"])
        if expired:
            store.delete_days(self.data, expired)
            self.writer.forget(expired)
            self.totals.invalidate()

    # Status

    def status(self, now):
        engine = self.engine
        today = self.today(now)
        state = engine.state(now)
        if state == "waiting" and "kwin" in self.problems:
            state = "error"
        current = engine.current
        view = self.view()
        apps, _ = self.totals.credit(today, view, current if engine.day == today else None, now, self.reach())
        top_day = today
        if state != "recording" and not any(apps.values()):
            earlier, earlier_apps = self.totals.latest_before(today, view)
            if earlier:
                top_day, apps = earlier, earlier_apps
        if top_day == today:
            label = "Today"
        elif top_day == today - timedelta(days=1):
            label = "Yesterday"
        else:
            label = history.day_label(top_day)
        # The top apps leave out the bare desktop, which History still lists.
        top = sorted((a for a in apps.items() if a[1] > 0 and a[0] != DESKTOP),
                     key=lambda a: (-a[1], a[0].casefold()))[:3]
        upcoming = None
        if state == "off":
            start = schedule.next_start(datetime.fromtimestamp(now), self.settings)
            if start:
                upcoming = f"{start:%a} {clock.text(start, clock.twelve(self.settings['timeFormat']))}"
        return {
            "version": VERSION,
            "updated": int(now),
            "state": state,
            "current": None if current is None else {
                "app": current.app, "title": titles.without_app(current.title, current.app), "since": current.start,
                "input": current.input},
            "top": [{"app": app, "seconds": seconds} for app, seconds in top],
            "topLabel": label,
            "nextStart": upcoming,
            "paused": engine.paused,
            "problem": " ".join(self.problems.values()),
        }

    def publish(self, immediately):
        """Writes the status file that the widget reads."""
        now = time.time()
        monotonic = time.monotonic()
        if not immediately and monotonic - self.last_status_time < STATUS_SECONDS:
            return
        if immediately and monotonic - self.last_status_time < 0.5:
            self.last_status_time = monotonic - STATUS_SECONDS + 1  # Soon, on a coming tick.
            return
        self.last_status_time = monotonic
        paths.ensure_private(self.runtime)
        paths.write_atomic(self.runtime / "status.json", json.dumps(self.status(now)))

    # Requests from the app and widget

    @Slot(result=str)
    def Status(self):
        return json.dumps(self.status(time.time()))

    @Slot(result=str)
    def Now(self):
        engine = self.engine
        windows = engine.windows or []

        def view(window):
            app, title = engine.describe(window)
            return {"app": app, "title": title}

        focused = engine.focused()
        return json.dumps({
            "focused": view(focused) if engine.windows is not None else None,
            "others": [view(w) for w in windows if w.listed and not w.active and not w.shell],
        })

    @Slot(bool)
    def SetPaused(self, paused):
        config.save_paused(paused)
        self.engine.set_paused(time.time(), paused)
        self.last_status_time = 0.0
        self.publish(True)

    @Slot(str, result=bool)
    def SetSettings(self, text):
        try:
            raw = json.loads(text)
        except ValueError:
            return False
        if not isinstance(raw, dict):
            return False
        config.save(raw)
        self.Reload()
        return True

    @Slot()
    def Reload(self):
        previous = self.settings
        self.settings = config.load()
        now = time.time()
        self.engine.set_settings(now, self.settings)
        if self.raw_report:
            self.apply_report()  # Exclusions may have changed.
        if previous["idleSeconds"] != self.settings["idleSeconds"]:
            self.engine.set_active(now)
            self.start_idle()
            self.totals.invalidate()
        if previous["dayStart"] != self.settings["dayStart"]:
            self.totals.invalidate()
        self.apply_retention()
        self.last_status_time = 0.0
        self.publish(True)

    @Slot(str, result=int)
    def DeleteDays(self, text):
        try:
            wanted = set(json.loads(text))
        except (ValueError, TypeError):
            return 0
        now = time.time()
        days = [d for d in store.list_days(self.data) if d.isoformat() in wanted]
        if self.engine.day in days:
            self.engine.drop_current()
        removed = store.delete_days(self.data, days)
        self.writer.forget(days)
        self.totals.invalidate()
        self.engine.update(now)
        self.last_status_time = 0.0
        self.publish(True)
        return removed

    @Slot(str, result=bool)
    def DeleteEntry(self, text):
        try:
            entry = json.loads(text)
            start, app, title = int(entry["start"]), str(entry["app"]), str(entry["title"])
        except (ValueError, TypeError, KeyError):
            return False
        now = time.time()
        day = store.find_row(self.data, start, app, title)
        if day is None:
            return False
        if day == self.engine.day:
            self.engine.close_row(now)  # The file is rewritten below.
        found = store.delete_row(self.data, day, start, app, title)
        self.writer.forget([day])
        self.totals.invalidate()
        self.engine.update(now)
        self.last_status_time = 0.0
        self.publish(True)
        return found

    @Slot()
    def Quit(self):
        QTimer.singleShot(0, self.stop)

    def stop(self):
        """Ends the periodic work at once, then leaves the event loop."""
        self.stopping = True
        if self.timer:
            self.timer.stop()
        self.application.quit()

    def close(self):
        self.engine.shutdown(time.time())
        self.save_matches()
        if self.script_attached:
            self.call("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", "unloadScript", KWIN_SCRIPT_NAME)
        self.stop_idle()
        for name in ("status.json", "windows.js"):
            (self.runtime / name).unlink(missing_ok=True)


def run():
    from . import sandbox
    try:
        sandbox.block_network()
    except OSError as error:
        print(f"Recorder not started: {error}", file=sys.stderr)
        return 1
    os.umask(0o077)
    application = QCoreApplication(sys.argv[:1])
    recorder = Recorder(application)
    try:
        recorder.start()
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 1
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, lambda *_: recorder.stop())
    application.aboutToQuit.connect(recorder.close)
    return application.exec()
