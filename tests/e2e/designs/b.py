"""How to move around design B. The checks themselves are in ui.py.

Each design has its own copy of this file. It only opens pages and scrolls.
"""
from PySide6.QtCore import QCoreApplication, QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest

from timetracker import config, marks
from timetracker.titles import without_app
from lib import OUT, paths, pump
import uikit
from uikit import anywhere, click, find, label, press, scroll_into_view, scroll_to_end

# Scroll bars with the cells that must stay clear of them.
SCROLL_BARS = (("totalsBar", {"cellFocused", "cellIdle"}),
               ("timelineBar", {"entryDuration", "deleteEntryButton"}))

SETTINGS_SECTIONS = ("general", "recording", "reminders", "records", "privacy")
# Buttons that select a period directly, with the heading each gives.
PERIOD_BUTTONS = ()
# Shown at every size on the first page.
TEXT_PROBE = "focusedApp"

# Items that must share an edge, per screen of the layout test.
_TABLE = (("right", ("headFocused", "cellFocused")), ("right", ("headIdle", "cellIdle")),
          ("right", ("entryDuration",)))
_SETTINGS = (("right", ("startWithPcSwitch", "widgetSwitch", "themeCombo", "timeFormatCombo", "designCombo",
                        "zoomCombo", "dayMode_*",
                        "dayStartField", "idleCombo", "autoDeleteCombo")),
             ("left", ("dayMode_*",)), ("left", ("dayFrom_*",)),
             ("right", ("reminderLimit",)), ("right", ("removeReminder_*", "addReminderButton")),
             ("right", ("removeExcluded_*", "addExcludedButton")), ("left", ("excludedName",)))
ALIGNED = {"history-week": _TABLE, "history-month": _TABLE, "history-long": _TABLE,
           "history-timeline": (("right", ("entryDuration",)),)}
for _section in SETTINGS_SECTIONS:
    ALIGNED[f"settings-{_section}"] = _SETTINGS


def pages_reachable():
    return all(find(name) is not None for name in ("tabNow", "tabHistory", "tabSettings"))


def open_page(name):
    """`name` is "now", "history" or "settings"."""
    click({"now": "tabNow", "history": "tabHistory", "settings": "tabSettings"}[name])


def show_periods():
    """The list of periods is always in the side bar."""


def select_period(key):
    show_periods()
    if find("period_" + key) is None:
        scroll_into_view("period_" + key)
    click("period_" + key)


def show_totals():
    """Makes the totals per app visible. In a low window the page scrolls to them."""
    if find("totalsList") is None and find("viewApps") is not None:
        scroll_into_view("viewApps")
        click("viewApps")


def show_timeline():
    """Makes the timeline visible. In a low window the page scrolls to it."""
    if find("timelineList") is None and find("viewTimeline") is not None:
        scroll_into_view("viewTimeline")
        click("viewTimeline")


def expand_app(name):
    item = anywhere("expandApp_" + name)
    if item is not None and item.isVisible():
        click(item)


def show_section(section):
    scroll_into_view("section_" + section)


def reveal(name):
    """Makes a control of the settings visible and brings it into view."""
    scroll_into_view(name)


def scroll_settings(end):
    if end:
        flickable = find("settingsScroll")
        flickable.setProperty("contentY", max(0, flickable.property("contentHeight") - flickable.height()))
        pump(0.3)


def reveal_excluded():
    """Shows the end of the exclusion list with its input field."""
    scroll_to_end("excludedField")


def reveal_auto_delete():
    scroll_into_view("autoDeleteCombo")


def entry_texts(start, end, app, title, duration, also):
    """The strings a timeline entry displays. Times are shown to the minute, and other apps are not."""
    return (f"{start[:5]} – {end[:5]}", app, without_app(title, app), duration)


def _picker():
    open_page("settings")
    reveal_excluded()
    click("excludedFieldOpen")


def _dialog():
    open_page("history")
    select_period("yesterday")
    click("deleteButton")


def _periods():
    open_page("history")
    select_period("week")


def extra_views():
    """Screens the layout test visits besides the pages."""
    return (("picker", _picker), ("dialog-delete", _dialog), ("periods", _periods))


def close_extras():
    """Closes pop-ups and dialogs left open by a view."""
    if find("cancelDeleteButton") is not None:
        click("cancelDeleteButton")
    if find("excludedFieldList") is not None:
        click("excludedFieldOpen")


def _value(item, name):
    value = item.property(name)
    return value.toVariant() if hasattr(value, "toVariant") else value


def _in_view(name):
    item = anywhere(name)
    middle = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).y()
    return item.isVisible() and 0 < middle < uikit.window.property("height")


def extra_checks(check, backend):
    """Checks of what only this layout has."""
    window = uikit.window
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
    columns = sorted((i for i in uikit.items() if i.objectName() == "chartDay" and i.isVisible()), key=lambda i: i.x())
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


def _grab(name):
    pump(0.6)
    uikit.window.grabWindow().save(str(OUT / f"light-{name}.png"))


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
    QTest.mouseClick(uikit.window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, point)
    pump(0.7)


def _wheel(point, notches):
    """Ctrl + scroll at a place in the window. Positive notches scroll up."""
    window = uikit.window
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


def _type(name, value):
    click(name)
    press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    press(Qt.Key.Key_Backspace)
    for character in value:
        QTest.keyClick(uikit.window, character)
    pump(0.2)


def _entry(title_start, start_text):
    """The timeline entry that starts at a time and is headed by a title."""
    for item in uikit.items():
        if item.objectName() == "entry" and item.isVisible() and str(_value(item, "startShort")) == start_text:
            return item
    return None


def away_checks(check, backend, day):
    """Away time, marks, zoom and the away limit, on a day that has a run of two hours without input.

    The day holds 30 minutes with input, 2 hours without input (away), 20 minutes with input,
    40 minutes without input (idle) and 10 minutes with input. It starts at 09:00.
    """
    window = uikit.window
    root = paths.data_dir()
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
          not any("Faded" in t or "Drag across" in t for t in uikit.texts()))
    check("a the timeline names no other open apps", not any("Also open" in t for t in uikit.texts()))
    check("a the timeline lists the away entry with an Away badge",
          any(_value(e, "away") for e in [i for i in uikit.items() if i.objectName() == "entry"]))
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
          all(find(name) is not None for name in ("hereMenuItem", "awayMenuItem", "timesMenuItem")))
    check("a an unmarked block offers no removal", find("removeMarkMenuItem") is None)
    click("hereMenuItem")
    pump(0.8)
    saved = marks.load(root)
    check("a I was here marks the whole block",
          len(saved) == 1 and saved[0].kind == "here" and saved[0].end - saved[0].start == 7200
          and _totals_line() == "Total 3h 40m · Idle 40m 00s", f"{saved} {_totals_line()}")
    check("a the mark file is readable only by the user",
          oct(paths.data_dir().joinpath("marks.csv").stat().st_mode & 0o777) == "0o600")
    check("a marking moves nothing on the page",
          find("dayStrip").height() == height and _top("timelineList") == lists,
          f"{find('dayStrip').height()} {_top('timelineList')} against {height} {lists}")
    _right_click(_point(find("dayStrip"), clock + 90 * 60, lane=True))
    check("a a right click on a mark offers to remove it", find("removeMarkMenuItem") is not None)
    click("removeMarkMenuItem")
    pump(0.8)
    check("a removing the mark restores the totals", not marks.load(root) and _totals_line() == normal, _totals_line())

    # A part of the block.
    _right_click(_point(find("dayStrip"), clock + 90 * 60))
    click("timesMenuItem")
    pump(0.6)
    check("a Choose times starts with the times of the block",
          label("timesFrom") == "09:30" and label("timesTo") == "11:30", f"{label('timesFrom')} {label('timesTo')}")
    _grab("choose-times")
    _type("timesFrom", "11:20")
    _type("timesTo", "09:40")
    click("timesHereButton")
    check("a a start after the end is refused", "before" in (label("timesProblem") or ""), label("timesProblem"))
    _type("timesFrom", "09:40")
    _type("timesTo", "11:20")
    click("timesHereButton")
    pump(0.8)
    check("a a chosen part counts as active and the rest stays away",
          _totals_line() == "Total 3h 20m · Idle 40m 00s · Away 20m 00s", _totals_line())
    _grab("away-marked")
    check("a the mark is drawn under the bar",
          sum(1 for i in uikit.items() if i.objectName() == "dayMark" and i.isVisible()) == 1)
    _right_click(_point(find("dayStrip"), clock + 90 * 60, lane=True))
    click("removeMarkMenuItem")
    pump(0.8)

    # From a timeline entry.
    entry = _entry("Editor", "11:30")
    _right_click(entry.mapToScene(QPointF(entry.width() / 2, entry.height() / 2)).toPoint())
    check("a a timeline entry offers the marks with its other actions",
          all(find(name) is not None for name in ("entryHereMenuItem", "entryAwayMenuItem", "entryTimesMenuItem",
                                                  "excludeAppMenuItem", "deleteEntryMenuItem")))
    click("entryAwayMenuItem")
    pump(0.8)
    check("a I was away takes the entry out of the total",
          _totals_line() == "Total 1h 20m · Idle 40m 00s · Away 2h 20m", _totals_line())
    entry = _entry("Editor", "11:30")
    _right_click(entry.mapToScene(QPointF(entry.width() / 2, entry.height() / 2)).toPoint())
    click("entryRemoveMarkMenuItem")
    pump(0.8)
    check("a the entry's mark can be removed", not marks.load(root) and _totals_line() == normal, _totals_line())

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
    heading = find("periodHeading")
    _wheel(heading.mapToScene(QPointF(20, heading.height() / 2)).toPoint(), 1)
    bigger = window.property("font").pointSizeF()
    check("a Ctrl + scroll elsewhere still changes the text size", bigger > size, f"{size} to {bigger}")
    _wheel(heading.mapToScene(QPointF(20, heading.height() / 2)).toPoint(), -1)

    # The limit is a setting.
    open_page("settings")
    check("a the away limit can be switched off", _choose("awayCombo", 0))  # Never
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    check("a without a limit nothing is away", _totals_line() == "Total 3h 40m · Idle 2h 40m", _totals_line())
    open_page("settings")
    _choose("awayCombo", 2)  # 1 hour
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    check("a the default limit counts the run as away again", _totals_line() == normal, _totals_line())

    # The 12-hour format.
    open_page("settings")
    check("t the time format can be chosen", _choose("timeFormatCombo", 2))  # 12-hour
    scroll_into_view("dayStartField")
    check("t the start of the day is shown with AM or PM",
          label("dayStartField") == "4:00" and find("dayStartFieldPeriod") is not None, label("dayStartField"))
    _type("dayStartField", "5:00")
    press(Qt.Key.Key_Return)
    pump(0.8)
    check("t a typed time is saved in the 24-hour form", config.load()["dayStart"] == "05:00", config.load()["dayStart"])
    _type("dayStartField", "14:00")
    press(Qt.Key.Key_Return)
    pump(0.8)
    check("t an hour that does not exist with AM or PM is refused",
          config.load()["dayStart"] == "05:00" and label("dayStartField") == "5:00"
          and "AM or PM" in (label("settingsError") or ""), f"{label('dayStartField')} {label('settingsError')}")
    _type("dayStartField", "4:00")
    press(Qt.Key.Key_Return)
    pump(0.8)
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    shown = uikit.texts()
    check("t the timeline and the bar use AM and PM",
          any(t.endswith("AM") and "–" in t for t in shown)
          and any(t["label"].endswith(("AM", "PM")) for t in _value(find("dayStrip"), "ticks")), str(shown)[:200])
    _grab("twelve-hour")
    open_page("settings")
    _choose("timeFormatCombo", 1)  # 24-hour
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)

    # The week chart splits idle time from active time and leaves out away time.
    chart = backend.loadHistory("week", "")["chart"]
    parts = [p for column in chart["days"] for p in column["parts"]]
    check("a the chart has faded parts for idle time and counts no away time",
          any(p["idle"] for p in parts) and any(column["away"] > 0 for column in chart["days"]),
          str(parts[:3]))


def _choose(name, index):
    """Picks an entry of a combo box in Settings. Returns whether the box was found."""
    scroll_into_view(name)
    combo = find(name)
    if combo is None:
        return False
    model = combo.property("model")
    wanted = (model.toVariant() if hasattr(model, "toVariant") else model)[index]
    click(combo)
    pump(0.5)
    entries = [i for i in uikit.items() if i.isVisible() and i.property("text") == wanted
               and (i.objectName() == "option" or "ItemDelegate" in i.metaObject().className())]
    if not entries:
        return False
    click(entries[-1])
    pump(1)
    return True


def _pull(item, delta):
    """Drags an item up or down by some pixels."""
    window = uikit.window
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
    window = uikit.window
    open_page("history")
    click("period_week")
    pump(0.6)
    week_total = label("totalLabel")
    click("period_custom")
    pump(0.6)
    check("r Custom range opens a calendar with the last 7 days selected",
          find("applyRangeButton") is not None and " to " in (label("rangeSummary") or ""), label("rangeSummary"))
    _grab("calendar")
    today = backend.rangeDefaults()["to"]
    check("r today can be picked and no later day",
          find("day_" + today).property("enabled")
          and not any(i.property("enabled") for i in uikit.items() if i.objectName() > "day_" + today
                      and i.objectName().startswith("day_")))
    month = label("shownMonth")
    click("previousMonth")
    check("r the arrows change the month", label("shownMonth") != month, f"{month} to {label('shownMonth')}")
    click("nextMonth")
    check("r the calendar stops at the current month",
          label("shownMonth") == month and not find("nextMonth").property("enabled"), label("shownMonth"))
    click("quickWeek")
    click("applyRangeButton")
    pump(0.8)
    check("r Apply shows the period between the dates",
          find("applyRangeButton") is None and " to " in (label("periodHeading") or ""), label("periodHeading"))
    columns = [i for i in uikit.items() if i.objectName() == "chartDay" and i.isVisible()]
    check("r the chart has a column for each day of the range", len(columns) == 7, str(len(columns)))
    check("r the entry in the side bar is marked while a range is shown",
          bool(find("period_custom").property("selected")))
    check("r the same days give the same total as Last 7 days", label("totalLabel") == week_total,
          f"{label('totalLabel')!r} against {week_total!r}")
    click("period_custom")
    pump(0.5)
    first = backend.rangeDefaults()["from"]
    if find("day_" + first) is not None:
        click("day_" + today)
        click("day_" + first)
        check("r two clicks select a range, in either order", " to " in (label("rangeSummary") or ""),
              label("rangeSummary"))
    click("day_" + today)
    click("applyRangeButton")
    pump(0.8)
    check("r one day shows that day", find("dayStrip") is not None and " to " not in (label("periodHeading") or ""),
          label("periodHeading"))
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
