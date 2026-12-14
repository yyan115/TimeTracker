"""The recorder of the built AppImage in a real desktop session. The argument names the part.

record    what is recorded on a real window manager
apps      real programs, system signals and the full five-minute delay without input
system    X11 windows, shutdown at logout and the login startup entry
scripts   the window reporter alongside other KWin scripts
"""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from desktop import (APPIMAGE, BASE, FLATPAK, OUT, Pointer, TestWindow, activate, application, check, clear_rows, close_window,
                     config, describe, desktop_entry, finish, install_program, integration, kwin, pump, program, recorder_pid,
                     rows, run_program, session_processes, set_settings, start_recorder, status, stop_recorder, today, wait_for,
                     window_with, windows)
from PySide6.QtCore import ClassInfo, QObject, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage
from timetracker import APP_ID


def record():
    def cpu_seconds(pid):
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


    install_program()
    desktop_entry("test.editor", "Editor")
    desktop_entry("test.game", "Game")

    print("== Opening the program")
    opened = run_program()
    check("1 running the program opens the window", wait_for(lambda: window_with("Time Tracker"), 30))
    check("1 opening the window starts the recorder", wait_for(integration.running))
    pid = recorder_pid()
    second = run_program()
    second.wait(timeout=30)
    check("1 a second launch does not open a second window",
          len([w for w in windows() if "Time Tracker" in w["title"]]) == 1)
    close_window("Time Tracker")
    if not FLATPAK:  # "flatpak run" returns when the last process of the sandbox ends.
        opened.wait(timeout=30)
    pump(2)
    check("recorder keeps running after the window is closed", integration.running() and recorder_pid() == pid)

    print("== Network")
    details = Path(f"/proc/{pid}/status").read_text()
    check("9 recorder runs under a kernel system call filter", "Seccomp:\t2" in details and "NoNewPrivs:\t1" in details)
    sockets = subprocess.run(["ss", "-tuwpanH"], capture_output=True, text=True, check=False).stdout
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
    listed = json.loads(now)
    check("2 the live view lists the focused and other windows",
          listed["focused"] == {"app": "Editor", "title": "Chapter one", "recorded": True}
          and {"app": "Game", "title": "Level 1", "recorded": True} in listed["others"], now)
    store_path = config.data_dir() / f"{today().isoformat()}.csv"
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
    wait_for(lambda: '"title": ""' in integration.call("Status"), 15)
    check("6 the status the widget reads holds no excluded title", "secret" not in integration.call("Status"))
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
                    "unloadScript", "s", "time-tracker-windows"], capture_output=True, check=False)
    pump(13)
    clear_rows()
    activate("Level 1")
    pump(3)
    check("recorder reloads its window reporter if it is lost", rows() and rows()[-1].app == "Game", describe(rows()))

    print("== Stopping")
    stopped_at = time.time()
    stop_recorder()
    loaded = subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                             "isScriptLoaded", "s", "time-tracker-windows"], capture_output=True, text=True, check=False).stdout
    check("stopping unloads the window reporter", loaded.strip() == "b false", loaded.strip())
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


def apps():
    @ClassInfo(**{"D-Bus Interface": "org.freedesktop.ScreenSaver"})
    class FakeScreenSaver(QObject):
        active = False

        @Slot(result=bool)
        def GetActive(self):
            return self.active

        def change(self, active):
            self.active = active
            signal = QDBusMessage.createSignal("/ScreenSaver", "org.freedesktop.ScreenSaver", "ActiveChanged")
            signal.setArguments([active])
            QDBusConnection.sessionBus().send(signal)


    application()  # Calls over D-Bus are answered only once there is one.
    saver = FakeScreenSaver()
    session = QDBusConnection.sessionBus()
    session.registerObject("/ScreenSaver", saver, QDBusConnection.RegisterOption.ExportAllSlots)
    session.registerService("org.freedesktop.ScreenSaver")

    # The hidden desktop's own system bus. This process stands in for logind on it.
    address = os.environ["DBUS_SYSTEM_BUS_ADDRESS"]
    system = QDBusConnection.connectToBus(address, "fake-logind")
    system.registerService("org.freedesktop.login1")


    def prepare_for_sleep(sleeping):
        signal = QDBusMessage.createSignal("/org/freedesktop/login1", "org.freedesktop.login1.Manager", "PrepareForSleep")
        signal.setArguments([sleeping])
        system.send(signal)


    def text():
        return (config.data_dir() / f"{today().isoformat()}.csv").read_text()


    install_program()
    pointer = Pointer()
    run_program("recorder")
    # The starting recorder asks this process for the lock state. A question to the
    # recorder would hold this process until it answered, so none is asked yet.
    pump(5)
    wait_for(lambda: status()["state"] == "recording")
    check("status reports no problems", status()["problem"] == "", status()["problem"])

    print("== Konsole")
    project = BASE / "home" / "my-project"
    project.mkdir()


    def spinner_script(name, code):
        """A program that animates a title ten times a second for twenty seconds."""
        script = BASE / name
        script.write_text(f"""#!/bin/bash
sleep 3
frames=(⠂ ⠐ ✳ ✶ ✻ ✽)
for i in $(seq 1 200); do
  printf '\\033]{code};%s Fix login page\\007' "${{frames[$((i % 6))]}}"
  sleep 0.1
done
sleep 600
""")
        script.chmod(0o755)
        return script


    def konsole_run(script):
        return subprocess.Popen(["konsole", "--workdir", str(project), "-e", str(script)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


    def title_bar():
        return next((w["title"] for w in windows() if w["title"].endswith("Konsole")), "")


    # Programs set the window title with code 0. Konsole's default tab format
    # ignores it and keeps "folder : program".
    for code, expected in (("0", "my-project : window-title.sh — Konsole"), ("30", "Fix login page — Konsole")):
        script = spinner_script("window-title.sh" if code == "0" else "tab-title.sh", code)
        clear_rows()
        konsole = konsole_run(script)
        wait_for(lambda: window_with("Konsole"), 30)
        pump(27)
        shown = title_bar()
        # Closing the window completes the row. Until then the file can lag by a few seconds.
        konsole.kill()
        konsole.wait()
        pump(2)
        got = [r for r in rows() if r.app == "Konsole"]
        print("    " + describe(got))
        check(f"2 Konsole is recorded as its title bar reads (title code {code})",
              got and expected in got[-1].title and expected in shown, f"title bar {shown!r}")
        steady = [r for r in got if expected in r.title]
        check(f"3 a 20 second spinner makes one row (title code {code})",
              len(steady) == 1 and steady[0].seconds >= 20,
              f"{len(got)} rows in total, {[r.seconds for r in steady]} seconds")

    plain = subprocess.Popen(["konsole", "--workdir", str(project), "-e", "bash", "--norc"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wait_for(lambda: window_with("my-project"), 30)
    pump(4)
    got = rows()
    check("2 a plain Konsole tab is recorded with its folder", "my-project" in got[-1].title, got[-1].title)
    plain.kill()

    print("== Firefox, normal and private windows")
    profile = BASE / "firefox-profile"
    profile.mkdir()
    preferences = {
        "browser.shell.checkDefaultBrowser": "false", "browser.aboutwelcome.enabled": "false",
        "browser.startup.homepage_override.mstone": '"ignore"', "browser.startup.firstrunSkipsHomepage": "true",
        "datareporting.policy.dataSubmissionEnabled": "false", "toolkit.telemetry.reportingpolicy.firstRun": "false",
        "termsofuse.bypassNotification": "true", "termsofuse.acceptedVersion": "999",
        # No network access from the test browser.
        "network.proxy.type": "1", "network.proxy.http": '"127.0.0.1"', "network.proxy.http_port": "9",
        "network.proxy.ssl": '"127.0.0.1"', "network.proxy.ssl_port": "9",
    }
    (profile / "user.js").write_text("".join(f'user_pref("{k}", {v});\n' for k, v in preferences.items()))
    for name, title in (("normal", "Gardening guide"), ("private", "Zebra surprise gift")):
        (BASE / "home" / f"{name}.html").write_text(f"<!doctype html><title>{title}</title><p>{title}")
    clear_rows()


    def firefox(*arguments):
        return subprocess.Popen(["firefox", "--profile", str(profile), *arguments],
                                env={**os.environ, "MOZ_ENABLE_WAYLAND": "1"},
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


    browser = firefox("--new-instance", f"file://{BASE}/home/normal.html")
    check("Firefox opened its page", wait_for(lambda: window_with("Gardening guide"), 60), str([w["title"] for w in windows()]))
    activate("Gardening guide")
    pump(4)
    got = rows()
    check("2 a Firefox tab is recorded by its title",
          got[-1].app == "Firefox" and "Gardening guide" in got[-1].title, describe(got[-2:]))
    other = firefox("--private-window", f"file://{BASE}/home/private.html")
    private = wait_for(lambda: window_with("Zebra surprise gift"), 60)
    check("Firefox opened a private window", private, str([w["title"] for w in windows()]))
    print(f"    private window title bar: {private['title'] if private else None}")
    activate("Zebra surprise gift")
    pump(5)
    got = rows()
    check("6 a Firefox private window saves the app name only",
          got[-1].app == "Firefox" and got[-1].title == "" and "Zebra" not in text(), describe(got[-2:]))
    check("6 the private title is absent from the live view", "Zebra" not in integration.call("Now"))
    (OUT / "private-window-title.txt").write_text(private["title"] if private else "")
    browser.kill()
    other.kill()
    pump(1)
    for item in windows():
        close_window(item["title"])
    subprocess.run(["pkill", "-f", str(profile)], check=False)
    pump(3)

    print("== Suspend")
    clear_rows()
    pump(4)
    prepare_for_sleep(True)
    asleep = time.time()
    wait_for(lambda: status()["state"] == "asleep", 10)
    pump(6)
    check("4 suspended time is not recorded", status()["state"] == "asleep" and all(r.end <= asleep + 1 for r in rows()),
          f"{status()['state']} {describe(rows())}")
    prepare_for_sleep(False)
    woke = time.time()
    pump(4)
    got = rows()
    check("4 recording resumes after suspend", got[-1].start >= woke - 1.5 and got[-1].start >= asleep + 5, describe(got))

    print("== Lock and unlock")
    clear_rows()
    pump(3)
    saver.change(True)
    locked = time.time()
    pump(5)
    check("4 locked time is not recorded", status()["state"] == "locked" and all(r.end <= locked + 1 for r in rows()))
    saver.change(False)
    unlocked = time.time()
    pump(3)
    check("4 recording resumes after unlock",
          status()["state"] == "recording" and rows()[-1].start >= unlocked - 1.5, describe(rows()))

    print("== A stalled computer")
    clear_rows()
    pump(3)
    pid = recorder_pid()
    os.kill(pid, signal.SIGSTOP)
    stalled = time.time()
    pump(25)
    os.kill(pid, signal.SIGCONT)
    pump(4)
    got = rows()
    check("4 a gap the recorder slept through is not counted",
          len(got) == 2 and got[0].end <= stalled + 1.5 and got[1].start >= stalled + 24, describe(got))

    print("== No input for five minutes, with the default setting")
    check("the default delay is five minutes", config.load()["idleSeconds"] == 300)
    pointer.nudge()
    pump(1)
    pointer.nudge()
    last_input = time.time()
    clear_rows()
    pump(290)
    check("5 nothing is marked before five minutes", all(r.input for r in rows()), describe(rows()))
    pump(25)
    got = rows()
    print("    " + describe(got))
    silent = [r for r in got if not r.input]
    active = [r for r in got if r.input]
    check("5 No input is marked after five minutes, from when input stopped",
          silent and all(r.end <= last_input + 1.5 for r in active) and silent[-1].seconds >= 290,
          f"input stopped {datetime.fromtimestamp(last_input):%H:%M:%S}")

    stop_recorder()
    finish()


def system():
    install_program()
    desktop_entry("test.editor", "Editor")
    start_recorder()
    wait_for(lambda: status()["state"] == "recording")

    print("== X11 windows, as many games use")
    check("an X server for older applications is running", wait_for(lambda: os.environ.get("DISPLAY"), 10),
          os.environ.get("DISPLAY", "none"))
    x11 = subprocess.Popen([sys.executable, str(Path(__file__).with_name("appwindow.py")), "test.editor",
                            "Dungeon, floor 3"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                           env={**os.environ, "QT_QPA_PLATFORM": "xcb"})
    x11.stdout.readline()
    wait_for(lambda: window_with("Dungeon"), 20)
    activate("Dungeon")
    pump(4)
    got = rows()
    check("2 an X11 window is recorded with its title", bool(got) and got[-1].title == "Dungeon, floor 3", describe(got[-2:]))

    print("== Logout")


    def helper_processes():
        """The processes that run the program beside Python: the server of the AppImage's
        files, or the Flatpak's sandbox and bus proxy.
        """
        names = (b"bwrap", b"xdg-dbus-proxy") if FLATPAK else (b"time-tracker.appimage",)
        return session_processes(lambda command: command[0].rsplit(b"/", 1)[-1] in names)


    # The login system stops every process of the program at once, including the one
    # that provides its files. The recorder must still close cleanly.
    for attempt in range(3):
        if attempt:
            start_recorder()
            wait_for(lambda: status()["state"] == "recording")
        activate("Dungeon")
        pump(3)
        pid, servers = recorder_pid(), helper_processes()
        log_start = (OUT / "program.log").stat().st_size
        ended = time.time()
        for process in [*servers, pid]:
            os.kill(process, signal.SIGTERM)
        stopped = wait_for(lambda process=pid: not Path(f"/proc/{process}").exists()
                           or "zombie" in Path(f"/proc/{process}/status").read_text(), 15)
        pump(1)
        noise = (OUT / "program.log").read_bytes()[log_start:].decode(errors="replace")
        check(f"a stop of every program process ends cleanly (run {attempt + 1})",
              servers and stopped and "Traceback" not in noise and "Error" not in noise,
              f"{len(servers)} other processes; {noise.strip().splitlines()[-1:] }")
        check(f"the last row is completed (run {attempt + 1})", abs(rows()[-1].end - ended) <= 2,
              describe(rows()[-1:]))

    # The AppImage's files are served by a process, so at a stop they can disappear before
    # the recorder has finished. A Flatpak's cannot. Here they are removed first, and the
    # recorder is then made to load its reporter again.
    if not FLATPAK:
        start_recorder()
        wait_for(lambda: status()["state"] == "recording")
        pid, servers = recorder_pid(), helper_processes()
        log_start = (OUT / "program.log").stat().st_size
        image = next(Path(argument).parents[3] for argument in
                     Path(f"/proc/{pid}/cmdline").read_bytes().decode().split("\0") if argument.endswith("main.py"))
        for process in servers:
            os.kill(process, signal.SIGTERM)
        check("the program's files are gone while the recorder still runs",
              wait_for(lambda: not (image / "usr").exists(), 10) and integration.running(), str(image))
        subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                        "unloadScript", "s", "time-tracker-windows"], capture_output=True, check=False)
        pump(14)
        activate("Dungeon")
        pump(3)
        ended = time.time()
        os.kill(pid, signal.SIGTERM)
        wait_for(lambda: not integration.running(), 15)
        pump(1)
        noise = (OUT / "program.log").read_bytes()[log_start:].decode(errors="replace")
        check("the recorder needs none of its files after starting",
              "Traceback" not in noise and "Error" not in noise, str(noise.strip().splitlines()[-1:]))
        check("it still closes the last row", rows() and abs(rows()[-1].end - ended) <= 2, describe(rows()[-1:]))
    x11.kill()

    print("== Start with PC")
    subprocess.run(program("autostart", "on"), capture_output=True, check=True)
    generator = Path("/usr/lib/systemd/user-generators/systemd-xdg-autostart-generator")
    units = config.data_home().parent / "units"
    units.mkdir(parents=True)
    subprocess.run([str(generator), str(units), str(units), str(units)], check=True,
                   env={**os.environ, "XDG_CONFIG_HOME": os.environ["XDG_CONFIG_HOME"], "XDG_CONFIG_DIRS": "/nonexistent"})
    unit = next(units.glob(f"app-{APP_ID}@autostart.service"), None)
    text = unit.read_text() if unit else ""
    line = next((entry for entry in text.splitlines() if entry.startswith("ExecStart=")), "")
    starts = APP_ID if FLATPAK else str(APPIMAGE)
    check("7 the login system turns the entry into a service that starts the recorder",
          starts in line and "recorder" in line, line or str(list(units.iterdir())))
    finish()


def scripts():
    def scripting(method, *arguments):
        done = subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                               method, *arguments], capture_output=True, text=True, check=True)
        return done.stdout.strip()


    def other_script(name):
        path = BASE / f"{name}.js"
        path.write_text("var unused = 0;\n")
        scripting("loadScript", "ss", str(path), name)
        scripting("start")


    install_program()
    # Leaves one other script loaded, holding the number the next script will get.
    other_script("other-one")
    other_script("other-two")
    scripting("unloadScript", "s", "other-one")

    run_program("recorder")
    wait_for(integration.running)
    recording = wait_for(lambda: status()["state"] == "recording", 20)
    pump(3)
    check("the reporter runs when its script number is already taken", recording and rows(),
          f"state={status()['state']} problem={status()['problem']!r}")
    stop_recorder()
    finish()


{"record": record, "apps": apps, "system": system, "scripts": scripts}[sys.argv[1]]()
