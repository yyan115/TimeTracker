"""Finding and operating controls of the window inside the hidden desktop."""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from lib import (pump)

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
