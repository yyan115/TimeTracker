"""Activity Log: a local record of the windows used on a KDE Plasma desktop."""
from pathlib import Path

VERSION = "0.4.0"
APP_NAME = "Activity Log"
DESKTOP_ID = "activity-log"
WIDGET_ID = "org.activitylog.widget"

# A preview build carries a file naming it. It opens only the window: it leaves
# the installed program, its recorder, autostart entry and widget as they are.
_marker = Path(__file__).with_name("preview")
PREVIEW = _marker.read_text(encoding="utf-8").strip() if _marker.is_file() else ""

RECORDER_SERVICE = "org.activitylog.Recorder"
RECORDER_PATH = "/Recorder"
APP_SERVICE = f"org.activitylog.Preview{PREVIEW}" if PREVIEW else "org.activitylog.App"
APP_PATH = "/App"
