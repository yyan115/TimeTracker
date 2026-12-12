"""History, app names, the network block and the two switches."""
from datetime import date, datetime, timedelta
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

import support
from timetracker import appearance, appnames, config, history, integration, paths, reminders, store, suggestions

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
        self.assertEqual(labels, ["Today", "Yesterday", "Last 7 days", "Custom range…", "This month", "November 2026",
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
        self.assertEqual((summary["total"], summary["idle"]), (270, 90))
        self.assertEqual([{k: v for k, v in a.items() if k != "titles"} for a in summary["apps"]], [
            {"app": "Editor", "focused": 180, "idle": 0, "background": 90},
            {"app": "Game", "focused": 90, "idle": 90, "background": 180}])

    def test_each_app_lists_the_time_of_its_titles(self):
        rows = [row(TODAY, 9, 0, 10, "Terminal", "one"), row(TODAY, 9, 1, 50, "Terminal", "two"),
                row(TODAY, 9, 2, 20, "Terminal", "one", input=False), row(TODAY, 9, 3, 5, "Terminal", "")]
        app = history.summarize(rows)["apps"][0]
        self.assertEqual((app["focused"], app["idle"]), (85, 20))
        self.assertEqual(app["titles"], [{"title": "two", "focused": 50, "idle": 0},
                                         {"title": "one", "focused": 30, "idle": 20},
                                         {"title": "", "focused": 5, "idle": 0}])

    def test_export_names_carry_the_dates(self):
        names = {key: history.export_name(key, TODAY)
                 for key in ("today", "yesterday", "week", "month:2026-11", "day:2026-10-30")}
        self.assertEqual(names, {
            "today": "time-tracker-2026-12-05.csv", "yesterday": "time-tracker-2026-12-04.csv",
            "week": "time-tracker-2026-11-29_to_2026-12-05.csv", "month:2026-11": "time-tracker-2026-11.csv",
            "day:2026-10-30": "time-tracker-2026-10-30.csv"})

    def test_one_entry_is_deleted_and_the_other_lines_are_kept(self):
        path = store.day_path(self.data, TODAY)
        with open(path, "ab") as handle:
            handle.write(b"a line added by hand\n")
        before = path.read_bytes().split(b"\n")
        target = store.read_day(self.data, TODAY)[1]
        day = store.find_row(self.data, target.start, target.app, target.title)
        self.assertEqual(day, TODAY)
        self.assertTrue(store.delete_row(self.data, day, target.start, target.app, target.title))
        after = path.read_bytes().split(b"\n")
        self.assertEqual(after, before[:2] + before[3:])
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertFalse(store.delete_row(self.data, day, target.start, target.app, target.title))
        self.assertIsNone(store.find_row(self.data, target.start, target.app, "another title"))

    def test_search_matches_app_and_title(self):
        self.assertEqual([r.app for r in history.load(self.data, "today", TODAY, "LEVEL")], ["Game"])
        self.assertEqual([r.app for r in history.load(self.data, "today", TODAY, "edit")], ["Editor"])
        self.assertEqual(history.load(self.data, "today", TODAY, "absent"), [])

    def test_export_is_one_file_for_the_period(self):
        target = self.root / "out.csv"
        rows = history.load(self.data, "month:2026-11", TODAY)
        self.assertEqual(history.export(rows, target), 6)
        lines = target.read_text().splitlines()
        self.assertEqual(lines[0], "Start,End,Seconds,App,Title,Also open,Input,State")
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
        from timetracker.app import TimelineModel
        model = TimelineModel()
        model.set_rows([row(TODAY, 23, 0, 60, "Game"), row(TODAY + timedelta(days=1), 1, 30, 60, "Game")], "04:00")
        day = Qt.ItemDataRole.UserRole + model.ROLES.index("day")
        self.assertEqual([model.data(model.index(i), day) for i in range(2)], ["Sat 5 Dec 2026"] * 2)


class ReporterTests(support.TemporaryHome):
    def test_a_reporter_that_stays_silent_is_loaded_again(self):
        from PySide6.QtCore import QCoreApplication
        from timetracker import recorder as module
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


class RecorderRequestTests(support.TemporaryHome):
    """Requests that change files while a row is being recorded."""

    def setUp(self):
        super().setUp()
        from PySide6.QtCore import QCoreApplication
        from timetracker import recorder as module
        from timetracker.engine import Window
        self.application = QCoreApplication.instance() or QCoreApplication([])
        self.recorder = module.Recorder(self.application)
        self.recorder.publish = lambda immediately: None
        self.now = datetime.now().replace(hour=12, minute=0, second=0, microsecond=0).timestamp()
        self.window = Window("1", "Editor", "editor", "notes", True)
        clock = patch.object(module.time, "time", lambda: self.now)
        clock.start()
        self.addCleanup(clock.stop)
        self.today = datetime.fromtimestamp(self.now).date()
        self.recorder.engine.set_windows(self.now, [self.window])
        self.run_for(10)

    def run_for(self, seconds):
        for _ in range(seconds):
            self.now += 1
            self.recorder.engine.tick(self.now)

    def stored(self, day=None):
        return store.read_day(paths.data_dir(), day or self.today)

    def old_day(self, days_ago):
        day = self.today - timedelta(days=days_ago)
        store.day_path(paths.data_dir(), day).write_bytes(store.header() + store.encode(row(day, 9, 0, 60, "Game")))
        return day

    def test_deleting_another_day_does_not_count_the_current_row_twice(self):
        old = self.old_day(1)
        self.assertEqual(self.recorder.DeleteDays(f'["{old.isoformat()}"]'), 1)
        self.run_for(10)
        self.recorder.engine.shutdown(self.now)
        self.assertEqual([r.seconds for r in self.stored()], [20])

    def test_auto_delete_does_not_count_the_current_row_twice(self):
        self.old_day(40)
        self.recorder.settings["autoDeleteDays"] = 30
        self.recorder.apply_retention()
        self.run_for(10)
        self.recorder.engine.shutdown(self.now)
        self.assertEqual([r.seconds for r in self.stored()], [20])

    def test_deleting_an_entry_of_an_older_day(self):
        old = self.old_day(3)
        entry = store.read_day(paths.data_dir(), old)[0]
        self.assertTrue(self.recorder.DeleteEntry(json.dumps({"start": entry.start, "app": "Game", "title": ""})))
        self.run_for(10)
        self.recorder.engine.shutdown(self.now)
        self.assertEqual(self.stored(old), [])
        self.assertEqual([r.seconds for r in self.stored()], [20])

    def test_deleting_the_entry_being_recorded_starts_a_new_one(self):
        self.now += 0
        current = self.recorder.engine.current
        request = json.dumps({"start": current.start, "app": "Editor", "title": "notes"})
        self.assertTrue(self.recorder.DeleteEntry(request))
        deleted_at = int(self.now)
        self.run_for(10)
        self.recorder.engine.shutdown(self.now)
        self.assertEqual([(r.start, r.seconds) for r in self.stored()], [(deleted_at, 10)])
        self.assertFalse(self.recorder.DeleteEntry(request))
        self.assertFalse(self.recorder.DeleteEntry("not json"))

    def test_a_reminder_is_shown_once_a_day_when_the_limit_is_passed(self):
        shown = []
        self.recorder.notify = lambda summary, body: shown.append((summary, body))
        self.recorder.settings["reminders"] = [{"match": "NOTES", "minutes": 1}]
        self.recorder.check_reminders(self.now)
        self.assertEqual(shown, [])
        self.run_for(55)
        self.recorder.check_reminders(self.now)
        self.assertEqual(shown, [("Time limit reached", "NOTES: 1 minute today")])
        self.run_for(60)
        self.recorder.check_reminders(self.now)
        self.assertEqual(len(shown), 1)
        config.save_paused(True)  # Other state must not be lost.
        self.assertEqual(config.load_state()["reminded"]["keys"], ["notes\n1"])
        self.recorder.settings["reminders"] = [{"match": "notes", "minutes": 2}]  # A new limit applies again.
        self.recorder.check_reminders(self.now)
        self.assertEqual(shown[-1][1], "notes: 2 minutes today")


class ReminderTests(unittest.TestCase):
    def test_matching_app_names_and_titles_are_added_together(self):
        totals = {("Browser", "Cooking - VideoSite"): 100, ("Player", "videosite clip"): 50, ("Editor", "notes"): 900}
        wanted = [{"match": "VideoSite", "minutes": 2}, {"match": "editor", "minutes": 20}]
        self.assertEqual(reminders.due(wanted, totals, set()), [wanted[0]])
        self.assertEqual(reminders.due(wanted, totals, {reminders.key(wanted[0])}), [])
        self.assertEqual(reminders.message({"match": "<b>&", "minutes": 45}),
                         ("Time limit reached", "&lt;b&gt;&amp;: 45 minutes today"))


class AppearanceTests(support.TemporaryHome):
    def test_colour_schemes_are_read(self):
        light, dark = (appearance.palette_from(appearance.SCHEMES[name]) for name in ("light", "dark"))
        self.assertGreater(light.window().color().lightness(), 200)
        self.assertLess(dark.window().color().lightness(), 60)
        self.assertGreater(dark.windowText().color().lightness(), 200)
        self.assertIsNone(appearance.palette_from(self.root / "missing.colors"))

    def test_one_wheel_notch_is_one_step(self):
        from PySide6.QtGui import QFont

        class Stub:
            def font(self):
                return QFont()

            def setFont(self, font):
                pass

        window = appearance.Appearance(Stub())
        levels = []
        for delta in (120, 180, 960, -180, 40, 40, 40, 100, -40, -40, -40):
            window.turn_wheel(delta)
            levels.append(window.zoom)
        # Large values count once, small ones add up, and turning back starts afresh.
        self.assertEqual(levels, [1.1, 1.25, 1.5, 1.25, 1.25, 1.25, 1.5, 1.5, 1.5, 1.5, 1.25])

    def test_zoom_levels(self):
        self.assertEqual([appearance.nearest_level(z) for z in (0.1, 1.04, 1.2, 9)], [0.7, 1.0, 1.25, 2.0])


class SuggestionTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = paths.ensure_private(paths.data_dir())
        self.add(TODAY, row(TODAY, 9, 0, 600, "Editor", "notes"), row(TODAY, 10, 0, 60, "Browser", "Cats - VideoSite"),
                 row(TODAY, 11, 0, 60, "Browser", ""), row(TODAY, 12, 0, 30, "Browser", "Dogs - videosite"))
        self.add(TODAY - timedelta(days=29), row(TODAY - timedelta(days=29), 9, 0, 5, "Game", "Level"))
        self.add(TODAY - timedelta(days=30), row(TODAY - timedelta(days=30), 9, 0, 5, "Old App", "Old title"))
        self.known = suggestions.build(self.data, TODAY, [("Chat", "general")])

    def add(self, day, *rows):
        store.day_path(self.data, day).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))

    def test_apps_by_use_then_titles_by_recency(self):
        offered = suggestions.suggest(self.known, "")
        self.assertEqual([c["text"] for c in offered if c["kind"] == "App"], ["Editor", "Browser", "Game", "Chat"])
        self.assertEqual([c["text"] for c in offered if c["kind"] == "Title"],
                         ["general", "Dogs - videosite", "Cats - VideoSite", "notes", "Level"])

    def test_typing_narrows_the_list_without_case(self):
        self.assertEqual([c["text"] for c in suggestions.suggest(self.known, "VIDEO")],
                         ["Dogs - videosite", "Cats - VideoSite"])
        self.assertEqual(suggestions.suggest(self.known, "old"), [])

    def test_the_effect_of_a_word_is_described_before_adding_it(self):
        self.assertEqual(suggestions.describe_match(self.known, "videosite"),
                         "Matches 2 titles in the last 30 days")
        self.assertEqual(suggestions.describe_match(self.known, "Browser", True),
                         "Matches app Browser in the last 30 days · In use now")
        self.assertEqual(suggestions.describe_match(self.known, "o"),
                         "Matches apps Browser, Editor and 3 titles in the last 30 days")
        self.assertEqual(suggestions.describe_match(self.known, "nothing"), "No match in the last 30 days")
        self.assertEqual(suggestions.describe_match(self.known, "  "), "")


class ExclusionStateTests(support.TemporaryHome):
    def test_matches_are_reported_remembered_and_forgotten_with_their_entry(self):
        from PySide6.QtCore import QCoreApplication
        from timetracker import recorder as module
        from timetracker.engine import Window
        self.application = QCoreApplication.instance() or QCoreApplication([])
        recorder = module.Recorder(self.application)
        recorder.publish = lambda immediately: None
        recorder.settings["excluded"] = ["Private Browsing", "diary"]
        recorder.engine.windows = [Window("1", "Editor", "editor", "My secret Diary", True)]
        recorder.note_matches(1000.5)
        state = json.loads(recorder.ExclusionState('["diary", "Private Browsing"]'))
        self.assertEqual(state, {"diary": {"open": True, "last": 1000},
                                 "Private Browsing": {"open": False, "last": None}})
        recorder.save_matches()
        self.assertEqual(config.load_state()["matched"], {"diary": 1000})
        self.assertNotIn("secret", json.dumps(config.load_state()))
        recorder.engine.windows = []
        self.assertEqual(json.loads(recorder.ExclusionState('["diary"]'))["diary"], {"open": False, "last": 1000})
        self.assertEqual(module.Recorder(self.application).matched, {"diary": 1000})
        recorder.settings["excluded"] = ["other"]
        recorder.matched_changed = True
        recorder.save_matches()
        self.assertEqual(config.load_state()["matched"], {})
        self.assertEqual(recorder.ExclusionState("not json"), "{}")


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
from timetracker import sandbox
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
        os.environ["APPIMAGE"] = "/elsewhere/time-tracker.appimage"
        integration.refresh()
        self.assertIn("/elsewhere/time-tracker.appimage", integration.autostart_file().read_text())
        self.assertIn("/elsewhere/time-tracker.appimage", integration.menu_file().read_text())

    @unittest.skipUnless(os.path.exists("/usr/bin/desktop-file-validate"), "validator not installed")
    def test_entries_are_valid_desktop_files(self):
        integration.set_autostart(True)
        for path in (integration.autostart_file(), integration.menu_file()):
            done = subprocess.run(["desktop-file-validate", str(path)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout)


if __name__ == "__main__":
    unittest.main()
