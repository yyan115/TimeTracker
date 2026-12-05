"""How to move around this layout. The checks themselves are in ui.py.

Each design has its own copy of this file. It only opens pages and scrolls.
"""
from uikit import anywhere, click, find, scroll_into_view, scroll_to_end

# Scroll bars with the cells that must stay clear of them.
SCROLL_BARS = (("totalsBar", {"cellFocused", "cellIdle", "cellBackground"}),
               ("timelineBar", {"entryDuration", "deleteEntryButton"}))


def open_page(name):
    """`name` is "now", "history" or "settings"."""
    click({"now": "tabNow", "history": "tabHistory", "settings": "tabSettings"}[name])


def show_periods():
    """Makes the list of periods visible."""


def select_period(key):
    click("period_" + key)


def expand_app(name):
    item = anywhere("expandApp_" + name)
    if item is not None and item.isVisible():
        click(item)


def show_section(section):
    pass


def scroll_settings(end):
    pass


SETTINGS_SECTIONS = ("page",)
ALIGNED = {}


def extra_views():
    return ()


def close_extras():
    pass


def pages_reachable():
    return find("tabNow") is not None


def show_totals():
    """Makes the totals per app visible."""


def show_timeline():
    """Makes the timeline visible."""


def reveal(name):
    """Makes a control of the settings visible and brings it into view."""
    scroll_into_view(name)


def reveal_excluded():
    """Shows the end of the exclusion list with its input field."""
    scroll_to_end("excludedField")


def reveal_auto_delete():
    scroll_to_end("autoDeleteCombo")


def entry_texts(start, end, app, title, duration, also):
    """The strings a timeline entry displays."""
    return (f"{start} to {end}", app, title, duration, f"Also open: {also}")
