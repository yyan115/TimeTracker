"""Theme and text size of the window. The desktop widget follows the desktop."""
import configparser
import json
import os
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Property, Qt, Signal, Slot
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPalette

from . import paths

THEMES = ("system", "light", "dark")
# The window comes in three layouts. A is the KDE style, B a dashboard, C a compact column.
# Only the dashboard is offered. The others are complete and tested, and are kept for a later
# release. The choice is saved as `design` in window.json. The desktop widget follows it: the
# dashboard and the KDE style share one widget, and the compact layout has its own.
DESIGNS = ("a", "b", "c")
DEFAULT_DESIGN = "b"
# Settings does not offer the choice. TIME_TRACKER_LAYOUTS=1 shows it, and the command
# `time-tracker.appimage layout a|b|c` always works. An open window starts again with the layout.
# Set this to True to offer the choice to everyone.
OFFER_LAYOUTS = os.environ.get("TIME_TRACKER_LAYOUTS") == "1"
SCHEMES = {name: Path(f"/usr/share/color-schemes/Breeze{name.title()}.colors") for name in ("light", "dark")}
ZOOM_LEVELS = (0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0)
WHEEL_STEP = 120  # One notch of a mouse wheel, in eighths of a degree.
SCHEME_PROPERTY = "KDE_COLOR_SCHEME_PATH"  # Read by KDE's styles and icons.


def palette_from(path):
    """A Qt palette from a KDE colour scheme file, or None if it cannot be read."""
    parser = configparser.RawConfigParser(strict=False, interpolation=None)
    parser.optionxform = str
    try:
        if not parser.read(path, encoding="utf-8"):
            return None

        def colour(group, name):
            return QColor(*(int(part) for part in parser[f"Colors:{group}"][name].split(",")[:3]))

        roles = {
            QPalette.ColorRole.Window: colour("Window", "BackgroundNormal"),
            QPalette.ColorRole.WindowText: colour("Window", "ForegroundNormal"),
            QPalette.ColorRole.Base: colour("View", "BackgroundNormal"),
            QPalette.ColorRole.AlternateBase: colour("View", "BackgroundAlternate"),
            QPalette.ColorRole.Text: colour("View", "ForegroundNormal"),
            QPalette.ColorRole.PlaceholderText: colour("View", "ForegroundInactive"),
            QPalette.ColorRole.Link: colour("View", "ForegroundLink"),
            QPalette.ColorRole.LinkVisited: colour("View", "ForegroundVisited"),
            QPalette.ColorRole.Button: colour("Button", "BackgroundNormal"),
            QPalette.ColorRole.ButtonText: colour("Button", "ForegroundNormal"),
            QPalette.ColorRole.Highlight: colour("Selection", "BackgroundNormal"),
            QPalette.ColorRole.HighlightedText: colour("Selection", "ForegroundNormal"),
            QPalette.ColorRole.ToolTipBase: colour("Tooltip", "BackgroundNormal"),
            QPalette.ColorRole.ToolTipText: colour("Tooltip", "ForegroundNormal"),
        }
    except (KeyError, ValueError, OSError, configparser.Error):
        return None
    palette = QPalette()
    for role, value in roles.items():
        palette.setColor(role, value)
    window = roles[QPalette.ColorRole.Window]
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        text = roles[role]
        faded = QColor(*((a + b) // 2 for a, b in zip(text.getRgb()[:3], window.getRgb()[:3])))
        palette.setColor(QPalette.ColorGroup.Disabled, role, faded)
    return palette


def nearest_level(zoom):
    return min(ZOOM_LEVELS, key=lambda level: abs(level - zoom))


def _file():
    return paths.config_dir() / "window.json"


def _saved():
    try:
        saved = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def saved_design():
    """The layout chosen last. It decides the style of the controls, so it is read first."""
    design = _saved().get("design")
    return design if design in DESIGNS else DEFAULT_DESIGN


def save_design(design):
    """Keeps the other choices in the file."""
    saved = _saved()
    saved["design"] = design
    paths.ensure_private(paths.config_dir())
    paths.write_atomic(_file(), json.dumps(saved) + "\n")


class Appearance(QObject):
    changed = Signal()
    # The window is started again, because the controls of a layout are chosen at start.
    restartRequested = Signal()

    def __init__(self, application, parent=None):
        super().__init__(parent)
        self.application = application
        self.base_font = QFont(application.font())
        self._wheel = 0
        self._wheel_held = False  # Whether a control under the pointer uses Ctrl + scroll itself.
        self._theme, self._zoom, self._design = "system", 1.0, saved_design()
        try:
            saved = _saved()
            if saved.get("theme") in THEMES:
                self._theme = saved["theme"]
            self._zoom = nearest_level(float(saved.get("zoom", 1.0)))
        except (ValueError, TypeError):
            pass

    def _save(self):
        try:
            paths.ensure_private(paths.config_dir())
            paths.write_atomic(_file(), json.dumps({"theme": self._theme, "zoom": self._zoom,
                                                    "design": self._design}) + "\n")
        except OSError:
            pass  # The choice still applies to this window.

    def apply(self):
        self._apply_theme()
        self._apply_zoom()

    def _apply_theme(self):
        palette = palette_from(SCHEMES[self._theme]) if self._theme in SCHEMES else None
        if palette is not None:
            self.application.setProperty(SCHEME_PROPERTY, str(SCHEMES[self._theme]))
            self.application.setPalette(palette)
        elif self.application.property(SCHEME_PROPERTY):
            self.application.setProperty(SCHEME_PROPERTY, None)
            self.application.setPalette(QPalette())  # Back to the desktop's colours.

    def _font(self):
        font = QFont(self.base_font)
        font.setPointSizeF(self.base_font.pointSizeF() * self._zoom)
        return font

    def _apply_zoom(self):
        self.application.setFont(self._font())
        self.changed.emit()

    # Values for QML

    @Property(str, notify=changed)
    def theme(self):
        return self._theme

    @Property(str, notify=changed)
    def design(self):
        return self._design

    @Property(bool, constant=True)
    def layoutChoice(self):
        """Whether Settings offers the choice of layout."""
        return OFFER_LAYOUTS

    @Property(bool, notify=changed)
    def dark(self):
        """Whether the colors in use are a dark scheme."""
        return self.application.palette().color(QPalette.ColorRole.Window).lightness() < 128

    @Property(float, notify=changed)
    def zoom(self):
        return self._zoom

    @Property(float, notify=changed)
    def fontSize(self):
        return self._font().pointSizeF()

    @Property(int, notify=changed)
    def unit(self):
        """The line height, the measure for column widths and row heights."""
        return QFontMetrics(self._font()).height()

    @Property("QVariantList", constant=True)
    def zoomLevels(self):
        return list(ZOOM_LEVELS)

    @Slot(str)
    def setTheme(self, theme):
        if theme in THEMES and theme != self._theme:
            self._theme = theme
            self._save()
            self._apply_theme()
            self.changed.emit()

    @Slot(str)
    def setDesign(self, design):
        if design in DESIGNS and design != self._design:
            self._design = design
            self._save()
            self.changed.emit()
            self.restartRequested.emit()

    @Slot(float)
    def setZoom(self, zoom):
        level = nearest_level(zoom)
        if level != self._zoom:
            self._zoom = level
            self._save()
            self._apply_zoom()

    @Slot(bool)
    def holdWheel(self, held):
        self._wheel_held = held

    def turn_wheel(self, delta):
        """One step per notch, however large a value the mouse reports for it.

        Touchpads and fine wheels send small values, which add up to one step.
        """
        if (delta > 0) != (self._wheel > 0):
            self._wheel = 0
        self._wheel += delta
        if abs(self._wheel) >= WHEEL_STEP:
            self.step(1 if self._wheel > 0 else -1)
            self._wheel = 0

    def step(self, amount):
        index = ZOOM_LEVELS.index(self._zoom) + amount
        self.setZoom(ZOOM_LEVELS[max(0, min(index, len(ZOOM_LEVELS) - 1))])

    # Ctrl + scroll, Ctrl + plus, Ctrl + minus and Ctrl + 0

    def eventFilter(self, watched, event):
        kind = event.type()
        if kind == QEvent.Type.ApplicationPaletteChange:
            self.changed.emit()  # The desktop's colors were changed.
        if kind not in (QEvent.Type.Wheel, QEvent.Type.KeyPress):
            return False
        if not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            return False
        if kind == QEvent.Type.Wheel:
            if self._wheel_held:
                return False
            self.turn_wheel(event.angleDelta().y())
            return True
        if event.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.step(1)
        elif event.key() in (Qt.Key.Key_Minus, Qt.Key.Key_Underscore):
            self.step(-1)
        elif event.key() == Qt.Key.Key_0:
            self.setZoom(1.0)
        else:
            return False
        return True
