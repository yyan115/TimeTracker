"""Entry point and command line. Without arguments the window opens."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from timetracker import APP_NAME, VERSION  # noqa: E402

USAGE = f"""{APP_NAME} {VERSION}

  (no arguments)       open the window
  recorder             run the background recorder
  status               print the recorder state without titles
  autostart on|off     the "Start with PC" switch
  widget on|off        the "Desktop widget" switch
  stop                 stop the recorder
"""


def main(arguments):
    command = arguments[0] if arguments else ""
    if command == "recorder":
        from timetracker import recorder
        return recorder.run()
    if command in ("", "open"):
        from timetracker import app
        return app.run()
    if command in ("--help", "-h", "help"):
        print(USAGE)
        return 0
    if command == "--version":
        print(VERSION)
        return 0

    from PySide6.QtCore import QCoreApplication
    from timetracker import integration
    application = QCoreApplication(sys.argv[:1])
    try:
        if command == "status":
            if not integration.running():
                print("Recorder not running")
                return 1
            status = json.loads(integration.call("Status"))
            print(f"state={status['state']} paused={status['paused']} problem={status['problem'] or 'none'}")
            return 0
        if command in ("autostart", "widget") and arguments[1:] in (["on"], ["off"]):
            enabled = arguments[1] == "on"
            if command == "autostart":
                integration.set_autostart(enabled)
            else:
                integration.set_widget(enabled)
            print(f"{command} {arguments[1]}")
            return 0
        if command == "stop":
            if integration.running():
                integration.call("Quit")
            return 0
    except (integration.IntegrationError, integration.Unavailable, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        del application
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
