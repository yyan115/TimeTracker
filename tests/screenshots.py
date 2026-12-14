"""The pictures of the README, taken with made-up data.

Run with: tests/run.py screenshots
The pictures go to build/test-results/screenshots. They all have the same size. The
README shows them in two rows, the light ones above the dark ones.
"""
from datetime import timedelta
import os
import time

from desktop import (APPIMAGE, OUT, TestWindow, activate, check, config, finish, install_program, pump,
                     set_settings, start_recorder, stop_recorder, today, window_application)

qt_application, screen_warnings = window_application()

import desktop  # noqa: E402
import interface  # noqa: E402
from timetracker import app as gui, store  # noqa: E402

WIDTH, HEIGHT = 1000, 720
target = OUT
target.mkdir(exist_ok=True)
os.environ["APPIMAGE"] = str(APPIMAGE)
install_program()
desktop.sample_entries()
base = today()
desktop.write_history(base, days=30)
desktop.write(base, desktop.today_rows(base, time.time(), hours=9))

# A day with a break at lunch that counts as away, and a call inside it that the day is marked present for.
showcase = next(day for day in (base - timedelta(days=back) for back in range(1, 12))
                if day.toordinal() % 3 != 0 and day.weekday() < 5 and store.day_path(config.data_dir(), day).exists())
lunch = next(r for r in store.read_day(config.data_dir(), showcase) if not r.input and r.seconds >= 3600)
store.add_mark(config.data_dir(), lunch.start + 20 * 60, lunch.start + 50 * 60, "here")

set_settings(reminders=[{"match": "Space Quest", "minutes": 45}, {"match": "YouTube", "minutes": 30}],
             ignored=["diary"], excluded=["Private Browsing", "Steam", "diary"])
windows = [TestWindow("sample.kate", "budget.py — household — Kate"),
           TestWindow("sample.firefox", "Python documentation — Mozilla Firefox"),
           TestWindow("sample.chat", "# study-group — Chat"),
           TestWindow("sample.game", "Space Quest, level 12")]
start_recorder()
activate("budget.py")
pump(4)

gui.configure(qt_application)
engine, backend = gui.create(qt_application)
window = engine.rootObjects()[0]
interface.attach(window)
window.setWidth(WIDTH)
window.setHeight(HEIGHT)
pump(3)


def shot(name):
    pump(1.0)
    image = window.grabWindow()
    assert (image.width(), image.height()) == (WIDTH, HEIGHT), (image.width(), image.height())
    image.save(str(target / f"{name}.png"))


def show_today():
    interface.open_page("now")
    activate("budget.py")  # The window in front is the one being recorded, not this one.
    pump(3)


def show_day():
    interface.open_page("history")
    month = f"month:{showcase:%Y-%m}"
    if interface.find(f"period_day:{showcase.isoformat()}") is None:
        interface.click("expand_" + month)
    interface.click(f"period_day:{showcase.isoformat()}")
    interface.show_timeline()


def show_week():
    interface.open_page("history")
    interface.select_period("week")
    interface.show_totals()


def show_calendar():
    interface.open_page("history")
    interface.select_period("week")
    interface.click("period_custom")


SCREENS = (("today", "light", show_today), ("history-day", "light", show_day),
           ("history-week", "dark", show_week), ("calendar", "dark", show_calendar))
appearance = window.property("appearance")
for name, theme, show in SCREENS:
    appearance.setTheme(theme)
    show()
    shot(name)
check("every picture was taken", all((target / f"{name}.png").exists() for name, _, _ in SCREENS), str(target))
stop_recorder()
for other in windows:
    other.close()
del engine
finish()
