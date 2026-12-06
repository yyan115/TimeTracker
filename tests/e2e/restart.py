"""The window starts again with another layout.

Part one runs the program from source and chooses a layout through the setting.
Part two runs the real AppImage and changes the layout from the command line.

Run with: session.py restart.py
"""
import os
from pathlib import Path
import subprocess
import sys

from lib import APPIMAGE, BASE, OUT, ROOT, check, client, close_window, finish, install_appimage, pump, wait_for, window_with
from activitylog import appearance

os.environ["APPIMAGE"] = str(APPIMAGE)
install_appimage()


def running_layout():
    done = subprocess.run(["busctl", "--user", "call", "org.activitylog.App", "/App", "org.activitylog.App", "Layout"],
                          capture_output=True, text=True)
    return done.stdout.split('"')[1] if done.returncode == 0 and '"' in done.stdout else None


print("== Choosing a layout in the window")
log = BASE / "restart.log"
runner = BASE / "runner.py"
runner.write_text(f'''
import sys
sys.path.insert(0, {str(ROOT / "src")!r})
from PySide6.QtCore import QTimer
from activitylog import app

log = open({str(log)!r}, "w")
create = app.create


def with_choice(application):
    engine, backend = create(application)
    QTimer.singleShot(3000, lambda: engine.rootContext().contextProperty("appearance").setDesign("c"))
    return engine, backend


def replace_process(path, arguments):
    log.write(repr((path, list(arguments))))
    log.flush()
    app.QApplication.instance().quit()


app.create = with_choice
app.os.execv = replace_process
sys.argv = ["activity-log"]
sys.exit(app.run())
''')
runner_process = subprocess.Popen([sys.executable, str(runner)], stdout=open(OUT / "restart-runner.log", "wb"),
                                  stderr=subprocess.STDOUT)
check("the window opens", wait_for(lambda: window_with("Activity Log"), 40))
wait_for(lambda: log.exists() and log.read_text(), 20)
text = log.read_text() if log.exists() else ""
check("choosing a layout saves it", appearance.saved_design() == "c", appearance.saved_design())
check("the program asks to be started again with its own command line",
      text.startswith(f"({sys.executable!r}, [{sys.executable!r}, ") and str(runner) in text, text[:200])
runner_process.wait(timeout=20)
if client.running():
    client.call("Quit")
    wait_for(lambda: not client.running())
appearance.save_design("b")

print("== Changing the layout of the real program")
program = subprocess.Popen([str(APPIMAGE)], stdout=open(OUT / "restart-program.log", "wb"), stderr=subprocess.STDOUT)
check("the program starts with the saved layout", wait_for(lambda: running_layout() == "b", 40), str(running_layout()))
for key in ("a", "c", "b"):
    done = subprocess.run([str(APPIMAGE), "layout", key], capture_output=True, text=True, timeout=60)
    check(f"the layout {key} is accepted", done.returncode == 0 and done.stdout.strip() == f"layout {key}",
          done.stdout + done.stderr)
    check(f"the open window starts again with layout {key}", wait_for(lambda: running_layout() == key, 30),
          str(running_layout()))
    pump(2)
    check(f"it is the same process, with its window, in layout {key}",
          program.poll() is None and window_with("Activity Log") is not None, str(program.poll()))
done = subprocess.run([str(APPIMAGE), "layout", "z"], capture_output=True, text=True, timeout=60)
check("an unknown layout is refused", done.returncode == 2 and appearance.saved_design() == "b", done.stderr[:100])
close_window("Activity Log")
check("closing the window ends the program", wait_for(lambda: program.poll() is not None, 20))
done = subprocess.run([str(APPIMAGE), "layout", "a"], capture_output=True, text=True, timeout=60)
check("with no window open the choice is only saved", done.returncode == 0 and appearance.saved_design() == "a")
if client.running():
    client.call("Quit")
finish()
