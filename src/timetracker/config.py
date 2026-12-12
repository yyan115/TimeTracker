"""User settings and recorder state."""
import json
import re

from . import paths

TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
MODES = ("all", "hours", "off")
AUTO_DELETE_CHOICES = (0, 7, 30, 90, 365)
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
    return sanitize(_read(paths.config_dir() / "settings.json"))


def save(settings):
    paths.ensure_private(paths.config_dir())
    clean = sanitize(settings)
    paths.write_atomic(paths.config_dir() / "settings.json", json.dumps(clean, indent=2) + "\n")
    return clean


def load_state():
    """What the recorder remembers between runs: pause and reminders already shown."""
    state = _read(paths.config_dir() / "state.json")
    return state if isinstance(state, dict) else {}


def update_state(**changes):
    paths.ensure_private(paths.config_dir())
    state = {**load_state(), **changes}
    paths.write_atomic(paths.config_dir() / "state.json", json.dumps(state) + "\n")


def load_paused():
    return bool(load_state().get("paused"))


def save_paused(paused):
    update_state(paused=bool(paused))
