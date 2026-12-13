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


def control(command, options):
    """The commands that ask the recorder something or turn a switch."""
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
        elif command == "stop":
            if integration.running():
                integration.call("Quit")
        else:
            switch = integration.set_autostart if command == "autostart" else integration.set_widget
            switch(options == ["on"])
            print(f"{command} {options[0]}")
        return 0
    except (integration.IntegrationError, integration.Unavailable, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        del application


def main(arguments):
    command, options = (arguments[0], arguments[1:]) if arguments else ("", [])
    if command == "recorder":
        from timetracker import recorder
        return recorder.run()
    if command in ("", "open"):
        from timetracker import app
        return app.run()
    if command in ("--help", "-h", "help", "--version"):
        print(VERSION if command == "--version" else USAGE)
        return 0
    if command in ("status", "stop") or (command in ("autostart", "widget") and options in (["on"], ["off"])):
        return control(command, options)
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
