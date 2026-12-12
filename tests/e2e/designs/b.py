"""How to move around design B. The checks themselves are in ui.py.

Each design has its own copy of this file. It only opens pages and scrolls.
"""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from timetracker import marks
from lib import OUT, paths, pump
import uikit
from uikit import anywhere, click, find, label, press, scroll_into_view, scroll_to_end

# Scroll bars with the cells that must stay clear of them.
SCROLL_BARS = (("totalsBar", {"cellFocused", "cellIdle", "cellBackground"}),
               ("timelineBar", {"entryDuration", "deleteEntryButton"}))

SETTINGS_SECTIONS = ("general", "recording", "reminders", "records", "privacy")
# Buttons that select a period directly, with the heading each gives.
PERIOD_BUTTONS = ()
# Shown at every size on the first page.
TEXT_PROBE = "focusedApp"

# Items that must share an edge, per screen of the layout test.
_TABLE = (("right", ("headFocused", "cellFocused")), ("right", ("headIdle", "cellIdle")),
          ("right", ("headBackground", "cellBackground")), ("right", ("entryDuration",)))
_SETTINGS = (("right", ("startWithPcSwitch", "widgetSwitch", "themeCombo", "designCombo", "zoomCombo", "dayMode_*",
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
    """The strings a timeline entry displays. Times are shown to the minute."""
    return (f"{start[:5]} – {end[:5]}", app, title, duration, f"Also open: {also}")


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
    window.setProperty("width", 720)
    pump(1)
    check("d a narrow window keeps the side bar with its periods and its recording state",
          all(find(name) is not None for name in ("period_today", "tabNow", "stateLabel", "stateDot"))
          and (find("pauseButton") or find("startButton")) is not None)
    rail = find("tabNow").parentItem()
    check("d the side bar takes at most a third of a narrow window", rail.width() <= window.property("width") / 3 + 1,
          f"{rail.width()} of {window.property('width')}")
    window.setProperty("width", width)
    pump(1)
    dot, words, button = find("stateDot"), find("stateLabel"), find("pauseButton") or find("startButton")
    left = dot.mapToScene(QPointF(0, 0)).x()
    right = words.mapToScene(QPointF(words.property("contentWidth"), 0)).x()
    middle = button.mapToScene(QPointF(button.width() / 2, 0)).x()
    check("d the recording state is centered over its button", abs((left + right) / 2 - middle) <= 1.5,
          f"state {(left + right) / 2:.1f}, button {middle:.1f}")


def _drag(strip, start, end):
    """Drags across the day bar from one second after the first stretch to another. Times are seconds in the day."""
    picture = _value(strip, "picture")
    window = uikit.window
    span = picture["to"] - picture["from"]
    y = strip.property("barHeight") / 2
    first = strip.mapToScene(QPointF((start - picture["from"]) / span * strip.width(), y)).toPoint()
    last = strip.mapToScene(QPointF((end - picture["from"]) / span * strip.width(), y)).toPoint()
    QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, first)
    for step in range(1, 9):
        QTest.mouseMove(window, first + (last - first) * step / 8)
        pump(0.05)
    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, last)
    pump(0.7)


def _grab(name):
    pump(0.6)
    uikit.window.grabWindow().save(str(OUT / f"light-{name}.png"))


def _totals_line():
    return label("totalLabel")


def away_checks(check, backend, day):
    """Away time, marks, zoom and the away limit, on a day that has a run of two hours without input.

    The day holds 30 minutes with input, 2 hours without input (away), 20 minutes with input,
    40 minutes without input (idle) and 10 minutes with input. It starts at 09:00.
    """
    window = uikit.window
    root = paths.data_dir()
    open_page("history")
    month = f"month:{day:%Y-%m}"
    if find("expand_" + month) is not None and find(f"period_day:{day.isoformat()}") is None:
        click("expand_" + month)
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    check("a the day is shown", label("periodHeading") == f"{day:%a} {day.day} {day:%b %Y}", label("periodHeading"))
    check("a time without input over an hour is counted apart as away",
          _totals_line() == "Total 1h 40m · Idle 40m 00s · Away 2h 00m", _totals_line())
    picture = _value(find("dayStrip"), "picture")
    check("a the bar shows the run as away and the shorter one as idle",
          [s["state"] for s in picture["segments"]] == ["active", "away", "active", "idle", "active"],
          str([s["state"] for s in picture["segments"]]))
    note = label("chartNote") or ""
    check("a the note names faded and outlined time and the drag",
          "Faded time has no input." in note and "Outlined time is away." in note and "Drag across the bar" in note, note)
    entries = sorted((i for i in uikit.items() if i.objectName() == "entry" and i.isVisible()), key=lambda i: i.y())
    check("a the timeline lists the away entry with an Away badge",
          any(_value(e, "away") for e in [i for i in uikit.items() if i.objectName() == "entry"]), str(len(entries)))

    _grab("away-day")
    clock = 9 * 3600 - 4 * 3600  # 09:00, seconds after the start of the day at 04:00.
    # Marks the middle of the away run as present.
    _drag(find("dayStrip"), clock + 40 * 60, clock + 140 * 60)
    check("a dragging across the bar offers zoom and the two marks",
          all(find(name) is not None for name in ("zoomMenuItem", "hereMenuItem", "awayMenuItem")))
    click("hereMenuItem")
    pump(0.8)
    saved = marks.load(root)
    check("a I was here saves one mark in a file only the user can read",
          len(saved) == 1 and saved[0].kind == "here" and oct(paths.data_dir().joinpath("marks.csv").stat().st_mode & 0o777) == "0o600",
          str(saved))
    length = saved[0].end - saved[0].start if saved else 0
    check("a the mark covers what was dragged, to whole minutes",
          saved and saved[0].start % 60 == 0 and saved[0].end % 60 == 0 and 95 * 60 <= length <= 105 * 60, str(saved))
    away_left = 7200 - length
    expected = (f"Total {_text(6000 + length)} · Idle 40m 00s · Away {_text(away_left)}")
    check("a the marked time counts as active and leaves the away time", _totals_line() == expected,
          f"{_totals_line()!r}, wanted {expected!r}")
    _grab("away-marked")
    check("a the mark is drawn under the bar",
          sum(1 for i in uikit.items() if i.objectName() == "dayMark" and i.isVisible()) == 1)

    # Removes it with a right click on the mark.
    strip = find("dayStrip")
    picture = _value(strip, "picture")
    span = picture["to"] - picture["from"]
    middle = (clock + 90 * 60 - picture["from"]) / span * strip.width()
    lane = strip.property("barHeight") + strip.property("laneGap") + strip.property("lane") / 2
    QTest.mouseClick(window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier,
                     strip.mapToScene(QPointF(middle, lane)).toPoint())
    pump(0.7)
    check("a a right click on a mark offers to remove it", find("removeMarkMenuItem") is not None)
    click("removeMarkMenuItem")
    pump(0.8)
    check("a removing the mark restores the totals", not marks.load(root)
          and _totals_line() == "Total 1h 40m · Idle 40m 00s · Away 2h 00m", _totals_line())

    # Marks active time as away.
    _drag(find("dayStrip"), clock + 5 * 60, clock + 25 * 60)
    click("awayMenuItem")
    pump(0.8)
    saved = marks.load(root)
    away_marked = saved[0].end - saved[0].start if saved else 0
    check("a I was away takes active time out of the total",
          saved and saved[0].kind == "away" and _totals_line()
          == f"Total {_text(6000 - away_marked)} · Idle 40m 00s · Away {_text(7200 + away_marked)}", _totals_line())
    strip = find("dayStrip")
    QTest.mouseClick(window, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier,
                     strip.mapToScene(QPointF((clock + 15 * 60 - picture["from"]) / span * strip.width(), lane)).toPoint())
    pump(0.6)
    click("removeMarkMenuItem")
    pump(0.8)
    check("a that mark is removed too", not marks.load(root), str(marks.load(root)))

    # Zoom.
    check("a the whole day is shown at first", find("zoomResetButton") is None)
    _drag(find("dayStrip"), clock + 40 * 60, clock + 80 * 60)
    click("zoomMenuItem")
    pump(0.8)
    zoom = label("zoomRange") or ""
    check("a zooming in shows the range and a way back",
          zoom.startswith("Zoomed to 09:") and find("zoomResetButton") is not None, zoom)
    _grab("away-zoomed")
    labels = [t["label"] for t in _value(find("dayStrip"), "ticks")]
    check("a the labels follow the zoomed range",
          len(labels) >= 3 and all(text[:2] in ("09", "10") for text in labels), str(labels))
    click("zoomResetButton")
    pump(0.6)
    check("a Whole day shows the whole day again", find("zoomResetButton") is None and not label("zoomRange"))

    # The limit is a setting.
    open_page("settings")
    choose = _choose("awayCombo", 0)  # Never
    check("a the away limit can be switched off", choose)
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    check("a without a limit nothing is away", _totals_line() == "Total 3h 40m · Idle 2h 40m",
          _totals_line())
    open_page("settings")
    _choose("awayCombo", 2)  # 1 hour
    open_page("history")
    click(f"period_day:{day.isoformat()}")
    pump(0.8)
    check("a the default limit counts the run as away again", _totals_line().endswith("Away 2h 00m"), _totals_line())

    # The week chart splits idle time from active time and leaves out away time.
    chart = backend.loadHistory("week", "")["chart"]
    parts = [p for column in chart["days"] for p in column["parts"]]
    check("a the chart has faded parts for idle time and counts no away time",
          any(p["idle"] for p in parts) and any(column["away"] > 0 for column in chart["days"]),
          str(parts[:3]))


def _text(seconds):
    from timetracker import history
    return history.format_duration(seconds)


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


def _type(name, value):
    click(name)
    press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    press(Qt.Key.Key_Backspace)
    for character in value:
        QTest.keyClick(uikit.window, character)
    pump(0.2)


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


def history_checks(check, backend):
    """The custom range and the handle between the chart and the lists."""
    window = uikit.window
    open_page("history")
    click("period_week")
    pump(0.6)
    # A custom range.
    click("period_custom")
    pump(0.5)
    check("r Custom range opens a dialog with the last 7 days filled in",
          find("applyRangeButton") is not None and find("rangeFrom").property("text") != ""
          and find("rangeTo").property("text") != "", f"{label('rangeFrom')!r}")
    _grab("range-dialog")
    _type("rangeFrom", "2026-13-40")
    click("applyRangeButton")
    check("r a date that does not exist is refused in the dialog",
          find("applyRangeButton") is not None and "YYYY-MM-DD" in (label("rangeProblem") or ""), label("rangeProblem"))
    defaults = backend.rangeDefaults()
    _type("rangeFrom", defaults["to"])
    _type("rangeTo", defaults["from"])
    click("applyRangeButton")
    check("r a start after the end is refused", find("applyRangeButton") is not None
          and "after" in (label("rangeProblem") or ""), label("rangeProblem"))
    _type("rangeFrom", defaults["from"])
    _type("rangeTo", defaults["to"])
    click("applyRangeButton")
    pump(0.8)
    check("r Apply shows the period between the dates",
          find("applyRangeButton") is None and " to " in (label("periodHeading") or ""), label("periodHeading"))
    columns = [i for i in uikit.items() if i.objectName() == "chartDay" and i.isVisible()]
    check("r the chart has a column for each day of the range", len(columns) == 7, str(len(columns)))
    check("r the entry in the side bar is marked while a range is shown",
          bool(find("period_custom").property("selected")))
    shown_total = label("totalLabel") or ""
    click("period_week")
    pump(0.6)
    check("r the same days give the same total as Last 7 days", (label("totalLabel") or "") == shown_total,
          f"{label('totalLabel')!r} against {shown_total!r}")
    click("period_custom")
    _type("rangeFrom", defaults["to"])
    _type("rangeTo", defaults["to"])
    click("applyRangeButton")
    pump(0.8)
    check("r one date twice shows that day", find("dayStrip").isVisible() and "to" not in (label("periodHeading") or "")
          , label("periodHeading"))
    click("period_week")
    pump(0.6)

    # The handle between the chart and the lists.
    chart = find("columnChart")
    divider = find("chartDivider")
    _grab("history-week-handle")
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
    # A low window keeps the chart.
    low = window.property("height")
    window.setProperty("height", window.property("minimumHeight"))
    pump(0.8)
    _grab("history-low")
    check("r in the lowest window the chart is still shown", find("columnChart") is not None
          and find("columnChart").height() >= 40, str(find("columnChart") and find("columnChart").height()))
    window.setProperty("height", low)
    pump(0.6)
