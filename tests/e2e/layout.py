"""Every screen at several window sizes, text sizes and both themes, measured.

Run with: session.py layout.py --width 3440 --height 1920 --timeout 1800
AL_SIZES=0,3 limits the sizes, AL_THEMES=light the themes, AL_VIEWS=now the views.
Screenshots go to the output folder, under layout/.
"""
from datetime import datetime, timedelta
import os
from pathlib import Path
import shutil
import sys
import time

from PySide6.QtWidgets import QApplication

config_home = Path(os.environ["XDG_CONFIG_HOME"])
config_home.mkdir(parents=True, exist_ok=True)
shutil.copy("/usr/share/color-schemes/BreezeLight.colors", config_home / "kdeglobals")
qt_application = QApplication(sys.argv[:1])

from PySide6.QtCore import qInstallMessageHandler  # noqa: E402

screen_warnings = []


def record_message(mode, context, message):
    if ".qml" in message or ".qml" in (context.file or "") or "recursive rearrange" in message:
        screen_warnings.append(message.split("activitylog/")[-1])
    sys.stderr.write(message + "\n")


qInstallMessageHandler(record_message)

from lib import (APPIMAGE, OUT, TestWindow, activate, check, config, finish, install_appimage, paths,  # noqa: E402
                 pump, set_settings, start_recorder, stop_recorder, today, use_design)
from activitylog import app as gui  # noqa: E402
import audit  # noqa: E402
import design  # noqa: E402
import sample  # noqa: E402
import uikit  # noqa: E402

# The window of the program, a large screen, a wide one, a tall one, and the smallest window.
SIZES = ((960, 680), (1920, 1080), (3440, 1440), (1080, 1920), (720, 480))
ZOOMS = tuple(float(z) for z in os.environ.get("AL_ZOOMS", "1.0,1.5,2.0").split(","))
SHOTS = OUT / "layout"
SHOTS.mkdir(exist_ok=True)

os.environ["APPIMAGE"] = str(APPIMAGE)
install_appimage()
sample.desktop_entries()
base = today()
sample.history(base)
sample.write(base - timedelta(days=1), sample.stress_rows(base - timedelta(days=1)))
sample.write(base, sample.today_rows(base, time.time()))
set_settings(reminders=[{"match": "Space Quest", "minutes": 45}, {"match": sample.LONG_TITLE, "minutes": 1440}],
             excluded=["Private Browsing", "Steam", sample.LONG_TITLE, "diary"])

windows = [TestWindow("sample.kate", "budget.py — household — Kate"),
           TestWindow("sample.firefox", sample.LONG_TITLE),
           TestWindow("sample.chat", "# study-group — Chat"),
           TestWindow("sample.game", "Space Quest, level 12")]
start_recorder()
activate("budget.py")
pump(5)

use_design()
gui.configure(qt_application)
engine, backend = gui.create(qt_application)
window = engine.rootObjects()[0]
uikit.attach(window)
appearance = engine.rootContext().contextProperty("appearance")


def resize(width, height):
    # A window manager keeps a window from becoming smaller than it asks to be.
    window.setWidth(max(width, window.property("minimumWidth")))
    window.setHeight(max(height, window.property("minimumHeight")))
    pump(0.8)


def history_week():
    design.open_page("history")
    design.select_period("week")
    design.show_totals()


def history_month():
    design.open_page("history")
    design.select_period(f"month:{base:%Y-%m}")
    design.show_totals()


def history_long():
    design.open_page("history")
    design.select_period("yesterday")
    design.show_totals()
    design.expand_app(sample.LONG_APP)


def history_timeline():
    design.open_page("history")
    design.select_period("yesterday")
    design.show_timeline()


def settings_view(section, end):
    def show():
        design.open_page("settings")
        design.show_section(section)
        design.scroll_settings(end)
    return show


def now_page():
    design.open_page("now")


VIEWS = [("now", now_page), ("history-week", history_week), ("history-month", history_month),
         ("history-long", history_long), ("history-timeline", history_timeline)]
for section in design.SETTINGS_SECTIONS:
    VIEWS.append((f"settings-{section}", settings_view(section, False)))
    VIEWS.append((f"settings-{section}-end", settings_view(section, True)))
VIEWS += list(design.extra_views())

only = os.environ.get("AL_VIEWS", "")
found = {}
measured = 0
sizes = [SIZES[int(i)] for i in os.environ.get("AL_SIZES", "0,1,2,3,4").split(",")]
for theme in os.environ.get("AL_THEMES", "light,dark").split(","):
    appearance.setTheme(theme)
    pump(1)
    for width, height in sizes:
        print(f"== {theme} {width}x{height}", flush=True)
        resize(width, height)
        for zoom in ZOOMS:
            appearance.setZoom(zoom)
            pump(0.8)
            resize(width, height)  # The smallest window grows with the text size.
            for name, show in VIEWS:
                if only and not name.startswith(only):
                    continue
                where = f"{theme} {width}x{height} {int(zoom * 100)}% {name}"
                try:
                    show()
                    pump(0.4)
                    # Colors do not depend on the size, so contrast is measured on two of them.
                    problems = audit.audit(window, design.ALIGNED.get(name, ()),
                                           contrast=(width, height) in SIZES[:2] and zoom in (1.0, 2.0),
                                           popups_only=name.startswith("dialog"), unit=appearance.property("unit"))
                except Exception as error:  # A view that cannot be shown is a failure.
                    problems = [f"could not be shown: {type(error).__name__}: {error}"]
                measured += 1
                for problem in problems:
                    if problem not in found:
                        print(f"    new: {problem}  [{where}]", flush=True)
                if zoom == 1.0 or width == 960:
                    window.grabWindow().save(str(SHOTS / f"{theme}-{width}x{height}-{int(zoom * 100)}-{name}.png"))
                for problem in problems:
                    found.setdefault(problem, []).append(where)
                design.close_extras()

for problem, places in sorted(found.items()):
    print(f"    {problem}  [{len(places)}x, first: {places[0]}]")
check(f"{measured} screens have no cut off, overlapping, misaligned or faint text", not found, f"{len(found)} problems")
check("the window reported no layout or script warnings", not screen_warnings,
      f"{len(screen_warnings)}: " + " | ".join(sorted(set(screen_warnings))[:4]))
stop_recorder()
for other in windows:
    other.close()
del engine
finish()
