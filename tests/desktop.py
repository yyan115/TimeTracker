"""What the scenarios use inside the hidden desktop: the program under test, KWin,
input devices and made-up records. No real record is read.
"""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import random
import shutil
import socket
import subprocess
import sys
import time

from PySide6.QtCore import ClassInfo, QCoreApplication, QObject, Slot, qInstallMessageHandler
from PySide6.QtDBus import QDBusConnection, QDBusMessage

ROOT = Path(os.environ["TT_ROOT"])
OUT = Path(os.environ["TT_OUT"])
BASE = Path(os.environ["TT_BASE"])
# Which package is tested, the AppImage or the Flatpak, and whether this process
# itself runs inside the Flatpak, as the window test then does.
FLATPAK = os.environ.get("TT_PACKAGE") == "flatpak"
SANDBOXED = os.path.exists("/.flatpak-info")
INSTALLED = Path("/app/share/time-tracker")
if SANDBOXED:
    # The sandbox is given no display of its own, so the hidden desktop's is named here.
    os.environ["WAYLAND_DISPLAY"] = str(BASE / "run" / "wayland-e2e")
sys.path.insert(0, str(INSTALLED if SANDBOXED else ROOT / "src"))

from timetracker import APP_ID, app as gui, config, integration, recorder, store  # noqa: E402

APPIMAGE = Path.home() / "AppImages" / "time-tracker.appimage"
failures = []
passes = []


def check(name, condition, detail=""):
    (passes if condition else failures).append(name)
    print(f"{'PASS' if condition else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    return bool(condition)


def finish():
    print(f"\n{len(passes)} passed, {len(failures)} failed")
    sys.exit(1 if failures else 0)


def application():
    """The application of this process. A scenario that shows the window makes its own first."""
    return QCoreApplication.instance() or QCoreApplication([])


def pump(seconds):
    events = application()
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        events.processEvents()
        time.sleep(0.02)


def wait_for(predicate, timeout=20, interval=0.2):
    end = time.monotonic() + timeout
    while True:
        value = predicate()
        if value or time.monotonic() > end:
            return value
        pump(interval)


# Program under test

def program(*arguments):
    """The command that runs the program under test."""
    if SANDBOXED:
        return [sys.executable, str(INSTALLED / "main.py"), *arguments]
    if FLATPAK:
        return ["flatpak", "run", APP_ID, *arguments]
    return [str(APPIMAGE), *arguments]


def install_program():
    """Puts the AppImage in its place. The Flatpak is installed before the tests."""
    if not FLATPAK:
        APPIMAGE.parent.mkdir(parents=True, exist_ok=True)
        APPIMAGE.write_bytes((ROOT / "build" / "time-tracker.appimage").read_bytes())
        APPIMAGE.chmod(0o755)


def run_program(*arguments, **environment):
    return subprocess.Popen(program(*arguments), env={**os.environ, **environment},
                            stdout=open(OUT / "program.log", "ab"), stderr=subprocess.STDOUT)


def start_recorder(**environment):
    process = run_program("recorder", **environment)
    wait_for(integration.running)
    wait_for(lambda: status()["state"] != "waiting")
    return process


def stop_recorder():
    if integration.running():
        integration.call("Quit")
    wait_for(lambda: not integration.running())


def status():
    return json.loads(integration.call("Status"))


def session_processes(wanted):
    """The processes of this hidden desktop whose command line `wanted` accepts.

    They are told apart from those of the real desktop by the test's own variable,
    which the Flatpak's sandbox passes on too.
    """
    marker = f"TT_BASE={BASE}".encode()
    found = []
    for entry in Path("/proc").iterdir():
        try:
            if (entry.name.isdigit() and marker in (entry / "environ").read_bytes().split(b"\0")
                    and wanted((entry / "cmdline").read_bytes().split(b"\0"))):
                found.append(int(entry.name))
        except OSError:
            pass
    return found


def recorder_pid():
    """The process of the recorder inside this hidden desktop."""
    def is_recorder(command):
        return any(part.endswith(b"main.py") for part in command[:-2]) and command[-2] == b"recorder"

    found = wait_for(lambda: session_processes(is_recorder))
    assert len(found) == 1, f"recorder processes: {found}"
    return found[0]


def scripting(method, *arguments):
    """A call to KWin's script loader."""
    message = QDBusMessage.createMethodCall("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", method)
    message.setArguments(list(arguments))
    reply = QDBusConnection.sessionBus().call(message)
    assert reply.type() != QDBusMessage.MessageType.ErrorMessage, f"{method}: {reply.errorMessage()}"
    return reply.arguments()


def today():
    return config.logical_date(datetime.now(), config.load()["dayStart"])


def rows():
    return store.read_day(config.data_dir(), today())


def clear_rows():
    integration.call("DeleteDays", json.dumps([today().isoformat()]))


def set_settings(**changes):
    settings = config.load()
    settings.update(changes)
    if integration.running():
        integration.call("SetSettings", json.dumps(settings))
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
_script_number = 0


def _listen():
    """Takes the answers of KWin's scripts on the session bus."""
    application()
    bus = QDBusConnection.sessionBus()
    bus.registerObject("/Harness", _receiver, QDBusConnection.RegisterOption.ExportAllSlots)
    bus.registerService("org.test.Harness")


def kwin(body):
    """Runs JavaScript in KWin and returns the value it returns."""
    global _script_number
    if not _script_number:
        _listen()
    _script_number += 1
    name = f"harness-{os.getpid()}-{_script_number}"
    path = BASE / f"{name}.js"
    path.write_text(f"var value = (function () {{ {body} }})();\n"
                    "callDBus('org.test.Harness', '/Harness', 'org.test.Harness', 'Result', "
                    "JSON.stringify(value === undefined ? null : value));\n")
    _receiver.values.clear()
    scripting("loadScript", str(path), name)
    scripting("start")
    wait_for(lambda: _receiver.values, 10, 0.05)
    scripting("unloadScript", name)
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
    directory = config.data_home() / "applications"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{identifier}.desktop").write_text(
        f"[Desktop Entry]\nType=Application\nName={name}\nExec=true\n" + (f"Icon={icon}\n" if icon else ""))


class TestWindow:
    """A real window of a made-up application."""

    def __init__(self, identifier, title):
        self.process = subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("appwindow.py")), identifier, title],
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

# Input requests of a test inside the Flatpak's sandbox are sent from outside it.
INPUT_SOCKET = BASE / "input.sock"


class Pointer:
    """Moves and clicks the pointer through KWin's input emulation."""

    LEFT = 0x110
    # Requests of KWin's fake input protocol.
    AUTHENTICATE, MOTION, BUTTON, AXIS, MOTION_ABSOLUTE, KEY = 0, 1, 2, 3, 9, 10
    NOTCH = 15  # The distance of one step of the wheel.
    FIXED = 256  # Coordinates are sent in 256ths.

    def __init__(self):
        if SANDBOXED:
            return  # A sandboxed program is not offered input emulation.
        self.connection = recorder.Connection()
        self.device, version = self.connection.bind("org_kde_kwin_fake_input", 4)
        assert version >= 3
        self.send(self.AUTHENTICATE, recorder.string("e2e") + recorder.string("tests"))

    def send(self, request, payload):
        if SANDBOXED:
            with socket.socket(socket.AF_UNIX) as relay:
                relay.connect(str(INPUT_SOCKET))
                relay.sendall(f"{request} {payload.hex()}\n".encode())
                assert relay.recv(3) == b"ok\n", "the input relay did not answer"
            return
        self.connection.send(self.device, request, payload)
        self.connection.roundtrip()

    def move(self, x, y):
        self.send(self.MOTION_ABSOLUTE, recorder.uint(int(x * self.FIXED), int(y * self.FIXED)))

    def key(self, code):
        """Presses a key given by its Linux input event code."""
        for state in (1, 0):
            self.send(self.KEY, recorder.uint(code, state))
            pump(0.1)

    def hold(self, code, down):
        self.send(self.KEY, recorder.uint(code, 1 if down else 0))
        pump(0.1)

    def chord(self, modifier, code):
        self.hold(modifier, True)
        self.key(code)
        self.hold(modifier, False)
        pump(0.3)

    def scroll(self, notches):
        """Turns the wheel. Positive notches scroll up."""
        for _ in range(abs(notches)):
            distance = self.NOTCH * self.FIXED
            value = (-distance if notches > 0 else distance) & 0xFFFFFFFF
            self.send(self.AXIS, recorder.uint(0, value))
            pump(0.15)

    def nudge(self):
        self.send(self.MOTION, recorder.uint(self.FIXED, self.FIXED))

    def click(self, x, y):
        self.move(x, y)
        pump(0.3)
        for state in (1, 0):
            self.send(self.BUTTON, recorder.uint(self.LEFT, state))
            pump(0.1)


def relay_input():
    """Sends on what a sandboxed test asks for, until the hidden desktop is closed."""
    pointer = Pointer()
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(INPUT_SOCKET))
        server.listen()
        while True:
            client, _ = server.accept()
            with client, client.makefile("r") as lines:
                request, payload = lines.readline().split()
                pointer.send(int(request), bytes.fromhex(payload))
                client.sendall(b"ok\n")


def screenshot(name):
    """A picture of the whole desktop, to look at afterwards. No check reads it."""
    target = OUT / f"{name}.png"
    if SANDBOXED:
        return target  # The sandbox has no program that takes one.
    subprocess.run(["spectacle", "--background", "--nonotify", "--fullscreen", "--output", str(target)],
                   capture_output=True, timeout=60, check=False)
    return target


# The window inside the test process

def use_scheme(theme):
    """Sets the desktop's color scheme, Breeze light or dark."""
    home = Path(os.environ["XDG_CONFIG_HOME"])
    home.mkdir(parents=True, exist_ok=True)
    scheme = "BreezeDark" if theme == "dark" else "BreezeLight"
    shutil.copy(f"/usr/share/color-schemes/{scheme}.colors", home / "kdeglobals")


def start_plasma(log_name, screens):
    """Starts Plasma and waits for a desktop on every screen. Returns its processes and whether they came."""
    # Plasma creates desktops only for an activity.
    activities = subprocess.Popen(["/usr/libexec/kactivitymanagerd"], stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
    pump(4)
    with open(OUT / log_name, "wb") as log:
        shell = subprocess.Popen(["plasmashell", "--no-respawn"], stdout=log, stderr=subprocess.STDOUT)

    def ready():
        try:
            return integration.plasma(
                "print(desktops().filter(function (d) { return d.screen >= 0; }).length);") == str(screens)
        except integration.IntegrationError:
            return False

    came = wait_for(ready, 90, 1)
    pump(8)
    return (shell, activities), came


def window_application(theme="light"):
    """The application as the program makes it, in a Breeze scheme, and the list that
    collects what the window reports. Layout loops and script errors arrive as
    messages, not as failures.
    """
    use_scheme(theme)
    created = gui.new_application()
    warnings = []

    def record(mode, context, message):
        if ".qml" in message or ".qml" in (context.file or "") or "recursive rearrange" in message:
            warnings.append(message.split("timetracker/")[-1])
        sys.stderr.write(message + "\n")

    qInstallMessageHandler(record)
    return created, warnings


# Made-up records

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


def sample_entries():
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


def write_history(today, days=75):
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


if __name__ == "__main__":
    relay_input()
