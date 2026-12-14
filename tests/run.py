#!/usr/bin/env python3
"""Builds the AppImage and the Flatpak and runs the tests.

    tests/run.py                 everything, on both packages, mostly real delays
    tests/run.py unit window     only the named parts
    tests/run.py flatpak-record  a part on the Flatpak

Each scenario runs inside a private, hidden KDE desktop. A virtual KWin gets its own
session bus, runtime directory and home folder, so nothing in the real session is read
or changed. Logs and screenshots of each part are written to build/test-results/PART.
"""
import contextlib
import os
from pathlib import Path
import re
import resource
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from typing import NamedTuple

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
LOGS = ROOT / "build" / "test-results"
# Tests run with the Python and Qt inside the built AppImage, as the program does.
PYTHON = ROOT / "build" / "AppDir" / "usr" / "python" / "bin" / "python3"
APP_ID = "io.github.yyan115.TimeTracker"
# The Flatpak under test is installed apart from the user's own programs.
FLATPAK_INSTALLATION = ROOT / "build" / "flatpak-test"
# No program error or screen warning may appear in any log, even where every check passed.
NOISE = re.compile(r"Traceback|recursive rearrange|Binding loop|timetracker/[^ ]*\.qml:[0-9]+|\.mount_[^ ]*\.qml:[0-9]+")


class Scenario(NamedTuple):
    file: str
    arguments: tuple = ()
    settings: dict = {}
    width: int = 1920
    height: int = 1080
    outputs: int = 1
    xwayland: bool = False
    no_lockscreen: bool = False
    timeout: int = 900
    sandboxed: bool = False  # Whether the test itself runs inside the Flatpak.


SCENARIOS = {
    "record": Scenario("recording.py", ("record",)),
    "apps": Scenario("recording.py", ("apps",), no_lockscreen=True),
    "window-light": Scenario("window.py", settings={"TT_THEME": "light"}),
    "window-dark": Scenario("window.py", settings={"TT_THEME": "dark"}),
    "widget-light": Scenario("widget.py", ("switches",), {"TT_THEME": "light"}, outputs=3),
    "widget-dark": Scenario("widget.py", ("switches",), {"TT_THEME": "dark"}, outputs=3),
    "widget-replaced": Scenario("widget.py", ("replaced",), outputs=3),
    "layout": Scenario("layout.py", width=3440, height=1920, timeout=1800),
    "system": Scenario("recording.py", ("system",), xwayland=True),
    "scripts": Scenario("recording.py", ("scripts",)),
}
# The recorder, window and widget scenarios again on the Flatpak. The window test runs
# inside its sandbox, with the Python, Qt and program that are installed there.
SCENARIOS.update({
    f"flatpak-{name}": scenario._replace(settings={**scenario.settings, "TT_PACKAGE": "flatpak"},
                                         sandboxed=name.startswith("window"))
    for name, scenario in list(SCENARIOS.items()) if name != "layout"
})
# Run by name only: the pictures of the README.
EXTRA = {"screenshots": Scenario("screenshots.py", width=1920, height=1200)}


def session_processes(base):
    """The processes of a scenario's desktop. A sandbox has its own runtime folder, so
    they are also told by the test's own variable.
    """
    markers = {f"XDG_RUNTIME_DIR={base / 'run'}".encode(), f"TT_BASE={base}".encode()}
    found = []
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit() and int(entry.name) != os.getpid():
            try:
                if markers.intersection((entry / "environ").read_bytes().split(b"\0")):
                    found.append(int(entry.name))
            except OSError:
                pass
    return found


def clean_up(base):
    for number in (signal.SIGTERM, signal.SIGKILL):
        for process in session_processes(base):
            with contextlib.suppress(ProcessLookupError):
                os.kill(process, number)
        time.sleep(1)
    mounts = subprocess.run(["findmnt", "-rn", "-o", "TARGET"], capture_output=True, text=True, check=False).stdout.split("\n")
    for target in sorted((m for m in mounts if m.startswith(str(base))), reverse=True):
        subprocess.run(["fusermount3", "-u", "-z", target], capture_output=True, check=False)


def scenario_command(scenario, out, base):
    script = [str(TESTS / scenario.file), *scenario.arguments]
    if not scenario.sandboxed:
        return [str(PYTHON), "-u", *script]
    # The window test sends keys and pointer input, which a sandboxed program may not, so
    # it is given the hidden desktop's display directly.
    grants = ["--nosocket=wayland", f"--filesystem={base}",
              f"--filesystem={ROOT}:ro", f"--filesystem={out}", "--own-name=org.test.Harness"]
    return ["flatpak", "run", *grants, "--command=python3", APP_ID, "-u", "-B", *script]


def run_scenario(name, scenario):
    """Runs one scenario in its own desktop, writing to its own emptied folder.
    Returns its exit code and output.
    """
    out = LOGS / name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    log = out / "scenario.log"
    base = Path(tempfile.mkdtemp(prefix="time-tracker-test-"))
    for folder in ("home", "run", "tmp"):
        (base / folder).mkdir(mode=0o700)
    environment = {
        key: os.environ[key] for key in ("PATH", "LANG", "USER", "LOGNAME", "SHELL") if key in os.environ
    }
    # Options of the scenarios.
    environment.update({key: value for key, value in os.environ.items() if key.startswith("TT_")})
    environment.update(scenario.settings)
    home = base / "home"
    environment.update(
        HOME=str(home), XDG_RUNTIME_DIR=str(base / "run"), TMPDIR=str(base / "tmp"),
        XDG_CONFIG_HOME=str(home / ".config"), XDG_DATA_HOME=str(home / ".local/share"),
        XDG_CACHE_HOME=str(home / ".cache"), XDG_STATE_HOME=str(home / ".local/state"),
        XDG_CURRENT_DESKTOP="KDE", XDG_SESSION_TYPE="wayland", KDE_FULL_SESSION="true", KDE_SESSION_VERSION="6",
        XDG_MENU_PREFIX="plasma-",
        KWIN_WAYLAND_NO_PERMISSION_CHECKS="1", KWIN_SCREENSHOT_NO_PERMISSION_CHECKS="1",
        PYTHONDONTWRITEBYTECODE="1", TT_ROOT=str(ROOT), TT_OUT=str(out), TT_BASE=str(base),
        # The 24-hour format, whatever the desktop of the person running the tests uses.
        LC_TIME="C",
        FLATPAK_USER_DIR=str(FLATPAK_INSTALLATION),
    )
    if scenario.settings.get("TT_PACKAGE") == "flatpak":
        # Where the desktop finds the entries and icons of installed Flatpaks.
        environment["XDG_DATA_DIRS"] = f"{FLATPAK_INSTALLATION / 'exports' / 'share'}:/usr/local/share:/usr/share"
    # A test without input would otherwise meet the automatic screen lock after
    # five minutes. Tests of locking lock the screen themselves.
    (home / ".config").mkdir(parents=True, exist_ok=True)
    (home / ".config" / "kscreenlockerrc").write_text("[Daemon]\nAutolock=false\nLockOnResume=false\n")
    system_bus = f"unix:path={base / 'system_bus'}"
    environment["DBUS_SYSTEM_BUS_ADDRESS"] = system_bus
    result = base / "exit-code"
    runner = base / "run.sh"
    runner.write_text("#!/bin/sh\n"
                      # Helper programs started on demand must find this desktop's display, or
                      # they crash.
                      "dbus-update-activation-environment WAYLAND_DISPLAY DISPLAY\n"
                      # A sandboxed test has its keys and pointer moved from here.
                      + (f"{shlex.join([str(PYTHON), str(TESTS / 'desktop.py')])} &\n" if scenario.sandboxed else "") +
                      f"{shlex.join(scenario_command(scenario, out, base))} "
                      f"> {shlex.quote(str(log))} 2>&1\n"
                      f"echo $? > {shlex.quote(str(result))}\n")
    runner.chmod(0o700)
    command = ["dbus-run-session", "--", "kwin_wayland", "--virtual", "--width", str(scenario.width),
               "--height", str(scenario.height), "--output-count", str(scenario.outputs),
               "--socket", "wayland-e2e", f"--exit-with-session={runner}"]
    if scenario.xwayland:
        command.insert(-1, "--xwayland")
    if scenario.no_lockscreen:
        command.insert(-1, "--no-lockscreen")
    system_daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", f"--address={system_bus}"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if (base / "system_bus").exists():
                break
            time.sleep(0.05)
        with open(log.with_suffix(".kwin.log"), "wb") as kwin_log:
            # Set before anything starts, so that no process of this desktop,
            # including helpers started on demand, stores a core dump.
            process = subprocess.Popen(command, env=environment, stdout=kwin_log, stderr=kwin_log, start_new_session=True,
                                       preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0)))  # noqa: PLW1509
            try:
                process.wait(timeout=scenario.timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                print("TIMEOUT")
    finally:
        # Clearing up is not interrupted.
        previous = signal.signal(signal.SIGTERM, signal.SIG_IGN)
        code = int(result.read_text()) if result.exists() else 99
        system_daemon.kill()
        clean_up(base)
        shutil.rmtree(base, ignore_errors=True)
        signal.signal(signal.SIGTERM, previous)
    return code, log.read_text() if log.exists() else ""


def install_flatpak():
    """Installs the built Flatpak for the tests, on the system's KDE runtime."""
    environment = {**os.environ, "FLATPAK_USER_DIR": str(FLATPAK_INSTALLATION)}
    return subprocess.run(["flatpak", "install", "--user", "--noninteractive", "--assumeyes", "--reinstall",
                           "--bundle", str(ROOT / "build" / "time-tracker.flatpak")],
                          env=environment, capture_output=True, text=True, check=False)


def run_unit_tests():
    done = subprocess.run([str(PYTHON), "-m", "unittest", "discover", "-s", str(TESTS), "-t", str(TESTS)], cwd=ROOT,
                          env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONDONTWRITEBYTECODE": "1"},
                          capture_output=True, text=True, check=False)
    return done.returncode, done.stderr


def report(name, code, output):
    summary = [line for line in output.splitlines() if re.search(r"passed|^OK|^Ran", line)]
    if code == 0:
        print(f"ok    {name}: {' '.join(summary[-2:])}", flush=True)
        return True
    failures = [line for line in output.splitlines() if re.search(r"FAIL|Error|Traceback|passed", line)]
    print(f"FAIL  {name}", *failures[:20], sep="\n", flush=True)
    return False


def main(names):
    unknown = [name for name in names if name not in (*SCENARIOS, *EXTRA, "unit")]
    if unknown:
        print(f"Unknown: {' '.join(unknown)}. Parts: unit {' '.join(SCENARIOS)} {' '.join(EXTRA)}", file=sys.stderr)
        return 2
    chosen = names or ("unit", *SCENARIOS)
    flatpak = any(name.startswith("flatpak-") for name in chosen)
    built = subprocess.run([str(ROOT / "build.sh"), "both" if flatpak else "appimage"], capture_output=True, text=True,
                           check=False)
    if built.returncode:
        print("FAIL  build", built.stderr[-2000:], sep="\n")
        return 1
    if flatpak:
        installed = install_flatpak()
        if installed.returncode:
            print("FAIL  Flatpak installation", installed.stderr[-2000:], sep="\n")
            return 1
    good = True
    for name in chosen:
        if name == "unit":
            good &= report(name, *run_unit_tests())
            continue
        scenario = SCENARIOS.get(name) or EXTRA[name]
        good &= report(name, *run_scenario(name, scenario))
        noise = sorted({line.strip() for log in (LOGS / name).glob("*.log")
                        for line in log.read_text(errors="replace").splitlines() if NOISE.search(line)})
        if noise:
            print(f"FAIL  {name}: errors or warnings in the log", *noise[:10], sep="\n")
            good = False
    return 0 if good else 1


if __name__ == "__main__":
    # When this runner is stopped, the hidden desktop is stopped with it.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    sys.exit(main(sys.argv[1:]))
