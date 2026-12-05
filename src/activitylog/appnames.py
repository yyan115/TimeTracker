"""Display names for windows, taken from the installed desktop entries."""
import os
from pathlib import Path
import re
import time

from . import APP_NAME, DESKTOP_ID, paths

# Identifiers that end in a long number carry no readable name.
OPAQUE = re.compile(r"([_-]\d{3,}|^\d+)$")


def application_dirs():
    system = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [paths.data_home() / "applications"] + [Path(d) / "applications" for d in system.split(":") if d]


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
