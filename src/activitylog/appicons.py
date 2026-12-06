"""Icons for app names, taken from the installed desktop entries."""
import time

from . import APP_NAME, DESKTOP_ID
from .appnames import application_dirs

# Apps without an icon are drawn with their first letter.
FALLBACK = ""
RESCAN_SECONDS = 60


def _read(path):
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
                name, icon = _read(entry)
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
