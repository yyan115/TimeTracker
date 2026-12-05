"""User settings and recorder state."""
import json
import re

from . import paths

TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
MODES = ("all", "hours", "off")
AUTO_DELETE_CHOICES = (0, 7, 30, 90, 365)


def defaults():
    return {
        "dayStart": "04:00",
        # Monday first.
        "days": [{"mode": "all", "from": "09:00", "to": "17:00"} for _ in range(7)],
        "autoDeleteDays": 0,
        "excluded": ["Private Browsing"],
        "idleSeconds": 300,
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


def load_paused():
    state = _read(paths.config_dir() / "state.json")
    return bool(isinstance(state, dict) and state.get("paused"))


def save_paused(paused):
    paths.ensure_private(paths.config_dir())
    paths.write_atomic(paths.config_dir() / "state.json", json.dumps({"paused": bool(paused)}) + "\n")
