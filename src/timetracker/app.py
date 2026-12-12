"""The application window and the backend its QML uses."""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sys
import time

from PySide6.QtCore import (ClassInfo, Property, QAbstractListModel, QByteArray, QModelIndex, QObject, Qt, QTimer,
                            QUrl, Slot)
from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from . import (APP_NAME, APP_PATH, APP_SERVICE, DESKTOP_ID, VERSION, appcolors, client, clock, config, history,
               integration, marks, paths, schedule, states, store, suggestions, titles)
from .appearance import Appearance, saved_design
from .appicons import AppIcons
from .engine import DESKTOP

QML = Path(__file__).parent / "qml"
ICON = Path(__file__).parent / "icon.svg"
COLOR_DAYS = 30  # Records that decide which apps get a chart color.
COLOR_SECONDS = 60.0
TODAY_APPS = 8


def _plain_look(name):
    return {"icon": "", "slot": -1}


class TimelineModel(QAbstractListModel):
    """Rows of the selected period, newest first."""

    ROLES = ("day", "start", "end", "app", "title", "shownTitle", "duration", "idle", "away", "also", "stamp",
             "startShort", "endShort", "startTime", "endTime", "icon", "slot")

    def __init__(self, decorate=None, parent=None):
        super().__init__(parent)
        self.decorate = decorate or _plain_look  # Gives the icon and color slot of an app.
        self.rows = []
        self.day_start = "04:00"
        self.twelve = False

    def set_rows(self, rows, day_start, twelve=False):
        self.beginResetModel()
        self.rows = list(reversed(rows))
        self.day_start = day_start
        self.twelve = twelve
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(name.encode()) for i, name in enumerate(self.ROLES)}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        number = role - Qt.ItemDataRole.UserRole
        if not index.isValid() or not 0 <= number < len(self.ROLES):
            return None
        row = self.rows[index.row()]
        name = self.ROLES[number]
        if name == "day":
            # Rows shortly after midnight are headed by the day they are filed under.
            return history.day_label(schedule.logical_date(datetime.fromtimestamp(row.start), self.day_start))
        if name in ("start", "end"):
            return clock.text(datetime.fromtimestamp(getattr(row, name)), self.twelve, seconds=True)
        if name in ("startShort", "endShort"):
            return clock.text(datetime.fromtimestamp(getattr(row, name[:-5])), self.twelve)
        if name in ("startTime", "endTime"):
            return getattr(row, name[:-4])  # Seconds since 1970, for marking the entry.
        if name == "shownTitle":
            return titles.without_app(row.title, row.app)
        if name in ("icon", "slot"):
            return self.decorate(row.app)[name]
        if name == "duration":
            return history.format_duration(row.seconds)
        if name == "idle":
            return history.state_of(row) != states.ACTIVE
        if name == "away":
            return history.state_of(row) == states.AWAY
        if name == "stamp":
            return str(getattr(row, "origin", row.start))  # Identifies the entry when it is deleted.
        if name == "also":
            return ", ".join(row.also)
        return getattr(row, name)


class TotalsModel(QAbstractListModel):
    """Totals per app. An app can be expanded to show the time of each title."""

    # A role must not share its name with a property of the cell showing it.
    # "background" is one: every Label has it.
    ROLES = ("kind", "app", "label", "focused", "idle", "behind", "share", "expandable", "expanded", "icon", "slot")

    def __init__(self, decorate=None, parent=None):
        super().__init__(parent)
        self.decorate = decorate or _plain_look
        self.apps = []
        self.longest = 1
        self.open = set()
        self.rows = []

    def _text(self, seconds):
        return history.format_duration(seconds) if seconds else ""

    def _app_row(self, app):
        return {"kind": "app", "app": app["app"], "label": app["app"], "focused": self._text(app["focused"]),
                "idle": self._text(app["idle"]), "behind": self._text(app["background"]),
                "share": app["focused"] / self.longest, "expandable": any(t["title"] for t in app["titles"]),
                "expanded": app["app"] in self.open, **self.decorate(app["app"])}

    def _title_rows(self, app):
        def shown(title):
            return titles.without_app(title, app["app"]) or title or "No title"

        return [{"kind": "title", "app": app["app"], "label": shown(t["title"]),
                 "focused": self._text(t["focused"]), "idle": self._text(t["idle"]), "behind": "",
                 "share": t["focused"] / self.longest, "expandable": False, "expanded": False,
                 **self.decorate(app["app"])}
                for t in app["titles"]]

    def set_apps(self, apps):
        self.beginResetModel()
        self.apps = apps
        self.longest = max((a["focused"] for a in apps), default=0) or 1
        self.rows = []
        for app in apps:
            self.rows.append(self._app_row(app))
            if app["app"] in self.open:
                self.rows.extend(self._title_rows(app))
        self.endResetModel()

    @Slot(str)
    def toggle(self, name):
        """Rows are inserted or removed so that the list keeps its position."""
        index = next((i for i, r in enumerate(self.rows) if r["kind"] == "app" and r["app"] == name), None)
        app = next((a for a in self.apps if a["app"] == name), None)
        if index is None or app is None:
            return
        if name in self.open:
            self.open.discard(name)
            count = len(app["titles"])
            self.beginRemoveRows(QModelIndex(), index + 1, index + count)
            del self.rows[index + 1:index + 1 + count]
            self.endRemoveRows()
        else:
            self.open.add(name)
            added = self._title_rows(app)
            self.beginInsertRows(QModelIndex(), index + 1, index + len(added))
            self.rows[index + 1:index + 1] = added
            self.endInsertRows()
        self.rows[index] = self._app_row(app)
        self.dataChanged.emit(self.index(index), self.index(index))

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(name.encode()) for i, name in enumerate(self.ROLES)}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        number = role - Qt.ItemDataRole.UserRole
        if not index.isValid() or not 0 <= number < len(self.ROLES):
            return None
        return self.rows[index.row()][self.ROLES[number]]


def _plain(value):
    """Converts a value received from QML to Python types."""
    return value.toVariant() if hasattr(value, "toVariant") else value


class Backend(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._icons = AppIcons(ICON)
        self._slots = {}
        self._slots_read = None
        self._timeline = TimelineModel(self._decorate, self)
        self._totals = TotalsModel(self._decorate, self)
        self._known = {"apps": {}, "titles": {}}
        try:
            marks.prune(paths.data_dir())  # The recorder never writes the marks, so this is the only writer.
        except OSError:
            pass

    def _today(self):
        return schedule.logical_date(datetime.now(), config.load()["dayStart"])

    @Property(QObject, constant=True)
    def timeline(self):
        return self._timeline

    @Property(QObject, constant=True)
    def totals(self):
        return self._totals

    @Property(str, constant=True)
    def dataPath(self):
        return str(paths.data_dir())

    @Property(str, constant=True)
    def privatePhrase(self):
        return config.PRIVATE_PHRASE

    # Icons and colors of apps

    def _decorate(self, name):
        return {"icon": self.appIcon(name), "slot": self._slots.get(name, -1)}

    def _update_colors(self):
        if self._slots_read is not None and time.monotonic() - self._slots_read < COLOR_SECONDS:
            return
        today = self._today()
        used = {}
        view = history.current_view(paths.data_dir())
        for day in store.list_days(paths.data_dir()):
            if day > today - timedelta(days=COLOR_DAYS):
                for row in states.credited(history.pieces(paths.data_dir(), day, view)):
                    used[row.app] = used.get(row.app, 0) + row.seconds
        self._slots = appcolors.update(sorted(used, key=lambda app: (-used[app], app.casefold())))
        self._slots_read = time.monotonic()

    @Slot(str, result=str)
    def appIcon(self, name):
        return "user-desktop" if name == DESKTOP else self._icons.icon(name)

    @Slot(str, result=int)
    def appSlot(self, name):
        return self._slots.get(name, -1)

    # Summaries for drawing

    def _day_picture(self, rows, day):
        """One day as a strip: its stretches, the hours it spans and the longest stretch."""
        day_start = config.load()["dayStart"]
        begins = int(schedule.day_boundary(day, day_start).timestamp())
        stretches = history.segments(rows, begins)

        twelve = self._twelve()

        def at_time(offset):
            return clock.text(datetime.fromtimestamp(begins + offset), twelve)

        result = {"segments": [], "ticks": [], "from": 0, "to": 0, "longest": None, "begins": begins, "marks": [],
                  "twelve": twelve}
        if not stretches:
            return result
        first = stretches[0]["at"] // 3600
        last = -(-max(s["at"] + s["seconds"] for s in stretches) // 3600)
        # At least four hours, so that a short record does not fill the strip.
        last = max(last, first + 4)
        step = max(1, -(-(last - first) // 8))
        result.update({
            "from": first * 3600, "to": last * 3600,
            "ticks": [{"at": hour * 3600, "label": at_time(hour * 3600)} for hour in range(first, last + 1, step)],
            "segments": [{"at": s["at"], "seconds": s["seconds"], "app": s["app"], "input": s["input"],
                          "state": s["state"],
                          "slot": -1 if s["state"] == states.AWAY else self._slots.get(s["app"], -1),
                          "text": f"{s['app']} · {at_time(s['at'])} to {at_time(s['at'] + s['seconds'])} · "
                                  f"{history.format_duration(s['seconds'])}" + (" · Idle" if s["state"] == states.IDLE else "")}
                         for s in stretches],
            "marks": self._picture_marks(begins, day, at_time),
        })
        # The bare desktop is not something time was spent in.
        longest = history.longest_stretch([s for s in stretches if s["app"] != DESKTOP])
        if longest:
            result["longest"] = {"app": longest["app"], "text": history.format_duration(longest["seconds"]),
                                 "range": f"{at_time(longest['at'])} to {at_time(longest['at'] + longest['seconds'])}"}
        return result

    def _twelve(self):
        return clock.twelve(config.load()["timeFormat"])

    def _picture_marks(self, begins, day, at_time):
        """The marks inside a day, with their place on its strip."""
        day_start = config.load()["dayStart"]
        ends = int(schedule.day_boundary(day + timedelta(days=1), day_start).timestamp())
        names = {"here": "I was here", "away": "I was away"}
        result = []
        for mark in marks.around(paths.data_dir(), begins, ends):
            start, end = max(mark.start, begins), min(mark.end, ends)
            result.append({"at": start - begins, "seconds": end - start, "kind": mark.kind,
                           "start": mark.start, "end": mark.end,
                           "text": f"{names[mark.kind]} · {at_time(start - begins)} to {at_time(end - begins)}"})
        return result

    def _chart(self, key, search):
        """Focused time per day, split by app, for periods longer than a day."""
        days = history.daily_totals(paths.data_dir(), history.chart_days(paths.data_dir(), key, self._today()), search)
        highest = max((d["total"] for d in days), default=0)
        columns = []
        for item in days:
            day = item["day"]
            parts = {}
            for index, source in enumerate((item["apps"], item["idle_apps"])):
                for app, seconds in source.items():
                    slot = self._slots.get(app, -1)
                    name = app if slot >= 0 else "Other"
                    total, _ = parts.get((name, index), (0, slot))
                    parts[(name, index)] = (total + seconds, slot)
            ordered = sorted(parts.items(), key=lambda p: (p[1][1] < 0, p[1][1], p[0][1]))
            active = item["total"] - item["idle"]
            columns.append({
                "key": f"day:{day.isoformat()}", "label": f"{day:%a}", "number": str(day.day),
                "title": history.day_label(day), "total": item["total"],
                "totalText": history.format_duration(item["total"]),
                "activeText": history.format_duration(active), "idleText": history.format_duration(item["idle"]),
                "awayText": history.format_duration(item["away"]), "idle": item["idle"], "away": item["away"],
                "parts": [{"app": name, "seconds": seconds, "slot": slot, "idle": index == 1,
                           "text": history.format_duration(seconds) + (" idle" if index == 1 else "")}
                          for (name, index), (seconds, slot) in ordered]})
        return {"days": columns, "highest": highest}

    def _legend(self, apps):
        """The apps of a view that have a color, most used first, then the rest."""
        named = [a["app"] for a in apps if a["focused"] and self._slots.get(a["app"], -1) >= 0]
        entries = [{"app": name, "slot": self._slots[name]} for name in named]
        if any(a["focused"] and self._slots.get(a["app"], -1) < 0 for a in apps):
            entries.append({"app": "Other", "slot": -1})
        return entries

    @Slot(result="QVariantMap")
    def today(self):
        """Today's totals for the first page."""
        self._update_colors()
        day = self._today()
        rows = history.load(paths.data_dir(), "today", day)
        summary = history.summarize(rows)
        used = [a for a in summary["apps"] if a["focused"] and a["app"] != DESKTOP]
        longest = max((a["focused"] for a in used), default=0) or 1
        return {
            "date": history.day_label(day), "totalSeconds": summary["total"],
            "total": history.format_duration(summary["total"]), "idle": history.format_duration(summary["idle"]),
            "away": history.format_duration(summary["away"]), "awaySeconds": summary["away"],
            "count": len(used), "legend": self._legend(summary["apps"]),
            "apps": [{"app": a["app"], "seconds": a["focused"], "text": history.format_duration(a["focused"]),
                      "share": a["focused"] / longest, **self._decorate(a["app"])} for a in used[:TODAY_APPS]],
            "picture": self._day_picture(rows, day),
        }

    # Recorder

    @Slot(result="QVariantMap")
    def status(self):
        try:
            if client.running():
                status = json.loads(client.call("Status"))
                if status["current"]:
                    since = status["current"]["since"]
                    status["current"]["sinceText"] = clock.text(datetime.fromtimestamp(since), self._twelve())
                    status["current"]["duration"] = history.format_duration(time.time() - since)
                return status
        except client.Unavailable:
            pass
        return {"state": "stopped", "paused": config.load_paused(), "current": None, "problem": ""}

    @Slot(result="QVariantMap")
    def now(self):
        try:
            if client.running():
                windows = json.loads(client.call("Now"))
                for window in [windows.get("focused"), *windows.get("others", [])]:
                    if window:
                        window["shownTitle"] = titles.without_app(window["title"], window["app"])
                return windows
        except client.Unavailable:
            pass
        return {"focused": None, "others": []}

    @Slot(bool)
    def setPaused(self, paused):
        try:
            if client.running():
                client.call("SetPaused", paused)
                return
        except client.Unavailable:
            pass
        config.save_paused(paused)

    @Slot()
    def startRecorder(self):
        client.start_recorder()

    # History

    @Slot("QVariant", result="QVariantList")
    def periods(self, expanded):
        return history.periods(paths.data_dir(), self._today(), set(_plain(expanded) or []))

    @Slot(str, str, result="QVariantMap")
    def loadHistory(self, key, search):
        self._update_colors()
        today = self._today()
        rows = history.load(paths.data_dir(), key, today, search)
        summary = history.summarize(rows, search)
        self._timeline.set_rows(rows, config.load()["dayStart"], self._twelve())
        self._totals.set_apps(summary["apps"])
        days = history.period_days(paths.data_dir(), key, today)
        single = key in ("today", "yesterday") or key.startswith("day:")
        result = {"count": len(rows), "total": history.format_duration(summary["total"]),
                  "idle": history.format_duration(summary["idle"]), "totalSeconds": summary["total"],
                  "away": history.format_duration(summary["away"]), "awaySeconds": summary["away"],
                  "apps": sum(1 for a in summary["apps"] if a["focused"] and a["app"] != DESKTOP),
                  "single": single, "legend": self._legend(summary["apps"]),
                  "picture": self._day_picture(rows, days[0]) if single and days else self._day_picture([], today),
                  "chart": {"days": [], "highest": 0} if single else self._chart(key, search)}
        return result

    @Slot(result="QVariantMap")
    def rangeDefaults(self):
        """The dates a custom range starts with: the last 7 days."""
        today = self._today()
        return {"from": (today - timedelta(days=6)).isoformat(), "to": today.isoformat()}

    @Slot(str, str, result="QVariantMap")
    def customRange(self, first, last):
        """The period between two dates written as YYYY-MM-DD."""
        start, end = history.parse_date(first), history.parse_date(last)
        if start is None or end is None:
            return {"ok": False, "message": "Enter both dates as YYYY-MM-DD."}
        if start > end:
            return {"ok": False, "message": "From must not be after To."}
        if start == end:
            return {"ok": True, "key": history.range_key(start, end), "label": history.day_label(start), "message": ""}
        return {"ok": True, "key": history.range_key(start, end), "label": history.range_label(start, end),
                "message": ""}

    @Slot(str, result=str)
    def exportName(self, key):
        return history.export_name(key, self._today())

    @Slot(str, str, QUrl, result="QVariantMap")
    def exportPeriod(self, key, search, destination):
        path = destination.toLocalFile()
        try:
            if not path:
                raise OSError("Choose a local file.")
            if Path(path).resolve().parent == paths.data_dir().resolve():
                raise OSError("Choose a folder other than the data location.")
            count = history.export(history.load(paths.data_dir(), key, self._today(), search), path)
        except OSError as error:
            return {"ok": False, "message": f"Export failed. {error}"}
        return {"ok": True, "message": f"Exported {count} rows to {path}"}

    @Slot(str, result="QVariantMap")
    def deletePeriod(self, key):
        days = [d.isoformat() for d in history.period_days(paths.data_dir(), key, self._today())]
        try:
            if client.running():
                removed = client.call("DeleteDays", json.dumps(days), timeout=30000)
            else:
                removed = store.delete_days(paths.data_dir(),
                                            [d for d in store.list_days(paths.data_dir()) if d.isoformat() in days])
        except (client.Unavailable, OSError) as error:
            return {"ok": False, "message": f"Delete failed. {error}"}
        marks.prune(paths.data_dir())
        return {"ok": True, "message": f"Deleted records for {removed} {'day' if removed == 1 else 'days'}"}

    # Marks

    def _marks_changed(self):
        """Tells the recorder, so that the widget and reminders use the new marks."""
        try:
            if client.running():
                client.call("Reload")
        except client.Unavailable:
            pass

    @Slot(int, int, str, result="QVariantMap")
    def addMark(self, start, end, kind):
        """Marks a time range as present or away. The range is widened to whole minutes."""
        start -= start % 60
        end += -end % 60
        try:
            marks.add(paths.data_dir(), start, end, kind)
        except (ValueError, OSError) as error:
            return {"ok": False, "message": f"The mark was not saved. {error}"}
        self._marks_changed()
        return {"ok": True, "message": ""}

    @Slot(int, int, result=bool)
    def hasMarks(self, start, end):
        """Whether a time range touches a mark."""
        return bool(marks.around(paths.data_dir(), start, end))

    @Slot(int, int, result="QVariantMap")
    def removeMarks(self, start, end):
        """Removes every mark that touches a time range."""
        try:
            found = [marks.remove(paths.data_dir(), m.start, m.end, m.kind)
                     for m in marks.around(paths.data_dir(), start, end)]
        except OSError as error:
            return {"ok": False, "message": f"The mark was not removed. {error}"}
        self._marks_changed()
        return {"ok": bool(found), "message": "" if found else "The mark no longer exists"}

    # Times of day

    @Slot(str, result=bool)
    def twelveHours(self, setting):
        return clock.twelve(setting)

    @Slot(int, result="QVariantMap")
    def timeField(self, stamp):
        """The text and period of a time field for a moment, and the date it falls on."""
        moment = datetime.fromtimestamp(stamp)
        text, period = clock.parts(f"{moment.hour:02d}:{moment.minute:02d}", self._twelve())
        return {"text": text, "period": period, "date": moment.date().isoformat(), "day": history.day_label(moment.date())}

    @Slot(str, bool, result="QVariantMap")
    def timeParts(self, value, twelve):
        text, period = clock.parts(value, twelve)
        return {"text": text, "period": period}

    @Slot(str, str, result=str)
    def parseTime(self, text, period):
        return clock.parse(text, period) or ""

    @Slot(float, str, str, str, result=float)
    def momentNear(self, anchor, date, text, period):
        """The moment a typed time means on a date, or -1. `anchor` is a moment on that date."""
        value = clock.parse(text, period)
        day = history.parse_date(date) if date else datetime.fromtimestamp(anchor).date()
        if value is None or day is None:
            return -1
        hour, minute = (int(part) for part in value.split(":"))
        return datetime(day.year, day.month, day.day, hour, minute).timestamp()

    @Slot(int, int, str, result="QVariantMap")
    def removeMark(self, start, end, kind):
        try:
            found = marks.remove(paths.data_dir(), start, end, kind)
        except OSError as error:
            return {"ok": False, "message": f"The mark was not removed. {error}"}
        self._marks_changed()
        return {"ok": found, "message": "" if found else "The mark no longer exists"}

    @Slot(str, str, str, result="QVariantMap")
    def deleteEntry(self, stamp, app, title):
        start = int(stamp)
        try:
            if client.running():
                found = client.call("DeleteEntry", json.dumps({"start": start, "app": app, "title": title}),
                                    timeout=30000)
            else:
                day = store.find_row(paths.data_dir(), start, app, title)
                found = day is not None and store.delete_row(paths.data_dir(), day, start, app, title)
        except (client.Unavailable, OSError) as error:
            return {"ok": False, "message": f"Delete failed. {error}"}
        return {"ok": bool(found), "message": "Entry deleted" if found else "The entry no longer exists"}

    # Choosing apps and titles

    @Slot()
    def loadSuggestions(self):
        now = self.now()
        open_windows = [(w["app"], w["title"]) for w in [now.get("focused"), *now.get("others", [])] if w]
        self._known = suggestions.build(paths.data_dir(), self._today(), open_windows)

    @Slot(str, result="QVariantList")
    def suggest(self, query):
        return suggestions.suggest(self._known, query)

    def _exclusion_state(self, phrases):
        try:
            if client.running():
                return json.loads(client.call("ExclusionState", json.dumps(phrases)))
        except client.Unavailable:
            pass
        saved = config.load_state().get("matched")
        saved = saved if isinstance(saved, dict) else {}
        return {p: {"open": False, "last": saved.get(p.casefold())} for p in phrases}

    @Slot(str, result=str)
    def matchText(self, phrase):
        phrase = phrase.strip()
        if not phrase:
            return ""
        open_now = self._exclusion_state([phrase]).get(phrase, {}).get("open", False)
        return suggestions.describe_match(self._known, phrase, open_now)

    @Slot("QVariant", result="QVariantList")
    def exclusionState(self, phrases):
        """One entry per phrase, in order: whether it matches now and a label."""
        phrases = [str(p) for p in _plain(phrases) or []]
        state = self._exclusion_state(phrases)

        def entry(phrase):
            item = state.get(phrase, {})
            if item.get("open"):
                return {"open": True, "label": "In use now"}
            last = item.get("last")
            if not last:
                return {"open": False, "label": "Not matched yet"}
            moment = datetime.fromtimestamp(last)
            day = "" if moment.date() == datetime.now().date() else f"{moment.day} {moment:%b} "
            return {"open": False, "label": f"Last matched {day}{clock.text(moment, self._twelve())}"}

        return [entry(p) for p in phrases]

    @Slot(str, result="QVariantMap")
    def addExclusion(self, phrase):
        phrase = phrase.strip()
        values = config.load()
        if not phrase:
            return {"ok": False, "message": "Nothing to exclude"}
        if any(phrase.casefold() == existing.casefold() for existing in values["excluded"]):
            return {"ok": True, "message": f"Already in Excluded titles: {phrase}"}
        values["excluded"].append(phrase)
        result = self.saveSettings(values)
        if not result["ok"]:
            return result
        return {"ok": True, "message": f"Added to Excluded titles: {phrase}. Applies to new records."}

    # Settings

    @Slot(result="QVariantMap")
    def settings(self):
        return config.load()

    @Slot("QVariant", result="QVariantMap")
    def saveSettings(self, values):
        values = _plain(values)
        try:
            if client.running():
                client.call("SetSettings", json.dumps(values))
            else:
                config.save(values)
        except (client.Unavailable, OSError) as error:
            return {"ok": False, "message": f"Settings were not saved. {error}"}
        return {"ok": True, "message": ""}

    @Slot(str, result=bool)
    def isTime(self, text):
        return config.is_time(text)

    @Slot(result=bool)
    def startWithPc(self):
        return integration.autostart_enabled()

    @Slot(result=bool)
    def widgetEnabled(self):
        return integration.widget_enabled()

    def _switch(self, action, enabled):
        try:
            action(enabled)
        except (integration.IntegrationError, OSError) as error:
            return {"ok": False, "message": str(error)}
        return {"ok": True, "message": ""}

    @Slot(bool, result="QVariantMap")
    def setStartWithPc(self, enabled):
        return self._switch(integration.set_autostart, enabled)

    @Slot(bool, result="QVariantMap")
    def setWidget(self, enabled):
        return self._switch(integration.set_widget, enabled)

    @Slot()
    def openDataFolder(self):
        paths.ensure_private(paths.data_dir())
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.data_dir())))


@ClassInfo(**{"D-Bus Interface": APP_SERVICE})
class SingleInstance(QObject):
    """Raises the open window when the program is started again."""

    def __init__(self, window, layout=""):
        super().__init__()
        self.window = window
        self.layout = layout  # The layout this window was started with.

    @Slot(str)
    def Activate(self, token):
        if token:
            os.environ["XDG_ACTIVATION_TOKEN"] = token
        self.window.show()
        self.window.raise_()
        self.window.requestActivate()

    @Slot()
    def Restart(self):
        restart()

    @Slot(result=str)
    def Layout(self):
        return self.layout


def restart():
    """Starts the program again in the same process, so the saved layout applies."""
    QTimer.singleShot(150, lambda: os.execv(sys.executable, sys.orig_argv))


def _activate_running_instance():
    bus = QDBusConnection.sessionBus()
    if bus.registerService(APP_SERVICE):
        return False
    message = QDBusMessage.createMethodCall(APP_SERVICE, APP_PATH, APP_SERVICE, "Activate")
    message.setArguments([os.environ.get("XDG_ACTIVATION_TOKEN", "")])
    bus.call(message, QDBus.CallMode.Block, 3000)
    return True


def _restart_outdated_recorder():
    try:
        if client.running() and json.loads(client.call("Status")).get("version") != VERSION:
            client.call("Quit")
            for _ in range(50):
                if not client.running():
                    break
                time.sleep(0.1)
    except (client.Unavailable, ValueError):
        pass


def create(application):
    """Builds the window. Returns the QML engine and backend."""
    engine = QQmlApplicationEngine()
    backend = Backend(engine)
    appearance = Appearance(application, engine)
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("appearance", appearance)
    engine.load(QUrl.fromLocalFile(str(QML / appearance.design / "Main.qml")))
    if engine.rootObjects():
        engine.rootObjects()[0].installEventFilter(appearance)
        appearance.apply()  # After loading, so the saved size applies once.
    return engine, backend


def configure(application):
    application.setApplicationName(DESKTOP_ID)
    application.setApplicationDisplayName(APP_NAME)
    application.setApplicationVersion(VERSION)
    application.setDesktopFileName(DESKTOP_ID)
    application.setWindowIcon(QIcon(str(Path(__file__).parent / "icon.svg")))
    if not os.environ.get("QT_QUICK_CONTROLS_STYLE"):
        # Layout A uses the controls of the desktop. B and C draw their own.
        QQuickStyle.setStyle("org.kde.desktop" if saved_design() == "a" else "Basic")


def run():
    application = QApplication(sys.argv[:1])
    configure(application)
    if _activate_running_instance():
        return 0
    try:
        integration.refresh()
    except OSError as error:
        print(error, file=sys.stderr)
    _restart_outdated_recorder()
    client.start_recorder()
    engine, backend = create(application)
    if not engine.rootObjects():
        return 1
    engine.rootContext().contextProperty("appearance").restartRequested.connect(restart)
    instance = SingleInstance(engine.rootObjects()[0], engine.rootContext().contextProperty("appearance").design)
    QDBusConnection.sessionBus().registerObject(APP_PATH, instance, QDBusConnection.RegisterOption.ExportAllSlots)
    result = application.exec()
    # QML must be torn down before the backend it refers to.
    del engine
    return result
