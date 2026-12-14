"""Folders, settings, the start of a day, recording hours and how times of day are written.

A day begins at the configured day start, so time shortly after midnight belongs to
the previous date. Records and exports always use the 24-hour format.
"""
from datetime import date, datetime, time, timedelta
import json
import locale
import os
from pathlib import Path
import re

from PySide6.QtCore import QLocale

# Folders, following the XDG base directory rules

FOLDER_NAME = "time-tracker"


def in_flatpak():
    return os.path.exists("/.flatpak-info")


def host_path(path):
    """A file of the system, under the name this process can read it by."""
    if in_flatpak() and str(path).startswith("/usr/"):
        return Path("/run/host") / str(path).lstrip("/")
    return Path(path)


def _xdg(variable, default):
    if in_flatpak():
        # The sandbox has a home of its own. The program's files are on the host.
        variable = "HOST_" + variable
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


def ensure_private(path):
    """Creates a directory readable by the current user only."""
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path, 0o700)
    return path


def write_atomic(path, content, mode=0o600):
    """Writes text or bytes to a new file and puts it in the place of the old one."""
    data = content.encode("utf-8") if isinstance(content, str) else content
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
    os.replace(temporary, path)


def english_dates():
    """The interface is in English, so days and months are named in English."""
    locale.setlocale(locale.LC_TIME, "C")


# Settings and recorder state

# How many days, counting today, are searched for the next recording hours.
SEARCHED_DAYS = 9
TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
MODES = ("all", "hours", "off")
TIME_FORMATS = ("system", "24", "12")
MAX_REMINDERS = 50
MAX_PHRASE = 200  # Longest phrase that is excluded or reminded about.
MAX_RETENTION_DAYS = 36500
MAX_IDLE_SECONDS = 3600  # Rows older than twice this are no longer revised.
DEFAULT_AWAY_SECONDS = 3600
DEFAULT_IDLE_SECONDS = 300
MIN_AWAY_SECONDS = 60
MAX_AWAY_SECONDS = 86400
MAX_REMINDER_MINUTES = 1440
HALF_DAY_HOURS = 12
LAST_HOUR = 23
LAST_MINUTE = 59
# The default exclusion. Firefox and Zen add these words to private window titles.
# The window shows it as the "Private windows" switch.
PRIVATE_PHRASE = "Private Browsing"


def defaults():
    return {
        "dayStart": "04:00",
        # Monday first.
        "days": [{"mode": "all", "from": "09:00", "to": "17:00"} for _ in range(7)],
        "autoDeleteDays": 0,
        # Windows with one of these words are saved without their title. For the
        # words that are also in "ignored", nothing is saved.
        "excluded": [PRIVATE_PHRASE],
        "ignored": [],
        # Time without input for this long is shown as idle. 0 shows it as active.
        "idleSeconds": DEFAULT_IDLE_SECONDS,
        # Time without input for this long is away, credited to no app. 0 is never.
        "awaySeconds": DEFAULT_AWAY_SECONDS,
        # "system" follows the desktop. "24" and "12" override it.
        "timeFormat": "system",
        # Each is {"match": app name or title word, "minutes": limit per day}.
        "reminders": [],
    }


def is_time(value):
    return isinstance(value, str) and TIME.fullmatch(value) is not None


def _number(value, low, high):
    """`value` if it is a number from `low` to `high`, else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        return None
    return value


def _copy_days(days, saved):
    if not isinstance(saved, list):
        return
    for target, source in zip(days, saved, strict=False):
        if not isinstance(source, dict):
            continue
        if source.get("mode") in MODES:
            target["mode"] = source["mode"]
        for key in ("from", "to"):
            if is_time(source.get(key)):
                target[key] = source[key]


def _phrases(saved):
    phrases = (item.strip()[:MAX_PHRASE] for item in saved if isinstance(item, str) and item.strip())
    return list(dict.fromkeys(phrases))


def _reminders(saved):
    reminders = []
    for item in saved:
        if len(reminders) >= MAX_REMINDERS or not isinstance(item, dict):
            continue
        match, minutes = item.get("match"), _number(item.get("minutes"), 1, MAX_REMINDER_MINUTES)
        if not isinstance(match, str) or not match.strip() or minutes is None:
            continue
        entry = {"match": match.strip()[:MAX_PHRASE], "minutes": int(minutes)}
        if entry not in reminders:
            reminders.append(entry)
    return reminders


def idle_seconds(settings):
    """After how long without input the recorder notes that there was none. It notes
    this also when idle time is not shown, because time away is worked out from it.
    """
    return settings["idleSeconds"] or DEFAULT_IDLE_SECONDS


def sanitize(raw):
    """Returns complete, valid settings. Invalid fields keep their default."""
    result = defaults()
    if not isinstance(raw, dict):
        return result
    if is_time(raw.get("dayStart")):
        result["dayStart"] = raw["dayStart"]
    _copy_days(result["days"], raw.get("days"))
    for key, low, high in (("autoDeleteDays", 0, MAX_RETENTION_DAYS), ("idleSeconds", 0, MAX_IDLE_SECONDS)):
        number = _number(raw.get(key), low, high)
        if number is not None:
            result[key] = int(number)
    away = _number(raw.get("awaySeconds"), 0, MAX_AWAY_SECONDS)
    if away is not None and (away == 0 or away >= MIN_AWAY_SECONDS):
        result["awaySeconds"] = int(away)
    if raw.get("timeFormat") in TIME_FORMATS:
        result["timeFormat"] = raw["timeFormat"]
    if isinstance(raw.get("excluded"), list):
        result["excluded"] = _phrases(raw["excluded"])
    if isinstance(raw.get("ignored"), list):
        result["ignored"] = _phrases(raw["ignored"])
        result["excluded"] = list(dict.fromkeys([*result["excluded"], *result["ignored"]]))
    if isinstance(raw.get("reminders"), list):
        result["reminders"] = _reminders(raw["reminders"])
    return result


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def settings_file():
    return config_dir() / "settings.json"


def _damaged():
    """Whether there is a settings file that does not hold settings."""
    return settings_file().exists() and not isinstance(_read(settings_file()), dict)


def load():
    """The settings. A damaged file is marked, because the titles it excluded are not known."""
    saved = _read(settings_file())
    if not isinstance(saved, dict) and settings_file().exists():
        return {**defaults(), "damaged": True}
    return sanitize(saved)


def save(settings):
    ensure_private(config_dir())
    if _damaged():
        os.replace(settings_file(), settings_file().with_name("settings.damaged.json"))
    clean = sanitize(settings)
    write_atomic(settings_file(), json.dumps(clean, indent=2) + "\n")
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
    for ahead in range(SEARCHED_DAYS):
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
    hour = moment.hour % HALF_DAY_HOURS or HALF_DAY_HOURS
    return f"{hour}:{moment.minute:02d}{tail} {'AM' if moment.hour < HALF_DAY_HOURS else 'PM'}"


DATE_PARTS = 3  # Day, month and year.
YEAR_DIGITS = 4
SHORT_YEAR_DIGITS = 2
MONTH_LETTERS = 3  # The fewest letters that name a month.
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december")


def date_pattern(short_format=None):
    """How a date is typed: the order and separator of the desktop's short date, with
    two digits for the day and month and four for the year.
    """
    if short_format is None:
        short_format = QLocale.system().dateFormat(QLocale.FormatType.ShortFormat)
    if "MMM" in short_format or not all(part in short_format for part in "dMy"):
        return "yyyy-MM-dd"
    separator = next((c for c in short_format if c in "/.-"), "/")
    return separator.join({"d": "dd", "M": "MM", "y": "yyyy"}[part] for part in sorted("dMy", key=short_format.index))


def date_text(day, pattern):
    return pattern.replace("yyyy", f"{day.year:04d}").replace("MM", f"{day.month:02d}").replace("dd", f"{day.day:02d}")


def parse_date_text(text, pattern):
    """A typed date: in the order of `pattern`, as year-month-day, or with the month's
    name such as "14 Dec 2026". None if it is not a date.
    """
    words = [word for word in re.split(r"[\s/.,\-]+", text.strip().casefold()) if word]
    if len(words) != DATE_PARTS:
        return None
    try:
        named = [i for i, word in enumerate(words) if word.isalpha()]
        if named:
            name = words.pop(named[0])
            letters = len(name) >= MONTH_LETTERS
            month = next((n for n, full in enumerate(MONTHS, 1) if letters and full.startswith(name)), 0)
            day, year = words
            if len(named) > 1 or len(year) != YEAR_DIGITS:
                return None
        elif len(words[0]) == YEAR_DIGITS:
            year, month, day = words
        else:
            values = dict(zip(sorted("dMy", key=pattern.index), words, strict=True))
            year, month, day = values["y"], values["M"], values["d"]
        number = int(year)
        return date(number + 2000 if len(year) == SHORT_YEAR_DIGITS else number, int(month), int(day))
    except ValueError:
        return None


def time_parts(value, twelve_hours):
    """A saved "HH:MM" value as the text of a field and its period, "AM", "PM" or ""."""
    hour, minute = (int(part) for part in value.split(":"))
    if not twelve_hours:
        return f"{hour:02d}:{minute:02d}", ""
    return f"{hour % HALF_DAY_HOURS or HALF_DAY_HOURS}:{minute:02d}", "AM" if hour < HALF_DAY_HOURS else "PM"


def parse_time(typed, period=""):
    """The "HH:MM" value of a typed time, or None. `period` is "AM" or "PM" for 12-hour fields."""
    match = _TYPED.fullmatch(str(typed).strip())
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2) or 0)
    if minute > LAST_MINUTE:
        return None
    if period:
        if period not in ("AM", "PM") or not 1 <= hour <= HALF_DAY_HOURS:
            return None
        hour = hour % HALF_DAY_HOURS + (HALF_DAY_HOURS if period == "PM" else 0)
    elif hour > LAST_HOUR:
        return None
    return f"{hour:02d}:{minute:02d}"
