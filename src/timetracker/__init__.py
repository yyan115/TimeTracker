"""Time Tracker: a local record of the windows used on a KDE Plasma desktop."""

VERSION = "1.0.0"
APP_NAME = "Time Tracker"
# The name the desktop knows the program by. Its D-Bus names and widget start with it.
APP_ID = "io.github.yyan115.TimeTracker"
WIDGET_ID = APP_ID + ".widget"

RECORDER_SERVICE = APP_ID + ".Recorder"
RECORDER_PATH = "/Recorder"
APP_SERVICE = APP_ID + ".App"
APP_PATH = "/App"

# The recorder's state as it is shown.
STATE_LABELS = {
    "recording": "Recording", "paused": "Paused", "locked": "Screen locked", "asleep": "Suspended",
    "off": "Outside recording hours", "waiting": "Starting", "error": "Unavailable",
    "stopped": "Recorder not running",
}
