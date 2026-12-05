"""The application window and the backend its QML uses."""
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import time

from PySide6.QtCore import (ClassInfo, Property, QAbstractListModel, QByteArray, QModelIndex, QObject, Qt, QUrl,
                            Signal, Slot)
from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from . import (APP_NAME, APP_PATH, APP_SERVICE, DESKTOP_ID, VERSION, client, config, history, integration, paths,
               schedule, store)

QML = Path(__file__).parent / "qml"


class TimelineModel(QAbstractListModel):
    """Rows of the selected period, newest first."""

    ROLES = ("day", "start", "end", "app", "title", "duration", "noInput", "also")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.day_start = "04:00"

    def set_rows(self, rows, day_start):
        self.beginResetModel()
        self.rows = list(reversed(rows))
        self.day_start = day_start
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
            return datetime.fromtimestamp(getattr(row, name)).strftime("%H:%M:%S")
        if name == "duration":
            return history.format_duration(row.seconds)
        if name == "noInput":
            return not row.input
        if name == "also":
            return ", ".join(row.also)
        return getattr(row, name)


def _plain(value):
    """Converts a value received from QML to Python types."""
    return value.toVariant() if hasattr(value, "toVariant") else value


class Backend(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._timeline = TimelineModel(self)

    def _today(self):
        return schedule.logical_date(datetime.now(), config.load()["dayStart"])

    @Property(QObject, constant=True)
    def timeline(self):
        return self._timeline

    @Property(str, constant=True)
    def dataPath(self):
        return str(paths.data_dir())

    # Recorder

    @Slot(result="QVariantMap")
    def status(self):
        try:
            if client.running():
                status = json.loads(client.call("Status"))
                if status["current"]:
                    since = status["current"]["since"]
                    status["current"]["sinceText"] = datetime.fromtimestamp(since).strftime("%H:%M")
                    status["current"]["duration"] = history.format_duration(time.time() - since)
                return status
        except client.Unavailable:
            pass
        return {"state": "stopped", "paused": config.load_paused(), "current": None, "problem": ""}

    @Slot(result="QVariantMap")
    def now(self):
        try:
            if client.running():
                return json.loads(client.call("Now"))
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
        rows = history.load(paths.data_dir(), key, self._today(), search)
        summary = history.summarize(rows, search)
        self._timeline.set_rows(rows, config.load()["dayStart"])
        longest = max((a["focused"] for a in summary["apps"]), default=0) or 1

        def text(seconds):
            return history.format_duration(seconds) if seconds else ""

        return {
            "count": len(rows),
            "total": history.format_duration(summary["total"]),
            "noInput": history.format_duration(summary["noInput"]),
            "apps": [{"app": a["app"], "focused": text(a["focused"]),
                      "noInput": text(a["noInput"]), "background": text(a["background"]),
                      "share": a["focused"] / longest} for a in summary["apps"]],
        }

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
        return {"ok": True, "message": f"Deleted records for {removed} {'day' if removed == 1 else 'days'}"}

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
    engine.rootContext().setContextProperty("backend", backend)
    engine.load(QUrl.fromLocalFile(str(QML / "Main.qml")))
    return engine, backend


def configure(application):
    application.setApplicationName(DESKTOP_ID)
    application.setApplicationDisplayName(APP_NAME)
    application.setApplicationVersion(VERSION)
    application.setDesktopFileName(DESKTOP_ID)
    application.setWindowIcon(QIcon(str(Path(__file__).parent / "icon.svg")))
    if not os.environ.get("QT_QUICK_CONTROLS_STYLE"):
        QQuickStyle.setStyle("org.kde.desktop")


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
    instance = SingleInstance(engine.rootObjects()[0])
    QDBusConnection.sessionBus().registerObject(APP_PATH, instance, QDBusConnection.RegisterOption.ExportAllSlots)
    result = application.exec()
    # QML must be torn down before the backend it refers to.
    del engine
    return result
