#!/usr/bin/env python3
"""Runs a scenario inside a private, hidden KDE desktop.

A virtual KWin gets its own session bus, runtime directory and home folder, so
nothing in the real session is read or changed.

    python3 tests/e2e/session.py SCENARIO.py [--outputs N] [--out DIR]
"""
import argparse
import os
from pathlib import Path
import resource
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
# Scenarios run with the Python and Qt inside the built AppImage, as the program does.
PYTHON = ROOT / "build" / "AppDir" / "usr" / "python" / "bin" / "python3"


def session_processes(run_directory):
    marker = f"XDG_RUNTIME_DIR={run_directory}".encode()
    found = []
    for entry in Path("/proc").iterdir():
        if entry.name.isdigit() and int(entry.name) != os.getpid():
            try:
                if marker in (entry / "environ").read_bytes().split(b"\0"):
                    found.append(int(entry.name))
            except OSError:
                pass
    return found


def clean_up(base):
    for number in (signal.SIGTERM, signal.SIGKILL):
        for process in session_processes(base / "run"):
            try:
                os.kill(process, number)
            except ProcessLookupError:
                pass
        time.sleep(1)
    mounts = subprocess.run(["findmnt", "-rn", "-o", "TARGET"], capture_output=True, text=True).stdout.split("\n")
    for target in sorted((m for m in mounts if m.startswith(str(base))), reverse=True):
        subprocess.run(["fusermount3", "-u", "-z", target], capture_output=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario")
    parser.add_argument("--outputs", type=int, default=1)
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--out", default=str(ROOT / "build" / "e2e"))
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--no-lockscreen", action="store_true",
                        help="Leave the screen saver interface for the scenario to provide.")
    parser.add_argument("--xwayland", action="store_true")
    options = parser.parse_args()
    # When this runner is stopped, the hidden desktop is stopped with it.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))

    base = Path(tempfile.mkdtemp(prefix="al-e2e-"))
    out = Path(options.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for name in ("home", "run", "tmp"):
        (base / name).mkdir(mode=0o700)
    environment = {
        key: os.environ[key] for key in ("PATH", "LANG", "USER", "LOGNAME", "SHELL") if key in os.environ
    }
    # Options of the scenarios.
    environment.update({key: value for key, value in os.environ.items() if key.startswith("AL_")})
    home = base / "home"
    environment.update(
        HOME=str(home), XDG_RUNTIME_DIR=str(base / "run"), TMPDIR=str(base / "tmp"),
        XDG_CONFIG_HOME=str(home / ".config"), XDG_DATA_HOME=str(home / ".local/share"),
        XDG_CACHE_HOME=str(home / ".cache"), XDG_STATE_HOME=str(home / ".local/state"),
        XDG_CURRENT_DESKTOP="KDE", XDG_SESSION_TYPE="wayland", KDE_FULL_SESSION="true", KDE_SESSION_VERSION="6",
        XDG_MENU_PREFIX="plasma-",
        KWIN_WAYLAND_NO_PERMISSION_CHECKS="1", KWIN_SCREENSHOT_NO_PERMISSION_CHECKS="1",
        PYTHONDONTWRITEBYTECODE="1", AL_ROOT=str(ROOT), AL_OUT=str(out), AL_BASE=str(base),
        # The 24-hour format, whatever the desktop of the person running the tests uses.
        LC_TIME="C",
    )
    # A test without input would otherwise meet the automatic screen lock after
    # five minutes. Tests of locking lock the screen themselves.
    (home / ".config").mkdir(parents=True, exist_ok=True)
    (home / ".config" / "kscreenlockerrc").write_text("[Daemon]\nAutolock=false\nLockOnResume=false\n")
    scenario = Path(options.scenario).resolve()
    system_bus = f"unix:path={base / 'system_bus'}"
    environment["DBUS_SYSTEM_BUS_ADDRESS"] = system_bus
    result = base / "exit-code"
    runner = base / "run.sh"
    runner.write_text("#!/bin/sh\n"
                      # Helper programs started on demand must find this desktop's display, or
                      # they crash.
                      "dbus-update-activation-environment WAYLAND_DISPLAY DISPLAY\n"
                      f"{shlex.quote(str(PYTHON))} -u {shlex.quote(str(scenario))} "
                      f"> {shlex.quote(str(out / (scenario.stem + '.log')))} 2>&1\n"
                      f"echo $? > {shlex.quote(str(result))}\n")
    runner.chmod(0o700)
    command = ["dbus-run-session", "--", "kwin_wayland", "--virtual", "--width", str(options.width),
               "--height", str(options.height), "--output-count", str(options.outputs),
               "--socket", "wayland-e2e", f"--exit-with-session={runner}"]
    if options.xwayland:
        command.insert(-1, "--xwayland")
    if options.no_lockscreen:
        command.insert(-1, "--no-lockscreen")
    system_daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", f"--address={system_bus}"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if (base / "system_bus").exists():
                break
            time.sleep(0.05)
        with open(out / (scenario.stem + ".kwin.log"), "wb") as log:
            # Set before anything starts, so that no process of this desktop,
            # including helpers started on demand, stores a core dump.
            process = subprocess.Popen(command, env=environment, stdout=log, stderr=log, start_new_session=True,
                                       preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0)))
            try:
                process.wait(timeout=options.timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                print("TIMEOUT")
    finally:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        code = int(result.read_text()) if result.exists() else 99
        system_daemon.kill()
        clean_up(base)
        if options.keep:
            print(f"kept {base}")
        else:
            shutil.rmtree(base, ignore_errors=True)
    print((out / (scenario.stem + ".log")).read_text())
    return code


if __name__ == "__main__":
    sys.exit(main())
