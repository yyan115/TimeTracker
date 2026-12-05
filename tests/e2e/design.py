"""How to move around design B. The checks themselves are in ui.py.

Each design has its own copy of this file. It only opens pages and scrolls.
"""
from PySide6.QtCore import Qt

from lib import pump
import uikit
from uikit import anywhere, click, find, press, scroll_into_view, scroll_to_end

# Scroll bars with the cells that must stay clear of them.
SCROLL_BARS = (("totalsBar", {"cellFocused", "cellIdle", "cellBackground"}),
               ("timelineBar", {"entryDuration", "deleteEntryButton"}))

SETTINGS_SECTIONS = ("general", "recording", "reminders", "records", "privacy")
# Shown at every size on the first page.
TEXT_PROBE = "focusedApp"

# Items that must share an edge, per screen of the layout test.
_TABLE = (("right", ("headFocused", "cellFocused")), ("right", ("headIdle", "cellIdle")),
          ("right", ("headBackground", "cellBackground")), ("right", ("entryDuration",)))
_SETTINGS = (("right", ("startWithPcSwitch", "widgetSwitch", "themeCombo", "zoomCombo")),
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
    if find("periodList") is not None:
        press(Qt.Key.Key_Escape)
        pump(0.3)
    click({"now": "tabNow", "history": "tabHistory", "settings": "tabSettings"}[name])


def show_periods():
    """Makes the list of periods visible."""
    if find("period_today") is None:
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
    click("section_" + section)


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
    if find("periodList") is not None:
        press(Qt.Key.Key_Escape)
        pump(0.3)
