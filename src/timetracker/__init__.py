"""Time Tracker: a local record of the windows used on a KDE Plasma desktop."""

VERSION = "1.0.0"
APP_NAME = "Time Tracker"
DESKTOP_ID = "time-tracker"
WIDGET_ID = "org.timetracker.widget"

RECORDER_SERVICE = "org.timetracker.Recorder"
RECORDER_PATH = "/Recorder"
APP_SERVICE = "org.timetracker.App"
APP_PATH = "/App"

# The recorder's state as it is shown.
STATE_LABELS = {
    "recording": "Recording", "paused": "Paused", "locked": "Screen locked", "asleep": "Suspended",
    "off": "Outside recording hours", "waiting": "Starting", "error": "Unavailable",
    "stopped": "Recorder not running",
}
