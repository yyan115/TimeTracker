"""Command line. The window is the default; the rest mirrors its controls."""
import json
import sys

from . import APP_NAME, PREVIEW, VERSION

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
    if PREVIEW and command not in ("", "open", "--version"):
        print("This is a preview build. It only opens the window.", file=sys.stderr)
        return 2
    if command == "recorder":
        from . import recorder
        return recorder.run()
    if command in ("", "open"):
        from . import app
        return app.run()
    if command in ("--help", "-h", "help"):
        print(USAGE)
        return 0
    if command == "--version":
        print(VERSION)
        return 0

    from PySide6.QtCore import QCoreApplication
    from . import client, integration
    application = QCoreApplication(sys.argv[:1])
    try:
        if command == "status":
            if not client.running():
                print("Recorder not running")
                return 1
            status = json.loads(client.call("Status"))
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
            if client.running():
                client.call("Quit")
            return 0
    except (integration.IntegrationError, client.Unavailable, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        del application
    print(USAGE, file=sys.stderr)
    return 2
