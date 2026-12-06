"""Helpers for scenarios running inside the hidden desktop."""
from datetime import date, datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from PySide6.QtCore import ClassInfo, QCoreApplication, QObject, Slot
from PySide6.QtDBus import QDBusConnection

ROOT = Path(os.environ["AL_ROOT"])
OUT = Path(os.environ["AL_OUT"])
BASE = Path(os.environ["AL_BASE"])
sys.path.insert(0, str(ROOT / "src"))

from activitylog import client, config, paths, schedule, store, wayland  # noqa: E402

APPIMAGE = Path.home() / "AppImages" / "activity-log.appimage"
application = QCoreApplication.instance() or QCoreApplication([])
failures = []
passes = []


def check(name, condition, detail=""):
    (passes if condition else failures).append(name)
    print(f"{'PASS' if condition else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    return bool(condition)


def finish():
    print(f"\n{len(passes)} passed, {len(failures)} failed")
    sys.exit(1 if failures else 0)


def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        application.processEvents()
        time.sleep(0.02)


def wait_for(predicate, timeout=20, interval=0.2):
    end = time.monotonic() + timeout
    while True:
        value = predicate()
        if value or time.monotonic() > end:
            return value
        pump(interval)


# Program under test

def install_appimage():
    APPIMAGE.parent.mkdir(parents=True, exist_ok=True)
    APPIMAGE.write_bytes((ROOT / "build" / "activity-log.appimage").read_bytes())
    APPIMAGE.chmod(0o755)


def run_appimage(*arguments, **environment):
    return subprocess.Popen([str(APPIMAGE), *arguments], env={**os.environ, **environment},
                            stdout=open(OUT / "program.log", "ab"), stderr=subprocess.STDOUT)


def start_recorder(**environment):
    process = run_appimage("recorder", **environment)
    wait_for(client.running)
    wait_for(lambda: status()["state"] != "waiting")
    return process


def stop_recorder():
    if client.running():
        client.call("Quit")
    wait_for(lambda: not client.running())


def status():
    return json.loads(client.call("Status"))


def recorder_pid():
    """The process of the recorder inside this hidden desktop.

    It is asked of the private session bus. A search by process name would also
    find a recorder running on the real desktop.
    """
    reply = subprocess.run(["busctl", "--user", "call", "org.freedesktop.DBus", "/org/freedesktop/DBus",
                            "org.freedesktop.DBus", "GetConnectionUnixProcessID", "s", "org.activitylog.Recorder"],
                           capture_output=True, text=True, check=True)
    pid = int(reply.stdout.split()[1])
    environment = Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
    assert f"XDG_RUNTIME_DIR={BASE / 'run'}".encode() in environment, "not a process of this test desktop"
    return pid


def use_design():
    """Saves the layout named by AL_DESIGN, so that the window starts with it."""
    from activitylog import appearance
    appearance.save_design(os.environ.get("AL_DESIGN", "b"))


def today():
    return schedule.logical_date(datetime.now(), config.load()["dayStart"])


def rows():
    return store.read_day(paths.data_dir(), today())


def clear_rows():
    client.call("DeleteDays", json.dumps([today().isoformat()]))


def set_settings(**changes):
    settings = config.load()
    settings.update(changes)
    if client.running():
        client.call("SetSettings", json.dumps(settings))
    else:
        config.save(settings)


def describe(items):
    return "; ".join(f"{datetime.fromtimestamp(r.start):%H:%M:%S}+{r.seconds}s {r.app} {r.title!r} "
                     f"also={list(r.also)} input={r.input}" for r in items) or "no rows"


# Desktop

@ClassInfo(**{"D-Bus Interface": "org.test.Harness"})
class _Receiver(QObject):
    def __init__(self):
        super().__init__()
        self.values = []

    @Slot(str)
    def Result(self, text):
        self.values.append(json.loads(text))


_receiver = _Receiver()
QDBusConnection.sessionBus().registerObject("/Harness", _receiver, QDBusConnection.RegisterOption.ExportAllSlots)
QDBusConnection.sessionBus().registerService("org.test.Harness")
_script_number = 0


def kwin(body):
    """Runs JavaScript in KWin and returns the value it returns."""
    global _script_number
    _script_number += 1
    name = f"harness-{os.getpid()}-{_script_number}"
    path = BASE / f"{name}.js"
    path.write_text(f"var value = (function () {{ {body} }})();\n"
                    "callDBus('org.test.Harness', '/Harness', 'org.test.Harness', 'Result', "
                    "JSON.stringify(value === undefined ? null : value));\n")
    _receiver.values.clear()
    for method, arguments in (("loadScript", ("ss", str(path), name)), ("start", ())):
        subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                        method, *arguments], capture_output=True, check=True)
    wait_for(lambda: _receiver.values, 10, 0.05)
    subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                    "unloadScript", "s", name], capture_output=True)
    return _receiver.values[0] if _receiver.values else None


def windows():
    return kwin("return workspace.windowList().filter(function (w) { return w.normalWindow; }).map(function (w) {"
                "var g = w.frameGeometry; return {title: String(w.caption), cls: String(w.resourceClass), "
                "desktopFile: String(w.desktopFileName), active: w === workspace.activeWindow, "
                "x: g.x, y: g.y, width: g.width, height: g.height}; });") or []


def window_with(text):
    return next((w for w in windows() if text in w["title"]), None)


def activate(text):
    found = kwin("var hit = null; workspace.windowList().forEach(function (w) {"
                 f"if (w.normalWindow && String(w.caption).indexOf({json.dumps(text)}) >= 0) hit = w; }});"
                 "if (hit) workspace.activeWindow = hit; return hit !== null;")
    return found


def close_window(text):
    return kwin("var count = 0; workspace.windowList().forEach(function (w) {"
                f"if (w.normalWindow && String(w.caption).indexOf({json.dumps(text)}) >= 0) {{ w.closeWindow(); count++; }} }});"
                "return count;")


def desktop_entry(identifier, name, icon=""):
    directory = paths.data_home() / "applications"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{identifier}.desktop").write_text(
        f"[Desktop Entry]\nType=Application\nName={name}\nExec=true\n" + (f"Icon={icon}\n" if icon else ""))


class TestWindow:
    """A real window of a made-up application."""

    def __init__(self, identifier, title):
        self.process = subprocess.Popen(
            [sys.executable, str(ROOT / "tests" / "e2e" / "testwindow.py"), identifier, title],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.process.stdout.readline()  # Shown.
        wait_for(lambda: window_with(title))

    def send(self, command):
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait()


# Input

class Pointer:
    """Moves and clicks the pointer through KWin's input emulation."""

    LEFT = 0x110

    def __init__(self):
        self.connection = wayland.Connection()
        self.device, version = self.connection.bind("org_kde_kwin_fake_input", 4)
        assert version >= 3
        self.connection.send(self.device, 0, wayland.string("e2e") + wayland.string("tests"))  # authenticate
        self.connection.roundtrip()

    def move(self, x, y):
        self.connection.send(self.device, 9, wayland.uint(int(x * 256), int(y * 256)))
        self.connection.roundtrip()

    def key(self, code):
        """Presses a key given by its Linux input event code."""
        for state in (1, 0):
            self.connection.send(self.device, 10, wayland.uint(code, state))
            self.connection.roundtrip()
            pump(0.1)

    def hold(self, code, down):
        self.connection.send(self.device, 10, wayland.uint(code, 1 if down else 0))
        self.connection.roundtrip()
        pump(0.1)

    def chord(self, modifier, code):
        self.hold(modifier, True)
        self.key(code)
        self.hold(modifier, False)
        pump(0.3)

    def scroll(self, notches):
        """Turns the wheel. Positive notches scroll up."""
        for _ in range(abs(notches)):
            value = int(-15 * 256 if notches > 0 else 15 * 256) & 0xFFFFFFFF
            self.connection.send(self.device, 3, wayland.uint(0, value))
            self.connection.roundtrip()
            pump(0.15)

    def nudge(self):
        self.connection.send(self.device, 1, wayland.uint(256, 256))  # relative motion
        self.connection.roundtrip()

    def click(self, x, y):
        self.move(x, y)
        pump(0.3)
        for state in (1, 0):
            self.connection.send(self.device, 2, wayland.uint(self.LEFT, state))
            self.connection.roundtrip()
            pump(0.1)


def screenshot(name):
    target = OUT / f"{name}.png"
    subprocess.run(["spectacle", "--background", "--nonotify", "--fullscreen", "--output", str(target)],
                   capture_output=True, timeout=60)
    return target
