"""Names, icons and chart colors of apps, from the installed desktop entries.

An app keeps its color from one view to the next, so the most used apps are given
numbered slots that are saved. Apps without a slot are drawn in gray.
"""
import json
import os
from pathlib import Path
import re
import time
import zlib

from . import APP_NAME, APP_ID, config
from .engine import DESKTOP

# Names

# Identifiers that end in a long number carry no readable name.
OPAQUE = re.compile(r"([_-]\d{3,}|^\d+)$")
# A window title that stands in for a missing name is cut to this length.
MAX_NAME = 60
# An identifier such as org.kde.kate has this many dots at least.
REVERSE_DNS_DOTS = 2
# A name or icon that is not known yet is looked for again after this long.
RESCAN_SECONDS = 60


def data_dirs():
    """The folders that installed programs put their entries and icons in, the user's first."""
    if config.in_flatpak():
        shared = [config.data_home() / "flatpak" / "exports" / "share", Path("/var/lib/flatpak/exports/share"),
                  config.host_path("/usr/local/share"), config.host_path("/usr/share")]
    else:
        system = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
        shared = [Path(folder) for folder in system.split(":") if folder]
    return [config.data_home(), *shared]


def application_dirs():
    return [folder / "applications" for folder in data_dirs()]


def read_desktop_entry(path):
    """The keys of a desktop file's main group. A file that cannot be read has none."""
    keys = {}
    inside = False
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for raw in handle:
                line = raw.strip()
                if line.startswith("["):
                    if inside:
                        break
                    inside = line == "[Desktop Entry]"
                elif inside:
                    key, separator, value = line.partition("=")
                    if separator:
                        keys[key.strip()] = value.strip()
    except OSError:
        pass
    return keys


def clean_name(name):
    """A name as it is saved: without commas, which separate the other open apps."""
    return " ".join(name.replace(",", " ").split())


def desktop_entries(directories):
    """Each desktop file under the folders with its keys. Earlier folders come first."""
    for directory in directories or application_dirs():
        try:
            paths = sorted(Path(directory).rglob("*.desktop"))
        except OSError:
            continue
        for path in paths:
            yield path, read_desktop_entry(path)


class AppNames:
    def __init__(self, directories=None):
        self.directories = directories
        self._by_file = {}
        self._by_class = {}
        self._scanned = None

    def _scan(self):
        # This program's own window, which has a menu entry only while a switch is on.
        self._by_file, self._by_class = {APP_ID.casefold(): APP_NAME}, {}
        for path, keys in desktop_entries(self.directories):
            name, window_class = keys.get("Name"), keys.get("StartupWMClass")
            if not name:
                continue
            self._by_file.setdefault(path.stem.casefold(), name)
            if window_class:
                self._by_class.setdefault(window_class.casefold(), name)
        self._scanned = time.monotonic()

    def _find(self, identifiers):
        for identifier in identifiers:
            found = self._by_file.get(identifier) or self._by_class.get(identifier)
            if found:
                return found
        return None

    def name(self, desktop_file, resource_class, title=""):
        identifiers = [i.casefold().removesuffix(".desktop") for i in (desktop_file, resource_class) if i]
        if self._scanned is None:
            self._scan()
        found = self._find(identifiers)
        if not found and time.monotonic() - self._scanned > RESCAN_SECONDS:
            self._scan()
            found = self._find(identifiers)
        if not found:
            found = self._fallback(resource_class or desktop_file, title)
        return clean_name(found) or "Unknown"

    @staticmethod
    def _fallback(identifier, title):
        if identifier and OPAQUE.search(identifier) and title:
            return title[:MAX_NAME]
        if identifier.count(".") >= REVERSE_DNS_DOTS:
            last = identifier.rsplit(".", 1)[1]
            return last[:1].upper() + last[1:]
        return identifier or "Unknown"


# Icons

# Apps without an icon are drawn with their first letter.
FALLBACK = ""


class AppIcons:
    """Records hold display names, so icons are found by name."""

    def __init__(self, own_icon, directories=None):
        self.directories = directories
        self.own_icon = own_icon
        self._icons = {}
        self._scanned = None

    def _scan(self):
        icons = {APP_NAME: str(self.own_icon)}
        for path, keys in desktop_entries(self.directories):
            name, icon = keys.get("Name"), keys.get("Icon")
            if name and icon and path.stem != APP_ID:
                icons.setdefault(clean_name(name), icon)  # As the records name the app.
        self._icons = icons
        self._scanned = time.monotonic()

    def icon(self, name):
        """An icon theme name or a file path."""
        if self._scanned is None or (name not in self._icons and time.monotonic() - self._scanned > RESCAN_SECONDS):
            self._scan()
        return self._icons.get(name, FALLBACK)


# Chart colors

SLOTS = 8
# The bare desktop is not an app and stays gray.
NEUTRAL = (DESKTOP,)


def tile_color(saved, name, chart_slot, slots=SLOTS):
    """The color of an app's letter tile. It starts from the app's chart color, and
    differs from the tiles of other apps with the same first letter while colors last.
    """
    letter = name[:1].casefold()
    used = [slot for other, slot in saved.items() if other != name and other[:1].casefold() == letter]
    first = chart_slot if 0 <= chart_slot < slots else zlib.crc32(name.encode()) % slots
    return min(((first + step) % slots for step in range(slots)), key=used.count)


class Tiles:
    """The colors of letter tiles. An app keeps the color it was first given."""

    def __init__(self):
        self._saved = None

    def color(self, name, chart_slot):
        path = config.config_dir() / "tiles.json"
        if self._saved is None:
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                saved = {}
            saved = saved if isinstance(saved, dict) else {}
            self._saved = {app: slot for app, slot in saved.items() if isinstance(slot, int) and 0 <= slot < SLOTS}
        if name not in self._saved:
            self._saved[name] = tile_color(self._saved, name, chart_slot)
            try:
                config.ensure_private(config.config_dir())
                config.write_atomic(path, json.dumps(self._saved) + "\n")
            except OSError:
                pass  # The color still holds while the window is open.
        return self._saved[name]


def assign_colors(previous, ranked, slots=SLOTS):
    """`previous` maps apps to slots. `ranked` names apps, the most used first."""
    wanted = [app for app in ranked if app not in NEUTRAL][:slots]
    result = {}
    for app in wanted:
        slot = previous.get(app)
        if isinstance(slot, int) and 0 <= slot < slots and slot not in result.values():
            result[app] = slot
    free = [slot for slot in range(slots) if slot not in result.values()]
    # Slots of apps that are no longer among the most used go last.
    taken = {slot for slot in previous.values() if isinstance(slot, int)}
    free.sort(key=lambda slot: (slot in taken, slot))
    for app in wanted:
        if app not in result:
            result[app] = free.pop(0)
    return result


def _colors_file():
    return config.config_dir() / "colors.json"


def load_colors():
    try:
        saved = json.loads(_colors_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def update_colors(ranked):
    previous = load_colors()
    result = assign_colors(previous, ranked)
    if result != previous:
        try:
            config.ensure_private(config.config_dir())
            config.write_atomic(_colors_file(), json.dumps(result) + "\n")
        except OSError:
            pass  # The colors still apply to this window.
    return result
