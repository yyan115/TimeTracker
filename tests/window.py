"""Every control of the window, driven by mouse and keyboard events.

TT_THEME=dark switches the color scheme. Screenshots go to the part's folder in build/test-results.
"""
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import shutil

from desktop import (APPIMAGE, OUT, SANDBOXED, Pointer, TestWindow, activate, check, close_window, config, desktop_entry,
                     finish, install_program, pump, screenshot, set_settings, start_recorder, status, stop_recorder,
                     store, today, wait_for, window_application, window_with, windows)
from PySide6.QtCore import QCoreApplication, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest

THEME = os.environ.get("TT_THEME", "light")
qt_application, screen_warnings = window_application(THEME)

import interface  # noqa: E402
from interface import (anywhere, click, find, items, label, open_page, press,  # noqa: E402
                       scroll_into_view, select_period, show_timeline, show_totals, texts, choose, type_into)
from timetracker import APP_ID, app as gui, integration  # noqa: E402


def _value(item, name):
    value = item.property(name)
    return value.toVariant() if hasattr(value, "toVariant") else value


def _grab(name):
    pump(0.6)
    interface.window.grabWindow().save(str(OUT / f"{THEME}-{name}.png"))


def _totals_line():
    return label("totalLabel")


def _point(strip, at, lane=False):
    """The place of a moment on the day bar, or in the mark lane under it. `at` is seconds in the day."""
    start, end = strip.property("viewFrom"), strip.property("viewTo")
    y = strip.property("barHeight") / 2
    if lane:
        y = strip.property("barHeight") + strip.property("laneGap") + strip.property("lane") / 2
    return strip.mapToScene(QPointF((at - start) / (end - start) * strip.width(), y)).toPoint()


def _right_click(point):
    QTest.mouseClick(interface.window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, point)
    pump(0.7)


def _right_drag(start, end):
    window = interface.window
    QTest.mouseMove(window, start)
    QTest.mousePress(window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, start)
    for step in range(1, 7):
        QTest.mouseMove(window, start + (end - start) * step / 6)
        pump(0.05)
    QTest.mouseRelease(window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, end)
    pump(0.7)


def _wheel(point, notches):
    """Ctrl + scroll at a place in the window. Positive notches scroll up."""
    window = interface.window
    QTest.mouseMove(window, point)
    pump(0.3)
    event = QWheelEvent(QPointF(point), QPointF(window.mapToGlobal(point)), QPoint(0, 0), QPoint(0, 120 * notches),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.ControlModifier,
                        Qt.ScrollPhase.NoScrollPhase, False)
    QCoreApplication.sendEvent(window, event)
    pump(0.6)


def _top(name):
    item = find(name)
    return item.mapToScene(QPointF(0, 0)).y() if item is not None else None


def _entry(start_text):
    """The timeline entry that starts at a time."""
    for item in items():
        if item.objectName() == "entry" and item.isVisible() and str(_value(item, "startShort")) == start_text:
            return item
    return None


def away_checks(check, backend, day):
    """Away time, marks, zoom and the away limit, on a day that has a run of two hours without input.

    The day holds 30 minutes with input, 2 hours without input (away), 20 minutes with input,
    40 minutes without input (idle) and 10 minutes with input. It starts at 09:00.
    """
    window = interface.window
    root = config.data_dir()
    normal = "Total 1h 40m · Idle 40m 00s · Away 2h 00m"
    open_page("history")
    month = f"month:{day:%Y-%m}"
    if find("expand_" + month) is not None and find(f"period_day:{day.isoformat()}") is None:
        click("expand_" + month)
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    check("a the day is shown", label("periodHeading") == f"{day:%a} {day.day} {day:%b %Y}", label("periodHeading"))
    check("a time without input over an hour is counted apart as away", _totals_line() == normal, _totals_line())
    picture = _value(find("dayStrip"), "picture")
    check("a the bar shows the run as away and the shorter one as idle",
          [s["state"] for s in picture["segments"]] == ["active", "away", "active", "idle", "active"],
          str([s["state"] for s in picture["segments"]]))
    check("a no line of notes is printed under the bar",
          not any("Faded" in t or "Drag across" in t for t in texts()))
    check("a the timeline names no other open apps", not any("Also open" in t for t in texts()))
    check("a the timeline lists the away entry with an Away badge",
          any(_value(e, "away") for e in [i for i in items() if i.objectName() == "entry"]))
    _grab("away-day")
    clock = 9 * 3600 - 4 * 3600  # 09:00, seconds after the start of the day at 04:00.
    strip = find("dayStrip")
    height, lists = strip.height(), _top("timelineList")

    # A left click opens nothing.
    click(strip)
    check("a a left click on the bar opens no menu", find("hereMenuItem") is None)

    # The whole away block, from the bar.
    _right_click(_point(strip, clock + 90 * 60))
    check("a a right click on a block offers the marks",
          all(find(name) is not None for name in ("hereMenuItem", "awayMenuItem")))
    check("a an unmarked block offers no removal", find("removeMarkMenuItem") is None)
    click("hereMenuItem")
    pump(0.8)
    saved = store.load_marks(root)
    check("a I was here marks the whole block",
          len(saved) == 1 and saved[0].kind == "here" and saved[0].end - saved[0].start == 7200
          and _totals_line() == "Total 3h 40m · Idle 40m 00s", f"{saved} {_totals_line()}")
    check("a the mark file is readable only by the user",
          oct(config.data_dir().joinpath("marks.csv").stat().st_mode & 0o777) == "0o600")
    check("a marking moves nothing on the page",
          find("dayStrip").height() == height and _top("timelineList") == lists,
          f"{find('dayStrip').height()} {_top('timelineList')} against {height} {lists}")
    _right_click(_point(find("dayStrip"), clock + 90 * 60, lane=True))
    check("a a right click on a mark offers to remove it", find("removeMarkMenuItem") is not None)
    click("removeMarkMenuItem")
    pump(0.8)
    check("a removing the mark restores the totals", not store.load_marks(root) and _totals_line() == normal, _totals_line())

    # A range selected with the right button.
    strip = find("dayStrip")
    begins = _value(strip, "picture")["begins"]
    second = (strip.property("viewTo") - strip.property("viewFrom")) / strip.width()  # Seconds in a pixel.
    _right_drag(_point(strip, clock + 40 * 60), _point(strip, clock + 140 * 60))
    check("a a right drag selects a range and offers the marks",
          find("hereMenuItem") is not None and find("daySelection") is not None)
    _grab("selected-range")
    click("hereMenuItem")
    pump(0.8)
    saved = store.load_marks(root)
    check("a the mark covers the selected range",
          len(saved) == 1 and abs(saved[0].start - begins - clock - 40 * 60) <= 2 * second
          and abs(saved[0].end - begins - clock - 140 * 60) <= 2 * second,
          str([(m.start - begins - clock, m.end - begins - clock) for m in saved]))
    check("a the selection goes with the menu", find("daySelection") is None)
    check("a the mark is drawn under the bar",
          sum(1 for i in items() if i.objectName() == "dayMark" and i.isVisible()) == 1)
    _grab("away-marked")
    _right_click(_point(find("dayStrip"), clock + 90 * 60, lane=True))
    click("removeMarkMenuItem")
    pump(0.8)
    # The ends snap to a stretch that starts or ends nearby.
    edge = 3 * second
    _right_drag(_point(find("dayStrip"), clock + 30 * 60 + edge), _point(find("dayStrip"), clock + 150 * 60 - edge))
    click("hereMenuItem")
    pump(0.8)
    saved = store.load_marks(root)
    check("a the ends of a selection snap to the edges of a block",
          len(saved) == 1 and saved[0].start - begins == clock + 30 * 60 and saved[0].end - saved[0].start == 7200,
          str([(m.start - begins - clock, m.end - m.start) for m in saved]))
    _right_click(_point(find("dayStrip"), clock + 90 * 60, lane=True))
    click("removeMarkMenuItem")
    pump(0.8)

    # From a timeline entry.
    entry = _entry("11:30")
    _right_click(entry.mapToScene(QPointF(entry.width() / 2, entry.height() / 2)).toPoint())
    check("a a timeline entry offers the marks with its other actions",
          all(find(name) is not None for name in ("hereMenuItem", "awayMenuItem",
                                                  "excludeAppMenuItem", "deleteEntryMenuItem")))
    click("awayMenuItem")
    pump(0.8)
    check("a I was away takes the entry out of the total",
          _totals_line() == "Total 1h 20m · Idle 40m 00s · Away 2h 20m", _totals_line())
    marked_marks = store.load_marks(root)
    press(Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    pump(0.8)
    check("u Ctrl + Z undoes a mark", not store.load_marks(root) and _totals_line() == normal,
          f"{store.load_marks(root)} {_totals_line()}")
    check("u and moves nothing on the page", _top("timelineList") == lists, f"{_top('timelineList')} against {lists}")
    press(Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    pump(0.8)
    check("u Ctrl + Shift + Z redoes it", store.load_marks(root) == marked_marks,
          f"{store.load_marks(root)} {_totals_line()}")
    # A text field keeps these keys for its own text.
    type_into("searchField", "r", submit=False)
    press(Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    pump(0.8)
    check("u Ctrl + Z in the search field leaves the marks",
          store.load_marks(root) == marked_marks and find("searchField").property("text") != "r",
          f"{find('searchField').property('text')!r} {store.load_marks(root)}")
    type_into("searchField", "", submit=False)
    find("searchField").setProperty("focus", False)
    pump(0.8)
    entry = _entry("11:30")
    _right_click(entry.mapToScene(QPointF(entry.width() / 2, entry.height() / 2)).toPoint())
    ink = find("removeMarkMenuItem").property("ink")
    check("a Remove mark is red", ink.red() > ink.green() * 1.5 and ink.red() > ink.blue() * 1.5, ink.name())
    _grab("remove-mark")
    click("removeMarkMenuItem")
    pump(0.8)
    check("a the entry's mark can be removed", not store.load_marks(root) and _totals_line() == normal, _totals_line())
    press(Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    pump(0.8)
    check("u Ctrl + Z brings a removed mark back", store.load_marks(root) == marked_marks, str(store.load_marks(root)))
    # A change on a day that is not on screen is named.
    click("period_today")
    pump(0.8)
    press(Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    pump(0.8)
    check("u undoing on another day says what changed",
          (label("historyMessage") or "").startswith("Undone: I was away on "), label("historyMessage"))
    press(Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    pump(0.8)
    check("u and so does redoing", (label("historyMessage") or "").startswith("Redone: I was away on "),
          label("historyMessage"))
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    entry = _entry("11:30")
    _right_click(entry.mapToScene(QPointF(entry.width() / 2, entry.height() / 2)).toPoint())
    click("removeMarkMenuItem")
    pump(0.8)
    check("u the mark is removed again", not store.load_marks(root), str(store.load_marks(root)))

    # Zoom.
    check("a the whole day is shown at first", find("zoomResetButton") is None)
    strip = find("dayStrip")
    size = window.property("font").pointSizeF()
    _wheel(_point(strip, clock + 60 * 60), 3)
    start, end = strip.property("viewFrom"), strip.property("viewTo")
    check("a Ctrl + scroll over the bar zooms at the pointer",
          find("zoomResetButton") is not None and end - start < 4 * 3600 / 2 and start < clock + 60 * 60 < end,
          f"{start} to {end}")
    check("a zooming the bar leaves the text size", window.property("font").pointSizeF() == size)
    check("a zooming moves nothing on the page",
          strip.height() == height and _top("timelineList") == lists, f"{strip.height()} {_top('timelineList')}")
    labels = [t["label"] for t in _value(strip, "ticks")]
    check("a the labels follow the zoomed range",
          len(labels) >= 3 and all(text[:2] in ("09", "10", "11") for text in labels), str(labels))
    _grab("away-zoomed")
    before = strip.property("viewFrom")
    point = _point(strip, (start + end) / 2)
    QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    for step in range(1, 6):
        QTest.mouseMove(window, point - QPoint(30 * step, 0))
        pump(0.05)
    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point - QPoint(150, 0))
    pump(0.6)
    check("a dragging moves along the zoomed bar", strip.property("viewFrom") > before,
          f"{before} to {strip.property('viewFrom')}")
    QTest.mouseDClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                      _point(strip, (strip.property("viewFrom") + strip.property("viewTo")) / 2))
    pump(0.6)
    check("a a double click shows the whole day", find("zoomResetButton") is None)
    _wheel(_point(strip, clock + 60 * 60), 2)
    click("zoomResetButton")
    pump(0.6)
    check("a Whole day shows the whole day again", find("zoomResetButton") is None)
    _wheel(_point(strip, clock + 30 * 60), 40)
    start, end = strip.property("viewFrom"), strip.property("viewTo")
    labels = [t["label"] for t in _value(strip, "ticks")]
    check("a the bar zooms in to half a minute, with seconds in the labels",
          abs(end - start - 30) < 0.01 and len(labels) >= 2 and all(text.count(":") == 2 for text in labels),
          f"{end - start} {labels}")
    _grab("away-seconds")
    _right_drag(_point(strip, start + 10), _point(strip, start + 14))
    click("awayMenuItem")
    pump(0.8)
    saved = store.load_marks(root)
    check("a a few seconds can be selected and marked",
          len(saved) == 1 and 3 <= saved[0].end - saved[0].start <= 5,
          str([m.end - m.start for m in saved]))
    _right_click(_point(find("dayStrip"), saved[0].start - _value(strip, "picture")["begins"] + 1, lane=True))
    click("removeMarkMenuItem")
    pump(0.8)
    click("zoomResetButton")
    pump(0.6)
    heading = find("periodHeading")
    _wheel(heading.mapToScene(QPointF(20, heading.height() / 2)).toPoint(), 1)
    bigger = window.property("font").pointSizeF()
    check("a Ctrl + scroll elsewhere leaves the text size", bigger == size, f"{size} to {bigger}")

    # The limit is a setting.
    open_page("settings")
    check("a the away limit can be switched off", choose("awayCombo", 0))  # Never
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    check("a without a limit nothing is away", _totals_line() == "Total 3h 40m · Idle 2h 40m", _totals_line())
    open_page("settings")
    choose("awayCombo", 2)  # 1 hour
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    check("a the default limit counts the run as away again", _totals_line() == normal, _totals_line())

    # The 12-hour format.
    open_page("settings")
    check("t the time format can be chosen", choose("timeFormatCombo", 2))  # 12-hour
    scroll_into_view("dayStartField")
    check("t the start of the day is shown with AM or PM",
          label("dayStartField") == "4:00" and find("dayStartFieldPeriod") is not None, label("dayStartField"))
    type_into("dayStartField", "5:00", submit=False)
    press(Qt.Key.Key_Return)
    pump(0.8)
    check("t a typed time is saved in the 24-hour form", config.load()["dayStart"] == "05:00", config.load()["dayStart"])
    type_into("dayStartField", "14:00", submit=False)
    press(Qt.Key.Key_Return)
    pump(0.8)
    check("t an hour that does not exist with AM or PM is refused",
          config.load()["dayStart"] == "05:00" and label("dayStartField") == "5:00"
          and "AM or PM" in (label("settingsError") or ""), f"{label('dayStartField')} {label('settingsError')}")
    type_into("dayStartField", "4:00", submit=False)
    press(Qt.Key.Key_Return)
    pump(0.8)
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    shown = texts()
    check("t the timeline and the bar use AM and PM",
          any(t.endswith("AM") and "–" in t for t in shown)
          and any(t["label"].endswith(("AM", "PM")) for t in _value(find("dayStrip"), "ticks")), str(shown)[:200])
    _grab("twelve-hour")
    open_page("settings")
    choose("timeFormatCombo", 1)  # 24-hour
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)

    # The week chart splits idle time from active time and leaves out away time.
    chart = backend.loadHistory("week", "")["chart"]
    parts = [p for column in chart["days"] for p in column["parts"]]
    check("a the chart has faded parts for idle time and counts no away time",
          any(p["idle"] for p in parts) and any(column["away"] > 0 for column in chart["days"]),
          str(parts[:3]))


def _pull(item, delta):
    """Drags an item up or down by some pixels."""
    window = interface.window
    start = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
    QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    for step in range(1, 7):
        QTest.mouseMove(window, start + QPointF(0, delta * step / 6).toPoint())
        pump(0.05)
    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                       start + QPointF(0, delta).toPoint())
    pump(0.6)


def _sizes():
    """What must not change with the size of the window."""
    heading, search = find("periodHeading"), find("searchField")
    export, delete = find("exportButton"), find("deleteButton")
    return {"heading": heading.property("font").pointSizeF(), "search": search.width(),
            "export": export.width(), "delete": delete.width(), "chart": find("columnChart").height(),
            "side bar": find("tabNow").parentItem().width(),
            "columns": [name for name in ("headFocused", "headIdle", "rowLabel") if find(name) is not None]}


def history_checks(check, backend):
    """The calendar, the fixed sizes and the handle between the chart and the lists."""
    window = interface.window
    open_page("history")
    click("period_week")
    pump(0.6)
    week_total = label("totalLabel")
    click("period_custom")
    pump(0.6)
    today = backend.rangeDefaults()["to"]
    first = backend.rangeDefaults()["from"]

    def ends():
        return label("rangeFromField"), label("rangeToField")

    def shown():
        return find("yearCombo").property("currentIndex"), find("monthCombo").property("currentIndex")

    opened = ends()
    written = (backend.dateText(first), backend.dateText(today))
    check("r Custom range opens a calendar with the last 7 days selected",
          find("applyRangeButton") is not None and opened == written, str(opened))
    check("r the fields say how to type a date",
          find("rangeFromField").property("placeholderText") == backend.property("datePlaceholder"),
          find("rangeFromField").property("placeholderText"))
    check("r the calendar has no list of periods beside it", find("quickWeek") is None)
    _grab("calendar")
    check("r today can be picked and no later day",
          find("day_" + today).property("enabled")
          and not any(i.property("enabled") for i in items() if i.objectName() > "day_" + today
                      and i.objectName().startswith("day_")))
    month = shown()
    click("previousMonth")
    check("r the arrows change the month", shown() != month, f"{month} to {shown()}")
    click("nextMonth")
    check("r the calendar stops at the current month",
          shown() == month and not find("nextMonth").property("enabled"), str(shown()))
    if month[1] > 0:
        check("r a month can be chosen from its list", choose("monthCombo", month[1] - 1) and shown()[1] == month[1] - 1,
              str(shown()))
        choose("monthCombo", month[1])
    click("applyRangeButton")
    pump(0.8)
    check("r Apply shows the period between the dates",
          find("applyRangeButton") is None and " to " in (label("periodHeading") or ""), label("periodHeading"))
    columns = [i for i in items() if i.objectName() == "chartDay" and i.isVisible()]
    check("r the chart has a column for each day of the range", len(columns) == 7, str(len(columns)))
    check("r the entry in the side bar is marked while a range is shown",
          bool(find("period_custom").property("selected")))
    check("r the same days give the same total as Last 7 days", label("totalLabel") == week_total,
          f"{label('totalLabel')!r} against {week_total!r}")
    click("period_custom")
    pump(0.5)
    if find("day_" + first) is not None:
        click("day_" + today)
        check("r the first click starts a new range", ends()[1] == "", str(ends()))
        click("day_" + first)
        check("r two clicks select a range, in either order", ends() == opened, str(ends()))
        click("rangeToField")
        click("day_" + today)
        click("rangeFromField")
        click("day_" + first)
        check("r From and To change one end each", ends() == opened, str(ends()))
    click("day_" + today)
    click("applyRangeButton")
    pump(0.8)
    check("r one day shows that day", find("dayStrip") is not None and " to " not in (label("periodHeading") or ""),
          label("periodHeading"))
    click("period_custom")
    pump(0.5)

    def wrong(name):
        return bool(find(name).property("invalid"))

    type_into("rangeFromField", "2026-13-40")
    check("r a date that does not exist is marked and not taken", wrong("rangeFromField"))
    click("applyRangeButton")
    check("r Apply waits for dates that can be read", find("applyRangeButton") is not None)
    type_into("rangeFromField", (date.fromisoformat(today) + timedelta(days=1)).isoformat())
    check("r a day after today is refused", wrong("rangeFromField"))
    type_into("rangeFromField", first)
    check("r a typed date is taken", not wrong("rangeFromField") and ends()[0] == written[0], str(ends()))
    type_into("rangeToField", first)
    type_into("rangeFromField", today)
    check("r a From after To empties To", ends() == (written[1], ""), str(ends()))
    type_into("rangeFromField", first, submit=False)
    type_into("rangeToField", today, submit=False)
    _grab("calendar-typed")
    click("applyRangeButton")
    pump(0.8)
    check("r Apply takes a date that is still being typed",
          find("applyRangeButton") is None and " to " in (label("periodHeading") or ""), label("periodHeading"))
    columns = [i for i in items() if i.objectName() == "chartDay" and i.isVisible()]
    check("r and shows the typed range", len(columns) == 7, str(len(columns)))

    # A double click on a month shows or hides its days.
    month = f"month:{date.fromisoformat(today):%Y-%m}"

    def open_days():
        return sum(1 for i in items() if i.objectName().startswith("period_day:") and i.isVisible())

    before = open_days()
    row = find("period_" + month)
    point = row.mapToScene(QPointF(row.width() / 3, row.height() / 2)).toPoint()
    QTest.mouseDClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    pump(0.8)
    toggled = open_days()
    check("m a double click on a month shows or hides its days", (toggled == 0) != (before == 0),
          f"{before} to {toggled}")
    pump(0.8)  # So that the next one is not counted with it.
    QTest.mouseDClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    pump(0.8)
    check("m and a second one puts it back", open_days() == before, f"{before} to {open_days()}")
    click("period_week")
    pump(0.6)

    # Nothing but the space changes with the window.
    show_totals()
    width, height = window.property("width"), window.property("height")
    seen = {}
    for size in ((window.property("minimumWidth"), 680), (1100, 800), (1600, 900), (1800, 600)):
        window.setProperty("width", size[0])
        window.setProperty("height", size[1])
        pump(1)
        show_totals()
        seen[size] = _sizes()
    first_size = next(iter(seen.values()))
    check("r resizing the window changes no size, column or control",
          all(values == first_size for values in seen.values()), str(seen))
    window.setProperty("width", width)
    window.setProperty("height", height)
    pump(1)

    # The handle between the chart and the lists.
    chart = find("columnChart")
    divider = find("chartDivider")
    check("r the chart and its handle are shown", chart is not None and divider is not None)
    before = chart.height()
    show_totals()
    lists = find("totalsList").height()
    _pull(divider, -60)
    after = find("columnChart").height()
    check("r dragging the handle up makes the chart lower", after < before, f"{before} to {after}")
    show_totals()
    check("r the lists gain what the chart gave up", find("totalsList").height() > lists,
          f"{lists} to {find('totalsList').height()}")
    _pull(find("chartDivider"), -400)
    smallest = find("columnChart").height()
    check("r the chart stops at a readable height", 40 <= smallest < before, f"{smallest}, usual {before}")
    _pull(find("chartDivider"), 40)
    QTest.mouseDClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                      find("chartDivider").mapToScene(QPointF(find("chartDivider").width() / 2,
                                                              find("chartDivider").height() / 2)).toPoint())
    pump(0.6)
    check("r a double click gives the chart its usual height", abs(find("columnChart").height() - before) < 2,
          f"{find('columnChart').height()} against {before}")
    _grab("history-week-handle")
    window.setProperty("height", window.property("minimumHeight"))
    pump(0.8)
    check("r a low window keeps the chart at its height",
          abs(find("columnChart").height() - before) < 2, str(find("columnChart").height()))
    _grab("history-low")
    window.setProperty("height", height)
    pump(0.6)


def side_bar_checks(check):
    """The side bar and what History shows from it."""
    window = interface.window
    open_page("now")
    click("period_yesterday")
    pump(0.5)
    check("d a period in the side bar opens History from another page",
          window.property("page") == "history" and label("periodHeading") == "Yesterday", label("periodHeading"))
    check("d the side bar keeps the list of periods on every page",
          all(find("period_" + key) is not None for key in ("today", "yesterday", "week")))
    click("period_week")
    pump(0.5)
    check("d choosing Last 7 days in the side bar shows it", label("periodHeading") == "Last 7 days")
    columns = sorted((i for i in items() if i.objectName() == "chartDay" and i.isVisible()), key=lambda i: i.x())
    check("d the chart has a column for each of the 7 days", len(columns) == 7, str(len(columns)))
    filled = [c for c in columns if _value(c, "modelData")["total"] > 0]
    wanted = _value(filled[0], "modelData")["title"]
    click(filled[0])
    pump(0.5)
    check("d a column of the chart opens its day", label("periodHeading") == wanted,
          f"{label('periodHeading')!r}, wanted {wanted!r}")
    strip = find("dayStrip")
    segment = _value(strip, "picture")["segments"][0]
    shown = _value(strip, "picture")
    x = (segment["at"] + segment["seconds"] / 2 - shown["from"]) / (shown["to"] - shown["from"]) * strip.width()
    QTest.mouseMove(window, strip.mapToScene(QPointF(x, strip.property("barHeight") / 2)).toPoint())
    pump(0.8)
    check("d the day strip names the app under the pointer", strip.property("hoverText") == segment["text"],
          f"{strip.property('hoverText')!r}, wanted {segment['text']!r}")
    width = window.property("width")
    rail = find("tabNow").parentItem()
    before = rail.width()
    window.setProperty("width", window.property("minimumWidth"))
    pump(1)
    check("d a narrow window keeps the side bar with its periods and its recording state",
          all(find(name) is not None for name in ("period_today", "tabNow", "stateLabel", "stateDot"))
          and (find("pauseButton") or find("startButton")) is not None)
    check("d the side bar has one width", find("tabNow").parentItem().width() == before,
          f"{find('tabNow').parentItem().width()} against {before}")
    window.setProperty("width", width)
    pump(1)
    dot, words, button = find("stateDot"), find("stateLabel"), find("pauseButton") or find("startButton")
    left = dot.mapToScene(QPointF(0, 0)).x()
    right = words.mapToScene(QPointF(words.property("contentWidth"), 0)).x()
    middle = button.mapToScene(QPointF(button.width() / 2, 0)).x()
    check("d the recording state is centered over its button", abs((left + right) / 2 - middle) <= 1.5,
          f"state {(left + right) / 2:.1f}, button {middle:.1f}")


os.environ["APPIMAGE"] = str(APPIMAGE)
install_program()
# Icons that are a missing file, none, a file that can be read and an unknown name.
for identifier, name, icon in (("test.editor", "Editor", "/nowhere/editor.png"), ("test.game", "Game", ""),
                               ("test.chat", "Chat", str(gui.ICON)), ("test.browser", "Browser", "no-such-icon")):
    desktop_entry(identifier, name, icon)


def seed(day, entries, hour=9):
    clock = int(datetime(day.year, day.month, day.day, hour).timestamp())
    rows = []
    for app, title, minutes, also, active in entries:
        rows.append(store.Row(clock, clock + int(minutes * 60), app, title, tuple(also), active))
        clock += int(minutes * 60)
    config.ensure_private(config.data_dir())
    store.day_path(config.data_dir(), day).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))
    return rows


SAMPLE = [
    ("Editor", "Quarterly report.odt — Editor", 42, ["Browser", "Chat"], True),
    ("Browser", "Train times to the airport — Browser", 8, ["Editor", "Chat"], True),
    ("Game", "Space Quest, level 12", 65, ["Chat"], True),
    ("Browser", "How to cook rice — Video — Browser", 34, ["Chat", "Game"], False),
    ("Chat", "# general — Chat", 6, ["Browser", "Game"], True),
    ("Editor", "Quarterly report.odt — Editor", 15, ["Browser"], True),
]
base = today()
seed(base - timedelta(days=1), SAMPLE)
seed(base - timedelta(days=3), SAMPLE[:3])
seed(base - timedelta(days=45), SAMPLE[:2])
old_month = (base - timedelta(days=45))

editor = TestWindow("test.editor", "Quarterly report.odt — Editor")
game = TestWindow("test.game", "Space Quest, level 12")
chat = TestWindow("test.chat", "# general — Chat")
start_recorder()
activate("Quarterly report")
pump(6)
activate("Space Quest")
pump(3)
activate("Quarterly report")
pump(2)

gui.configure(qt_application)
engine, backend = gui.create(qt_application)
window = engine.rootObjects()[0]
interface.attach(window)
window.setWidth(960)
window.setHeight(680)
pump(3)


def shot(name):
    pump(0.8)
    window.grabWindow().save(str(OUT / f"{THEME}-{name}.png"))


timeline = backend.timeline

print("== Now")
check("7 state reads Recording", label("stateLabel") == "Recording", label("stateLabel"))
pump(2)
lettered = {t.property("app"): t.property("shade") for t in items()
            if t.objectName() == "letterTile" and t.isVisible()}
check("i an app with a missing icon file or no icon has a letter on a color",
      all(lettered.get(name, -1) >= 0 for name in ("Editor", "Game")), str(lettered))
check("i an app whose icon can be read keeps it", "Chat" not in lettered, str(lettered))
check("i the colors are saved", (config.config_dir() / "tiles.json").exists())
# The Time Tracker window itself has focus once it opens.
check("7 the focused window is shown", label("focusedApp") == "Time Tracker", label("focusedApp"))
shown = texts()
check("7 other open windows are listed",
      all(t in shown for t in ("Editor", "Game", "Chat", "Space Quest, level 12")), str(shown)[:300])
shot("now")
click("pauseButton")
check("7 Pause pauses the recorder", status()["paused"] and wait_for(lambda: label("stateLabel") == "Paused", 5))
check("7 the button reads Resume", label("pauseButton") == "Resume")
shot("now-paused")
click("pauseButton")
check("7 Resume resumes", not status()["paused"] and wait_for(lambda: label("stateLabel") == "Recording", 5))

print("== History")
open_page("history")
entries = sorted((i for i in items() if i.objectName().startswith("period_")), key=lambda i: i.y())
periods = [i.property("text") for i in entries]
check("7 periods are listed in order, starting with Today",
      periods[:5] == ["Today", "Yesterday", "Last 7 days", "Custom range…", "This month"]
      and f"{old_month:%B %Y}" in periods, str(periods))
check("7 today shows the recorded rows", timeline.rowCount() > 0 and label("periodHeading") == "Today",
      f"{timeline.rowCount()} rows")
click("period_yesterday")
check("7 Yesterday shows its rows", timeline.rowCount() == len(SAMPLE), f"{timeline.rowCount()} rows")
check("7 totals include idle time", label("totalLabel") == "Total 2h 50m · Idle 34m 00s",
      label("totalLabel"))
shot("history-yesterday")


def total_rows():
    show_totals()
    found = sorted((i for i in items() if i.isVisible() and (i.objectName().startswith("appRow_")
                    or i.objectName().startswith("titleRow_"))), key=lambda i: i.y())
    return [(i.property("kind"), i.property("label"), i.property("focused"), i.property("idle")) for i in found]


def cells():
    """The totals table as it is displayed, not as the model holds it."""
    show_totals()
    table = {}
    for item in items():
        if item.isVisible() and item.objectName().startswith("appRow_"):
            shown = {i.objectName(): i.property("text") for i in items(item) if i.objectName().startswith("cell")}
            table[item.objectName()[7:]] = (shown.get("cellFocused"), shown.get("cellIdle"))
    return table


check("7 every column of the totals table shows its values", cells() == {
    "Game": ("1h 05m", ""), "Editor": ("57m 00s", ""),
    "Browser": ("42m 00s", "34m 00s"), "Chat": ("6m 00s", "")}, str(cells()))

show_timeline()
chat_line = next(i for i in items() if i.objectName() == "entry" and i.isVisible() and i.property("app") == "Chat")
shown_line = [i.property("text") for i in items(chat_line)
              if i.isVisible() and isinstance(i.property("text"), str) and i.property("text")]
check("7 a timeline entry displays its time, app, title and duration",
      all(text in shown_line for text in interface.entry_texts("11:29:00", "11:35:00", "Chat", "# general — Chat",
                                                          "6m 00s")), str(shown_line))

print("== Titles inside an app")
check("n3 apps start collapsed", all(row[0] == "app" for row in total_rows()), str(total_rows()))
show_totals()
click("expandApp_Browser")
shown = total_rows()
position = next(i for i, row in enumerate(shown) if row[1] == "Browser")
check("n3 expanding an app lists the time of each title",
      shown[position + 1:position + 3] == [("title", "How to cook rice — Video", "34m 00s", "34m 00s"),
                                           ("title", "Train times to the airport", "8m 00s", "")], str(shown))
click("expandApp_Editor")
check("n3 several apps can be open at once", sum(row[0] == "title" for row in total_rows()) == 3, str(total_rows()))
shot("history-expanded")
click("expandApp_Browser")
click("expandApp_Editor")
check("n3 collapsing hides the titles", all(row[0] == "app" for row in total_rows()))
click("period_week")
today_rows = len([r for r in store.read_day(config.data_dir(), base) if r.seconds > 0])
check("7 Last 7 days adds the days together", abs(timeline.rowCount() - len(SAMPLE) - 3 - today_rows) <= 1,
      f"{timeline.rowCount()} rows, {today_rows} of them today")
shot("history-week")
month_key = f"month:{old_month:%Y-%m}"
click("period_" + month_key)
check("7 an older month shows its rows",
      timeline.rowCount() == 2 and label("periodHeading") == f"{old_month:%B %Y}", label("periodHeading"))
click("expand_" + month_key)
day_key = f"period_day:{old_month.isoformat()}"
check("7 a month expands into days", find(day_key) is not None)
stray = [i.objectName() for i in items() if i.objectName().startswith("period_") and i.objectName() != "period_" + month_key
         and (i.property("activeFocus") or i.property("highlighted"))]
check("7 opening a month leaves only that month marked", not stray, str(stray))
click(day_key)
check("7 a single day can be opened", timeline.rowCount() == 2)
shot("history-day")
click("expand_" + month_key)
check("7 a month collapses again", find(day_key) is None)

click("period_yesterday")
type_into("searchField", "rice", submit=False)
pump(0.8)
check("7 search filters the timeline and totals",
      timeline.rowCount() == 1 and label("totalLabel").startswith("Total 34m"), f"{timeline.rowCount()} {label('totalLabel')}")
check("7 Delete is disabled during a search", not find("deleteButton").property("enabled"))
shot("history-search")
type_into("searchField", "nothing like this", submit=False)
pump(0.8)
check("7 a search without matches says so", label("emptyLabel") == "No matches")
type_into("searchField", "", submit=False)
pump(0.8)
check("7 clearing the search restores the rows", timeline.rowCount() == len(SAMPLE))

documents = Path.home() / "Documents"
documents.mkdir(exist_ok=True)
target = documents / f"time-tracker-{(base - timedelta(days=1)).isoformat()}.csv"
before = {w["title"] for w in windows()}
click("exportButton")
dialog = wait_for(lambda: [w for w in windows() if w["title"] not in before], 20)
check("7 Export opens a save dialog", dialog, str([w["title"] for w in windows()]))
pump(1.5)
screenshot(f"{THEME}-history-export-dialog")
Pointer().key(28)  # Enter accepts the suggested name.
wait_for(target.exists, 10)
pump(1)
lines = target.read_text().splitlines() if target.exists() else []
check("n5 the suggested file name carries the date", target.exists(), str(sorted(p.name for p in documents.iterdir())))
check("7 export writes the period to one CSV file",
      len(lines) == len(SAMPLE) + 1 and lines[0] == "Start,End,Seconds,App,Title,Also open,Input,State", f"{len(lines)} lines")
check("7 the result of the export is reported", (label("historyMessage") or "").startswith("Exported 6 rows"),
      label("historyMessage"))
window.requestActivate()
pump(1)

yesterday_file = store.day_path(config.data_dir(), base - timedelta(days=1))

print("== Deleting single entries")


def entry_lines():
    show_timeline()
    return sorted((i for i in items() if i.objectName() == "entry" and i.isVisible()), key=lambda i: i.y())


def middle(item, x=0.5):
    return item.mapToScene(QPointF(item.width() * x, item.height() * 0.3)).toPoint()


def train():
    return next(i for i in entry_lines() if i.property("title").startswith("Train times"))


def delete_buttons():
    return [i for i in items(train()) if i.objectName() == "deleteEntryButton"]


check("n7 the delete button is hidden until the pointer is on the entry", delete_buttons()[0].property("opacity") == 0)
QTest.mouseMove(window, middle(train(), 0.4))
pump(0.8)
check("n7 it appears on the entry under the pointer", delete_buttons()[0].property("opacity") == 1)
click(delete_buttons()[0])
check("n7 deleting an entry asks first and names it",
      find("confirmEntryButton") is not None
      and "Train times to the airport" in (label("deleteTitle") or label("entryText") or ""),
      label("deleteTitle") or label("entryText"))
shot("history-entry-delete")
click("cancelEntryButton")
check("n7 Cancel keeps the entry", len(store.read_day(config.data_dir(), base - timedelta(days=1))) == len(SAMPLE))
QTest.mouseClick(window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, middle(train(), 0.4))
pump(0.8)
check("n7 a right click offers the same action", find("deleteEntryMenuItem") is not None)
shot("history-entry-menu")
click("deleteEntryMenuItem")
click("confirmEntryButton")
left = store.read_day(config.data_dir(), base - timedelta(days=1))
check("n7 only that entry is deleted",
      len(left) == len(SAMPLE) - 1 and not any(r.title.startswith("Train times") for r in left)
      and timeline.rowCount() == len(SAMPLE) - 1, f"{len(left)} rows, {label('historyMessage')}")
today_before = [r.start for r in store.read_day(config.data_dir(), base)]
check("n7 no row of today is doubled", len(today_before) == len(set(today_before)), str(today_before))

print("== Excluding from History")


def right_click_entry(app):
    line = next(i for i in entry_lines() if i.property("app") == app)
    QTest.mouseClick(window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, middle(line, 0.4))
    pump(0.8)


right_click_entry("Game")
shot("history-exclude-menu")
click("excludeAppMenuItem")
check("x a right click excludes the app", config.load()["excluded"] == ["Private Browsing", "Game"],
      f"{config.load()['excluded']} {label('historyMessage')}")
right_click_entry("Chat")
click("excludeTitleMenuItem")
check("x a right click excludes the title", config.load()["excluded"][-1] == "# general — Chat",
      str(config.load()["excluded"]))
check("x it says what was added", label("historyMessage").startswith("Added to Excluded apps and titles: # general — Chat"),
      label("historyMessage"))
right_click_entry("Chat")
click("excludeTitleMenuItem")
check("x the same entry is not added twice",
      len(config.load()["excluded"]) == 3 and label("historyMessage").startswith("Already"), label("historyMessage"))
set_settings(excluded=["Private Browsing"])

click("deleteButton")
press(Qt.Key.Key_Escape)
pump(0.6)
check("k Escape closes the confirmation and keeps the records",
      find("confirmDeleteButton") is None and yesterday_file.exists())
click("deleteButton")
check("7 Delete asks for confirmation", find("confirmDeleteButton") is not None)
shot("history-delete")
click("cancelDeleteButton")
check("7 Cancel keeps the records", yesterday_file.exists())
click("deleteButton")
click("confirmDeleteButton")
check("7 confirming deletes the period", not yesterday_file.exists() and timeline.rowCount() == 0
      and label("emptyLabel") == "No records", label("historyMessage"))
shot("history-empty")

print("== Away, marks and zoom")
AWAY_SAMPLE = [
    ("Editor", "Quarterly report.odt — Editor", 30, [], True),
    ("Terminal", "Lesson recording", 120, [], False),
    ("Editor", "Quarterly report.odt — Editor", 20, [], True),
    ("Browser", "How to cook rice — Video — Browser", 40, [], False),
    ("Game", "Space Quest, level 12", 10, [], True),
]
away_day = base - timedelta(days=2)
seed(away_day, AWAY_SAMPLE)
away_checks(check, backend, away_day)
history_checks(check, backend)

print("== Settings")
open_page("settings")
shot("settings")
scroll_into_view("dataPathField")
check("7 the data location is shown", find("dataPathField").property("text") == str(config.data_dir()))
scroll_into_view("startWithPcSwitch")
click("startWithPcSwitch")
entry = integration.autostart_file()
# The Flatpak installs its menu entry itself, and the desktop writes its login entry.
if SANDBOXED:
    added = wait_for(entry.exists) and APP_ID in entry.read_text() and "recorder" in entry.read_text()
else:
    added = entry.exists() and f'"{APPIMAGE}" "recorder"' in entry.read_text() and integration.menu_file().exists()
check("7 Start with PC adds the autostart entry", added, entry.read_text() if entry.exists() else "missing")
click("startWithPcSwitch")
check("7 Start with PC off removes it", not entry.exists() and not integration.menu_file().exists())
click("widgetSwitch")
check("7 without a Plasma desktop the widget switch reports why and stays off",
      "Plasma" in (label("settingsError") or "") and not find("widgetSwitch").property("checked"),
      label("settingsError"))
integration.widget_dir().exists() and shutil.rmtree(integration.widget_dir())
integration.sync_menu()

open_page("now")
open_page("settings")


def background():
    image = window.grabWindow()
    return image.pixelColor(image.width() - 3, image.height() - 3).lightness()


def saved_window():
    return json.loads((config.config_dir() / "window.json").read_text())


print("== Theme")
system_light = THEME == "light"
check("n1 the window starts with the desktop's colors", (background() > 128) == system_light, str(background()))
for index, (name, bright) in enumerate((("Light", True), ("Dark", False)), start=1):
    scroll_into_view("themeCombo")
    choose("themeCombo", index)
    check(f"n1 {name} applies at once", (background() > 128) == bright and saved_window()["theme"] == name.lower(),
          f"lightness {background()}")
    shot(f"theme-{name.lower()}-settings")
    open_page("now")
    shot(f"theme-{name.lower()}-now")
    open_page("history")
    click("period_week")
    shot(f"theme-{name.lower()}-history")
    open_page("settings")
scroll_into_view("themeCombo")
choose("themeCombo", 0)
check("n1 System returns to the desktop's colors",
      (background() > 128) == system_light and saved_window()["theme"] == "system", str(background()))

print("== Text size")
appearance = engine.rootObjects()[0].property("appearance")
keys = Pointer()
CTRL, PLUS, MINUS, ZERO = 29, 13, 12, 11
frame = window_with("Time Tracker")
keys.move(frame["x"] + frame["width"] / 2, frame["y"] + frame["height"] / 2)
open_page("now")


def text_height():
    # A text that the layout shows at every size, named in interface.py.
    return find(interface.TEXT_PROBE).height()


normal = text_height()
keys.chord(CTRL, PLUS)
check("n2 Ctrl + plus makes text bigger",
      appearance.property("zoom") == 1.1 and text_height() > normal, f"{appearance.property('zoom')} {text_height()}")
keys.chord(CTRL, MINUS)
keys.chord(CTRL, MINUS)
check("n2 Ctrl + minus makes text smaller",
      appearance.property("zoom") == 0.9 and text_height() < normal, f"{appearance.property('zoom')} {text_height()}")
keys.chord(CTRL, ZERO)
check("n2 Ctrl + 0 returns to normal", appearance.property("zoom") == 1.0 and text_height() == normal)
keys.hold(CTRL, True)
keys.scroll(3)
keys.hold(CTRL, False)
pump(1)
check("n2 Ctrl + scroll leaves the text size", appearance.property("zoom") == 1.0, str(appearance.property("zoom")))
keys.chord(CTRL, PLUS)
keys.chord(CTRL, PLUS)
check("n2 the size is saved", saved_window()["zoom"] == 1.25)
from timetracker.app import Appearance  # noqa: E402
check("n2 a new window starts with the saved size", Appearance(qt_application).property("zoom") == 1.25)
def covered(bar_name, cell_names):
    """Cells whose right end lies under a visible scroll bar."""
    bar = find(bar_name)
    if bar is None or bar.property("size") >= 1:
        return [], False
    edge = bar.mapToScene(QPointF(0, 0)).x()
    hidden = [f"{i.objectName()} ends {i.mapToScene(QPointF(i.width(), 0)).x() - edge:.0f}px past"
              for i in items() if i.isVisible() and i.objectName() in cell_names
              and i.mapToScene(QPointF(i.width(), 0)).x() > edge + 0.5]
    return hidden, True


def debug_lists():
    found = []
    for name in ("totalsList", "timelineList"):
        item = find(name)
        found.append(f"{name} {item.height():.0f} of {item.property('contentHeight'):.0f}" if item else f"{name} hidden")
    return f"{', '.join(found)}, window {window.height():.0f}"


for level in (1.0, 1.5, 2.0):
    appearance.setZoom(level)
    # As short as the window may be, so that both lists need a scroll bar.
    window.setHeight(max(480, window.property("minimumHeight")))
    pump(1)
    open_page("history")
    click("period_week")
    show_totals()
    # Open apps make the list long enough to scroll in every layout. The buttons
    # are tested above; here a row may be out of view, so the model is told.
    for name in ("Browser", "Editor", "Game"):
        backend.totals.toggle(name)
    pump(0.8)  # The list takes its new rows in the next frames.
    for bar, cells_shown in interface.SCROLL_BARS:
        (show_totals if bar == "totalsBar" else show_timeline)()
        hidden, scrolling = covered(bar, cells_shown)
        check(f"x the {bar.replace('Bar', '')} scroll bar covers nothing at {int(level * 100)}%",
              scrolling and not hidden,
              f"scrolling={scrolling} {hidden[:2]} {debug_lists()}")
    for name in ("Browser", "Editor", "Game"):
        backend.totals.toggle(name)
window.setHeight(680)
pump(1)

for level in (0.7, 1.5, 2.0):
    appearance.setZoom(level)
    pump(1)
    for name in ("now", "history", "settings"):
        open_page(name)
        if name == "history":
            click("period_week")
            show_totals()
            click("expandApp_Browser")
        shot(f"zoom{int(level * 100)}-{name}")
        if name == "history":
            click("expandApp_Browser")
    scroll_into_view("zoomCombo")
    check(f"n2 the tabs and buttons stay usable at {int(level * 100)}%",
          find("zoomCombo") is not None and interface.pages_reachable())
scroll_into_view("zoomCombo")
choose("zoomCombo", 3)
check("n2 the size can be chosen in Settings", appearance.property("zoom") == 1.0 and saved_window()["zoom"] == 1.0)

widths = []
for name in ("addReminderButton", "addExcludedButton"):
    scroll_into_view(name)
    widths.append(find(name).width())
check("s the Add buttons are equally wide", abs(widths[0] - widths[1]) < 0.5, str(widths))

print("== Idle limit")
scroll_into_view("idleCombo")
check("n6 the limit starts at 5 minutes", find("idleCombo").property("currentIndex") == 2)
choose("idleCombo", 3)
check("n6 a new limit is saved", config.load()["idleSeconds"] == 600, str(config.load()["idleSeconds"]))
choose("idleCombo", 0)
check("n6 idle time can be switched off", config.load()["idleSeconds"] == 0, str(config.load()["idleSeconds"]))
open_page("history")
select_period("today")
pump(0.8)
show_totals()
check("n6 History then shows no idle time",
      "Idle" not in label("totalLabel") and find("headIdle") is None and find("cellIdle") is None, label("totalLabel"))
open_page("settings")
scroll_into_view("idleCombo")
choose("idleCombo", 2)
check("n6 and can be switched on again", config.load()["idleSeconds"] == 300)

print("== Reminders")
scroll_into_view("reminderMatch")
type_into("reminderMatch", "Game", submit=False)
click("addReminderButton")
check("n8 a reminder is added", config.load()["reminders"] == [{"match": "Game", "minutes": 45}],
      str(config.load()["reminders"]))
scroll_into_view("reminderMatch")
click(find("reminderMinutes").property("contentItem"))
press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
for character in "10":
    QTest.keyClick(window, character)
type_into("reminderMatch", "VideoSite", submit=False)
click("addReminderButton")
check("n8 a typed limit is used", config.load()["reminders"][-1] == {"match": "VideoSite", "minutes": 10},
      str(config.load()["reminders"]))
scroll_into_view("reminderMatch")
shot("settings-reminders")
click("removeReminder_0")
check("n8 a reminder is removed", [r["match"] for r in config.load()["reminders"]] == ["VideoSite"],
      str(config.load()["reminders"]))
scroll_into_view("removeReminder_0")
click("removeReminder_0")
check("no screen uses the old wording", not any("No input" in t for t in texts()))
scroll_into_view("dayMode_0")
choose("dayMode_0", 2)
check("7 a weekday can be set to Off", config.load()["days"][0]["mode"] == "off", str(config.load()["days"][0]))
choose("dayMode_0", 1)
check("7 a weekday can be set to hours",
      config.load()["days"][0]["mode"] == "hours" and find("dayFrom_0").property("enabled"))
type_into("dayFrom_0", "19:00")
type_into("dayTo_0", "23:05")
rule = config.load()["days"][0]
check("7 hours are saved", (rule["from"], rule["to"]) == ("19:00", "23:05"), str(rule))
type_into("dayFrom_0", "25:99")
check("7 an invalid time is refused and the field restored",
      config.load()["days"][0]["from"] == "19:00" and find("dayFrom_0").property("text") == "19:00"
      and "HH:MM" in label("settingsError"))
shot("settings-hours")
choose("dayMode_0", 0)
check("7 a weekday returns to All day", config.load()["days"][0]["mode"] == "all")
check("7 other weekdays were not changed", all(d["mode"] == "all" for d in config.load()["days"]))
scroll_into_view("dayStartField")
type_into("dayStartField", "05:30")
check("7 the day start is saved", config.load()["dayStart"] == "05:30")
type_into("dayStartField", "04:00")


scroll_into_view("autoDeleteCombo")
old_file = store.day_path(config.data_dir(), old_month)
choose("autoDeleteCombo", 2)
check("7 turning on auto-delete asks first", find("confirmAutoDeleteButton") is not None and old_file.exists())
shot("settings-auto-delete")
click("confirmAutoDeleteButton")
check("7 confirming applies auto-delete",
      config.load()["autoDeleteDays"] == 30 and wait_for(lambda: not old_file.exists(), 5))
choose("autoDeleteCombo", 0)
check("7 auto-delete can be turned off", config.load()["autoDeleteDays"] == 0)
interface.reveal_excluded()
type_into("excludedField", "diary")
check("7 an excluded title is added", config.load()["excluded"] == ["Private Browsing", "diary"],
      str(config.load()["excluded"]))
interface.reveal_excluded()
shot("settings-bottom")
click("removeExcluded_0")
check("7 an excluded title is removed", config.load()["excluded"] == ["Private Browsing"])
interface.reveal_excluded()
type_into("excludedField", "notes", submit=False)
click("addExcludedButton")
check("7 the Add button adds an entry", "notes" in config.load()["excluded"])
interface.reveal_excluded()
choose("excludedModeAdd", 1)  # Don't record
type_into("excludedField", "secrets")
check("7 an entry can be added as not recorded",
      config.load()["ignored"] == ["secrets"] and "secrets" in config.load()["excluded"], str(config.load()))
interface.reveal_excluded()
choose("excludedMode_1", 0)  # Hide title
check("7 an entry can be changed back to hiding its title",
      config.load()["ignored"] == [] and "secrets" in config.load()["excluded"], str(config.load()))
interface.reveal_excluded()
click("removeExcluded_1")
interface.reveal_excluded()
choose("excludedModeAdd", 0)
interface.reveal_excluded()
click("removeExcluded_0")
interface.reveal_excluded()

print("== Private windows switch")
scroll_into_view("privateSwitch")
check("p private windows are excluded by default",
      find("privateSwitch").property("checked") and config.load()["excluded"] == ["Private Browsing"])
check("p an entry that never matched says so", label("privateState") == "Not matched yet", label("privateState"))
shot("settings-private")
interface.reveal_excluded()
check("p the list holds only added entries, so the switch has no Remove button",
      find("removeExcluded_0") is None and anywhere("removeExcluded_0") is None)
type_into("excludedField", "diary")
scroll_into_view("privateSwitch")
click("privateSwitch")
check("p switching it off removes only that exclusion", config.load()["excluded"] == ["diary"]
      and not find("privateSwitch").property("checked"), str(config.load()["excluded"]))
shot("settings-private-off")
click("privateSwitch")
check("p switching it on adds the exclusion again, first", config.load()["excluded"] == ["Private Browsing", "diary"]
      and find("privateSwitch").property("checked"), str(config.load()["excluded"]))
interface.reveal_excluded()
click("removeExcluded_0")
interface.reveal_excluded()

print("== Choosing what to exclude")


def choices():
    found = sorted((i for i in items() if i.objectName() == "choice" and i.isVisible()), key=lambda i: i.y())
    return found


def choice(text):
    return next(i for i in choices() if i.property("text") == text)


def shown_choices():
    return [i.property("text") for i in choices()]


def vertical(item):
    top = item.mapToScene(QPointF(0, 0)).y()
    return top, top + item.height()


def clear_of_field():
    """Whether the visible list, not counting rows clipped away, leaves the field uncovered."""
    field_top, field_bottom = vertical(find("excludedFieldInput"))
    view = find("excludedFieldList")
    if view is None or not choices():
        return False
    top, bottom = vertical(view)
    return bottom <= field_top + 1 or top >= field_bottom - 1


def excluded_state(index):
    item = find(f"excludedState_{index}")
    return item.property("text") if item else None


click("excludedFieldOpen")
offered = shown_choices()
check("x the list offers apps and recent titles", "Game" in offered and "Editor" in offered
      and "Space Quest, level 12" in offered, str(offered))
check("x near the bottom of the window the list opens without covering the field", clear_of_field(),
      f"list {vertical(find('excludedFieldList'))} field {vertical(find('excludedFieldInput'))}")
shot("settings-picker")
click("excludedFieldOpen")
check("x the list closes again", not choices())
type_into("excludedField", "space", submit=False)
pump(1)
offered = shown_choices()
check("x typing narrows the list", offered and all("space" in t.casefold() for t in offered), str(offered))
hint = label("excludedFieldHint") or ""
check("x the effect is shown with the list, before adding",
      hint.startswith("Matches 1 title") and "In use now" in hint and label("exclusionPreview") == hint, hint)


check("x the list does not cover the field", clear_of_field())
shot("settings-picker-typed")
press(Qt.Key.Key_Down)
press(Qt.Key.Key_Return)
pump(0.5)
check("x arrow keys and Enter choose an entry",
      find("excludedFieldInput").property("text") == offered[0] and not choices()
      and config.load()["excluded"] == ["Private Browsing"], find("excludedFieldInput").property("text"))
press(Qt.Key.Key_Return)
pump(1)
check("x Enter then adds it", config.load()["excluded"] == ["Private Browsing", "Space Quest, level 12"],
      str(config.load()["excluded"]))
check("x an entry that matches an open window is marked In use now",
      wait_for(lambda: excluded_state(0) == "In use now", 8), excluded_state(0))
dot = find("excludedDot_0").property("color")
check("x its mark is green", dot.green() > dot.red() and dot.green() > dot.blue(), dot.name())
click("excludedFieldOpen")
click(choice("Editor"))
check("x a click chooses an entry", find("excludedFieldInput").property("text") == "Editor" and not choices())
click("addExcludedButton")
check("x the chosen app is added and in use", config.load()["excluded"][-1] == "Editor"
      and wait_for(lambda: excluded_state(1) == "In use now", 8), f"{config.load()['excluded']} {excluded_state(1)}")
interface.reveal_excluded()
shot("settings-exclusion-active")
game.close()
check("x after the window closes the entry says when it last matched",
      wait_for(lambda: (excluded_state(0) or "").startswith("Last matched "), 20), excluded_state(0))
shot("settings-exclusion-last")
click("removeExcluded_1")
click("removeExcluded_0")
check("x entries can be removed", config.load()["excluded"] == ["Private Browsing"])
scroll_into_view("reminderMatch")
click("reminderMatchOpen")
click(choice("Chat"))
check("x reminders offer the same choices", find("reminderMatchInput").property("text") == "Chat"
      and (label("reminderPreview") or "").startswith("Matches app Chat"),
      f"{find('reminderMatchInput').property('text')!r} {label('reminderPreview')!r}")
shot("settings-reminder-picker")
type_into("reminderMatch", "", submit=False)
interface.reveal_excluded()
before = {w["title"] for w in windows()}
scroll_into_view("openFolderButton")
click("openFolderButton")
opened = wait_for(lambda: [w for w in windows() if w["title"] not in before], 20)
check("7 Open folder opens the data location", opened and "time-tracker" in opened[0]["title"],
      str([w["title"] for w in opened or []]))
for item in opened or []:
    close_window(item["title"])

print("== Recorder not running")
window.requestActivate()
open_page("now")
stop_recorder()
pump(2)
check("7 a stopped recorder is reported", label("stateLabel") == "Recorder not running"
      and find("startButton") is not None and find("pauseButton") is None, label("stateLabel"))
shot("now-stopped")
click("startButton")
check("7 Start recorder starts it", wait_for(integration.running, 20) and wait_for(lambda: label("stateLabel") == "Recording", 10),
      f"running {integration.running()}, the window says {label('stateLabel')!r}")

print("== Today's summary")
stop_recorder()  # The records stand still while they are compared.
open_page("history")
select_period("today")
pump(0.8)
in_history = label("totalLabel").removeprefix("Total ").split(" · ")[0]
open_page("now")
pump(1)
check("t the first page shows the same total for today as History",
      in_history != "0s" and (label("todayTotal") or "").split(" · ")[0] == in_history,
      f"first page {label('todayTotal')!r}, History {in_history!r}")
side_bar_checks(check)

check("the window reported no layout or script warnings", not screen_warnings,
      f"{len(screen_warnings)}: " + " | ".join(sorted(set(screen_warnings))[:4]))
stop_recorder()
for other in (editor, game, chat):
    other.close()
del engine
finish()
