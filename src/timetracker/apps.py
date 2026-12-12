"""Names, icons and chart colors of apps, from the installed desktop entries.

An app keeps its color from one view to the next, so the most used apps are given
numbered slots that are saved. Apps without a slot are drawn in gray.
"""
import json
import os
from pathlib import Path
import re
import time

from . import APP_NAME, DESKTOP_ID, config

# Names

# Identifiers that end in a long number carry no readable name.
OPAQUE = re.compile(r"([_-]\d{3,}|^\d+)$")


def application_dirs():
    system = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [config.data_home() / "applications"] + [Path(d) / "applications" for d in system.split(":") if d]


def _parse(path):
    name = wm_class = ""
    inside = False
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if line.startswith("["):
                    if inside:
                        break
                    inside = line == "[Desktop Entry]"
                elif inside and line.startswith("Name="):
                    name = line[5:].strip()
                elif inside and line.startswith("StartupWMClass="):
                    wm_class = line[15:].strip()
    except OSError:
        pass
    return name, wm_class


class AppNames:
    RESCAN_SECONDS = 60

    def __init__(self, directories=None):
        self.directories = directories
        self._by_file = {}
        self._by_class = {}
        self._scanned = None

    def _scan(self):
        # This program's own window, which has a menu entry only while a switch is on.
        self._by_file, self._by_class = {DESKTOP_ID: APP_NAME}, {}
        for directory in self.directories or application_dirs():
            try:
                entries = sorted(Path(directory).rglob("*.desktop"))
            except OSError:
                continue
            for entry in entries:
                name, wm_class = _parse(entry)
                if not name:
                    continue
                # Earlier directories take precedence.
                self._by_file.setdefault(entry.stem.casefold(), name)
                if wm_class:
                    self._by_class.setdefault(wm_class.casefold(), name)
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
        if not found and time.monotonic() - self._scanned > self.RESCAN_SECONDS:
            self._scan()
            found = self._find(identifiers)
        if not found:
            found = self._fallback(resource_class or desktop_file, title)
        return " ".join(found.replace(",", " ").split()) or "Unknown"

    @staticmethod
    def _fallback(identifier, title):
        if identifier and OPAQUE.search(identifier) and title:
            return title[:60]
        if identifier.count(".") >= 2:  # Reverse-DNS identifier.
            last = identifier.rsplit(".", 1)[1]
            return last[:1].upper() + last[1:]
        return identifier or "Unknown"


# Icons

# Apps without an icon are drawn with their first letter.
FALLBACK = ""
RESCAN_SECONDS = 60


def _read_icon(path):
    name = icon = ""
    inside = False
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if line.startswith("["):
                    if inside:
                        break
                    inside = line == "[Desktop Entry]"
                elif inside and line.startswith("Name="):
                    name = line[5:].strip()
                elif inside and line.startswith("Icon="):
                    icon = line[5:].strip()
    except OSError:
        pass
    return name, icon


class AppIcons:
    """Records hold display names, so icons are found by name."""

    def __init__(self, own_icon, directories=None):
        self.directories = directories
        self.own_icon = own_icon
        self._icons = {}
        self._scanned = None

    def _scan(self):
        icons = {APP_NAME: str(self.own_icon)}
        for directory in self.directories or application_dirs():
            try:
                entries = sorted(directory.rglob("*.desktop"))
            except OSError:
                continue
            for entry in entries:
                name, icon = _read_icon(entry)
                if name and icon and entry.stem != DESKTOP_ID:
                    # Stored names have commas removed, see appnames.
                    icons.setdefault(" ".join(name.replace(",", " ").split()), icon)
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
NEUTRAL = ("Desktop",)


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
