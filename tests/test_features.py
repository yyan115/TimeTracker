"""History, app names, the network block and the two switches."""
from datetime import date, datetime, timedelta
import os
import subprocess
import sys
import unittest

import support
from activitylog import appnames, history, integration, paths, store

TODAY = date(2026, 12, 5)


def row(day, hour, minute, seconds, app, title="", also=(), input=True):
    start = int(datetime(day.year, day.month, day.day, hour, minute).timestamp())
    return store.Row(start, start + seconds, app, title, tuple(also), input)


class HistoryTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = paths.ensure_private(paths.data_dir())
        self.days = [TODAY, TODAY - timedelta(days=1), TODAY - timedelta(days=6), TODAY - timedelta(days=7),
                     date(2026, 11, 2), date(2026, 10, 30), date(2025, 12, 1)]
        for day in self.days:
            self.add(day, row(day, 10, 0, 60, "Editor", f"notes {day}", ["Game"]),
                     row(day, 10, 1, 30, "Game", "Level", ["Editor"], input=False))

    def add(self, day, *rows):
        store.day_path(self.data, day).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))

    def days_of(self, key):
        return history.period_days(self.data, key, TODAY)

    def test_periods_like_a_browser_history(self):
        labels = [p["label"] for p in history.periods(self.data, TODAY)]
        self.assertEqual(labels, ["Today", "Yesterday", "Last 7 days", "This month", "November 2026",
                                  "October 2026", "December 2025"])

    def test_months_expand_into_days(self):
        items = history.periods(self.data, TODAY, {"month:2026-12"})
        inside = [p for p in items if p["level"] == 1]
        self.assertEqual([p["key"] for p in inside],
                         ["day:2026-12-05", "day:2026-12-04"])
        self.assertEqual(inside[0]["label"], "Sat 5 Dec 2026")

    def test_each_period_selects_its_days(self):
        self.assertEqual(self.days_of("today"), [TODAY])
        self.assertEqual(self.days_of("yesterday"), [TODAY - timedelta(days=1)])
        self.assertEqual(self.days_of("week"), [TODAY - timedelta(days=6), TODAY - timedelta(days=1), TODAY])
        self.assertEqual(len(self.days_of("month:2026-11")), 3)  # 29 Nov, 28 Nov, 2 Nov
        self.assertEqual(self.days_of("day:2026-10-30"), [date(2026, 10, 30)])
        self.assertEqual(self.days_of("unknown"), [])

    def test_totals(self):
        summary = history.summarize(history.load(self.data, "week", TODAY))
        self.assertEqual((summary["total"], summary["noInput"]), (270, 90))
        self.assertEqual(summary["apps"], [
            {"app": "Editor", "focused": 180, "noInput": 0, "background": 90},
            {"app": "Game", "focused": 90, "noInput": 90, "background": 180}])

    def test_search_matches_app_and_title(self):
        self.assertEqual([r.app for r in history.load(self.data, "today", TODAY, "LEVEL")], ["Game"])
        self.assertEqual([r.app for r in history.load(self.data, "today", TODAY, "edit")], ["Editor"])
        self.assertEqual(history.load(self.data, "today", TODAY, "absent"), [])

    def test_export_is_one_file_for_the_period(self):
        target = self.root / "out.csv"
        rows = history.load(self.data, "month:2026-11", TODAY)
        self.assertEqual(history.export(rows, target), 6)
        lines = target.read_text().splitlines()
        self.assertEqual(lines[0], "Start,End,Seconds,App,Title,Also open,Input")
        self.assertEqual(len(lines), 7)

    def test_expired_days(self):
        self.assertEqual(history.expired_days(self.data, TODAY, 0), [])
        expired = history.expired_days(self.data, TODAY, 7)
        self.assertNotIn(TODAY - timedelta(days=6), expired)
        self.assertIn(TODAY - timedelta(days=7), expired)
        self.assertEqual(store.delete_days(self.data, expired), len(expired))
        self.assertEqual(len(store.list_days(self.data)), 3)

    def test_durations(self):
        self.assertEqual([history.format_duration(s) for s in (0, 59, 60, 3599, 3600, 90000)],
                         ["0s", "59s", "1m 00s", "59m 59s", "1h 00m", "25h 00m"])


class TimelineTests(unittest.TestCase):
    def test_rows_after_midnight_stay_under_their_day(self):
        from PySide6.QtCore import Qt
        from activitylog.app import TimelineModel
        model = TimelineModel()
        model.set_rows([row(TODAY, 23, 0, 60, "Game"), row(TODAY + timedelta(days=1), 1, 30, 60, "Game")], "04:00")
        day = Qt.ItemDataRole.UserRole + model.ROLES.index("day")
        self.assertEqual([model.data(model.index(i), day) for i in range(2)], ["Sat 5 Dec 2026"] * 2)


class ReporterTests(support.TemporaryHome):
    def test_a_reporter_that_stays_silent_is_loaded_again(self):
        from PySide6.QtCore import QCoreApplication
        from activitylog import recorder as module
        self.application = QCoreApplication.instance() or QCoreApplication([])
        recorder = module.Recorder(self.application)
        calls, loaded = [], [False]

        def fake(service, path, interface, method, *arguments):
            calls.append(method)
            if method == "isScriptLoaded":
                return [loaded[0]]
            if method == "loadScript":
                loaded[0] = True
                return [3]
            return []

        recorder.call = fake
        recorder.attach_script()
        self.assertEqual(calls, ["isScriptLoaded", "unloadScript", "loadScript", "start"])
        calls.clear()
        recorder.attach_script()  # Still within the time allowed for a report.
        self.assertEqual(calls, ["isScriptLoaded"])
        recorder.awaiting_report -= module.REPORT_TIMEOUT + 1
        calls.clear()
        recorder.attach_script()
        self.assertEqual(calls, ["isScriptLoaded", "unloadScript", "loadScript", "start"])
        self.assertIn("kwin", recorder.problems)
        recorder.Windows("[]")
        self.assertIsNone(recorder.awaiting_report)
        self.assertNotIn("kwin", recorder.problems)
        calls.clear()
        recorder.attach_script()
        self.assertEqual(calls, ["isScriptLoaded"])


class AppNameTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        directory = self.root / "apps"
        directory.mkdir()
        (directory / "org.example.Editor.desktop").write_text(
            "[Desktop Entry]\nName=Editor, Pro\nName[de]=Falsch\n[Desktop Action new]\nName=Wrong\n")
        (directory / "other.desktop").write_text("[Desktop Entry]\nName=Player\nStartupWMClass=PlayerWindow\n")
        self.names = appnames.AppNames([directory])

    def test_names_come_from_desktop_entries(self):
        self.assertEqual(self.names.name("org.example.Editor", ""), "Editor Pro")
        self.assertEqual(self.names.name("", "playerwindow"), "Player")

    def test_fallbacks(self):
        self.assertEqual(self.names.name("", "mystery"), "mystery")
        self.assertEqual(self.names.name("", "org.vendor.thing"), "Thing")
        self.assertEqual(self.names.name("", "runner_app_123456", "Space Quest"), "Space Quest")
        self.assertEqual(self.names.name("", "", ""), "Unknown")


class SandboxTests(unittest.TestCase):
    def test_internet_sockets_are_refused_and_local_sockets_work(self):
        code = """
import socket, sys, threading
sys.path.insert(0, sys.argv[1])
from activitylog import sandbox
sandbox.block_network()
def attempt(family, kind):
    try:
        socket.socket(family, kind).close()
        return "open"
    except PermissionError:
        return "blocked"
results = [attempt(f, k) for f in (socket.AF_INET, socket.AF_INET6) for k in (socket.SOCK_STREAM, socket.SOCK_DGRAM)]
results += [attempt(socket.AF_NETLINK, socket.SOCK_RAW), attempt(socket.AF_PACKET, socket.SOCK_RAW)]
thread = threading.Thread(target=lambda: results.append(attempt(socket.AF_INET, socket.SOCK_STREAM)))
thread.start(); thread.join()
results.append(attempt(socket.AF_UNIX, socket.SOCK_STREAM))
try:
    socket.create_connection(("1.1.1.1", 443), timeout=3)
    results.append("connected")
except PermissionError:
    results.append("blocked")
import subprocess
child = subprocess.run([sys.executable, "-c", "import socket; socket.socket()"], capture_output=True)
results.append("blocked" if b"PermissionError" in child.stderr else "open")
print(",".join(results))
"""
        done = subprocess.run([sys.executable, "-c", code, str(support.SOURCE)], capture_output=True, text=True)
        self.assertEqual(done.stdout.strip(), ",".join(["blocked"] * 7 + ["open", "blocked", "blocked"]), done.stderr)


class SwitchTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        os.environ["APPIMAGE"] = "/home/someone/My Apps/100% $HOME.appimage"

    def test_start_with_pc_writes_and_removes_the_entries(self):
        integration.set_autostart(True)
        self.assertTrue(integration.autostart_enabled())
        self.assertTrue(integration.menu_file().exists())
        self.assertTrue(integration.icon_file().exists())
        entry = integration.autostart_file().read_text()
        self.assertIn('Exec="/home/someone/My Apps/100%% \\\\$HOME.appimage" "recorder"\n', entry)
        integration.set_autostart(False)
        for path in (integration.autostart_file(), integration.menu_file(), integration.icon_file()):
            self.assertFalse(path.exists(), path)

    def test_entries_follow_a_moved_program_file(self):
        integration.set_autostart(True)
        os.environ["APPIMAGE"] = "/elsewhere/activity-log.appimage"
        integration.refresh()
        self.assertIn("/elsewhere/activity-log.appimage", integration.autostart_file().read_text())
        self.assertIn("/elsewhere/activity-log.appimage", integration.menu_file().read_text())

    @unittest.skipUnless(os.path.exists("/usr/bin/desktop-file-validate"), "validator not installed")
    def test_entries_are_valid_desktop_files(self):
        integration.set_autostart(True)
        for path in (integration.autostart_file(), integration.menu_file()):
            done = subprocess.run(["desktop-file-validate", str(path)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout)


if __name__ == "__main__":
    unittest.main()
