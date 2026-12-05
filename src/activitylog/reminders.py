"""Daily time limits that raise a notification when passed."""


def key(reminder):
    """Identifies a reminder. Changing its limit makes it a new one."""
    return f"{reminder['match'].casefold()}\n{reminder['minutes']}"


def matches(reminder, app, title):
    needle = reminder["match"].casefold()
    return needle in app.casefold() or needle in title.casefold()


def due(reminders, seconds_by_entry, shown):
    """Reminders whose limit is reached and that have not been shown today.

    `seconds_by_entry` maps (app, title) to the seconds it was in front today,
    including time without input, so that watching a video counts.
    """
    reached = []
    for reminder in reminders:
        if key(reminder) in shown:
            continue
        total = sum(seconds for (app, title), seconds in seconds_by_entry.items() if matches(reminder, app, title))
        if total >= reminder["minutes"] * 60:
            reached.append(reminder)
    return reached


def message(reminder):
    """Notification summary and body. The body is markup, so it is escaped."""
    text = reminder["match"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    unit = "minute" if reminder["minutes"] == 1 else "minutes"
    return "Time limit reached", f"{text}: {reminder['minutes']} {unit} today"
