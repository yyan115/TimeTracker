"""What the program puts on the desktop, and how its parts reach the recorder.

The switches "Launch at login" and "Desktop widget" add their entries, and while either
is on an application menu entry is present. With both off, nothing remains outside the
program's own file, settings and records.
"""
import hashlib
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from PySide6.QtCore import SLOT, QEventLoop, QObject, QTimer, Slot
from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage

from . import (APP_NAME, APP_ID, RECORDER_PATH, RECORDER_SERVICE, WIDGET_ID, config)

# Requests to the recorder, and starting it

# How long the recorder is given to answer. Deleting rewrites files and takes longer.
CALL_MILLISECONDS = 5000
DELETE_MILLISECONDS = 30000


PORTAL = "org.freedesktop.portal.Desktop"
PORTAL_MILLISECONDS = 60000  # The desktop may ask the user first.


class Unavailable(Exception):
    pass


def call(method, *arguments, timeout=CALL_MILLISECONDS):
    message = QDBusMessage.createMethodCall(RECORDER_SERVICE, RECORDER_PATH, RECORDER_SERVICE, method)
    message.setArguments(list(arguments))
    reply = QDBusConnection.sessionBus().call(message, QDBus.CallMode.Block, timeout)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        raise Unavailable(reply.errorMessage())
    values = reply.arguments()
    return values[0] if values else None


def running():
    bus = QDBusConnection.sessionBus()
    return bus.isConnected() and bus.interface().isServiceRegistered(RECORDER_SERVICE).value()


def launcher():
    """The command that starts this program."""
    appimage = os.environ.get("APPIMAGE")
    if appimage and not config.in_flatpak():
        return [appimage]
    return [sys.executable, str(Path(__file__).resolve().parents[1] / "main.py")]


def recorder_command():
    return launcher() + ["recorder"]


def start_recorder():
    command = recorder_command()
    if running():
        return
    # A separate session keeps the recorder running after the app closes.
    subprocess.Popen(command, start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd="/")


# Switches and the widget

PACKAGE = Path(__file__).parent
WIDGET_SIZE = (360, 300)
MARGIN = 24


class IntegrationError(Exception):
    pass


def autostart_file():
    return config.config_home() / "autostart" / f"{APP_ID}.desktop"


def menu_file():
    return config.data_home() / "applications" / f"{APP_ID}.desktop"


def icon_file():
    return config.data_home() / "icons" / "hicolor" / "scalable" / "apps" / f"{APP_ID}.svg"


def widget_dir():
    return config.data_home() / "plasma" / "plasmoids" / WIDGET_ID


def exec_value(arguments):
    """Quotes a command for the Exec key of a desktop entry."""
    def quote(argument):
        for character in ('\\', '"', '`', '$'):
            argument = argument.replace(character, "\\" + character)
        return '"' + argument.replace("%", "%%") + '"'
    # Backslashes are escaped once more by the desktop entry string rules.
    return " ".join(quote(a) for a in arguments).replace("\\", "\\\\")


def _entry(name, arguments, extra=""):
    return ("[Desktop Entry]\nType=Application\n"
            f"Name={name}\nExec={exec_value(arguments)}\nIcon={APP_ID}\nTerminal=false\n{extra}")


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        config.write_atomic(path, text, mode=0o644)


def _autostart_text():
    return _entry(f"{APP_NAME} recorder", launcher() + ["recorder"])


def _menu_text():
    return _entry(APP_NAME, launcher(), "Categories=Utility;\nComment=Records the windows you use\n"
                                              f"StartupWMClass={APP_ID}\n")


# What the portal last did for this process.
_granted = {}


def autostart_enabled():
    # A Flatpak sees the autostart folder only if it was there when the program started.
    if config.in_flatpak() and not autostart_file().parent.is_dir():
        return _granted.get("autostart", False)
    return autostart_file().exists()


_requests = itertools.count()  # Each request to the portal has a name of its own.


class _PortalAnswer(QObject):
    """Waits for the portal's answer to one request."""

    def __init__(self):
        super().__init__()
        self.code, self.results = None, {}
        self.loop = QEventLoop()

    @Slot("uint", "QVariantMap")
    def response(self, code, results):
        self.code, self.results = code, results
        self.loop.quit()


def _request_autostart(enabled):
    """Asks the desktop to start the recorder at login, or to stop doing so. A Flatpak
    has no other way to the autostart folder.
    """
    bus = QDBusConnection.sessionBus()
    token = f"autostart{os.getpid()}_{next(_requests)}"
    sender = bus.baseService().lstrip(":").replace(".", "_")
    answer = _PortalAnswer()
    bus.connect(PORTAL, f"/org/freedesktop/portal/desktop/request/{sender}/{token}",
                "org.freedesktop.portal.Request", "Response", answer, SLOT("response(uint,QVariantMap)"))
    message = QDBusMessage.createMethodCall(PORTAL, "/org/freedesktop/portal/desktop",
                                            "org.freedesktop.portal.Background", "RequestBackground")
    message.setArguments(["", {"handle_token": token, "reason": "Records the windows you use after login.",
                               "autostart": enabled, "commandline": ["time-tracker", "recorder"]}])
    reply = bus.call(message, QDBus.CallMode.Block, CALL_MILLISECONDS)
    if reply.type() != QDBusMessage.MessageType.ErrorMessage:
        QTimer.singleShot(PORTAL_MILLISECONDS, answer.loop.quit)
        if answer.code is None:
            answer.loop.exec()
    if answer.code != 0 or bool(answer.results.get("autostart")) != enabled:
        raise IntegrationError("The desktop did not change Launch at login.")
    _granted["autostart"] = enabled


def set_autostart(enabled):
    if config.in_flatpak():
        _request_autostart(enabled)
    elif enabled:
        _write(autostart_file(), _autostart_text())
    else:
        autostart_file().unlink(missing_ok=True)
    sync_menu()


def sync_menu():
    if config.in_flatpak():
        return  # The Flatpak installs the menu entry and icon itself.
    if autostart_enabled() or widget_dir().exists():
        icon_file().parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PACKAGE / "icon.svg", icon_file())
        _write(menu_file(), _menu_text())
    else:
        menu_file().unlink(missing_ok=True)
        icon_file().unlink(missing_ok=True)


# Plasma

def plasma(script):
    """Runs a Plasma desktop scripting snippet and returns what it prints."""
    message = QDBusMessage.createMethodCall("org.kde.plasmashell", "/PlasmaShell",
                                            "org.kde.PlasmaShell", "evaluateScript")
    message.setArguments([script])
    reply = QDBusConnection.sessionBus().call(message, QDBus.CallMode.Block, 15000)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        raise IntegrationError(f"The Plasma desktop did not respond: {reply.errorMessage()}")
    values = reply.arguments()
    return str(values[0]).strip() if values else ""


_FIND = ("var found = []; desktops().concat(panels()).forEach(function (c) { "
         f"found = found.concat(c.widgets({json.dumps(WIDGET_ID)})); }});")


def widget_count():
    answer = plasma(_FIND + " print(found.length);")
    try:
        return int(answer)
    except ValueError:
        raise IntegrationError(f"Unexpected answer from Plasma: {answer}") from None


def widget_enabled():
    if not widget_dir().exists():
        return False
    try:
        return widget_count() > 0
    except IntegrationError:
        return True


def widget_files():
    """The files of the widget package as they are installed, with their content.

    Plasma keeps the compiled form of a widget file in memory under its name, and
    shows that copy again after the file is replaced. The widget is therefore
    installed as a file named after its content, and the file `screen` holds that
    name. The entry file `main.qml` never changes, so no old copy of it is kept.
    """
    source = PACKAGE / "widget"
    files = {path.relative_to(source).as_posix(): path.read_bytes()
             for path in sorted(source.rglob("*")) if path.is_file() and "__pycache__" not in path.parts}
    content = files.pop("contents/ui/screen.qml")
    named = f"screen-{hashlib.sha256(content).hexdigest()[:10]}.qml"
    files[f"contents/ui/{named}"] = content
    files["contents/ui/screen"] = named.encode()
    return files


def _install_widget_files():
    target = widget_dir()
    if target.exists():
        shutil.rmtree(target)
    for name, content in widget_files().items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        path.chmod(0o644)
    for folder in [target, *(p for p in target.rglob("*") if p.is_dir())]:
        folder.chmod(0o755)


def _widget_files_current():
    return all((widget_dir() / name).is_file() and (widget_dir() / name).read_bytes() == content
               for name, content in widget_files().items())


def _place_widget():
    """Adds the widget at the top right of the rightmost screen."""
    width, height = WIDGET_SIZE
    answer = plasma(f"""
        var best = null, edge = -1;
        desktops().forEach(function (d) {{
            if (d.screen < 0) return;
            var g = screenGeometry(d.screen);
            if (g.x + g.width > edge) {{ edge = g.x + g.width; best = d; }}
        }});
        if (!best) {{ print("none"); }} else {{
            var screen = screenGeometry(best.screen);
            best.addWidget({json.dumps(WIDGET_ID)}, screen.width - {width + MARGIN}, {MARGIN}, {width}, {height});
            print(best.screen);
        }}
    """)
    if answer == "none" or not answer.lstrip("-").isdigit():
        reason = "" if answer == "none" else f" {answer}"
        raise IntegrationError(f"No desktop accepted the widget.{reason}")


def set_widget(enabled):
    if enabled:
        present = widget_count()  # Fails here, before any change, without Plasma.
        _install_widget_files()
        try:
            if not present:
                _place_widget()
                if not widget_count():
                    raise IntegrationError("Plasma did not add the widget.")
        except IntegrationError:
            shutil.rmtree(widget_dir(), ignore_errors=True)
            sync_menu()
            raise
    elif widget_dir().exists():
        plasma(_FIND + " found.forEach(function (w) { w.remove(); });")
        shutil.rmtree(widget_dir())
    sync_menu()


def _removed_by_hand():
    """Whether the widget was deleted from the desktop, leaving its files."""
    try:
        return widget_count() == 0
    except IntegrationError:
        return False


def refresh():
    """Updates existing entries after the program file moves or changes."""
    if autostart_enabled() and not config.in_flatpak():
        _write(autostart_file(), _autostart_text())
    removed = widget_dir().exists() and _removed_by_hand()
    if removed:
        shutil.rmtree(widget_dir())
    elif widget_dir().exists() and not _widget_files_current():
        _install_widget_files()
    if removed or autostart_enabled() or widget_dir().exists():
        sync_menu()
