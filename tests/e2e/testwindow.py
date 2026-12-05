"""A window with a chosen application id and title, controlled over stdin."""
import sys

from PySide6.QtCore import QSocketNotifier, QTimer
from PySide6.QtWidgets import QApplication, QWidget

FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


def main():
    identifier, title = sys.argv[1], sys.argv[2]
    application = QApplication(sys.argv[:1])
    application.setDesktopFileName(identifier)
    window = QWidget()
    window.setWindowTitle(title)
    window.resize(400, 300)
    window.show()
    timer = QTimer()
    state = {"step": 0}

    def tick(text, mode):
        state["step"] += 1
        step = state["step"]
        if mode == "spin":
            window.setWindowTitle(f"{FRAMES[step % len(FRAMES)]} {text}")
        else:
            window.setWindowTitle(f"{text} {step // 60:02d}:{step % 60:02d}")

    def command():
        line = sys.stdin.readline()
        if not line:
            application.quit()
            return
        verb, _, rest = line.rstrip("\n").partition(" ")
        timer.stop()
        if timer.receivers("2timeout()"):
            timer.timeout.disconnect()
        if verb == "title":
            window.setWindowTitle(rest)
        elif verb in ("spin", "timer"):
            interval, _, text = rest.partition(" ")
            state["step"] = 0
            timer.timeout.connect(lambda: tick(text, verb))
            timer.start(int(interval))

    notifier = QSocketNotifier(sys.stdin.fileno(), QSocketNotifier.Type.Read)
    notifier.activated.connect(lambda *_: command())
    print("shown", flush=True)
    sys.exit(application.exec())


main()
