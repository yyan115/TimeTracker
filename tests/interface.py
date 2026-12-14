"""Finding and operating the controls of the window, and moving around it."""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from desktop import pump
from timetracker.engine import without_app

window = None


def attach(target):
    global window
    window = target


def items(item=None):
    """The visual tree, including popups, which live in the window's overlay."""
    item = item or window.contentItem().parentItem() or window.contentItem()
    yield item
    for child in item.childItems():
        yield from items(child)


def find(name):
    return next((i for i in items() if i.objectName() == name and i.isVisible()), None)


def anywhere(name):
    return next((i for i in items() if i.objectName() == name), None)


def texts():
    return [i.property("text") for i in items() if i.isVisible() and isinstance(i.property("text"), str)]


def label(name):
    item = find(name)
    return item.property("text") if item else None


def click(name_or_item):
    item = find(name_or_item) if isinstance(name_or_item, str) else name_or_item
    assert item is not None, f"{name_or_item} is not visible"
    point = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    pump(0.7)


def press(key, modifier=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(window, key, modifier)
    pump(0.1)


def flickable_of(item):
    """The nearest scrolling area around an item."""
    parent = item.parentItem()
    while parent is not None:
        if parent.property("contentY") is not None and parent.property("contentHeight") is not None:
            return parent
        parent = parent.parentItem()
    return None


def scroll_into_view(name):
    """Scrolls the area around an item so that the item is near its middle."""
    item = anywhere(name)
    assert item is not None, f"{name} does not exist"
    flickable = flickable_of(item)
    if flickable is None:
        return
    content = flickable.property("contentItem")
    top = item.mapToItem(content, QPointF(0, 0)).y()
    origin = flickable.property("originY") or 0
    highest = max(0, flickable.property("contentHeight") - flickable.height())
    flickable.setProperty("contentY", origin + max(0, min(top - origin - flickable.height() / 2, highest)))
    pump(0.5)


def scroll_to_end(name):
    """Scrolls the area around an item to its end."""
    item = anywhere(name)
    assert item is not None, f"{name} does not exist"
    flickable = flickable_of(item)
    if flickable is None:
        return
    origin = flickable.property("originY") or 0
    flickable.setProperty("contentY", origin + max(0, flickable.property("contentHeight") - flickable.height()))
    pump(0.5)


# Moving around

# Scroll bars with the cells that must stay clear of them.
SCROLL_BARS = (("totalsBar", {"cellFocused", "cellIdle"}),
               ("timelineBar", {"entryDuration", "deleteEntryButton"}))


SETTINGS_SECTIONS = ("general", "recording", "reminders", "records", "privacy")


# Shown at every size on the first page.
TEXT_PROBE = "focusedApp"


# Items that must share an edge, per screen of the layout test.
_TABLE = (("right", ("headFocused", "cellFocused")), ("right", ("headIdle", "cellIdle")),
          ("right", ("entryDuration",)))


_SETTINGS = (("right", ("startWithPcSwitch", "widgetSwitch", "themeCombo", "timeFormatCombo", "zoomCombo", "dayMode_*",
                        "dayStartField", "idleCombo", "autoDeleteCombo")),
             ("left", ("dayMode_*",)), ("left", ("dayFrom_*",)),
             ("right", ("reminderLimit",)), ("right", ("removeReminder_*", "addReminderButton")),
             ("right", ("removeExcluded_*", "addExcludedButton")), ("left", ("excludedName",)),
             ("left", ("removeReminder_*", "addReminderButton", "removeExcluded_*", "addExcludedButton")),
             ("left", ("excludedMode_*", "excludedModeAdd")))


ALIGNED = {"history-week": _TABLE, "history-month": _TABLE, "history-long": _TABLE,
           "history-timeline": (("right", ("entryDuration",)),)}
for _section in SETTINGS_SECTIONS:
    ALIGNED[f"settings-{_section}"] = _SETTINGS


def pages_reachable():
    return all(find(name) is not None for name in ("tabNow", "tabHistory", "tabSettings"))


def open_page(name):
    """`name` is "now", "history" or "settings"."""
    click({"now": "tabNow", "history": "tabHistory", "settings": "tabSettings"}[name])


def select_period(key):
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


def scroll_settings(end):
    if end:
        flickable = find("settingsScroll")
        flickable.setProperty("contentY", max(0, flickable.property("contentHeight") - flickable.height()))
        pump(0.3)


def reveal_excluded():
    """Shows the end of the exclusion list with its input field."""
    scroll_to_end("excludedField")


def type_into(name, value, submit=True):
    """Replaces what a field holds by typing, and presses Enter unless told otherwise."""
    click(name)
    press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    press(Qt.Key.Key_Backspace)
    for character in value:
        QTest.keyClick(window, character)
    pump(0.2)
    if submit:
        press(Qt.Key.Key_Return)
    pump(0.7)


def choose(name, index):
    """Opens a combo box and clicks one of its entries. Returns whether the box was found."""
    scroll_into_view(name)
    combo = find(name)
    if combo is None:
        return False
    model = combo.property("model")
    wanted = (model.toVariant() if hasattr(model, "toVariant") else model)[index]
    click(combo)
    pump(0.5)
    entries = [i for i in items() if i.isVisible() and i.property("text") == wanted
               and (i.objectName() == "option" or "MenuItem" in i.metaObject().className()
                    or "ItemDelegate" in i.metaObject().className())]
    assert entries, f"no entry {wanted!r} in the list of {name}"
    click(entries[-1])
    pump(1)
    return True


def entry_texts(start, end, app, title, duration):
    """The strings a timeline entry displays. Times are shown to the minute."""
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
    return (("picker", _picker), ("dialog-delete", _dialog), ("dialog-range", _range), ("periods", _periods))


def _range():
    open_page("history")
    select_period("week")
    scroll_into_view("period_custom")
    click("period_custom")


def close_extras():
    """Closes pop-ups and dialogs left open by a view."""
    if find("cancelDeleteButton") is not None:
        click("cancelDeleteButton")
    if find("cancelRangeButton") is not None:
        click("cancelRangeButton")
    if find("excludedFieldList") is not None:
        click("excludedFieldOpen")
