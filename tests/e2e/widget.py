"""The desktop widget on a real Plasma shell, both switches, and removal.

Run with: session.py widget.py --outputs 3
AL_THEME=dark switches the colour scheme.
"""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

THEME = os.environ.get("AL_THEME", "light")
config_home = Path(os.environ["XDG_CONFIG_HOME"])
config_home.mkdir(parents=True, exist_ok=True)
scheme = "BreezeDark" if THEME == "dark" else "BreezeLight"
shutil.copy(f"/usr/share/color-schemes/{scheme}.colors", config_home / "kdeglobals")

from lib import (APPIMAGE, OUT, Pointer, TestWindow, activate, check, client, close_window, config,  # noqa: E402
                 desktop_entry, finish, install_appimage, kwin, paths, pump, rows, run_appimage, screenshot,
                 set_settings, start_recorder, status, stop_recorder, store, today, use_design, wait_for, window_with,
                 windows)
from activitylog import integration  # noqa: E402

os.environ["APPIMAGE"] = str(APPIMAGE)
install_appimage()
desktop_entry("test.editor", "Editor")
desktop_entry("test.game", "Game")
use_design()  # The widget follows the layout of the window.

# Plasma creates desktops only for an activity.
activity_service = subprocess.Popen(["/usr/libexec/kactivitymanagerd"], stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
pump(4)
shell = subprocess.Popen(["plasmashell", "--no-respawn"], stdout=open(OUT / "plasmashell.log", "wb"),
                         stderr=subprocess.STDOUT)


def shell_ready():
    try:
        return integration.plasma("print(desktops().filter(function (d) { return d.screen >= 0; }).length);") == "3"
    except integration.IntegrationError:
        return False


check("a Plasma desktop with three screens is running", wait_for(shell_ready, 90, 1))
pump(8)
screens = json.loads(integration.plasma(
    "var all = []; desktops().forEach(function (d) { if (d.screen >= 0) { var g = screenGeometry(d.screen); "
    "all.push({screen: d.screen, x: g.x, y: g.y, width: g.width, height: g.height}); } }); print(JSON.stringify(all));"))
rightmost = max(screens, key=lambda s: s["x"] + s["width"])
print(f"    screens {screens}")


def command(*arguments):
    done = subprocess.run([str(APPIMAGE), *arguments], capture_output=True, text=True, timeout=60)
    return done.returncode, done.stdout.strip() + done.stderr.strip()


def placed():
    return json.loads(integration.plasma(
        "var out = []; desktops().forEach(function (d) { d.widgets('org.activitylog.widget').forEach(function (w) {"
        " var g = w.geometry; out.push({screen: d.screen, x: g.x, y: g.y, width: g.width, height: g.height}); }); });"
        " print(JSON.stringify(out));"))


print("== Switches")
code, output = command("widget", "on")
check("8 the widget switch succeeds", code == 0, output)
pump(5)
where = placed()
print(f"    widget {where}")
check("8 one widget is on the rightmost screen",
      len(where) == 1 and where[0]["screen"] == rightmost["screen"], str(where))
frame = where[0]
check("8 the widget sits at the top right",
      rightmost["width"] - (frame["x"] + frame["width"]) <= 48 and frame["y"] <= 48,
      f"right gap {rightmost['width'] - frame['x'] - frame['width']}, top gap {frame['y']}")
code, output = command("widget", "on")
check("8 switching it on twice adds no second widget", code == 0 and len(placed()) == 1, output)
check("8 the switch reads on", integration.widget_enabled())
code, output = command("autostart", "on")
check("8 Start with PC adds the autostart entry", code == 0 and integration.autostart_file().exists()
      and integration.menu_file().exists(), output)

# Widget content area on the combined desktop.
left, top = rightmost["x"] + frame["x"], rightmost["y"] + frame["y"]


def widget_shot(name):
    full = screenshot(f"{THEME}-desktop-{name}")
    subprocess.run(["magick", str(full), "-crop", f"{frame['width'] + 24}x{frame['height'] + 24}+{left - 12}+{top - 12}",
                    "+repage", str(OUT / f"{THEME}-widget-{name}.png")], check=True)


print("== Widget states")
pump(4)
widget_shot("not-running")
editor = TestWindow("test.editor", "Quarterly report.odt — Editor")
game = TestWindow("test.game", "Space Quest, level 12")
start_recorder()
activate("Space Quest")
pump(4)
activate("Quarterly report")
pump(14)
widget_shot("recording")

pointer = Pointer()
pause_at = (left + int(os.environ.get("AL_PAUSE_X", 50)), top + frame["height"] - int(os.environ.get("AL_BUTTON_UP", 26)))
open_at = (left + frame["width"] - int(os.environ.get("AL_OPEN_X", 46)), pause_at[1])
# Minimise the test windows so that nothing covers the widget.
kwin("workspace.windowList().forEach(function (w) { if (w.normalWindow) w.minimized = true; });")
pump(1)
pointer.click(*pause_at)
check("8 Pause on the widget pauses the recorder", wait_for(lambda: status()["paused"], 8), f"clicked {pause_at}")
pump(4)
widget_shot("paused")
pointer.click(*pause_at)
check("8 Resume on the widget resumes", wait_for(lambda: not status()["paused"], 8))
pump(3)
check("8 nothing but the widget opened", window_with("Activity Log") is None, str([w["title"] for w in windows()]))
pointer.click(*open_at)
opened = wait_for(lambda: window_with("Activity Log"), 30)
check("8 Open on the widget opens the window", opened, f"clicked {open_at}: {[w['title'] for w in windows()]}")
if opened:
    pump(3)
    screenshot(f"{THEME}-desktop-app-open")
    close_window("Activity Log")
    pump(3)

settings = config.load()
for rule in settings["days"]:
    rule.update({"mode": "hours", "from": "04:00", "to": "04:01"})
set_settings(days=settings["days"])
pump(5)
check("the status names the next start outside recording hours",
      status()["state"] == "off" and status()["nextStart"] and status()["top"], str(status()))
widget_shot("outside-hours")
check("8 the widget lists at most three apps, without the bare desktop",
      0 < len(status()["top"]) <= 3 and "Desktop" not in [a["app"] for a in status()["top"]], str(status()["top"]))

# With nothing recorded today, the last day with records is shown.
day_before = today() - timedelta(days=1)
start = int(datetime(day_before.year, day_before.month, day_before.day, 20).timestamp())
store.day_path(paths.data_dir(), day_before).write_bytes(store.header() + b"".join(
    store.encode(store.Row(start + offset, start + offset + seconds, app, app, (), True))
    for offset, seconds, app in ((0, 3900, "Game"), (4000, 1500, "Editor"), (6000, 600, "Chat"), (7000, 60, "Mail"))))
client.call("DeleteDays", json.dumps([today().isoformat()]))
pump(5)
check("outside recording hours with nothing today, the last day's top 3 are shown",
      status()["topLabel"] == "Yesterday" and [a["app"] for a in status()["top"]] == ["Game", "Editor", "Chat"],
      str(status()))
widget_shot("last-day")
set_settings(days=config.defaults()["days"])

print("== Reminder notification")
# The recorder cannot use the internet, so the notification goes through notify-send.
activate("Quarterly")
monitor_log = open(OUT / f"{THEME}-notifications.log", "wb")
monitor = subprocess.Popen(["dbus-monitor", "--session",
                            "interface='org.freedesktop.Notifications',member='Notify'"],
                           stdout=monitor_log, stderr=subprocess.DEVNULL)
pump(1)
set_settings(reminders=[{"match": "Editor", "minutes": 1}])


def notifications():
    return (OUT / f"{THEME}-notifications.log").read_text(errors="replace").count('string "Editor: 1 minute today"')


check("n8 passing the limit raises a notification", wait_for(notifications, 80, 1), f"{notifications()} sent")
pump(1.5)
screenshot(f"{THEME}-desktop-reminder")
pump(15)
text = (OUT / f"{THEME}-notifications.log").read_text(errors="replace")
check("n8 it is sent once, with its title and the app icon",
      notifications() == 1 and '"Time limit reached"' in text and 'apps/activity-log.svg"' in text
      and 'string "desktop-entry"' in text, f"{notifications()} sent")
check("n8 the notification service accepted it", status()["problem"] == "", status()["problem"])
monitor.kill()
set_settings(reminders=[])

# The real menu entry opens the program, as the application menu would.
subprocess.Popen(["kstart", "--application", "activity-log"])
check("8 the application menu entry opens the window", wait_for(lambda: window_with("Activity Log"), 30))
close_window("Activity Log")
pump(3)

stop_recorder()
pump(5)
widget_shot("stopped")

print("== Widget removed by hand")
integration.plasma("desktops().forEach(function (d) { d.widgets('org.activitylog.widget').forEach(function (w) { w.remove(); }); });")
pump(2)
check("8 the switch reads off after removing the widget by hand", not integration.widget_enabled())
program = run_appimage()
wait_for(lambda: window_with("Activity Log"), 30)
check("12 opening the app then clears the leftover widget files", not integration.widget_dir().exists())
close_window("Activity Log")
program.wait(timeout=30)
code, output = command("widget", "on")
pump(3)
check("8 the widget can be added again", code == 0 and len(placed()) == 1, output)
stop_recorder()

print("== Removal")
records = sorted(p.name for p in paths.data_dir().glob("*.csv"))
code, output = command("widget", "off")
check("12 switching the widget off removes it", code == 0 and placed() == [] and not integration.widget_dir().exists(), output)
check("12 the menu entry stays while the other switch is on", integration.menu_file().exists())
code, output = command("autostart", "off")
check("12 switching Start with PC off removes the entries",
      code == 0 and not integration.autostart_file().exists() and not integration.menu_file().exists()
      and not integration.icon_file().exists(), output)
APPIMAGE.unlink()
home = Path.home()
left_over = []
for path in home.rglob("*"):
    name = str(path.relative_to(home))
    if path.is_file() and ("activitylog" in name.lower().replace("-", "")) and not name.startswith(
            (".local/share/activity-log/", ".config/activity-log/")):
        left_over.append(name)
# Plasma keeps its own caches of widgets and windows.
unexpected = [n for n in left_over if not n.startswith(".cache/") or n.startswith(".cache/activity-log/")]
check("12 nothing of the program remains outside records and settings", not unexpected, str(left_over))
check("12 records stay", records and sorted(p.name for p in paths.data_dir().glob("*.csv")) == records, str(records))

errors = [line for line in (OUT / "plasmashell.log").read_text(errors="replace").splitlines()
          if "org.activitylog" in line and ("Error" in line or "error" in line or "TypeError" in line)]
check("the widget reported no errors", not errors, "; ".join(errors[:3]))
editor.close()
game.close()
shell.kill()
activity_service.kill()
finish()
