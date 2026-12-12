"""Recording behaviour of the built AppImage on a real window manager."""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import subprocess
import time

from lib import (Pointer, TestWindow, activate, check, clear_rows, integration, close_window, config, describe,
                 desktop_entry, finish, install_appimage, kwin, pump, recorder_pid, rows, run_appimage, set_settings,
                 start_recorder, status, stop_recorder, today, wait_for, window_with, windows)


def cpu_seconds(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


install_appimage()
desktop_entry("test.editor", "Editor")
desktop_entry("test.game", "Game")

print("== Opening the program")
program = run_appimage()
check("1 running the AppImage opens the window", wait_for(lambda: window_with("Time Tracker"), 30))
check("1 opening the window starts the recorder", wait_for(integration.running))
pid = recorder_pid()
second = run_appimage()
second.wait(timeout=30)
check("1 a second launch does not open a second window",
      len([w for w in windows() if "Time Tracker" in w["title"]]) == 1)
close_window("Time Tracker")
program.wait(timeout=30)
pump(2)
check("recorder keeps running after the window is closed", integration.running() and recorder_pid() == pid)

print("== Network")
details = Path(f"/proc/{pid}/status").read_text()
check("9 recorder runs under a kernel system call filter", "Seccomp:\t2" in details and "NoNewPrivs:\t1" in details)
sockets = subprocess.run(["ss", "-tuwpanH"], capture_output=True, text=True).stdout
check("9 recorder holds no internet sockets", f"pid={pid}," not in sockets)

print("== Focused window and other windows")
wait_for(lambda: status()["state"] == "recording")
editor = TestWindow("test.editor", "Chapter one")
game = TestWindow("test.game", "Level 1")
activate("Chapter one")
pump(1.5)
clear_rows()
start = time.time()
pump(6)
activate("Level 1")
switched = time.time()
pump(5)
activate("Chapter one")
back = time.time()
pump(3)
got = rows()
print("    " + describe(got))
check("2 focus changes create rows in order", [r.app for r in got] == ["Editor", "Game", "Editor"])
if len(got) == 3:
    check("2 title and other open apps are recorded",
          [(r.title, r.also) for r in got] == [("Chapter one", ("Game",)), ("Level 1", ("Editor",)),
                                               ("Chapter one", ("Game",))])
    errors = [abs(got[0].end - switched), abs(got[1].start - switched), abs(got[1].end - back),
              abs(got[2].start - back), abs(got[0].start - start)]
    check("2 times are accurate to the second", max(errors) <= 1.5, f"largest difference {max(errors):.2f}s")
    check("2 consecutive rows share their boundary", got[0].end == got[1].start and got[1].end == got[2].start)
now = integration.call("Now")
check("2 the live view lists the focused and other windows",
      '"focused": {"app": "Editor", "title": "Chapter one"}' in now and '{"app": "Game", "title": "Level 1"}' in now, now)
header = store_path = config.data_dir() / f"{today().isoformat()}.csv"
check("records are a CSV file per day, readable by the owner only",
      store_path.read_text().startswith("Start,End,Seconds,App,Title,Also open,Input\n")
      and store_path.stat().st_mode & 0o777 == 0o600)

print("== Changing titles")
clear_rows()
editor.send("spin 100 compiling")
pump(10)
got = rows()
print("    " + describe(got))
check("3 a spinning title adds no row per frame", len(got) <= 2 and got[-1].title == "compiling", f"{len(got)} rows")
editor.send("title Chapter two")
pump(2)
clear_rows()
editor.send("timer 1000 Song")
pump(12)
got = rows()
print("    " + describe(got))
check("3 a title that counts every second adds at most one change", len(got) <= 2, f"{len(got)} rows")
game_rows_before = len(rows())
game.send("spin 100 farming")
pump(5)
check("3 a background window with a changing title adds no rows", len(rows()) == game_rows_before)
game.send("title Level 1")

print("== Busy title load")
editor.send("spin 100 working")
before, since = cpu_seconds(pid), time.monotonic()
pump(60)
busy = (cpu_seconds(pid) - before) / (time.monotonic() - since) * 100
check("10 CPU under 1% with a title changing ten times a second", busy < 1.0, f"{busy:.2f}%")
editor.send("title Chapter one")
pump(1)
before, since = cpu_seconds(pid), time.monotonic()
pump(60)
quiet = (cpu_seconds(pid) - before) / (time.monotonic() - since) * 100
check("10 CPU under 1% while nothing changes", quiet < 1.0, f"{quiet:.2f}%")

print("== Pause")
clear_rows()
pump(3)
integration.call("SetPaused", True)
paused_at = time.time()
pump(5)
activate("Level 1")
pump(3)
check("4 paused time is not recorded", max(r.end for r in rows()) <= paused_at + 1 and status()["state"] == "paused",
      describe(rows()))
stop_recorder()
start_recorder()
check("pause stays on after the recorder restarts", status()["state"] == "paused")
integration.call("SetPaused", False)
pump(3)
got = rows()
check("4 recording resumes", got[-1].app == "Game" and got[-1].start >= paused_at + 7, describe(got))
pid = recorder_pid()

print("== Recording hours")
clear_rows()
settings = config.load()
for rule in settings["days"]:
    rule["mode"] = "off"
set_settings(days=settings["days"])
cut = time.time()
pump(4)
activate("Chapter one")
pump(3)
check("4 a day set to Off records nothing", status()["state"] == "off" and all(r.end <= cut + 1 for r in rows()),
      describe(rows()))
clear_rows()
begin = datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=1)
if begin.second == 0 and (begin - datetime.now()).total_seconds() < 8:
    begin += timedelta(minutes=1)
for rule in settings["days"]:
    rule.update({"mode": "hours", "from": f"{begin:%H:%M}", "to": f"{begin + timedelta(minutes=1):%H:%M}"})
set_settings(days=settings["days"])
check("4 outside set hours the state says so and gives the next start",
      status()["state"] == "off" and status()["nextStart"] == f"{begin:%a %H:%M}", str(status()["nextStart"]))
pump((begin - datetime.now()).total_seconds() + 66)
got = rows()
print("    " + describe(got))
check("4 only the set hours are recorded",
      len(got) == 1 and abs(got[0].start - begin.timestamp()) <= 1.5
      and abs(got[0].end - (begin.timestamp() + 60)) <= 1.5)
set_settings(days=config.defaults()["days"])

print("== No input")
pointer = Pointer()
pointer.nudge()
set_settings(idleSeconds=5)
pump(1)
pointer.nudge()
clear_rows()
last_input = time.time()
for _ in range(4):
    pump(2)
    pointer.nudge()
    last_input = time.time()
check("5 input keeps the time marked as active", all(r.input for r in rows()), describe(rows()))
pump(12)
marked = rows()
print("    " + describe(marked))
silent = [r for r in marked if not r.input]
check("5 time without input is marked from when input stopped",
      len(silent) == 1 and abs(silent[0].start - last_input) <= 1.5, f"input stopped {datetime.fromtimestamp(last_input):%H:%M:%S}")
pointer.nudge()
pump(3)
got = rows()
check("5 input resumes the active time", got[-1].input and not got[-2].input, describe(got))
set_settings(idleSeconds=300)

print("== Excluded titles")
clear_rows()
set_settings(excluded=["Private Browsing", "diary"])
editor.send("title My secret diary")
activate("My secret diary")
pump(4)
text = (config.data_dir() / f"{today().isoformat()}.csv").read_text()
got = rows()
check("6 an excluded title is not saved", "secret" not in text and got[-1].app == "Editor" and got[-1].title == "",
      describe(got))
check("6 the live view hides an excluded title", "secret" not in integration.call("Now"))
runtime = config.runtime_dir() / "status.json"
wait_for(lambda: '"title": ""' in runtime.read_text(), 15)
check("6 the widget status file holds no excluded title", "secret" not in runtime.read_text())
set_settings(excluded=["Private Browsing"])
editor.send("title Chapter one")

print("== Deleting")
pump(3)
removed = integration.call("DeleteDays", '["%s"]' % today().isoformat())
deleted_at = time.time()
pump(3)
check("7 delete removes records and recording continues",
      removed == 1 and rows() and min(r.start for r in rows()) >= deleted_at - 1.5, describe(rows()))

print("== Deleting one entry")
activate("Level 1")
pump(4)
activate("Chapter one")
pump(4)
before = rows()
level = next(r for r in before if r.app == "Game")
older = config.data_dir() / f"{(today() - timedelta(days=2)).isoformat()}.csv"
older.write_text("Start,End,Seconds,App,Title,Also open,Input\n")
integration.call("DeleteDays", json.dumps([(today() - timedelta(days=2)).isoformat()]))
pump(7)
starts = [r.start for r in rows()]
check("n7 deleting another day while recording adds no second copy of a row",
      len(starts) == len(set(starts)), describe(rows()))
gone = integration.call("DeleteEntry", json.dumps({"start": level.start, "app": level.app, "title": level.title}))
pump(3)
check("n7 the recorder deletes one entry and keeps the others",
      gone and not any(r.start == level.start for r in rows()) and len(rows()) >= len(before) - 1, describe(rows()))

print("== Auto-delete")
old = config.data_dir() / f"{(today() - timedelta(days=40)).isoformat()}.csv"
old.write_text("Start,End,Seconds,App,Title,Also open,Input\n")
set_settings(autoDeleteDays=0)
check("7 auto-delete off keeps old records", old.exists())
set_settings(autoDeleteDays=30)
check("7 auto-delete removes records past the limit", not old.exists() and rows() != [])
set_settings(autoDeleteDays=0)

print("== Day start")
clear_rows()
current = datetime.now()
moved = (current + timedelta(minutes=2)).strftime("%H:%M")
set_settings(dayStart=moved)
pump(3)
yesterday = config.data_dir() / f"{(current - timedelta(days=1)).date().isoformat()}.csv"
check("7 a later day start files the time under the previous day", yesterday.exists())
set_settings(dayStart="04:00")
yesterday.unlink(missing_ok=True)

print("== Window manager restart of the reporter")
kwin("return true;")
subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                "unloadScript", "s", "time-tracker-windows"], capture_output=True)
pump(13)
clear_rows()
activate("Level 1")
pump(3)
check("recorder reloads its window reporter if it is lost", rows() and rows()[-1].app == "Game", describe(rows()))

print("== Stopping")
stopped_at = time.time()
stop_recorder()
loaded = subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                         "isScriptLoaded", "s", "time-tracker-windows"], capture_output=True, text=True).stdout
check("stopping unloads the window reporter and removes the status file",
      loaded.strip() == "b false" and not (config.runtime_dir() / "status.json").exists(), loaded.strip())
check("stopping completes the last row", abs(rows()[-1].end - stopped_at) <= 2)

print("== Screen lock")
start_recorder()
activate("Chapter one")
pump(2)
clear_rows()
pump(3)
subprocess.run(["busctl", "--user", "call", "org.freedesktop.ScreenSaver", "/ScreenSaver",
                "org.freedesktop.ScreenSaver", "Lock"], capture_output=True, check=True)
locked_at = time.time()
wait_for(lambda: status()["state"] == "locked", 15)
pump(8)
got = rows()
check("4 a real screen lock stops recording", status()["state"] == "locked"
      and all(r.end <= locked_at + 2 for r in got), f"state={status()['state']} {describe(got)}")
stop_recorder()
editor.close()
game.close()
finish()
