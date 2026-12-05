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

from lib import (APPIMAGE, BASE, OUT, ROOT, activate, check, client, describe, desktop_entry, finish, install_appimage,
                 paths, pump, recorder_pid, rows, start_recorder, status, wait_for, window_with, windows)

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


def image_processes():
    """The processes that serve the AppImage's files, in this test desktop only."""
    marker = f"XDG_RUNTIME_DIR={BASE / 'run'}".encode()
    found = []
    for entry in Path("/proc").iterdir():
        try:
            if (entry.name.isdigit() and (entry / "comm").read_text().startswith("activity-log")
                    and marker in (entry / "environ").read_bytes().split(b"\0")):
                found.append(int(entry.name))
        except OSError:
            pass
    return found


# The login system stops every process of the program at once, including the one
# that provides its files. The recorder must still close cleanly.
for attempt in range(3):
    if attempt:
        start_recorder()
        wait_for(lambda: status()["state"] == "recording")
    activate("Dungeon")
    pump(3)
    pid, servers = recorder_pid(), image_processes()
    log_start = (OUT / "program.log").stat().st_size
    ended = time.time()
    for process in [*servers, pid]:
        os.kill(process, signal.SIGTERM)
    stopped = wait_for(lambda: not Path(f"/proc/{pid}").exists() or "zombie" in Path(f"/proc/{pid}/status").read_text(), 15)
    pump(1)
    noise = (OUT / "program.log").read_bytes()[log_start:].decode(errors="replace")
    check(f"a stop of every program process ends cleanly (run {attempt + 1})",
          servers and stopped and "Traceback" not in noise and "Error" not in noise,
          f"{len(servers)} file server processes; {noise.strip().splitlines()[-1:] }")
    check(f"the last row is completed and the status file removed (run {attempt + 1})",
          abs(rows()[-1].end - ended) <= 2 and not (paths.runtime_dir() / "status.json").exists(),
          describe(rows()[-1:]))

# At a stop the files can disappear before the recorder has finished. Here they
# are removed first, and the recorder is then made to load its reporter again.
start_recorder()
wait_for(lambda: status()["state"] == "recording")
pid, servers = recorder_pid(), image_processes()
log_start = (OUT / "program.log").stat().st_size
image = next(Path(argument).parents[3] for argument in
             Path(f"/proc/{pid}/cmdline").read_bytes().decode().split("\0") if argument.endswith("main.py"))
for process in servers:
    os.kill(process, signal.SIGTERM)
check("the program's files are gone while the recorder still runs",
      wait_for(lambda: not (image / "usr").exists(), 10) and client.running(), str(image))
subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                "unloadScript", "s", "activity-log-windows"], capture_output=True)
pump(14)
activate("Dungeon")
pump(3)
ended = time.time()
os.kill(pid, signal.SIGTERM)
wait_for(lambda: not client.running(), 15)
pump(1)
noise = (OUT / "program.log").read_bytes()[log_start:].decode(errors="replace")
check("the recorder needs none of its files after starting",
      "Traceback" not in noise and "Error" not in noise, str(noise.strip().splitlines()[-1:]))
check("it still closes the last row", rows() and abs(rows()[-1].end - ended) <= 2, describe(rows()[-1:]))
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
