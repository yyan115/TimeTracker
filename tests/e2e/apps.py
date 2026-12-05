"""Real programs, system signals and the full five-minute no-input delay.

Run with: session.py apps.py --no-lockscreen
"""
from datetime import datetime
import subprocess
import time

from PySide6.QtCore import ClassInfo, QObject, Slot
from PySide6.QtDBus import QDBusConnection, QDBusMessage

from lib import (BASE, OUT, Pointer, activate, check, clear_rows, client, close_window, config, describe,
                 finish, install_appimage, paths, pump, rows, start_recorder, status, stop_recorder, today,
                 wait_for, window_with, windows)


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


saver = FakeScreenSaver()
session = QDBusConnection.sessionBus()
session.registerObject("/ScreenSaver", saver, QDBusConnection.RegisterOption.ExportAllSlots)
session.registerService("org.freedesktop.ScreenSaver")

# A private system bus that stands in for logind.
address = f"unix:path={BASE / 'system_bus'}"
system_daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", f"--address={address}"])
wait_for(lambda: (BASE / "system_bus").exists())
system = QDBusConnection.connectToBus(address, "fake-logind")
system.registerService("org.freedesktop.login1")


def prepare_for_sleep(sleeping):
    signal = QDBusMessage.createSignal("/org/freedesktop/login1", "org.freedesktop.login1.Manager", "PrepareForSleep")
    signal.setArguments([sleeping])
    system.send(signal)


def text():
    return (paths.data_dir() / f"{today().isoformat()}.csv").read_text()


install_appimage()
pointer = Pointer()
start_recorder(DBUS_SYSTEM_BUS_ADDRESS=address)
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
    got = [r for r in rows() if r.app == "Konsole"]
    print("    " + describe(got))
    check(f"2 Konsole is recorded as its title bar reads (title code {code})",
          got and expected in got[-1].title and expected in shown, f"title bar {shown!r}")
    steady = [r for r in got if expected in r.title]
    check(f"3 a 20 second spinner makes one row (title code {code})",
          len(steady) == 1 and steady[0].seconds >= 20, f"{len(got)} rows in total")
    konsole.kill()
    konsole.wait()
    pump(2)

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
                            env={**__import__("os").environ, "MOZ_ENABLE_WAYLAND": "1"},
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
check("6 the private title is absent from the live view", "Zebra" not in client.call("Now"))
(OUT / "private-window-title.txt").write_text(private["title"] if private else "")
browser.kill()
other.kill()
pump(1)
for item in windows():
    close_window(item["title"])
subprocess.run(["pkill", "-f", str(profile)])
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
pid = int(subprocess.run(["pgrep", "-f", "main.py recorder"], capture_output=True, text=True).stdout.split()[0])
import os
import signal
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
system_daemon.kill()
finish()
