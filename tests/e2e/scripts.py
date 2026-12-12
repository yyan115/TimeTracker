"""The window reporter alongside other KWin scripts.

KWin numbers a script object by how many scripts are loaded, so after one is
unloaded the next can receive a number that is already taken.
"""
import subprocess

from lib import (BASE, check, integration, finish, install_appimage, pump, rows, run_appimage, status, stop_recorder,
                 wait_for)


def scripting(method, *arguments):
    done = subprocess.run(["busctl", "--user", "call", "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                           method, *arguments], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def other_script(name):
    path = BASE / f"{name}.js"
    path.write_text("var unused = 0;\n")
    scripting("loadScript", "ss", str(path), name)
    scripting("start")


install_appimage()
# Leaves one other script loaded, holding the number the next script will get.
other_script("other-one")
other_script("other-two")
scripting("unloadScript", "s", "other-one")

run_appimage("recorder")
wait_for(integration.running)
recording = wait_for(lambda: status()["state"] == "recording", 20)
pump(3)
check("the reporter runs when its script number is already taken", recording and rows(),
      f"state={status()['state']} problem={status()['problem']!r}")
stop_recorder()
finish()
