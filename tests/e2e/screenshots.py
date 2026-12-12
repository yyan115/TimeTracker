"""The pictures of the README, taken with made-up data.

Run with: session.py screenshots.py --width 1920 --height 1200
The pictures go to the output folder, in "screenshots". They all have the same size.
"""
from datetime import datetime, timedelta
import os
from pathlib import Path
import shutil
import sys
import time

from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

config_home = Path(os.environ["XDG_CONFIG_HOME"])
config_home.mkdir(parents=True, exist_ok=True)
shutil.copy("/usr/share/color-schemes/BreezeLight.colors", config_home / "kdeglobals")
qt_application = QApplication(sys.argv[:1])

from lib import (APPIMAGE, OUT, TestWindow, activate, check, finish, install_appimage, paths, pump,  # noqa: E402
                 set_settings, start_recorder, stop_recorder, today, use_design)
from timetracker import app as gui, marks, store  # noqa: E402
import design  # noqa: E402
import sample  # noqa: E402
import uikit  # noqa: E402

WIDTH, HEIGHT = 1000, 720
target = OUT / "screenshots"
target.mkdir(exist_ok=True)
os.environ["APPIMAGE"] = str(APPIMAGE)
install_appimage()
sample.desktop_entries()
base = today()
sample.history(base, days=30)
sample.write(base, sample.today_rows(base, time.time(), hours=9))

# A day with a break at lunch that counts as away, and a call inside it that the day is marked present for.
showcase = next(day for day in (base - timedelta(days=back) for back in range(1, 12))
                if day.toordinal() % 3 != 0 and day.weekday() < 5 and store.day_path(paths.data_dir(), day).exists())
lunch = next(r for r in store.read_day(paths.data_dir(), showcase) if not r.input and r.seconds >= 3600)
marks.add(paths.data_dir(), lunch.start + 20 * 60, lunch.start + 50 * 60, "here")

set_settings(reminders=[{"match": "Space Quest", "minutes": 45}, {"match": "YouTube", "minutes": 30}],
             excluded=["Private Browsing", "Steam", "diary"])
windows = [TestWindow("sample.kate", "budget.py — household — Kate"),
           TestWindow("sample.firefox", "Python documentation — Mozilla Firefox"),
           TestWindow("sample.chat", "# study-group — Chat"),
           TestWindow("sample.game", "Space Quest, level 12")]
start_recorder()
activate("budget.py")
pump(4)

use_design()
gui.configure(qt_application)
engine, backend = gui.create(qt_application)
window = engine.rootObjects()[0]
uikit.attach(window)
window.setWidth(WIDTH)
window.setHeight(HEIGHT)
pump(3)


def shot(name):
    pump(1.0)
    image = window.grabWindow()
    assert (image.width(), image.height()) == (WIDTH, HEIGHT), (image.width(), image.height())
    image.save(str(target / f"{name}.png"))


def show_today():
    design.open_page("now")
    activate("budget.py")  # The window in front is the one being recorded, not this one.
    pump(3)


def show_day():
    design.open_page("history")
    month = f"month:{showcase:%Y-%m}"
    design.show_periods()
    if uikit.find(f"period_day:{showcase.isoformat()}") is None:
        uikit.click("expand_" + month)
    uikit.click(f"period_day:{showcase.isoformat()}")
    design.show_timeline()


def show_week():
    design.open_page("history")
    design.select_period("week")
    design.show_totals()


def show_settings():
    design.open_page("settings")
    section = uikit.anywhere("section_recording")
    flickable = uikit.flickable_of(section)
    top = section.mapToItem(flickable.property("contentItem"), QPointF(0, 0)).y()
    flickable.setProperty("contentY", top - 24)


SCREENS = (("today", show_today), ("history-day", show_day), ("history-week", show_week), ("settings", show_settings))
for name, show in SCREENS:
    show()
    shot(name)
check("every picture was taken", all((target / f"{name}.png").exists() for name, _ in SCREENS), str(target))
stop_recorder()
for other in windows:
    other.close()
del engine
finish()
