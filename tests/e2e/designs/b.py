"""How to move around design B. The checks themselves are in ui.py.

Each design has its own copy of this file. It only opens pages and scrolls.
"""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from lib import pump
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
_SETTINGS = (("right", ("startWithPcSwitch", "widgetSwitch", "themeCombo", "designCombo", "zoomCombo")),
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
    if find("periodPopupList") is not None:
        press(Qt.Key.Key_Escape)
        pump(0.3)
    click({"now": "tabNow", "history": "tabHistory", "settings": "tabSettings"}[name])


def show_periods():
    """Makes the list of periods visible: in the side bar, or from the button of a narrow window."""
    if find("period_today") is None and find("periodMore") is not None:
        click("periodMore")


def select_period(key):
    show_periods()
    if find("period_" + key) is None:
        scroll_into_view("period_" + key)
    click("period_" + key)


def show_totals():
    """Makes the totals per app visible."""
    if find("totalsList") is None and find("viewApps") is not None:
        click("viewApps")


def show_timeline():
    """Makes the timeline visible."""
    if find("timelineList") is None and find("viewTimeline") is not None:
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
    if find("periodMore") is not None:
        click("periodMore")


def extra_views():
    """Screens the layout test visits besides the pages."""
    return (("picker", _picker), ("dialog-delete", _dialog), ("periods", _periods))


def close_extras():
    """Closes pop-ups and dialogs left open by a view."""
    if find("cancelDeleteButton") is not None:
        click("cancelDeleteButton")
    if find("excludedFieldList") is not None:
        click("excludedFieldOpen")
    if find("periodPopupList") is not None:
        press(Qt.Key.Key_Escape)
        pump(0.3)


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
    check("d a narrow window has a button for the periods in place of the list",
          find("periodMore") is not None and find("period_today") is None)
    click("periodMore")
    pump(0.5)
    check("d the button lists the periods", find("period_yesterday") is not None)
    press(Qt.Key.Key_Escape)
    pump(0.5)
    check("d Escape closes that list", find("periodPopupList") is None)
    click("periodMore")
    pump(0.5)
    click("period_week")
    pump(0.5)
    check("d choosing from that list closes it and shows the period",
          find("periodPopupList") is None and label("periodHeading") == "Last 7 days", label("periodHeading"))
    window.setProperty("width", width)
    pump(1)
