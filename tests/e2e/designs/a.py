"""How to move around design A. The checks themselves are in ui.py.

Each design has its own copy of this file. It only opens pages and scrolls.
"""
from PySide6.QtCore import Qt

from lib import pump
import uikit
from uikit import anywhere, click, find, label, press, scroll_into_view, scroll_to_end

# Scroll bars with the cells that must stay clear of them.
SCROLL_BARS = (("totalsBar", {"cellFocused", "cellIdle", "cellBackground"}),
               ("timelineBar", {"entryDuration", "deleteEntryButton"}))

SETTINGS_SECTIONS = ("general", "recording", "reminders", "privacy")
# Shown at every size on the first page.
TEXT_PROBE = "stateLabel"
SECTION_OF = {"startWithPc": "general", "widgetSwitch": "general", "themeCombo": "general", "designCombo": "general",
              "zoomCombo": "general",
              "autoDelete": "general", "dataPath": "general", "openFolder": "general", "day": "recording",
              "idle": "recording", "reminder": "reminders", "removeReminder": "reminders",
              "addReminder": "reminders", "excluded": "privacy", "removeExcluded": "privacy",
              "addExcluded": "privacy", "private": "privacy", "exclusion": "privacy"}

# Items that must share an edge, per screen of the layout test.
_TABLE = (("right", ("headFocused", "cellFocused")), ("right", ("headIdle", "cellIdle")),
          ("right", ("headBackground", "cellBackground")), ("right", ("entryDuration",)),
          ("left", ("entryTime",)))
ALIGNED = {
    "history-week": _TABLE, "history-month": _TABLE, "history-long": _TABLE,
    "settings-general": (("left", ("startWithPcSwitch", "widgetSwitch", "themeCombo", "designCombo", "zoomCombo",
                                   "autoDeleteCombo", "dataPathField", "openFolderButton")),),
    "settings-recording": (("left", ("dayMode_*", "dayStartField", "idleCombo")), ("left", ("dayFrom_*",))),
    "settings-reminders": (("right", ("reminderLimit",)), ("right", ("removeReminder_*", "addReminderButton"))),
    "settings-privacy": (("left", ("excludedName",)), ("right", ("removeExcluded_*", "addExcludedButton"))),
}


def _menu_if_needed(name):
    if find(name) is None and find("menuButton") is not None:
        click("menuButton")


def pages_reachable():
    """Every page can be opened: the sidebar is shown, or its button is."""
    _menu_if_needed("tabNow")
    reachable = all(find(name) is not None for name in ("tabNow", "tabHistory", "tabSettings"))
    if find("menuButton") is not None:
        press(Qt.Key.Key_Escape)
        pump(0.5)
    return reachable


def open_page(name):
    """`name` is "now", "history" or "settings"."""
    target = {"now": "tabNow", "history": "tabHistory", "settings": "tabSettings"}[name]
    _menu_if_needed(target)
    click(target)


def show_periods():
    """Makes the list of periods visible."""
    _menu_if_needed("period_today")


def select_period(key):
    show_periods()
    if find("period_" + key) is None:
        scroll_into_view("period_" + key)
    click("period_" + key)


def show_totals():
    """Makes the totals per app visible."""


def show_timeline():
    """Makes the timeline visible."""


def expand_app(name):
    item = anywhere("expandApp_" + name)
    if item is not None and item.isVisible():
        click(item)


def show_section(section):
    click("section_" + section)


def reveal(name):
    """Makes a control of the settings visible and brings it into view."""
    section = next(value for prefix, value in SECTION_OF.items() if name.startswith(prefix))
    show_section(section)
    scroll_into_view(name)


def scroll_settings(end):
    scroll = next((i for i in uikit.items() if i.objectName() == "settingsScroll" and i.isVisible()), None)
    flickable = scroll.property("contentItem")
    flickable.setProperty("contentY",
                          max(0, flickable.property("contentHeight") - flickable.height()) if end else 0)
    pump(0.3)


def reveal_excluded():
    """Shows the end of the exclusion list with its input field."""
    show_section("privacy")
    scroll_to_end("excludedField")


def reveal_auto_delete():
    reveal("autoDeleteCombo")


def entry_texts(start, end, app, title, duration, also):
    """The strings a timeline entry displays."""
    return (f"{start} to {end}", app, title, duration, f"Also open: {also}")


def _picker():
    open_page("settings")
    reveal_excluded()
    click("excludedFieldOpen")


def _menu():
    open_page("history")
    select_period("yesterday")
    click("deleteButton")


def extra_views():
    """Screens the layout test visits besides the pages."""
    return (("picker", _picker), ("dialog-delete", _menu))


def close_extras():
    """Closes pop-ups and dialogs left open by a view."""
    if find("cancelDeleteButton") is not None:
        click("cancelDeleteButton")
    if find("excludedFieldList") is not None:
        click("excludedFieldOpen")
    if find("period_today") is not None and find("menuButton") is not None:
        press(Qt.Key.Key_Escape)


def extra_checks(check, backend):
    """Checks of what only this layout has."""
    window = uikit.window
    open_page("now")
    select_period("yesterday")
    check("d a period in the sidebar opens History from another page",
          uikit.window.property("page") == "history" and label("periodHeading") == "Yesterday", label("periodHeading"))
    for section, control in (("recording", "dayStartField"), ("reminders", "addReminderButton"),
                             ("privacy", "privateSwitch"), ("general", "themeCombo")):
        open_page("settings")
        show_section(section)
        check(f"d the {section} tab shows its settings", find(control) is not None)
    size = window.property("width")
    window.setProperty("width", 720)
    pump(1)
    check("d a narrow window hides the sidebar behind a button",
          find("menuButton") is not None and find("tabNow") is None)
    click("menuButton")
    pump(0.5)
    click("period_week")
    pump(0.5)
    check("d the menu opens a period and closes", label("periodHeading") == "Last 7 days"
          and find("period_week") is None, label("periodHeading"))
    window.setProperty("width", size)
    pump(1)


def away_checks(check, backend, day):
    """The marks, zoom and divider exist in design B only."""


def history_checks(check, backend):
    """The custom range and the chart handle exist in design B only."""
