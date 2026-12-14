"""Every screen at several window sizes, text sizes and both themes, measured.

TT_SIZES=0,3 limits the sizes, TT_THEMES=light the themes, TT_VIEWS=now the views.
Screenshots go to build/test-results/layout.
"""
from collections import Counter
from datetime import timedelta
import os
import time

from desktop import (APPIMAGE, OUT, TestWindow, activate, check, finish, install_program, pump, set_settings,
                     start_recorder, stop_recorder, today, window_application)
from PySide6.QtCore import QRectF
from PySide6.QtGui import QFontInfo
from PySide6.QtQml import QQmlEngine, QQmlExpression

qt_application, screen_warnings = window_application()

import desktop  # noqa: E402
import interface  # noqa: E402
from timetracker import app as gui  # noqa: E402

# Measuring a screen. Cut off, overlapping or overflowing text, controls that are
# squeezed or lie on each other, columns that do not line up and text with too
# little contrast are found. Text that is cut off on purpose, such as a window
# title, carries the property `elidable`.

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
        QQmlEngine.contextForObject(interface.window), item,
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
    for item in interface.items():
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


def check_controls(width):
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
        kept = not row and not marked(item, "elidable") and not has_class(item, ("QQuickTextField",))
        if kept and item.width() < item.implicitWidth() - 1.5:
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
                      for f, b in zip((colour.redF(), colour.greenF(), colour.blueF()), behind, strict=True))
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
    return [f"list has no room: {item.objectName()} is {item.height():.0f} high" for item in interface.items()
            if item.objectName() in ("totalsList", "timelineList") and item.isVisible()
            and item.height() < unit * 3.5]


def audit(window, groups=(), contrast=True, popups_only=False, unit=19):
    width, height = window.width(), window.height()
    problems = check_texts(width, height) + check_controls(width) + check_alignment(groups) + check_lists(unit)
    if contrast:
        problems += check_contrast(window.grabWindow(), width, popups_only)
    return sorted(set(problems))


def check_range(window, zoom):
    """The calendar stays inside the window. It scrolls only where larger text leaves no room."""
    area, apply = interface.find("rangeScroll"), interface.find("applyRangeButton")
    if area is None or apply is None:
        return ["the calendar did not open"]
    problems = []
    if scene_rect(apply).bottom() > window.height() or scene_rect(area).top() < 0:
        problems.append("the calendar reaches past the window")
    if area.property("interactive"):
        if zoom == 1.0:
            problems.append("the calendar scrolls at the normal text size")
    else:
        bottom = scene_rect(area).bottom()
        days = [i for i in interface.items() if i.objectName().startswith("day_") and i.isVisible()]
        if not days or any(scene_rect(day).bottom() > bottom + 1 for day in days):
            problems.append("a day of the calendar is cut off")
    return problems


# The screens to measure

# The window of the program, a large screen, a wide one, a tall one, and the smallest window.
SIZES = ((960, 680), (1920, 1080), (3440, 1440), (1080, 1920), (720, 480))
ZOOMS = tuple(float(z) for z in os.environ.get("TT_ZOOMS", "1.0,1.5,2.0").split(","))

os.environ["APPIMAGE"] = str(APPIMAGE)
install_program()
desktop.sample_entries()
base = today()
desktop.write_history(base)
desktop.write(base - timedelta(days=1), desktop.stress_rows(base - timedelta(days=1)))
desktop.write(base, desktop.today_rows(base, time.time()))
set_settings(reminders=[{"match": "Space Quest", "minutes": 45}, {"match": desktop.LONG_TITLE, "minutes": 1440}],
             ignored=["diary"], excluded=["Private Browsing", "Steam", desktop.LONG_TITLE, "diary"])

windows = [TestWindow("sample.kate", "budget.py — household — Kate"),
           TestWindow("sample.firefox", desktop.LONG_TITLE),
           TestWindow("sample.chat", "# study-group — Chat"),
           TestWindow("sample.game", "Space Quest, level 12")]
start_recorder()
activate("budget.py")
pump(5)

gui.configure(qt_application)
engine, backend = gui.create(qt_application)
window = engine.rootObjects()[0]
interface.attach(window)
appearance = engine.rootObjects()[0].property("appearance")


def resize(width, height):
    # A window manager keeps a window from becoming smaller than it asks to be.
    window.setWidth(max(width, window.property("minimumWidth")))
    window.setHeight(max(height, window.property("minimumHeight")))
    pump(0.8)


def history_week():
    interface.open_page("history")
    interface.select_period("week")
    interface.show_totals()


def history_month():
    interface.open_page("history")
    interface.select_period(f"month:{base:%Y-%m}")
    interface.show_totals()


def history_long():
    interface.open_page("history")
    interface.select_period("yesterday")
    interface.show_totals()
    interface.expand_app(desktop.LONG_APP)


def history_timeline():
    interface.open_page("history")
    interface.select_period("yesterday")
    interface.show_timeline()


def settings_view(section, end):
    def show():
        interface.open_page("settings")
        interface.show_section(section)
        interface.scroll_settings(end)
    return show


def now_page():
    interface.open_page("now")


VIEWS = [("now", now_page), ("history-week", history_week), ("history-month", history_month),
         ("history-long", history_long), ("history-timeline", history_timeline)]
for section in interface.SETTINGS_SECTIONS:
    VIEWS.append((f"settings-{section}", settings_view(section, False)))
    VIEWS.append((f"settings-{section}-end", settings_view(section, True)))
VIEWS += list(interface.extra_views())

only = os.environ.get("TT_VIEWS", "")
found = {}
measured = 0
sizes = [SIZES[int(i)] for i in os.environ.get("TT_SIZES", "0,1,2,3,4").split(",")]
for theme in os.environ.get("TT_THEMES", "light,dark").split(","):
    appearance.setTheme(theme)
    pump(1)
    for width, height in sizes:
        print(f"== {theme} {width}x{height}", flush=True)
        resize(width, height)
        for zoom in ZOOMS:
            appearance.setZoom(zoom)
            pump(0.8)
            resize(width, height)  # The smallest window grows with the text size.
            for name, show in VIEWS:
                if only and not name.startswith(only):
                    continue
                where = f"{theme} {width}x{height} {int(zoom * 100)}% {name}"
                try:
                    show()
                    pump(0.4)
                    # Colors do not depend on the size, so contrast is measured on two of them.
                    problems = audit(window, interface.ALIGNED.get(name, ()),
                                           contrast=(width, height) in SIZES[:2] and zoom in (1.0, 2.0),
                                           popups_only=name.startswith("dialog"), unit=appearance.property("unit"))
                    if name == "dialog-range":
                        problems += check_range(window, zoom)
                except Exception as error:  # A view that cannot be shown is a failure.
                    problems = [f"could not be shown: {type(error).__name__}: {error}"]
                measured += 1
                for problem in problems:
                    if problem not in found:
                        print(f"    new: {problem}  [{where}]", flush=True)
                if zoom == 1.0 or width == 960:
                    window.grabWindow().save(str(OUT / f"{theme}-{width}x{height}-{int(zoom * 100)}-{name}.png"))
                for problem in problems:
                    found.setdefault(problem, []).append(where)
                interface.close_extras()

for problem, places in sorted(found.items()):
    print(f"    {problem}  [{len(places)}x, first: {places[0]}]")
check(f"{measured} screens have no cut off, overlapping, misaligned or faint text", not found, f"{len(found)} problems")
check("the window reported no layout or script warnings", not screen_warnings,
      f"{len(screen_warnings)}: " + " | ".join(sorted(set(screen_warnings))[:4]))
stop_recorder()
for other in windows:
    other.close()
del engine
finish()
