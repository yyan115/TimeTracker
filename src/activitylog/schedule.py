"""Day boundaries and recording hours.

A day begins at the configured day start, so time shortly after midnight
belongs to the previous date.
"""
from datetime import datetime, time, timedelta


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
