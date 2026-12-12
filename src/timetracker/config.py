"""Folders, settings, the start of a day, recording hours and how times of day are written.

A day begins at the configured day start, so time shortly after midnight belongs to
the previous date. Records and exports always use the 24-hour format.
"""
from datetime import datetime, time, timedelta
import json
import os
from pathlib import Path
import re

from PySide6.QtCore import QLocale

# Folders, following the XDG base directory rules

FOLDER_NAME = "time-tracker"


def _xdg(variable, default):
    value = os.environ.get(variable, "")
    return Path(value) if os.path.isabs(value) else Path.home() / default


def data_home():
    return _xdg("XDG_DATA_HOME", ".local/share")


def config_home():
    return _xdg("XDG_CONFIG_HOME", ".config")


def data_dir():
    """Directory holding one CSV file of records per day."""
    return data_home() / FOLDER_NAME


def config_dir():
    return config_home() / FOLDER_NAME


def runtime_dir():
    base = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    return Path(base) / FOLDER_NAME


def ensure_private(path):
    """Creates a directory readable by the current user only."""
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path, 0o700)
    return path


def write_atomic(path, text, mode=0o600):
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(temporary, path)


# Settings and recorder state

TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
MODES = ("all", "hours", "off")
MAX_REMINDERS = 50
# The default exclusion. Firefox and Zen add these words to private window titles.
# The window shows it as the "Private windows" switch.
PRIVATE_PHRASE = "Private Browsing"


def defaults():
    return {
        "dayStart": "04:00",
        # Monday first.
        "days": [{"mode": "all", "from": "09:00", "to": "17:00"} for _ in range(7)],
        "autoDeleteDays": 0,
        "excluded": [PRIVATE_PHRASE],
        "idleSeconds": 300,
        # Time without input for this long is away, credited to no app. 0 is never.
        "awaySeconds": 3600,
        # "system" follows the desktop. "24" and "12" override it.
        "timeFormat": "system",
        # Each is {"match": app name or title word, "minutes": limit per day}.
        "reminders": [],
    }


def is_time(value):
    return isinstance(value, str) and TIME.fullmatch(value) is not None


def sanitize(raw):
    """Returns complete, valid settings. Invalid fields keep their default."""
    result = defaults()
    if not isinstance(raw, dict):
        return result
    if is_time(raw.get("dayStart")):
        result["dayStart"] = raw["dayStart"]
    days = raw.get("days")
    if isinstance(days, list):
        for target, source in zip(result["days"], days):
            if not isinstance(source, dict):
                continue
            if source.get("mode") in MODES:
                target["mode"] = source["mode"]
            for key in ("from", "to"):
                if is_time(source.get(key)):
                    target[key] = source[key]
    retention = raw.get("autoDeleteDays")
    if isinstance(retention, (int, float)) and not isinstance(retention, bool) and 0 <= retention <= 36500:
        result["autoDeleteDays"] = int(retention)
    excluded = raw.get("excluded")
    if isinstance(excluded, list):
        phrases = []
        for item in excluded:
            if isinstance(item, str) and item.strip() and item.strip() not in phrases:
                phrases.append(item.strip()[:200])
        result["excluded"] = phrases
    idle = raw.get("idleSeconds")
    # The recorder can revise at most the last two hours of rows.
    if isinstance(idle, (int, float)) and not isinstance(idle, bool) and 1 <= idle <= 3600:
        result["idleSeconds"] = int(idle)
    away = raw.get("awaySeconds")
    if isinstance(away, (int, float)) and not isinstance(away, bool) and (away == 0 or 60 <= away <= 86400):
        result["awaySeconds"] = int(away)
    if raw.get("timeFormat") in ("system", "24", "12"):
        result["timeFormat"] = raw["timeFormat"]
    reminders = raw.get("reminders")
    if isinstance(reminders, list):
        for item in reminders:
            if len(result["reminders"]) >= MAX_REMINDERS or not isinstance(item, dict):
                continue
            match, minutes = item.get("match"), item.get("minutes")
            if (not isinstance(match, str) or not match.strip() or isinstance(minutes, bool)
                    or not isinstance(minutes, (int, float)) or not 1 <= minutes <= 1440):
                continue
            entry = {"match": match.strip()[:200], "minutes": int(minutes)}
            if entry not in result["reminders"]:
                result["reminders"].append(entry)
    return result


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load():
    return sanitize(_read(config_dir() / "settings.json"))


def save(settings):
    ensure_private(config_dir())
    clean = sanitize(settings)
    write_atomic(config_dir() / "settings.json", json.dumps(clean, indent=2) + "\n")
    return clean


def load_state():
    """What the recorder remembers between runs: pause and reminders already shown."""
    state = _read(config_dir() / "state.json")
    return state if isinstance(state, dict) else {}


def update_state(**changes):
    ensure_private(config_dir())
    state = {**load_state(), **changes}
    write_atomic(config_dir() / "state.json", json.dumps(state) + "\n")


def load_paused():
    return bool(load_state().get("paused"))


def save_paused(paused):
    update_state(paused=bool(paused))


# Days and recording hours

def minutes(text):
    hours, mins = text.split(":")
    return int(hours) * 60 + int(mins)


def logical_date(moment, day_start):
    return (moment - timedelta(minutes=minutes(day_start))).date()


def day_boundary(day, day_start):
    start = minutes(day_start)
    return datetime.combine(day, time(start // 60, start % 60))


def _window(rule, start):
    """Recording window as minute offsets from the day start."""
    first = (minutes(rule["from"]) - start) % 1440
    last = (minutes(rule["to"]) - start) % 1440 or 1440
    return first, last


def is_recording_time(moment, settings):
    day_start = settings["dayStart"]
    rule = settings["days"][logical_date(moment, day_start).weekday()]
    if rule["mode"] == "all":
        return True
    if rule["mode"] == "off":
        return False
    start = minutes(day_start)
    offset = (moment.hour * 60 + moment.minute - start) % 1440
    first, last = _window(rule, start)
    if first < last:
        return first <= offset < last
    return offset >= first or offset < last


def next_start(moment, settings):
    """The next time recording begins after the given moment, or None."""
    day_start = settings["dayStart"]
    today = logical_date(moment, day_start)
    for ahead in range(9):
        day = today + timedelta(days=ahead)
        rule = settings["days"][day.weekday()]
        boundary = day_boundary(day, day_start)
        candidates = [boundary]
        if rule["mode"] == "hours":
            first, _ = _window(rule, minutes(day_start))
            candidates.append(boundary + timedelta(minutes=first))
        for candidate in sorted(candidates):
            if candidate > moment and is_recording_time(candidate, settings):
                return candidate
    return None


# Times of day

_TYPED = re.compile(r"(\d{1,2})(?:[:.h]?(\d{2}))?")


def system_uses_12_hours():
    # Qt writes the AM and PM marker as "AP", "ap", "A" or "a" in a time pattern.
    return "a" in QLocale.system().timeFormat(QLocale.FormatType.ShortFormat).lower()


def twelve_hours(setting):
    """Whether a saved choice means the 12-hour format."""
    return setting == "12" or (setting not in ("12", "24") and system_uses_12_hours())


def time_text(moment, twelve_hours, seconds=False):
    """The time of day of a datetime."""
    tail = f":{moment.second:02d}" if seconds else ""
    if not twelve_hours:
        return f"{moment.hour:02d}:{moment.minute:02d}{tail}"
    hour = moment.hour % 12 or 12
    return f"{hour}:{moment.minute:02d}{tail} {'AM' if moment.hour < 12 else 'PM'}"


def time_parts(value, twelve_hours):
    """A saved "HH:MM" value as the text of a field and its period, "AM", "PM" or ""."""
    hour, minute = (int(part) for part in value.split(":"))
    if not twelve_hours:
        return f"{hour:02d}:{minute:02d}", ""
    return f"{hour % 12 or 12}:{minute:02d}", "AM" if hour < 12 else "PM"


def parse_time(typed, period=""):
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
