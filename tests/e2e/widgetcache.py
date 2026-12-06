"""A widget that is replaced by a newer version shows the newer version.

Run with: session.py widgetcache.py --outputs 3
AL_OLD is the program with the older widget, AL_NEW the program with the newer one.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess

from lib import OUT, check, finish, pump, screenshot, wait_for
from activitylog import integration

old = Path(os.environ["AL_OLD"])
new = Path(os.environ["AL_NEW"])
programs = Path.home() / "AppImages"
programs.mkdir(parents=True, exist_ok=True)
for name, source in (("old", old), ("new", new)):
    shutil.copyfile(source, programs / f"{name}.appimage")
    (programs / f"{name}.appimage").chmod(0o755)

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
        "var out = []; desktops().forEach(function (d) { d.widgets('org.activitylog.widget').forEach(function (w) {"
        " var g = w.geometry; var s = screenGeometry(d.screen); out.push({x: s.x + g.x, y: s.y + g.y, "
        "width: g.width, height: g.height}); }); }); print(JSON.stringify(out));"))[0]
    full = screenshot(f"cache-{name}-desktop")
    target = OUT / f"cache-{name}.png"
    subprocess.run(["magick", str(full), "-crop", f"{where['width']}x{where['height']}+{where['x']}+{where['y']}",
                    "+repage", str(target)], check=True)
    return target


def run(program, *arguments):
    return subprocess.run([str(programs / f"{program}.appimage"), *arguments], capture_output=True, text=True,
                          timeout=60)


run("old", "widget", "on")
pump(8)
first = widget_picture("first")
check("the older widget is shown", first.exists())
run("new", "widget", "off")
pump(2)
run("new", "widget", "on")
pump(8)
second = widget_picture("second")
different = subprocess.run(["compare", "-metric", "AE", "-fuzz", "8%", str(first), str(second), "null:"],
                           capture_output=True, text=True).stderr.split()[0]
check("the newer widget is shown in place of the older one", int(float(different)) > 300,
      f"{different} pixels differ")
run("new", "widget", "off")
shell.kill()
activity_service.kill()
finish()
