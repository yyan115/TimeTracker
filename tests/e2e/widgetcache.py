"""A widget that is replaced by a changed one shows the changed one.

Run with: session.py widgetcache.py --outputs 3
AL_NEW is the program to test. A second copy of it with a changed widget stands in for the next version.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess

from lib import (OUT, check, finish, pump, screenshot, wait_for)
from timetracker import integration

new = Path(os.environ["AL_NEW"])
programs = Path.home() / "AppImages"
programs.mkdir(parents=True, exist_ok=True)
for name in ("old", "new"):
    shutil.copyfile(new, programs / f"{name}.appimage")
    (programs / f"{name}.appimage").chmod(0o755)
# The next version: the same program with another heading in its widget.
subprocess.run([str(programs / "new.appimage"), "--appimage-extract"], cwd=programs, capture_output=True, check=True)
screen = programs / "squashfs-root/usr/lib/time-tracker/timetracker/widget/contents/ui/screen.qml"
text = screen.read_text()
assert text.count('text: "Time Tracker"') == 1
screen.write_text(text.replace('text: "Time Tracker"', 'text: "Time Tracker changed"'))
changed = programs / "squashfs-root/AppRun"

activity_service = subprocess.Popen(["/usr/libexec/kactivitymanagerd"], stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
pump(4)
shell = subprocess.Popen(["plasmashell", "--no-respawn"], stdout=open(OUT / "plasmashell-cache.log", "wb"),
                         stderr=subprocess.STDOUT)


def ready():
    try:
        return integration.plasma("print(desktops().filter(function (d) { return d.screen >= 0; }).length);") == "3"
    except integration.IntegrationError:
        return False


check("a Plasma desktop is running", wait_for(ready, 90, 1))
pump(8)


def widget_picture(name):
    where = json.loads(integration.plasma(
        "var out = []; desktops().forEach(function (d) { d.widgets('org.timetracker.widget').forEach(function (w) {"
        " var g = w.geometry; var s = screenGeometry(d.screen); out.push({x: s.x + g.x, y: s.y + g.y, "
        "width: g.width, height: g.height}); }); }); print(JSON.stringify(out));"))[0]
    full = screenshot(f"cache-{name}-desktop")
    target = OUT / f"cache-{name}.png"
    subprocess.run(["magick", str(full), "-crop", f"{where['width']}x{where['height']}+{where['x']}+{where['y']}",
                    "+repage", str(target)], check=True)
    return target


def run(program, *arguments):
    command = changed if program == "new" else programs / "old.appimage"
    return subprocess.run([str(command), *arguments], capture_output=True, text=True, timeout=60, check=False)


run("old", "widget", "on")
pump(8)
first = widget_picture("first")
check("the widget is shown", first.exists())
run("new", "widget", "off")
pump(2)
run("new", "widget", "on")
pump(8)
second = widget_picture("second")
different = subprocess.run(["compare", "-metric", "AE", "-fuzz", "8%", str(first), str(second), "null:"],
                           capture_output=True, text=True, check=False).stderr.split()[0]
check("the changed widget is shown in place of the first one", int(float(different)) > 300,
      f"{different} pixels differ")


def strong_red(picture):
    """Pixels of strong red. Plasma draws a large red symbol when a widget does not load."""
    from PySide6.QtGui import QColor, QImage
    image = QImage(str(picture))
    count = 0
    for y in range(image.height()):
        for x in range(image.width()):
            color = QColor(image.pixel(x, y))
            if color.red() > 170 and color.green() < 70 and color.blue() < 80:
                count += 1
    return count


# The widget has at most a small red dot. The error symbol is much larger.
check("the changed widget loaded without an error", strong_red(second) < 400, f"{strong_red(second)} red pixels")
check("the first widget loaded without an error", strong_red(first) < 400, f"{strong_red(first)} red pixels")
run("new", "widget", "off")
shell.kill()
activity_service.kill()
finish()
