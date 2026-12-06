"""Measures a screen of the window.

Finds cut off, overlapping or overflowing text, controls that are squeezed or
lie on each other, columns that do not line up and text with too little
contrast. Text that is cut off on purpose, such as a window title, carries the
property `elidable`.
"""
from collections import Counter

from PySide6.QtCore import QRectF
from PySide6.QtGui import QFontInfo
from PySide6.QtQml import QQmlEngine, QQmlExpression

import uikit

TEXT_CLASSES = ("QQuickText", "QQuickTextInput", "QQuickTextEdit")
# Interactive controls that must keep their size and must not lie on each other.
SOLID = ("QQuickAbstractButton", "QQuickComboBox", "QQuickSpinBox", "QQuickTextField")
# Rows of lists contain other controls and may be narrower than their text.
ROWS = ("QQuickItemDelegate", "QQuickMenuItem")
# WCAG 2 level AA.
CONTRAST_NORMAL = 4.5
CONTRAST_LARGE = 3.0


def classes(item):
    meta = item.metaObject()
    while meta is not None:
        yield meta.className()
        meta = meta.superClass()


def has_class(item, names):
    return any(name in names for name in classes(item))


def ancestors(item):
    parent = item.parentItem()
    while parent is not None:
        yield parent
        parent = parent.parentItem()


def marked(item, name):
    """Whether the item, or one of its near parents, carries a mark."""
    chain = [item]
    for parent in ancestors(item):
        chain.append(parent)
        if len(chain) > 3:
            break
    return any(bool(i.property(name)) for i in chain)


def layer(item):
    """Popups, dialogs and hover cards are drawn over the page, so they are measured apart."""
    for parent in [item, *ancestors(item)]:
        if parent.property("floating") or any("QQuickPopupItem" in name for name in classes(parent)):
            return id(parent)
    return 0


def opacity(item):
    value = item.opacity()
    for parent in ancestors(item):
        value *= parent.opacity()
    return value


def scene_rect(item):
    return item.mapRectToScene(QRectF(0, 0, item.width(), item.height()))


def clipped(item, rect):
    """The part of a rectangle that is not clipped away by a parent."""
    for parent in ancestors(item):
        if parent.clip():
            rect = rect.intersected(scene_rect(parent))
    return rect


def settings_of(item):
    """Alignment, wrapping and eliding of a text. Python cannot read these directly."""
    expression = QQmlExpression(
        QQmlEngine.contextForObject(uikit.window), item,
        "[Number(typeof effectiveHorizontalAlignment === 'undefined' ? 1 : effectiveHorizontalAlignment),"
        " Number(typeof verticalAlignment === 'undefined' ? 32 : verticalAlignment),"
        " Number(typeof wrapMode === 'undefined' ? 0 : wrapMode),"
        " Number(typeof elide === 'undefined' ? 3 : elide)]")
    value = expression.evaluate()
    value = value[0] if isinstance(value, tuple) else value
    value = value.toVariant() if hasattr(value, "toVariant") else value
    assert not expression.hasError() and value and len(value) == 4, expression.error().toString()
    return [int(v) for v in value]


def painted(item):
    """Where the text itself is drawn, in window coordinates."""
    width = item.property("contentWidth") or 0
    height = item.property("contentHeight") or 0
    left = item.property("leftPadding") or 0
    right = item.property("rightPadding") or 0
    top = item.property("topPadding") or 0
    bottom = item.property("bottomPadding") or 0
    horizontal, vertical = settings_of(item)[:2]
    x = left
    if horizontal == 2:  # Right
        x = item.width() - right - width
    elif horizontal == 4:  # Center
        x = left + (item.width() - left - right - width) / 2
    y = top
    if vertical == 64:  # Bottom
        y = item.height() - bottom - height
    elif vertical == 128:  # Center
        y = top + (item.height() - top - bottom - height) / 2
    x = max(x, 0) if width > item.width() else x
    return item.mapRectToScene(QRectF(x, y, width, height))


def text_of(item):
    text = item.property("text")
    return text if isinstance(text, str) else ""


def short(text):
    return repr(text if len(text) <= 40 else text[:37] + "...")


def visible_items():
    for item in uikit.items():
        if item.isVisible() and item.width() > 0 and item.height() > 0 and opacity(item) > 0.05:
            yield item


def texts():
    for item in visible_items():
        if has_class(item, TEXT_CLASSES) and text_of(item).strip():
            yield item


def check_texts(width, height):
    problems = []
    drawn = []
    for item in texts():
        text = text_of(item)
        elidable = marked(item, "elidable")
        rect = painted(item)
        shown = clipped(item, rect)
        if shown.width() <= 0 or shown.height() <= 0:
            continue  # Scrolled out of view.
        is_input = has_class(item, ("QQuickTextInput", "QQuickTextEdit"))
        if item.property("truncated") and not elidable:
            problems.append(f"cut off: {short(text)}")
        _, _, wrap, elide = settings_of(item)
        wraps = wrap != 0
        elides = elide != 3  # Qt::ElideNone
        space = item.width() - (item.property("leftPadding") or 0) - (item.property("rightPadding") or 0)
        content = item.property("contentWidth") or 0
        if not wraps and (is_input or not elides) and content > space + 1.5 and not elidable:
            problems.append(f"does not fit its box: {short(text)} needs {content:.0f}, has {space:.0f}")
        if not elidable and not is_input:
            if shown.width() < rect.width() - 1.5:
                problems.append(f"cut off at an edge: {short(text)}")
            if shown.left() < -1 or shown.right() > width + 1:
                problems.append(f"outside the window: {short(text)}")
        if shown.bottom() > height + 1 or shown.top() < -1:
            problems.append(f"outside the window: {short(text)}")
        drawn.append((item, shown.adjusted(1, 1.5, -1, -1.5), layer(item)))
    for index, (first, a, first_layer) in enumerate(drawn):
        for second, b, second_layer in drawn[index + 1:]:
            if first_layer == second_layer and a.intersects(b) and second not in ancestors(first) \
                    and first not in ancestors(second):
                overlap = a.intersected(b)
                if overlap.width() > 1 and overlap.height() > 1:
                    problems.append(f"text overlaps: {short(text_of(first))} and {short(text_of(second))}")
    return problems


def check_controls(width, height):
    problems = []
    boxes = []
    for item in visible_items():
        if not has_class(item, SOLID) or marked(item, "overlaid"):
            continue
        name = item.objectName() or text_of(item) or item.metaObject().className()
        rect = scene_rect(item)
        shown = clipped(item, rect)
        if shown.width() <= 0 or shown.height() <= 0:
            continue
        row = has_class(item, ROWS)
        if not row and not marked(item, "elidable") and not has_class(item, ("QQuickTextField",)):
            if item.width() < item.implicitWidth() - 1.5:
                problems.append(f"control squeezed: {name} has {item.width():.0f} of {item.implicitWidth():.0f}")
        if shown.width() < rect.width() - 1.5 or shown.left() < -1 or shown.right() > width + 1:
            problems.append(f"control cut off at an edge: {name}")
        if not row:
            boxes.append((item, shown.adjusted(1, 1, -1, -1), layer(item), name))
    for index, (first, a, first_layer, first_name) in enumerate(boxes):
        for second, b, second_layer, second_name in boxes[index + 1:]:
            if first_layer == second_layer and a.intersects(b) and second not in ancestors(first) \
                    and first not in ancestors(second):
                overlap = a.intersected(b)
                if overlap.width() > 1 and overlap.height() > 1:
                    problems.append(f"controls overlap: {first_name} and {second_name}")
    return problems


def luminance(red, green, blue):
    def channel(value):
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)


def ratio(first, second):
    high, low = sorted((luminance(*first), luminance(*second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def background_colour(image, rect, scale):
    """The most common color of the pixels behind and around the text."""
    counts = Counter()
    left, top = max(0, int(rect.left() * scale)), max(0, int(rect.top() * scale))
    right = min(image.width(), int(rect.right() * scale) + 1)
    bottom = min(image.height(), int(rect.bottom() * scale) + 1)
    step = max(1, (right - left) // 30)
    rows = max(1, (bottom - top) // 10)
    for x in range(left, right, step):
        for y in range(top, bottom, rows):
            counts[image.pixel(x, y)] += 1
    if not counts:
        return None
    value = counts.most_common(1)[0][0]
    return ((value >> 16 & 255) / 255, (value >> 8 & 255) / 255, (value & 255) / 255)


def check_contrast(image, window_width, popups_only=False):
    problems = []
    scale = image.width() / window_width
    for item in texts():
        if not item.isEnabled() or marked(item, "decorative"):
            continue  # WCAG exempts controls that cannot be used.
        if popups_only and layer(item) == 0:
            continue  # The page behind a dialog is dimmed on purpose.
        colour = item.property("color")
        rect = clipped(item, painted(item))
        if colour is None or rect.width() < 3 or rect.height() < 6:
            continue
        behind = background_colour(image, rect.adjusted(-2, 0, 2, 0), scale)
        if behind is None:
            continue
        alpha = colour.alphaF() * opacity(item)
        front = tuple(alpha * f + (1 - alpha) * b
                      for f, b in zip((colour.redF(), colour.greenF(), colour.blueF()), behind))
        font = item.property("font")
        size = QFontInfo(font).pixelSize()
        large = size >= 24 or (size >= 18.6 and font.weight() >= 600)
        needed = CONTRAST_LARGE if large else CONTRAST_NORMAL
        value = ratio(front, behind)
        if value < needed - 0.05:
            problems.append(f"low contrast {value:.1f} (needs {needed}): {short(text_of(item))}")
    return problems


def check_alignment(groups):
    """`groups` holds (edge, names). Every visible item of a group shares that edge."""
    problems = []
    found = {}
    for item in visible_items():
        if item.objectName():
            found.setdefault(item.objectName(), []).append(item)
    for edge, names in groups:
        values = []
        for name in names:
            for key, matches in found.items():
                if key == name or (name.endswith("*") and key.startswith(name[:-1])):
                    for item in matches:
                        rect = scene_rect(item)
                        values.append((round(getattr(rect, edge)()), key))
        # A table without its headings is drawn in another form for narrow windows.
        if any(n.startswith("head") for n in names) and not any(k.startswith("head") for _, k in values):
            continue
        if len(values) > 1 and max(v for v, _ in values) - min(v for v, _ in values) > 1:
            spread = ", ".join(f"{key}={value}" for value, key in sorted(values)[:3] + sorted(values)[-2:])
            problems.append(f"not aligned ({edge}): {spread}")
    return problems


def check_lists(unit):
    """Lists keep room for at least two rows."""
    return [f"list has no room: {item.objectName()} is {item.height():.0f} high" for item in uikit.items()
            if item.objectName() in ("totalsList", "timelineList") and item.isVisible()
            and item.height() < unit * 3.5]


def audit(window, groups=(), contrast=True, popups_only=False, unit=19):
    width, height = window.width(), window.height()
    problems = check_texts(width, height) + check_controls(width, height) + check_alignment(groups) + check_lists(unit)
    if contrast:
        problems += check_contrast(window.grabWindow(), width, popups_only)
    return sorted(set(problems))
