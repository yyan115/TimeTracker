"""The application window, the backend its QML uses, and its theme and text size.
"""
import configparser
import contextlib
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sys
import time

from PySide6.QtCore import (ClassInfo, Property, QAbstractListModel, QByteArray, QEvent, QModelIndex, QObject, Qt, QUrl,
                            QSize, Signal, Slot)
from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage
from PySide6.QtGui import (QColor, QDesktopServices, QFont, QFontInfo, QFontMetrics, QGuiApplication, QIcon, QPainter,
                           QPalette)
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from . import APP_NAME, APP_PATH, APP_SERVICE, APP_ID, STATE_LABELS, VERSION, config, history, integration, store
from .apps import AppIcons, Tiles, data_dirs, update_colors
from .engine import DESKTOP, without_app

# Theme and text size of the window. The desktop widget follows the desktop.

THEMES = ("system", "light", "dark")
SCHEMES = {name: Path(f"/usr/share/color-schemes/Breeze{name.title()}.colors") for name in ("light", "dark")}
ZOOM_LEVELS = (0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0)
DARK_LIGHTNESS = 128  # A window color with less lightness than this belongs to a dark scheme.
SCHEME_PROPERTY = "KDE_COLOR_SCHEME_PATH"  # Read by KDE's styles and icons.


def palette_from(path):
    """A Qt palette from a KDE color scheme file, or None if it cannot be read."""
    parser = configparser.RawConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    try:
        if not parser.read(path, encoding="utf-8"):
            return None

        def colour(group, name):
            return QColor(*(int(part) for part in parser[f"Colors:{group}"][name].split(",")[:3]))

        roles = {
            QPalette.ColorRole.Window: colour("Window", "BackgroundNormal"),
            QPalette.ColorRole.WindowText: colour("Window", "ForegroundNormal"),
            QPalette.ColorRole.Base: colour("View", "BackgroundNormal"),
            QPalette.ColorRole.AlternateBase: colour("View", "BackgroundAlternate"),
            QPalette.ColorRole.Text: colour("View", "ForegroundNormal"),
            QPalette.ColorRole.PlaceholderText: colour("View", "ForegroundInactive"),
            QPalette.ColorRole.Link: colour("View", "ForegroundLink"),
            QPalette.ColorRole.LinkVisited: colour("View", "ForegroundVisited"),
            QPalette.ColorRole.Button: colour("Button", "BackgroundNormal"),
            QPalette.ColorRole.ButtonText: colour("Button", "ForegroundNormal"),
            QPalette.ColorRole.Highlight: colour("Selection", "BackgroundNormal"),
            QPalette.ColorRole.HighlightedText: colour("Selection", "ForegroundNormal"),
            QPalette.ColorRole.ToolTipBase: colour("Tooltip", "BackgroundNormal"),
            QPalette.ColorRole.ToolTipText: colour("Tooltip", "ForegroundNormal"),
        }
    except (KeyError, ValueError, OSError, configparser.Error):
        return None
    palette = QPalette()
    for role, value in roles.items():
        palette.setColor(role, value)
    window = roles[QPalette.ColorRole.Window]
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        text = roles[role]
        faded = QColor(*((a + b) // 2 for a, b in zip(text.getRgb()[:3], window.getRgb()[:3], strict=True)))
        palette.setColor(QPalette.ColorGroup.Disabled, role, faded)
    return palette


def nearest_level(zoom):
    return min(ZOOM_LEVELS, key=lambda level: abs(level - zoom))


def _window_file():
    return config.config_dir() / "window.json"


def _saved_window():
    try:
        saved = json.loads(_window_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


class Appearance(QObject):
    changed = Signal()

    def __init__(self, application, parent=None):
        super().__init__(parent)
        self.application = application
        self.base_font = QFont(application.font())
        if self.base_font.pixelSize() > 0:  # A font given in pixels cannot be zoomed by its points.
            self.base_font.setPointSizeF(QFontInfo(self.base_font).pointSizeF())
        self._theme, self._zoom = "system", 1.0
        try:
            saved = _saved_window()
            if saved.get("theme") in THEMES:
                self._theme = saved["theme"]
            self._zoom = nearest_level(float(saved.get("zoom", 1.0)))
        except (ValueError, TypeError):
            pass

    def _save(self):
        try:
            config.ensure_private(config.config_dir())
            config.write_atomic(_window_file(), json.dumps({"theme": self._theme, "zoom": self._zoom}) + "\n")
        except OSError:
            pass  # The choice still applies to this window.

    def apply(self):
        self._apply_theme()
        self._apply_zoom()

    def _apply_theme(self):
        palette = palette_from(SCHEMES[self._theme]) if self._theme in SCHEMES else None
        if palette is not None:
            self.application.setProperty(SCHEME_PROPERTY, str(SCHEMES[self._theme]))
            self.application.setPalette(palette)
        elif self.application.property(SCHEME_PROPERTY):
            self.application.setProperty(SCHEME_PROPERTY, None)
            self.application.setPalette(QPalette())  # Back to the desktop's colors.

    def _font(self):
        font = QFont(self.base_font)
        font.setPointSizeF(self.base_font.pointSizeF() * self._zoom)
        return font

    def _apply_zoom(self):
        self.application.setFont(self._font())
        self.changed.emit()

    # Values for QML

    @Property(str, notify=changed)
    def theme(self):
        return self._theme

    @Property(bool, notify=changed)
    def dark(self):
        """Whether the colors in use are a dark scheme."""
        return self.application.palette().color(QPalette.ColorRole.Window).lightness() < DARK_LIGHTNESS

    @Property(float, notify=changed)
    def zoom(self):
        return self._zoom

    @Property(float, notify=changed)
    def fontSize(self):
        return self._font().pointSizeF()

    @Property(int, notify=changed)
    def unit(self):
        """The line height, the measure for column widths and row heights."""
        return QFontMetrics(self._font()).height()

    @Property("QVariantList", constant=True)
    def zoomLevels(self):
        return list(ZOOM_LEVELS)

    @Slot(str)
    def setTheme(self, theme):
        if theme in THEMES and theme != self._theme:
            self._theme = theme
            self._save()
            self._apply_theme()
            self.changed.emit()

    @Slot(float)
    def setZoom(self, zoom):
        level = nearest_level(zoom)
        if level != self._zoom:
            self._zoom = level
            self._save()
            self._apply_zoom()

    def step(self, amount):
        index = ZOOM_LEVELS.index(self._zoom) + amount
        self.setZoom(ZOOM_LEVELS[max(0, min(index, len(ZOOM_LEVELS) - 1))])

    # Ctrl + plus, Ctrl + minus and Ctrl + 0

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind == QEvent.Type.ApplicationPaletteChange:
            self.changed.emit()  # The desktop's colors were changed.
        if kind != QEvent.Type.KeyPress or not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            return False
        if event.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.step(1)
        elif event.key() in (Qt.Key.Key_Minus, Qt.Key.Key_Underscore):
            self.step(-1)
        elif event.key() == Qt.Key.Key_0:
            self.setZoom(1.0)
        else:
            return False
        return True


# The window

QML = Path(__file__).parent / "qml"
ICON = Path(__file__).parent / "icon.svg"
COLOR_DAYS = 30  # Records that decide which apps get a chart color.
COLOR_SECONDS = 60.0
TODAY_APPS = 8
SHORTEST_STRIP_HOURS = 4
PRECISE_SECONDS = 300  # Stretches shorter than this name their times to the second.
MOST_TICKS = 8  # Hour labels under the day strip.
# A recorder of an older version is given this long to stop.
STOP_CHECKS = 50
STOP_CHECK_SECONDS = 0.1
ACTIVATE_MILLISECONDS = 3000  # For the window that is already open to come forward.


def _plain_look(name):
    return {"icon": "", "slot": -1}


def _clock(field, seconds=False):
    """The time of day of a row's start or end."""
    return lambda model, row: config.time_text(datetime.fromtimestamp(getattr(row, field)), model.twelve, seconds)


# What each role of the timeline shows of a row.
TIMELINE_VALUES = {
    # Rows shortly after midnight are headed by the day they are filed under.
    "day": lambda model, row: history.day_label(
        config.logical_date(datetime.fromtimestamp(row.start), model.day_start)),
    "start": _clock("start", seconds=True),
    "end": _clock("end", seconds=True),
    "app": lambda model, row: row.app,
    "title": lambda model, row: row.title,
    "shownTitle": lambda model, row: without_app(row.title, row.app),
    "duration": lambda model, row: history.format_duration(row.seconds),
    "idle": lambda model, row: history.state_of(row) != history.ACTIVE,
    "away": lambda model, row: history.state_of(row) == history.AWAY,
    # Identifies the entry when it is deleted.
    "stamp": lambda model, row: str(getattr(row, "origin", row.start)),
    "startShort": _clock("start"),
    "endShort": _clock("end"),
    # Seconds since 1970, for marking the entry.
    "startTime": lambda model, row: row.start,
    "endTime": lambda model, row: row.end,
    "icon": lambda model, row: model.decorate(row.app)["icon"],
    "slot": lambda model, row: model.decorate(row.app)["slot"],
}
# The index of a list's invisible root item.
NO_PARENT = QModelIndex()


class TimelineModel(QAbstractListModel):
    """Rows of the selected period, newest first."""

    ROLES = tuple(TIMELINE_VALUES)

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

    def rowCount(self, parent=NO_PARENT):
        return 0 if parent.isValid() else len(self.rows)

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(name.encode()) for i, name in enumerate(self.ROLES)}

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        number = role - Qt.ItemDataRole.UserRole
        if not index.isValid() or not 0 <= number < len(self.ROLES):
            return None
        return TIMELINE_VALUES[self.ROLES[number]](self, self.rows[index.row()])


class TotalsModel(QAbstractListModel):
    """Totals per app. An app can be expanded to show the time of each title."""

    ROLES = ("kind", "app", "label", "focused", "idle", "share", "expandable", "expanded", "icon", "slot")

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
                "idle": self._text(app["idle"]),
                "share": app["focused"] / self.longest, "expandable": any(t["title"] for t in app["titles"]),
                "expanded": app["app"] in self.open, **self.decorate(app["app"])}

    def _title_rows(self, app):
        def shown(title):
            return without_app(title, app["app"]) or title or "No title"

        return [{"kind": "title", "app": app["app"], "label": shown(t["title"]),
                 "focused": self._text(t["focused"]), "idle": self._text(t["idle"]),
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

    def rowCount(self, parent=NO_PARENT):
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
        self._tiles = Tiles()
        self._drawable = {}  # Whether an icon can be drawn, and when that was found.
        self._mark_history = store.MarkHistory(config.data_dir())
        self._slots = {}
        self._slots_read = None
        self._timeline = TimelineModel(self._decorate, self)
        self._totals = TotalsModel(self._decorate, self)
        self._known = {"apps": {}, "titles": {}}
        with contextlib.suppress(OSError):
            store.prune_marks(config.data_dir())  # The recorder only reads the marks.

    def _today(self):
        return config.logical_date(datetime.now(), config.load()["dayStart"])

    @Property(QObject, constant=True)
    def timeline(self):
        return self._timeline

    @Property(QObject, constant=True)
    def totals(self):
        return self._totals

    @Property(str, constant=True)
    def dataPath(self):
        return str(config.data_dir())

    @Property(str, constant=True)
    def privatePhrase(self):
        return config.PRIVATE_PHRASE

    # Limits of the settings, so that the window does not take what would be dropped.
    @Property(int, constant=True)
    def mostReminders(self):
        return config.MAX_REMINDERS

    @Property(int, constant=True)
    def longestReminder(self):
        return config.MAX_REMINDER_MINUTES

    @Property(int, constant=True)
    def longestPhrase(self):
        return config.MAX_PHRASE

    # Icons and colors of apps

    def _decorate(self, name):
        return {"icon": self.appIcon(name), "slot": self._slots.get(name, -1)}

    def _update_colors(self):
        if self._slots_read is not None and time.monotonic() - self._slots_read < COLOR_SECONDS:
            return
        today = self._today()
        used = {}
        view = history.current_view(config.data_dir())
        for day in store.list_days(config.data_dir()):
            if day > today - timedelta(days=COLOR_DAYS):
                for row in history.credited(history.pieces(config.data_dir(), day, view)):
                    used[row.app] = used.get(row.app, 0) + row.seconds
        self._slots = update_colors(sorted(used, key=lambda app: (-used[app], app.casefold())))
        self._slots_read = time.monotonic()

    @Slot(str, result=str)
    def appIcon(self, name):
        """The icon of an app as a theme name or a file path. Where there is none that
        can be drawn, "tile:N" asks for the app's first letter on color N.
        """
        icon = "user-desktop" if name == DESKTOP else self._icons.icon(name)
        if name and not (icon and self._can_draw(icon)):
            self._update_colors()  # A tile takes the app's chart color when it has one.
            return f"tile:{self._tiles.color(name, self._slots.get(name, -1))}"
        return icon

    def _can_draw(self, icon):
        """An entry can name a file that is missing, or one that a Flatpak may not read."""
        if not isinstance(QGuiApplication.instance(), QGuiApplication):
            return True  # Nothing is drawn without a screen.
        known = self._drawable.get(icon)
        if known is None or (not known[0] and time.monotonic() - known[1] > COLOR_SECONDS):
            source = QIcon(str(config.host_path(icon))) if os.path.isabs(icon) else QIcon.fromTheme(icon)
            found = not source.isNull() and not source.pixmap(QSize(32, 32), 1.0).isNull()
            known = self._drawable[icon] = (found, time.monotonic())
        return known[0]

    # Summaries for drawing

    def _day_picture(self, rows, day):
        """One day as a strip: its stretches, the hours it spans and its marks."""
        day_start = config.load()["dayStart"]
        begins = int(config.day_boundary(day, day_start).timestamp())
        stretches = history.segments(rows, begins)

        twelve = self._twelve()

        def at_time(offset, seconds=False):
            return config.time_text(datetime.fromtimestamp(begins + offset), twelve, seconds=seconds)

        result = {"segments": [], "ticks": [], "from": 0, "to": 0, "begins": begins, "marks": [], "twelve": twelve}
        if not stretches:
            return result
        hour_seconds = history.HOUR_SECONDS
        first = stretches[0]["at"] // hour_seconds
        last = -(-max(s["at"] + s["seconds"] for s in stretches) // hour_seconds)
        # A short record does not fill the strip.
        last = max(last, first + SHORTEST_STRIP_HOURS)
        step = max(1, -(-(last - first) // MOST_TICKS))
        result.update({
            "from": first * hour_seconds, "to": last * hour_seconds,
            "ticks": [{"at": hour * hour_seconds, "label": at_time(hour * hour_seconds)}
                      for hour in range(first, last + 1, step)],
            "segments": [{"at": s["at"], "seconds": s["seconds"], "app": s["app"], "input": s["input"],
                          "state": s["state"],
                          "slot": -1 if s["state"] == history.AWAY else self._slots.get(s["app"], -1),
                          "text": f"{s['app']} · {at_time(s['at'], s['seconds'] < PRECISE_SECONDS)} to "
                                  f"{at_time(s['at'] + s['seconds'], s['seconds'] < PRECISE_SECONDS)} · "
                                  f"{history.format_duration(s['seconds'])}"
                                  + (" · Idle" if s["state"] == history.IDLE else "")}
                         for s in stretches],
            "marks": self._picture_marks(begins, day, at_time),
        })
        return result

    def _twelve(self):
        return config.twelve_hours(config.load()["timeFormat"])

    def _picture_marks(self, begins, day, at_time):
        """The marks inside a day, with their place on its strip."""
        day_start = config.load()["dayStart"]
        ends = int(config.day_boundary(day + timedelta(days=1), day_start).timestamp())
        names = {"here": "I was here", "away": "I was away"}
        result = []
        for mark in store.marks_around(config.data_dir(), begins, ends):
            start, end = max(mark.start, begins), min(mark.end, ends)
            result.append({"at": start - begins, "seconds": end - start, "kind": mark.kind,
                           "start": mark.start, "end": mark.end,
                           "text": f"{names[mark.kind]} · {at_time(start - begins)} to {at_time(end - begins)}"})
        return result

    def _chart(self, key, search):
        """Focused time per day, split by app, for periods longer than a day."""
        wanted = history.chart_days(config.data_dir(), key, self._today())
        days = history.daily_totals(config.data_dir(), wanted, search)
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
            columns.append({
                "key": f"day:{day.isoformat()}", "label": f"{day:%a}", "number": str(day.day),
                "title": history.day_label(day), "total": item["total"],
                "totalText": history.format_duration(item["total"]),
                "idleText": history.format_duration(item["idle"]),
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
        rows = history.load(config.data_dir(), "today", day)
        summary = history.summarize(rows)
        used = [a for a in summary["apps"] if a["focused"] and a["app"] != DESKTOP]
        longest = max((a["focused"] for a in used), default=0) or 1
        return {
            "date": history.day_label(day), "totalSeconds": summary["total"],
            "total": history.format_duration(summary["total"]), "idle": history.format_duration(summary["idle"]),
            "away": history.format_duration(summary["away"]), "awaySeconds": summary["away"],
            "idleShown": config.load()["idleSeconds"] > 0,
            "count": len(used), "legend": self._legend(summary["apps"]),
            "apps": [{"app": a["app"], "seconds": a["focused"], "text": history.format_duration(a["focused"]),
                      "share": a["focused"] / longest, **self._decorate(a["app"])} for a in used[:TODAY_APPS]],
            "picture": self._day_picture(rows, day),
        }

    # Recorder

    @Slot(result="QVariantMap")
    def status(self):
        try:
            if integration.running():
                status = json.loads(integration.call("Status"))
                if status["current"]:
                    since = status["current"]["since"]
                    status["current"]["sinceText"] = config.time_text(datetime.fromtimestamp(since), self._twelve())
                    status["current"]["duration"] = history.format_duration(time.time() - since)
                return status
        except integration.Unavailable:
            pass
        return {"state": "stopped", "stateLabel": STATE_LABELS["stopped"], "paused": config.load_paused(),
                "current": None, "problem": ""}

    @Slot(result="QVariantMap")
    def now(self):
        try:
            if integration.running():
                windows = json.loads(integration.call("Now"))
                for window in [windows.get("focused"), *windows.get("others", [])]:
                    if window:
                        window["shownTitle"] = (without_app(window["title"], window["app"])
                                                if window.get("recorded", True) else "Not recorded")
                return windows
        except integration.Unavailable:
            pass
        return {"focused": None, "others": []}

    @Slot(bool)
    def setPaused(self, paused):
        try:
            if integration.running():
                integration.call("SetPaused", paused)
                return
        except integration.Unavailable:
            pass
        config.save_paused(paused)

    @Slot()
    def startRecorder(self):
        integration.start_recorder()

    # History

    @Slot("QVariant", result="QVariantList")
    def periods(self, expanded):
        return history.periods(config.data_dir(), self._today(), set(_plain(expanded) or []))

    @Slot(str, str, result="QVariantMap")
    def loadHistory(self, key, search):
        self._update_colors()
        today = self._today()
        rows = history.load(config.data_dir(), key, today, search)
        summary = history.summarize(rows)
        self._timeline.set_rows(rows, config.load()["dayStart"], self._twelve())
        self._totals.set_apps(summary["apps"])
        days = history.period_days(config.data_dir(), key, today)
        single = key in ("today", "yesterday") or key.startswith("day:")
        result = {"count": len(rows), "total": history.format_duration(summary["total"]),
                  "idle": history.format_duration(summary["idle"]), "totalSeconds": summary["total"],
                  "away": history.format_duration(summary["away"]), "awaySeconds": summary["away"],
                  "idleShown": config.load()["idleSeconds"] > 0,
                  "apps": sum(1 for a in summary["apps"] if a["focused"] and a["app"] != DESKTOP),
                  "single": single, "legend": self._legend(summary["apps"]),
                  "picture": self._day_picture(rows, days[0]) if single and days else self._day_picture([], today),
                  "chart": {"days": [], "highest": 0} if single else self._chart(key, search)}
        return result

    @Slot(result="QVariantMap")
    def rangeDefaults(self):
        """What the calendar starts with: the last 7 days, and the days that have records."""
        today = self._today()
        return {"from": (today - timedelta(days=6)).isoformat(), "to": today.isoformat(),
                "recorded": [day.isoformat() for day in store.list_days(config.data_dir())]}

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
            if Path(path).resolve().parent == config.data_dir().resolve():
                raise OSError("Choose a folder other than the data location.")
            count = history.export(history.load(config.data_dir(), key, self._today(), search), path)
        except OSError as error:
            return {"ok": False, "message": f"Export failed. {error}"}
        return {"ok": True, "message": f"Exported {count} {'row' if count == 1 else 'rows'} to {path}."}

    @Slot(str, result="QVariantMap")
    def deletePeriod(self, key):
        days = [d.isoformat() for d in history.period_days(config.data_dir(), key, self._today())]
        try:
            if integration.running():
                removed = integration.call("DeleteDays", json.dumps(days), timeout=30000)
            else:
                removed = store.delete_days(config.data_dir(),
                                            [d for d in store.list_days(config.data_dir()) if d.isoformat() in days])
        except (integration.Unavailable, OSError) as error:
            return {"ok": False, "message": f"Delete failed. {error}"}
        store.prune_marks(config.data_dir())
        return {"ok": True, "message": f"Deleted records for {removed} {'day' if removed == 1 else 'days'}."}

    # Marks

    def _marks_changed(self):
        """Tells the recorder, so that the widget and reminders use the new marks."""
        try:
            if integration.running():
                integration.call("Reload")
        except integration.Unavailable:
            pass

    # Moments are taken as float, because Qt's int ends in 2038.
    @Slot(float, float, str, result="QVariantMap")
    def addMark(self, start, end, kind):
        """Marks a time range as present or away."""
        start, end = int(start), int(end)
        try:
            self._mark_history.change(lambda: store.add_mark(config.data_dir(), start, end, kind), (kind, start, end))
        except (ValueError, OSError) as error:
            return {"ok": False, "message": f"The mark was not saved. {error}"}
        self._marks_changed()
        return {"ok": True, "message": ""}

    @Slot(float, float, result=bool)
    def hasMarks(self, start, end):
        """Whether a time range touches a mark."""
        return bool(store.marks_around(config.data_dir(), int(start), int(end)))

    @Slot(float, float, result="QVariantMap")
    def removeMarks(self, start, end):
        """Removes every mark that touches a time range."""
        root = config.data_dir()
        found = store.marks_around(root, int(start), int(end))
        if not found:
            return {"ok": False, "message": "The mark no longer exists."}

        def remove():
            for mark in found:
                store.remove_mark(root, mark.start, mark.end, mark.kind)

        try:
            self._mark_history.change(remove, ("remove", min(m.start for m in found), max(m.end for m in found)))
        except OSError as error:
            return {"ok": False, "message": f"The mark was not removed. {error}"}
        self._marks_changed()
        return {"ok": True, "message": ""}

    # `shown` is the period on screen. A change outside it is named, so that it is not
    # missed. One inside it shows by itself, and a message would move the page.
    @Slot(str, result="QVariantMap")
    def undoMark(self, shown):
        return self._step_marks(self._mark_history.undo, "Undone", shown)

    @Slot(str, result="QVariantMap")
    def redoMark(self, shown):
        return self._step_marks(self._mark_history.redo, "Redone", shown)

    def _step_marks(self, step, word, shown):
        try:
            change = step()
        except OSError as error:
            return {"ok": False, "message": f"The marks were not changed. {error}"}
        if change is None:
            return {"ok": False, "message": ""}
        self._marks_changed()
        kind, start, end = change
        first, last = datetime.fromtimestamp(start), datetime.fromtimestamp(end)
        twelve, seconds = self._twelve(), end - start < PRECISE_SECONDS
        day = config.logical_date(first, config.load()["dayStart"])
        if day in history.period_days(config.data_dir(), shown, self._today()):
            return {"ok": True, "message": ""}
        times = " to ".join(config.time_text(moment, twelve, seconds=seconds) for moment in (first, last))
        action = {"here": "I was here", "away": "I was away", "remove": "Remove mark"}[kind]
        return {"ok": True, "message": f"{word}: {action} on {history.day_label(day)}, {times}."}

    # Typed dates

    @Property(str, constant=True)
    def datePlaceholder(self):
        return config.date_pattern().upper()

    @Slot(str, result=str)
    def dateText(self, value):
        """A date written as YYYY-MM-DD, as it is typed on this desktop."""
        day = history.parse_date(value)
        return config.date_text(day, config.date_pattern()) if day else ""

    @Slot(str, result=str)
    def readDate(self, text):
        """A typed date as YYYY-MM-DD, or "" if it is not a date."""
        day = config.parse_date_text(text, config.date_pattern())
        return day.isoformat() if day else ""

    # Times of day

    @Slot(str, result=bool)
    def twelveHours(self, setting):
        return config.twelve_hours(setting)

    @Slot(str, bool, result="QVariantMap")
    def timeParts(self, value, twelve):
        text, period = config.time_parts(value, twelve)
        return {"text": text, "period": period}

    @Slot(str, str, result=str)
    def parseTime(self, text, period):
        return config.parse_time(text, period) or ""

    @Slot(str, str, str, result="QVariantMap")
    def deleteEntry(self, stamp, app, title):
        start = int(stamp)
        try:
            if integration.running():
                found = integration.call("DeleteEntry", json.dumps({"start": start, "app": app, "title": title}),
                                    timeout=integration.DELETE_MILLISECONDS)
            else:
                day = store.find_row(config.data_dir(), start, app, title)
                found = day is not None and store.delete_row(config.data_dir(), day, start, app, title)
        except (integration.Unavailable, OSError) as error:
            return {"ok": False, "message": f"Delete failed. {error}"}
        return {"ok": bool(found), "message": "Entry deleted." if found else "The entry no longer exists."}

    # Choosing apps and titles

    @Slot()
    def loadSuggestions(self):
        now = self.now()
        open_windows = [(w["app"], w["title"]) for w in [now.get("focused"), *now.get("others", [])] if w]
        self._known = history.known_choices(config.data_dir(), self._today(), open_windows)

    @Slot(str, result="QVariantList")
    def suggest(self, query):
        return history.suggest(self._known, query)

    def _exclusion_state(self, phrases):
        try:
            if integration.running():
                return json.loads(integration.call("ExclusionState", json.dumps(phrases)))
        except integration.Unavailable:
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
        return history.describe_match(self._known, phrase, open_now)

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
            return {"open": False, "label": f"Last matched {day}{config.time_text(moment, self._twelve())}"}

        return [entry(p) for p in phrases]

    @Slot(str, result="QVariantMap")
    def addExclusion(self, phrase):
        phrase = phrase.strip()
        values = config.load()
        if not phrase:
            return {"ok": False, "message": "Nothing to exclude."}
        if any(phrase.casefold() == existing.casefold() for existing in values["excluded"]):
            return {"ok": True, "message": f"Already in Excluded apps and titles: {phrase}."}
        values["excluded"].append(phrase)
        result = self.saveSettings(values)
        if not result["ok"]:
            return result
        return {"ok": True, "message": f"Added to Excluded apps and titles: {phrase}. Applies to new records."}

    # Settings

    @Slot(result="QVariantMap")
    def settings(self):
        return config.load()

    @Slot("QVariant", result="QVariantMap")
    def saveSettings(self, values):
        values = _plain(values)
        try:
            if integration.running():
                integration.call("SetSettings", json.dumps(values))
            else:
                config.save(values)
        except (integration.Unavailable, OSError) as error:
            return {"ok": False, "message": f"Settings were not saved. {error}"}
        return {"ok": True, "message": ""}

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
        config.ensure_private(config.data_dir())
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(config.data_dir())))


@ClassInfo(**{"D-Bus Interface": APP_SERVICE})
class SingleInstance(QObject):
    """Raises the open window when the program is started again."""

    def __init__(self, window):
        super().__init__()
        self.window = window

    @Slot(str)
    def Activate(self, token):
        if token:
            os.environ["XDG_ACTIVATION_TOKEN"] = token
        self.window.show()
        self.window.raise_()
        self.window.requestActivate()


def _activate_running_instance():
    bus = QDBusConnection.sessionBus()
    if bus.registerService(APP_SERVICE):
        return False
    message = QDBusMessage.createMethodCall(APP_SERVICE, APP_PATH, APP_SERVICE, "Activate")
    message.setArguments([os.environ.get("XDG_ACTIVATION_TOKEN", "")])
    bus.call(message, QDBus.CallMode.Block, ACTIVATE_MILLISECONDS)
    return True


def _restart_outdated_recorder():
    try:
        if integration.running() and json.loads(integration.call("Status")).get("version") != VERSION:
            integration.call("Quit")
            for _ in range(STOP_CHECKS):
                if not integration.running():
                    break
                time.sleep(STOP_CHECK_SECONDS)
    except (integration.Unavailable, ValueError):
        pass


class IconProvider(QQuickImageProvider):
    """Icons of the icon theme for the window. A symbol is drawn in the color asked for."""

    # For an app whose desktop entry names no icon that exists.
    FALLBACK = "application-x-executable"
    # Used where the window does not say how large it wants the icon.
    DEFAULT_SIZE = 32

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Pixmap)

    def requestPixmap(self, identifier, size, requested):
        """`identifier` is an icon name or a file path, with the color of a symbol after a "?"."""
        name, _, color = identifier.partition("?")
        if os.path.isabs(name):
            icon = QIcon(str(config.host_path(name)))
        else:
            icon = QIcon.fromTheme(name, QIcon.fromTheme(self.FALLBACK))
        edge = max(requested.width(), requested.height())
        edge = edge if edge > 0 else self.DEFAULT_SIZE
        pixmap = icon.pixmap(QSize(edge, edge), 1.0)  # The window asks in pixels of the screen.
        if color and not pixmap.isNull():
            painter = QPainter(pixmap)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            painter.fillRect(pixmap.rect(), QColor("#" + color))
            painter.end()
        return pixmap


def new_application():
    """The application, with the desktop's own file dialog through the XDG portal."""
    os.environ["QT_QPA_PLATFORMTHEME"] = "xdgdesktopportal"
    application = QApplication(sys.argv[:1])
    del os.environ["QT_QPA_PLATFORMTHEME"]  # Programs started from the window choose their own.
    config.english_dates()
    if config.in_flatpak():
        _add_host_icons()
    return application


def _add_host_icons():
    """The icons of installed programs, which a Flatpak has under other names."""
    folders = data_dirs()
    QIcon.setThemeSearchPaths(QIcon.themeSearchPaths() + [str(folder / "icons") for folder in folders])
    QIcon.setFallbackSearchPaths(QIcon.fallbackSearchPaths() + [str(folder / "pixmaps") for folder in folders])


def create(application):
    """Builds the window. Returns the QML engine and backend."""
    engine = QQmlApplicationEngine()
    engine.addImageProvider("icon", IconProvider())
    backend = Backend(engine)
    appearance = Appearance(application, engine)
    engine.setInitialProperties({"backend": backend, "appearance": appearance})
    engine.load(QUrl.fromLocalFile(str(QML / "Main.qml")))
    if engine.rootObjects():
        engine.rootObjects()[0].installEventFilter(appearance)
        appearance.apply()  # After loading, so the saved size applies once.
    return engine, backend


def configure(application):
    application.setApplicationName(APP_ID)
    application.setApplicationDisplayName(APP_NAME)
    application.setApplicationVersion(VERSION)
    application.setDesktopFileName(APP_ID)
    application.setWindowIcon(QIcon(str(Path(__file__).parent / "icon.svg")))
    QQuickStyle.setStyle("Basic")  # The window draws its own controls.


def run():
    application = new_application()
    configure(application)
    if not QDBusConnection.sessionBus().isConnected():
        print("The session bus is unavailable.", file=sys.stderr)
        return 1
    if _activate_running_instance():
        return 0
    try:
        integration.refresh()
    except OSError as error:
        print(error, file=sys.stderr)
    _restart_outdated_recorder()
    integration.start_recorder()
    engine, backend = create(application)
    if not engine.rootObjects():
        return 1
    instance = SingleInstance(engine.rootObjects()[0])
    QDBusConnection.sessionBus().registerObject(APP_PATH, instance, QDBusConnection.RegisterOption.ExportAllSlots)
    result = application.exec()
    # QML must be torn down before the backend it refers to.
    del engine
    return result
