"""Requests to the recorder, and starting it."""
import os
from pathlib import Path
import subprocess
import sys

from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage

from . import APP_PATH, APP_SERVICE, DESKTOP_ID, PREVIEW, RECORDER_PATH, RECORDER_SERVICE


class Unavailable(Exception):
    pass


def call(method, *arguments, timeout=5000):
    message = QDBusMessage.createMethodCall(RECORDER_SERVICE, RECORDER_PATH, RECORDER_SERVICE, method)
    message.setArguments(list(arguments))
    reply = QDBusConnection.sessionBus().call(message, QDBus.CallMode.Block, timeout)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage:
        raise Unavailable(reply.errorMessage())
    values = reply.arguments()
    return values[0] if values else None


def app_running():
    bus = QDBusConnection.sessionBus()
    return bus.isConnected() and bus.interface().isServiceRegistered(APP_SERVICE).value()


def call_app(method):
    message = QDBusMessage.createMethodCall(APP_SERVICE, APP_PATH, APP_SERVICE, method)
    QDBusConnection.sessionBus().call(message, QDBus.CallMode.NoBlock)


def running():
    bus = QDBusConnection.sessionBus()
    return bus.isConnected() and bus.interface().isServiceRegistered(RECORDER_SERVICE).value()


def launcher():
    """The command that starts this program."""
    appimage = os.environ.get("APPIMAGE")
    if appimage:
        return [appimage]
    return [sys.executable, str(Path(__file__).resolve().parents[1] / "main.py")]


def installed_program():
    return Path.home() / "AppImages" / f"{DESKTOP_ID}.appimage"


def recorder_command():
    """A preview starts the installed program's recorder, never its own."""
    if not PREVIEW:
        return launcher() + ["recorder"]
    program = installed_program()
    return [str(program), "recorder"] if program.is_file() else None


def start_recorder():
    command = recorder_command()
    if running() or command is None:
        return
    # A separate session keeps the recorder running after the app closes.
    subprocess.Popen(command, start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd="/")
