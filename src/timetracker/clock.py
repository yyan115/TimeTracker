"""Times of day as the user wants them written: 24-hour, or 12-hour with AM and PM.

Records and exports always use the 24-hour format.
"""
import re

from PySide6.QtCore import QLocale

CHOICES = ("system", "24", "12")
_TYPED = re.compile(r"(\d{1,2})(?:[:.h]?(\d{2}))?")


def system_uses_12_hours():
    # Qt writes the AM and PM marker as "AP", "ap", "A" or "a" in a time pattern.
    return "a" in QLocale.system().timeFormat(QLocale.FormatType.ShortFormat).lower()


def twelve(setting):
    """Whether a saved choice means the 12-hour format."""
    return setting == "12" or (setting not in ("12", "24") and system_uses_12_hours())


def text(moment, twelve_hours, seconds=False):
    """The time of day of a datetime."""
    tail = f":{moment.second:02d}" if seconds else ""
    if not twelve_hours:
        return f"{moment.hour:02d}:{moment.minute:02d}{tail}"
    hour = moment.hour % 12 or 12
    return f"{hour}:{moment.minute:02d}{tail} {'AM' if moment.hour < 12 else 'PM'}"


def parts(value, twelve_hours):
    """A saved "HH:MM" value as the text of a field and its period, "AM", "PM" or ""."""
    hour, minute = (int(part) for part in value.split(":"))
    if not twelve_hours:
        return f"{hour:02d}:{minute:02d}", ""
    return f"{hour % 12 or 12}:{minute:02d}", "AM" if hour < 12 else "PM"


def parse(typed, period=""):
    """The "HH:MM" value of a typed time, or None. `period` is "AM" or "PM" for 12-hour fields."""
    match = _TYPED.fullmatch(str(typed).strip())
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2) or 0)
    if minute > 59:
        return None
    if period:
        if period not in ("AM", "PM") or not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if period == "PM" else 0)
    elif hour > 23:
        return None
    return f"{hour:02d}:{minute:02d}"
