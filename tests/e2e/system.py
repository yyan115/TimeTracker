"""X11 windows, shutdown at logout and the login startup entry.

Run with: session.py system.py --xwayland
"""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from lib import (APPIMAGE, ROOT, activate, check, client, describe, desktop_entry, finish, install_appimage,
                 paths, pump, rows, start_recorder, status, wait_for, window_with, windows)

install_appimage()
desktop_entry("test.editor", "Editor")
start_recorder()
wait_for(lambda: status()["state"] == "recording")

print("== X11 windows, as many games use")
check("an X server for older applications is running", wait_for(lambda: os.environ.get("DISPLAY"), 10),
      os.environ.get("DISPLAY", "none"))
x11 = subprocess.Popen([sys.executable, str(ROOT / "tests" / "e2e" / "testwindow.py"), "test.editor",
                        "Dungeon, floor 3"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                       env={**os.environ, "QT_QPA_PLATFORM": "xcb"})
x11.stdout.readline()
wait_for(lambda: window_with("Dungeon"), 20)
activate("Dungeon")
pump(4)
got = rows()
check("2 an X11 window is recorded with its title", bool(got) and got[-1].title == "Dungeon, floor 3", describe(got[-2:]))

print("== Logout")
pid = int(subprocess.run(["busctl", "--user", "call", "org.freedesktop.DBus", "/org/freedesktop/DBus",
                          "org.freedesktop.DBus", "GetConnectionUnixProcessID", "s", "org.activitylog.Recorder"],
                         capture_output=True, text=True).stdout.split()[1])
pump(2)
ended = time.time()
os.kill(pid, signal.SIGTERM)
check("a termination signal stops the recorder", wait_for(lambda: not client.running(), 10))
check("the last row is completed and the status file removed",
      abs(rows()[-1].end - ended) <= 2 and not (paths.runtime_dir() / "status.json").exists())
x11.kill()

print("== Start with PC")
subprocess.run([str(APPIMAGE), "autostart", "on"], capture_output=True, check=True)
generator = Path("/usr/lib/systemd/user-generators/systemd-xdg-autostart-generator")
units = paths.data_home().parent / "units"
units.mkdir(parents=True)
subprocess.run([str(generator), str(units), str(units), str(units)], check=True,
               env={**os.environ, "XDG_CONFIG_HOME": os.environ["XDG_CONFIG_HOME"], "XDG_CONFIG_DIRS": "/nonexistent"})
unit = next(units.glob("app-activity*log@autostart.service"), None)
text = unit.read_text() if unit else ""
line = next((l for l in text.splitlines() if l.startswith("ExecStart=")), "")
check("7 the login system turns the entry into a service that starts the recorder",
      str(APPIMAGE) in line and "recorder" in line, line or str(list(units.iterdir())))
finish()
