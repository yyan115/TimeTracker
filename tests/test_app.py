"""Unit tests. They use made-up records and never reach the real desktop."""
import csv
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import random
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

# Unit tests must never reach the services of the real desktop, where an
# installed recorder may be running.
os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/nonexistent/unit-tests"
os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = "unix:path=/nonexistent/unit-tests"

SOURCE = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SOURCE))
sys.dont_write_bytecode = True


class TemporaryHome(unittest.TestCase):
    """Points every XDG directory at a temporary folder."""

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.root = Path(self._directory.name)
        self._saved = dict(os.environ)
        os.environ.update(
            XDG_DATA_HOME=str(self.root / "data"), XDG_CONFIG_HOME=str(self.root / "config"),
            XDG_RUNTIME_DIR=str(self.root / "run"))
        (self.root / "run").mkdir(mode=0o700)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._saved)
        self._directory.cleanup()


from timetracker import app, apps, config, engine, history, integration, store  # noqa: E402
from timetracker.engine import Engine, Window  # noqa: E402


# Recording and the CSV files

DAY = date(2026, 12, 5)
START = datetime(2026, 12, 5, 19, 0, 0).timestamp()


def window(identifier, app, title, active=False, **extra):
    return Window(identifier, app, app.lower(), title, active, **extra)


class EngineTestCase(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.engine = self.make()

    def make(self, **settings):
        values = config.defaults()
        values.update(settings)
        self.writer = store.Writer(config.data_dir())
        return Engine(self.writer, values)

    def show(self, offset, *windows):
        self.engine.set_windows(START + offset, windows)

    def run_until(self, first, last):
        for second in range(first, last + 1):
            self.engine.tick(START + second)

    def rows(self, day=DAY):
        return [(r.start - int(START), r.end - int(START), r.app, r.title, r.also, r.input)
                for r in store.read_day(config.data_dir(), day)]


class RecordingTests(EngineTestCase):
    def test_focus_changes_are_recorded_to_the_second(self):
        editor, game = window("1", "Editor", "notes", True), window("2", "Game", "Level 1")
        self.show(0, editor, game)
        self.show(65.9, window("1", "Editor", "notes"), window("2", "Game", "Level 1", True))
        self.engine.close_row(START + 100)
        self.assertEqual(self.rows(), [(0, 65, "Editor", "notes", ("Game",), True),
                                       (65, 100, "Game", "Level 1", ("Editor",), True)])

    def test_current_row_is_visible_in_the_file_while_recording(self):
        self.show(0, window("1", "Editor", "notes", True))
        self.run_until(1, 12)
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertGreaterEqual(rows[0][1], 7)

    def test_spinner_does_not_add_rows(self):
        frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        for step in range(100):
            self.show(step / 10, window("1", "Terminal", f"{frames[step % 10]} task", True))
        self.engine.close_row(START + 10)
        self.assertEqual(self.rows(), [(0, 10, "Terminal", "task", (), True)])

    def test_fast_timer_title_adds_one_change_not_one_per_second(self):
        self.show(0, window("1", "Player", "Song - 00:00", True))
        for second in range(1, 120):
            self.show(second, window("1", "Player", f"Song - 00:{second:02d}", True))
        self.engine.close_row(START + 120)
        self.assertLessEqual(len(self.rows()), 2)
        self.assertEqual(self.rows()[-1][1], 120)

    def test_real_title_changes_are_separate_rows(self):
        self.show(0, window("1", "Browser", "First page", True))
        self.show(1, window("1", "Browser", "Second page", True))
        self.show(2, window("1", "Browser", "Third article", True))
        self.show(60, window("1", "Browser", "Episode 1", True))
        self.show(900, window("1", "Browser", "Episode 2", True))
        self.engine.close_row(START + 1000)
        self.assertEqual([r[3] for r in self.rows()],
                         ["First page", "Second page", "Third article", "Episode 1", "Episode 2"])

    def test_background_title_changes_do_not_add_rows(self):
        self.show(0, window("1", "Editor", "notes", True), window("2", "Game", "Gold 1"))
        for second in range(1, 20):
            self.show(second, window("1", "Editor", "notes", True), window("2", "Game", f"Gold {second}"))
        self.engine.close_row(START + 20)
        self.assertEqual(len(self.rows()), 1)

    def test_switches_shorter_than_a_second_are_merged_away(self):
        first = [window("1", "Editor", "notes", True), window("2", "Chat", "room")]
        second = [window("1", "Editor", "notes"), window("2", "Chat", "room", True)]
        self.show(0, *first)
        self.show(10.1, *second)
        self.show(10.4, *first)
        self.engine.close_row(START + 20)
        self.assertEqual(self.rows(), [(0, 20, "Editor", "notes", ("Chat",), True)])

    def test_pause_lock_and_sleep_leave_gaps(self):
        self.show(0, window("1", "Editor", "notes", True))
        self.engine.set_paused(START + 10, True)
        self.engine.set_paused(START + 20, False)
        self.engine.set_locked(START + 30, True)
        self.show(35, window("9", "Lock screen", "secret", True))
        self.show(39, window("1", "Editor", "notes", True))
        self.engine.set_locked(START + 40, False)
        self.engine.set_sleeping(START + 50, True)
        self.engine.set_sleeping(START + 500, False)
        self.engine.close_row(START + 510)
        self.assertEqual([r[:2] for r in self.rows()], [(0, 10), (20, 30), (40, 50), (500, 510)])
        self.assertNotIn("Lock screen", [r[2] for r in self.rows()])

    def test_unannounced_suspend_is_not_counted(self):
        self.show(0, window("1", "Editor", "notes", True))
        self.run_until(1, 10)
        self.run_until(3000, 3005)
        self.engine.close_row(START + 3005)
        self.assertEqual([r[:2] for r in self.rows()], [(0, 10), (3000, 3005)])

    def test_only_configured_hours_are_recorded(self):
        days = [{"mode": "hours", "from": "19:01", "to": "19:02"} for _ in range(7)]
        self.engine = self.make(days=days)
        self.show(0, window("1", "Editor", "notes", True))
        self.run_until(1, 200)
        self.engine.close_row(START + 200)
        self.assertEqual([r[:2] for r in self.rows()], [(60, 120)])
        self.assertEqual(self.engine.state(START + 200), "off")

    def test_no_input_is_marked_from_when_input_stopped(self):
        self.show(0, window("1", "Editor", "notes", True))
        self.run_until(1, 100)
        self.show(100, window("2", "Video", "Clip A", True))
        self.run_until(101, 400)
        self.engine.set_idle(START + 400, START + 100 - 40)  # No input since second 60.
        self.run_until(401, 450)
        self.show(450, window("2", "Video", "Another film", True))
        self.engine.set_active(START + 480)
        self.engine.close_row(START + 500)
        self.assertEqual([(r[0], r[1], r[2], r[5]) for r in self.rows()], [
            (0, 60, "Editor", True), (60, 100, "Editor", False), (100, 450, "Video", False),
            (450, 480, "Video", False), (480, 500, "Video", True)])

    def test_idle_splits_the_row_being_recorded(self):
        self.show(0, window("1", "Editor", "notes", True))
        self.run_until(1, 400)
        self.engine.set_idle(START + 400, START + 100)
        self.engine.close_row(START + 410)
        self.assertEqual([(r[0], r[1], r[5]) for r in self.rows()], [(0, 100, True), (100, 410, False)])

    def test_excluded_window_keeps_only_the_app_name(self):
        self.show(0, window("1", "Browser", "Secret — Browser Private Browsing", True))
        self.engine.close_row(START + 10)
        self.assertEqual(self.rows(), [(0, 10, "Browser", "", (), True)])
        self.assertNotIn("Secret", store.day_path(config.data_dir(), DAY).read_text())

    def test_desktop_and_unlisted_windows(self):
        shell = window("0", "Shell", "panel", True, shell=True, listed=False)
        popup = window("5", "Popup", "tooltip", listed=False)
        self.show(0, shell, popup, window("1", "Editor", "notes"))
        self.engine.close_row(START + 10)
        self.assertEqual(self.rows(), [(0, 10, "Desktop", "", ("Editor",), True)])

    def test_rows_are_split_at_the_day_start(self):
        night = datetime(2026, 12, 6, 3, 59, 50).timestamp()
        self.engine.set_windows(night, [window("1", "Editor", "notes", True)])
        for second in range(1, 21):
            self.engine.tick(night + second)
        self.engine.close_row(night + 20)
        before = store.read_day(config.data_dir(), DAY)
        after = store.read_day(config.data_dir(), date(2026, 12, 6))
        self.assertEqual([r.seconds for r in before], [10])
        self.assertEqual([r.seconds for r in after], [10])
        self.assertEqual(before[0].end, after[0].start)


    def test_a_later_day_start_moves_the_present_to_the_previous_day(self):
        self.show(0, window("1", "Editor", "notes", True))
        self.run_until(1, 10)
        values = config.defaults()
        values["dayStart"] = "23:00"
        self.engine.set_settings(START + 10, values)
        self.run_until(11, 20)
        self.engine.close_row(START + 20)
        self.assertEqual([r.seconds for r in store.read_day(config.data_dir(), DAY)], [10])
        self.assertEqual([r.seconds for r in store.read_day(config.data_dir(), date(2026, 12, 4))], [10])


class StoreTests(EngineTestCase):
    def test_file_is_private_readable_csv(self):
        self.show(0, window("1", "Editor", 'a, "quoted" title', True), window("2", "Game", "g"))
        self.engine.close_row(START + 61)
        path = store.day_path(config.data_dir(), DAY)
        self.assertEqual(path.name, "2026-12-05.csv")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(config.data_dir().stat().st_mode & 0o777, 0o700)
        self.assertEqual(path.read_text().splitlines(), [
            "Start,End,Seconds,App,Title,Also open,Input",
            '2026-12-05 19:00:00,2026-12-05 19:01:01,61,Editor,"a, ""quoted"" title",Game,Yes'])

    def test_formula_like_text_is_neutralised(self):
        row = store.Row(int(START), int(START) + 5, "@app", "-1+1", ("=x",))
        encoded = store.encode(row).decode()
        for expected in ("'@app", "'-1+1", "'=x"):
            self.assertIn(expected, encoded)
        import csv
        self.assertEqual(store.decode(next(csv.reader([encoded]))), row)

    def test_damaged_last_line_is_skipped_and_new_rows_follow(self):
        self.show(0, window("1", "Editor", "one", True))
        self.engine.close_row(START + 5)
        path = store.day_path(config.data_dir(), DAY)
        with open(path, "ab") as handle:
            handle.write(b'2026-12-05 19:00:06,2026-12')  # Cut off by a power failure.
        self.engine = self.make()
        self.show(10, window("1", "Editor", "two", True))
        self.engine.close_row(START + 15)
        self.assertEqual([r[3] for r in self.rows()], ["one", "two"])

    def test_external_edit_is_not_overwritten(self):
        self.show(0, window("1", "Editor", "one", True))
        self.run_until(1, 10)
        path = store.day_path(config.data_dir(), DAY)
        path.write_bytes(store.header())  # Emptied by hand while recording.
        self.run_until(11, 20)
        self.engine.close_row(START + 20)
        self.assertEqual(path.read_text().splitlines()[0], ",".join(store.COLUMNS))
        self.assertEqual(len(self.rows()), 1)


# Title cleanup, exclusion, schedule and settings

class TitleTests(unittest.TestCase):
    def test_formula_guard_returns_every_title_unchanged(self):
        for title in ("=1+1", "'=x", "''-y", "'quoted", "plain", "@home"):
            line = store.encode(store.Row(0, 1, "Editor", title)).decode()
            fields = next(csv.reader([line]))
            self.assertFalse(fields[4].startswith(("=", "-", "@")), title)
            self.assertEqual(store.decode(fields).title, title)

    def test_the_repeated_hour_of_a_clock_change_is_read_back(self):
        os.environ["TZ"] = "Europe/London"
        time.tzset()
        try:
            # 01:30 happens twice on 25 October 2026, an hour apart.
            first = int(datetime(2026, 10, 25, 1, 30, fold=0).timestamp())
            for moment in (first, first + 3600):
                line = store.encode(store.Row(moment, moment + 60, "Editor", "notes")).decode()
                self.assertEqual(store.decode(next(csv.reader([line]))).start, moment)
            self.assertNotIn("+", store.time_text(first - 7200))
        finally:
            os.environ.pop("TZ")
            time.tzset()

    def test_spinners_and_status_symbols_are_removed(self):
        for raw in ("⠂ Fix the bug", "⠐ Fix the bug", "✳ Fix the bug", "● Fix the bug", "• Fix the bug",
                    "* Fix the bug", "✳️ Fix the bug", "Fix the bug ⠋"):
            self.assertEqual(engine.normalize_title(raw), "Fix the bug", repr(raw))

    def test_only_the_app_name_is_cut_from_the_end(self):
        self.assertEqual(engine.without_app("Inbox - Google", "Google Chrome"), "Inbox - Google")
        self.assertEqual(engine.without_app("News — Mozilla Firefox", "Firefox Web Browser"), "News")
        self.assertEqual(engine.without_app("News — Mozilla Firefox", "Firefox"), "News")

    def test_counters_are_removed(self):
        self.assertEqual(engine.normalize_title("(3) Inbox"), "Inbox")
        self.assertEqual(engine.normalize_title("[12+] Chat"), "Chat")
        self.assertEqual(engine.normalize_title("● (2) Chat"), "Chat")

    def test_ordinary_text_is_kept(self):
        for title in ("Episode 12 - Show", "report (final).pdf", "[1/3] Building", "~/code : bash — Konsole",
                      "日本語のページ", "2026 plans"):
            self.assertEqual(engine.normalize_title(title), title)

    def test_window_number_suffix_and_control_characters(self):
        self.assertEqual(engine.normalize_title("Notes <2>"), "Notes")
        self.assertEqual(engine.normalize_title("a\nb\tc"), "a b c")
        self.assertEqual(len(engine.normalize_title("x" * 1000)), engine.MAX_LENGTH)

    def test_exclusion_matches_title_or_app_without_case(self):
        phrases = ["Private Browsing", "keepass"]
        self.assertTrue(engine.is_excluded(phrases, "Page — Mozilla Firefox private browsing", "Browser"))
        self.assertTrue(engine.is_excluded(phrases, "Passwords", "KeePassXC"))
        self.assertTrue(engine.is_excluded(phrases, "Passwords", "Vault", "org.keepassxc.KeePassXC"))
        self.assertFalse(engine.is_excluded(phrases, "Page — Mozilla Firefox", "Browser"))
        self.assertFalse(engine.is_excluded([""], "Page", "Browser"))


def hours(day_start="04:00", mode="hours", first="19:00", last="23:05"):
    settings = config.defaults()
    settings["dayStart"] = day_start
    for rule in settings["days"]:
        rule.update({"mode": mode, "from": first, "to": last})
    return settings


class ScheduleTests(unittest.TestCase):
    def test_time_after_midnight_belongs_to_the_previous_day(self):
        self.assertEqual(config.logical_date(datetime(2026, 12, 6, 3, 59), "04:00"), date(2026, 12, 5))
        self.assertEqual(config.logical_date(datetime(2026, 12, 6, 4, 0), "04:00"), date(2026, 12, 6))

    def test_default_records_all_day(self):
        for hour in range(24):
            self.assertTrue(config.is_recording_time(datetime(2026, 12, 5, hour, 30), config.defaults()))

    def test_set_hours(self):
        settings = hours()
        self.assertFalse(config.is_recording_time(datetime(2026, 12, 5, 18, 59, 59), settings))
        self.assertTrue(config.is_recording_time(datetime(2026, 12, 5, 19, 0), settings))
        self.assertTrue(config.is_recording_time(datetime(2026, 12, 5, 23, 4, 59), settings))
        self.assertFalse(config.is_recording_time(datetime(2026, 12, 5, 23, 5), settings))

    def test_hours_that_cross_midnight(self):
        settings = hours(first="22:00", last="02:00")
        self.assertTrue(config.is_recording_time(datetime(2026, 12, 6, 1, 59), settings))
        self.assertFalse(config.is_recording_time(datetime(2026, 12, 6, 2, 0), settings))
        self.assertFalse(config.is_recording_time(datetime(2026, 12, 6, 21, 59), settings))

    def test_hours_that_cross_the_day_start(self):
        settings = hours(first="02:00", last="06:00")
        for hour, expected in ((1, False), (2, True), (3, True), (4, True), (5, True), (6, False)):
            self.assertEqual(config.is_recording_time(datetime(2026, 12, 6, hour), settings), expected, hour)

    def test_weekday_rules_follow_the_logical_day(self):
        settings = config.defaults()
        settings["days"][5]["mode"] = "off"  # Saturday
        self.assertFalse(config.is_recording_time(datetime(2026, 12, 5, 12), settings))
        self.assertFalse(config.is_recording_time(datetime(2026, 12, 6, 1), settings))  # Still Saturday.
        self.assertTrue(config.is_recording_time(datetime(2026, 12, 6, 4), settings))

    def test_next_start(self):
        self.assertEqual(config.next_start(datetime(2026, 12, 5, 12), hours()), datetime(2026, 12, 5, 19))
        self.assertEqual(config.next_start(datetime(2026, 12, 5, 23, 30), hours()), datetime(2026, 12, 6, 19))
        settings = config.defaults()
        settings["days"][5]["mode"] = "off"
        self.assertEqual(config.next_start(datetime(2026, 12, 5, 12), settings), datetime(2026, 12, 6, 4))
        for rule in settings["days"]:
            rule["mode"] = "off"
        self.assertIsNone(config.next_start(datetime(2026, 12, 5, 12), settings))


class SettingsTests(TemporaryHome):
    def test_defaults_match_the_agreed_behaviour(self):
        settings = config.load()
        self.assertEqual(settings["dayStart"], "04:00")
        self.assertEqual(settings["autoDeleteDays"], 0)
        self.assertEqual(settings["idleSeconds"], 300)
        self.assertEqual(settings["excluded"], ["Private Browsing"])
        self.assertTrue(all(rule["mode"] == "all" for rule in settings["days"]))

    def test_a_damaged_file_hides_every_title_and_is_kept_when_saving(self):
        config.ensure_private(config.config_dir())
        config.settings_file().write_text("{not json")
        settings = config.load()
        self.assertTrue(settings["damaged"])
        recording = Engine(store.Writer(config.data_dir()), settings)
        self.assertEqual(recording.describe(window("1", "Editor", "diary", True)), ("Editor", ""))
        config.save(settings)
        self.assertNotIn("damaged", config.load())
        self.assertEqual(config.settings_file().with_name("settings.damaged.json").read_text(), "{not json")

    def test_save_and_load(self):
        settings = config.defaults()
        settings.update(dayStart="05:30", autoDeleteDays=30, excluded=["a", "a", "  ", "b"])
        settings["days"][2] = {"mode": "off", "from": "01:00", "to": "02:00"}
        config.save(settings)
        loaded = config.load()
        self.assertEqual((loaded["dayStart"], loaded["autoDeleteDays"], loaded["excluded"]), ("05:30", 30, ["a", "b"]))
        self.assertEqual(loaded["days"][2]["mode"], "off")

    def test_invalid_values_keep_defaults(self):
        broken = {"dayStart": "25:00", "autoDeleteDays": -3, "excluded": "x", "idleSeconds": True,
                  "days": [{"mode": "sometimes", "from": "9", "to": None}, 5]}
        self.assertEqual(config.sanitize(broken), config.defaults())
        self.assertEqual(config.sanitize([1]), config.defaults())

    def test_reminders_are_checked(self):
        raw = {"reminders": [{"match": " Videos ", "minutes": 45}, {"match": "Videos", "minutes": 45},
                             {"match": "", "minutes": 5}, {"match": "x", "minutes": 0}, {"match": "y", "minutes": True},
                             {"match": "z"}, "text", {"match": "Game", "minutes": 90.7}]}
        self.assertEqual(config.sanitize(raw)["reminders"],
                         [{"match": "Videos", "minutes": 45}, {"match": "Game", "minutes": 90}])
        self.assertEqual(config.defaults()["reminders"], [])

    def test_pause_state_persists(self):
        self.assertFalse(config.load_paused())
        config.save_paused(True)
        self.assertTrue(config.load_paused())


# Active, idle and away time, marks and totals

HOUR = 3600


def at(hour, minute=0, second=0, day=DAY):
    return int(datetime(day.year, day.month, day.day, hour, minute, second).timestamp())


def rec(start, seconds, app="Editor", title="", input=True):
    return store.Row(start, start + seconds, app, title, (), input)


def kinds(pieces):
    return [(p.app, p.seconds, p.state) for p in pieces]


class RunTests(unittest.TestCase):
    def test_a_run_without_input_is_idle_below_the_limit_and_away_at_it(self):
        short = [rec(at(10), 600), rec(at(10, 10), HOUR - 1, input=False)]
        self.assertEqual([p.state for p in history.classify(short, HOUR)], ["active", "idle"])
        # The run counts from its first row: 1 second more makes it an hour.
        exact = [rec(at(10), 600), rec(at(10, 10), HOUR, input=False)]
        self.assertEqual([p.state for p in history.classify(exact, HOUR)], ["active", "away"])

    def test_the_whole_run_is_away_not_only_the_time_after_the_first_hour(self):
        rows = [rec(at(22), 1800, input=False), rec(at(22, 30), 3 * HOUR, "Terminal", input=False)]
        pieces = history.classify(rows, HOUR)
        self.assertEqual([p.state for p in pieces], ["away", "away"])
        self.assertEqual(sum(p.seconds for p in pieces), 1800 + 3 * HOUR)

    def test_rows_of_other_apps_without_input_are_part_of_the_same_run(self):
        rows = [rec(at(22), 2400, "Editor", input=False), rec(at(22, 40), 2400, "Player", input=False)]
        self.assertEqual([p.state for p in history.classify(rows, HOUR)], ["away", "away"])

    def test_a_gap_ends_the_run(self):
        rows = [rec(at(22), 2400, input=False), rec(at(23), 2400, input=False)]
        self.assertEqual([p.state for p in history.classify(rows, HOUR)], ["idle", "idle"])

    def test_input_ends_the_run(self):
        rows = [rec(at(22), 2400, input=False), rec(at(22, 40), 60), rec(at(22, 41), 2400, input=False)]
        self.assertEqual([p.state for p in history.classify(rows, HOUR)], ["idle", "active", "idle"])

    def test_a_limit_of_zero_means_never_away(self):
        rows = [rec(at(22), 10 * HOUR, input=False)]
        self.assertEqual([p.state for p in history.classify(rows, 0)], ["idle"])

    def test_a_run_that_crosses_the_start_of_a_day_is_one_run(self):
        late = [rec(at(3, 20), 2400, input=False)]
        early = [rec(at(4), 1800, "Terminal", input=False)]
        # 40 minutes before and 30 after the day starts make 70 minutes together.
        self.assertEqual([p.state for p in history.classify(early, HOUR, before=late)], ["away"])
        self.assertEqual([p.state for p in history.classify(late, HOUR, after=early)], ["away"])
        self.assertEqual([p.state for p in history.classify(early, HOUR)], ["idle"])

    def test_a_row_without_seconds_is_dropped(self):
        self.assertEqual(history.classify([rec(at(10), 0)], HOUR), [])


class MarkTests(unittest.TestCase):
    def setUp(self):
        # A night run from 20:00 to 08:00 after a typed hour.
        self.rows = [rec(at(19), HOUR), rec(at(20), 12 * HOUR, "Terminal", input=False)]

    def test_a_mark_makes_a_part_of_an_away_run_active(self):
        lesson = store.Mark(at(20, 30), at(22), "here")
        pieces = history.classify(self.rows, HOUR, [lesson])
        self.assertEqual(kinds(pieces), [("Editor", HOUR, "active"), ("Terminal", 1800, "away"),
                                         ("Terminal", 5400, "active"), ("Terminal", 12 * HOUR - 7200, "away")])
        self.assertEqual(sum(p.seconds for p in pieces), 13 * HOUR)

    def test_a_piece_keeps_the_start_of_the_row_it_belongs_to(self):
        pieces = history.classify(self.rows, HOUR, [store.Mark(at(21), at(22), "here")])
        self.assertEqual({p.origin for p in pieces if p.app == "Terminal"}, {at(20)})

    def test_an_away_mark_takes_active_time_out_of_the_totals(self):
        pieces = history.classify(self.rows, HOUR, [store.Mark(at(19, 10), at(19, 40), "away")])
        self.assertEqual(kinds(pieces)[:3], [("Editor", 600, "active"), ("Editor", 1800, "away"),
                                             ("Editor", 1200, "active")])

    def test_the_later_mark_wins_where_marks_overlap(self):
        first, second = store.Mark(at(21), at(23), "here"), store.Mark(at(22), at(23), "away")
        pieces = history.classify(self.rows, HOUR, [first, second])
        states_by_start = {p.start: p.state for p in pieces if p.app == "Terminal"}
        self.assertEqual(states_by_start[at(21)], "active")
        self.assertEqual(states_by_start[at(22)], "away")

    def test_a_mark_outside_the_rows_changes_nothing(self):
        pieces = history.classify(self.rows, HOUR, [store.Mark(at(10), at(11), "here")])
        self.assertEqual([p.state for p in pieces], ["active", "away"])


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.rows = [rec(at(9), 3600, "Editor", "a"), rec(at(10), 1200, "Editor", "a", input=False),
                     rec(at(12), 2 * HOUR, "Terminal", input=False)]

    def test_away_time_is_credited_to_no_app_and_counted_apart(self):
        summary = history.summarize(history.classify(self.rows, HOUR))
        self.assertEqual((summary["total"], summary["idle"], summary["away"]), (4800, 1200, 2 * HOUR))
        self.assertEqual([(a["app"], a["focused"], a["idle"]) for a in summary["apps"]], [("Editor", 4800, 1200)])

    def test_a_mark_moves_time_from_away_to_active(self):
        marked = history.classify(self.rows, HOUR, [store.Mark(at(12), at(13, 30), "here")])
        summary = history.summarize(marked)
        self.assertEqual((summary["total"], summary["idle"], summary["away"]), (4800 + 5400, 1200, 1800))

    def test_away_time_is_one_stretch_in_the_strip(self):
        rows = [rec(at(22), 2400, "Editor", input=False), rec(at(22, 40), 2400, "Player", input=False)]
        stretches = history.segments(history.classify(rows, HOUR), at(4))
        self.assertEqual([(s["app"], s["seconds"], s["state"], s["input"]) for s in stretches],
                         [("Away", 4800, "away", False)])

    def test_a_plain_record_still_counts_by_its_input(self):
        summary = history.summarize([rec(at(9), 60), rec(at(9, 1), 30, input=False)])
        self.assertEqual((summary["total"], summary["idle"], summary["away"]), (90, 30, 0))


class MarkFileTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = config.ensure_private(config.data_dir())

    def test_marks_are_kept_in_a_file_only_the_user_can_read(self):
        store.add_mark(self.data, at(10), at(11), "here")
        self.assertEqual(stat.S_IMODE(os.stat(store.marks_path(self.data)).st_mode), 0o600)
        self.assertEqual(store.load_marks(self.data), [store.Mark(at(10), at(11), "here")])

    def test_a_new_mark_replaces_the_marks_it_covers(self):
        store.add_mark(self.data, at(10), at(11), "here")
        store.add_mark(self.data, at(10, 10), at(10, 20), "away")
        store.add_mark(self.data, at(9), at(12), "here")
        self.assertEqual(store.load_marks(self.data), [store.Mark(at(9), at(12), "here")])

    def test_a_mark_can_be_removed(self):
        store.add_mark(self.data, at(10), at(11), "here")
        self.assertTrue(store.remove_mark(self.data, at(10), at(11), "here"))
        self.assertFalse(store.remove_mark(self.data, at(10), at(11), "here"))
        self.assertEqual(store.load_marks(self.data), [])

    def test_a_mark_needs_a_known_kind_and_a_start_before_its_end(self):
        with self.assertRaises(ValueError):
            store.add_mark(self.data, at(10), at(10), "here")
        with self.assertRaises(ValueError):
            store.add_mark(self.data, at(10), at(11), "lunch")

    def test_damaged_lines_are_skipped(self):
        store.add_mark(self.data, at(10), at(11), "here")
        with open(store.marks_path(self.data), "a", encoding="utf-8") as handle:
            handle.write("nonsense\n2026-12-05 12:00:00,2026-12-05 11:00:00,Here\n")
        self.assertEqual(len(store.load_marks(self.data)), 1)

    def test_marks_of_days_without_records_are_removed(self):
        store.day_path(self.data, DAY).write_bytes(store.header())
        store.add_mark(self.data, at(10), at(11), "here")
        store.add_mark(self.data, at(10, day=DAY - timedelta(days=20)), at(11, day=DAY - timedelta(days=20)), "away")
        self.assertEqual(store.prune_marks(self.data), 1)
        self.assertEqual([m.kind for m in store.load_marks(self.data)], ["here"])


class MarkHistoryTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = config.ensure_private(config.data_dir())
        self.history = store.MarkHistory(self.data)

    def mark(self, start, end, kind):
        self.history.change(lambda: store.add_mark(self.data, start, end, kind), (kind, start, end))

    def marks(self):
        return [(m.start, m.end, m.kind) for m in store.load_marks(self.data)]

    def test_a_change_can_be_undone_and_redone(self):
        self.mark(at(10), at(11), "here")
        self.assertEqual(self.history.undo(), ("here", at(10), at(11)))
        self.assertEqual(self.marks(), [])
        self.assertEqual(self.history.redo(), ("here", at(10), at(11)))
        self.assertEqual(self.marks(), [(at(10), at(11), "here")])
        self.assertIsNone(self.history.redo())

    def test_undo_brings_back_the_marks_that_a_wider_one_replaced(self):
        self.mark(at(10), at(11), "here")
        self.mark(at(12), at(13), "away")
        self.mark(at(9), at(14), "here")
        self.history.undo()
        self.assertEqual(self.marks(), [(at(10), at(11), "here"), (at(12), at(13), "away")])

    def test_a_new_change_ends_redo(self):
        self.mark(at(10), at(11), "here")
        self.history.undo()
        self.mark(at(12), at(13), "away")
        self.assertIsNone(self.history.redo())

    def test_a_change_that_changes_nothing_is_not_kept(self):
        self.history.change(lambda: None, ("remove", at(10), at(11)))
        self.assertIsNone(self.history.undo())

    def test_undo_keeps_what_else_happened_to_the_marks(self):
        store.add_mark(self.data, at(8), at(9), "away")
        self.mark(at(10), at(11), "here")
        store.remove_mark(self.data, at(8), at(9), "away")  # As when its records are deleted.
        self.history.undo()
        self.assertEqual(self.marks(), [])
        self.history.redo()
        self.assertEqual(self.marks(), [(at(10), at(11), "here")])


class TypedDateTests(unittest.TestCase):
    def test_the_order_and_separator_follow_the_desktop(self):
        for short, pattern in (("M/d/yy", "MM/dd/yyyy"), ("dd.MM.yy", "dd.MM.yyyy"), ("d/M/yyyy", "dd/MM/yyyy"),
                               ("yyyy/MM/dd", "yyyy/MM/dd"), ("yyyy. MM. dd.", "yyyy.MM.dd"),
                               ("d MMM yyyy", "yyyy-MM-dd")):
            self.assertEqual(config.date_pattern(short), pattern, short)

    def test_us_english_types_the_month_first(self):
        from PySide6.QtCore import QLocale
        english = QLocale(QLocale.Language.English, QLocale.Country.UnitedStates)
        self.assertEqual(config.date_pattern(english.dateFormat(QLocale.FormatType.ShortFormat)), "MM/dd/yyyy")

    def test_a_date_is_written_in_that_order(self):
        self.assertEqual(config.date_text(date(2026, 3, 5), "MM/dd/yyyy"), "03/05/2026")
        self.assertEqual(config.date_text(date(2026, 3, 5), "dd.MM.yyyy"), "05.03.2026")

    def test_typed_dates_are_read(self):
        wanted = date(2026, 12, 14)
        for text in ("12/14/2026", "12-14-26", " 12 14 2026 ", "2026-12-14", "14 Dec 2026", "Dec 14, 2026",
                     "14 December 2026"):
            self.assertEqual(config.parse_date_text(text, "MM/dd/yyyy"), wanted, text)
        self.assertEqual(config.parse_date_text("14/12/2026", "dd/MM/yyyy"), wanted)

    def test_text_that_is_not_a_date_is_refused(self):
        for text in ("", "12/14", "14/12/2026", "2/30/2026", "14 Dex 2026", "14 De 2026", "14 Dec 26", "today",
                     "12/14/2026/1"):
            self.assertIsNone(config.parse_date_text(text, "MM/dd/yyyy"), text)


class TileTests(TemporaryHome):
    def test_apps_with_the_same_first_letter_get_different_colors(self):
        tiles = apps.Tiles()
        colors = [tiles.color(name, -1) for name in ("Obsidian", "Okular", "OBS Studio", "okteta")]
        self.assertEqual(len(set(colors)), 4)

    def test_an_app_keeps_its_color(self):
        first = apps.Tiles()
        color = first.color("Legcord", 3)
        self.assertEqual(color, 3)
        self.assertEqual(first.color("Legcord", 5), 3)
        self.assertEqual(apps.Tiles().color("Legcord", -1), 3)

    def test_the_chart_color_is_left_to_the_app_that_has_it_first(self):
        tiles = apps.Tiles()
        self.assertEqual(tiles.color("Legcord", 2), 2)
        self.assertNotEqual(tiles.color("Lutris", 2), 2)

    def test_colors_are_shared_evenly_once_all_are_in_use(self):
        saved = {}
        for number in range(apps.SLOTS * 2):
            name = f"S{number}"
            saved[name] = apps.tile_color(saved, name, -1)
        self.assertEqual(sorted(saved.values()), sorted([*range(apps.SLOTS)] * 2))

    def test_an_app_without_an_icon_asks_for_its_letter(self):
        from PySide6.QtCore import QCoreApplication
        self.application = QCoreApplication.instance() or QCoreApplication([])
        config.ensure_private(config.config_dir())
        config.write_atomic(config.config_dir() / "colors.json", '{"Another Program": 4}')
        data = config.ensure_private(config.data_dir())
        today = date.today()
        store.day_path(data, today).write_bytes(store.header() + store.encode(rec(at(12, day=today), 60, "Another Program")))
        backend = app.Backend()
        self.assertEqual(backend.appIcon("Another Program"), "tile:4")  # The color of its chart.
        self.assertRegex(backend.appIcon("No Such Program"), r"^tile:[0-7]$")
        self.assertEqual(backend.appIcon("No Such Program"), backend.appIcon("No Such Program"))


class UndoRequestTests(TemporaryHome):
    def test_the_window_names_what_it_undid(self):
        from PySide6.QtCore import QCoreApplication
        self.application = QCoreApplication.instance() or QCoreApplication([])
        data = config.ensure_private(config.data_dir())
        store.day_path(data, DAY).write_bytes(store.header() + store.encode(rec(at(10), 600)))
        backend = app.Backend()
        self.assertEqual(backend.undoMark("today"), {"ok": False, "message": ""})
        backend.addMark(at(10), at(11), "here")
        # A change on the day on screen needs no words.
        self.assertEqual(backend.undoMark("day:2026-12-05"), {"ok": True, "message": ""})
        self.assertEqual(backend.redoMark("day:2026-12-05"), {"ok": True, "message": ""})
        day = history.day_label(DAY)
        twelve = backend._twelve()
        times = " to ".join(config.time_text(datetime.fromtimestamp(at(hour)), twelve) for hour in (10, 11))
        self.assertEqual(backend.undoMark("today")["message"], f"Undone: I was here on {day}, {times}.")
        self.assertEqual(store.load_marks(config.data_dir()), [])
        self.assertEqual(backend.redoMark("today")["message"], f"Redone: I was here on {day}, {times}.")
        backend.removeMarks(at(10), at(11))
        self.assertEqual(backend.undoMark("today")["message"], f"Undone: Remove mark on {day}, {times}.")
        self.assertEqual(len(store.load_marks(config.data_dir())), 1)


class ViewTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = config.ensure_private(config.data_dir())
        rows = [rec(at(9), 600), rec(at(9, 10), 2 * HOUR, "Terminal", input=False)]
        store.day_path(self.data, DAY).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))

    def test_the_away_limit_is_a_setting_and_changes_old_days(self):
        self.assertEqual(config.load()["awaySeconds"], HOUR)
        away = history.summarize(history.load(self.data, "today", DAY))
        self.assertEqual((away["total"], away["away"]), (600, 2 * HOUR))
        config.save({**config.load(), "awaySeconds": 4 * HOUR})
        idle = history.summarize(history.load(self.data, "today", DAY))
        self.assertEqual((idle["total"], idle["idle"], idle["away"]), (600 + 2 * HOUR, 2 * HOUR, 0))

    def test_the_away_limit_accepts_never_and_ignores_nonsense(self):
        self.assertEqual(config.sanitize({"awaySeconds": 0})["awaySeconds"], 0)
        self.assertEqual(config.sanitize({"awaySeconds": 5})["awaySeconds"], HOUR)
        self.assertEqual(config.sanitize({"awaySeconds": "1h"})["awaySeconds"], HOUR)
        self.assertEqual(config.sanitize({"awaySeconds": True})["awaySeconds"], HOUR)

    def test_a_mark_on_disk_applies_to_every_view_of_the_day(self):
        store.add_mark(self.data, at(9, 30), at(10, 30), "here")
        summary = history.summarize(history.load(self.data, "today", DAY))
        self.assertEqual((summary["total"], summary["away"]), (600 + HOUR, HOUR))
        totals = history.daily_totals(self.data, [DAY])[0]
        self.assertEqual((totals["total"], totals["away"], totals["idle"]), (600 + HOUR, HOUR, 0))

    def test_the_export_has_a_state_column_and_is_readable_only_by_the_user(self):
        target = self.root / "out.csv"
        store.add_mark(self.data, at(9, 30), at(10, 30), "here")
        rows = history.load(self.data, "today", DAY)
        history.export(rows, target)
        self.assertEqual(stat.S_IMODE(os.stat(target).st_mode), 0o600)
        lines = target.read_text().splitlines()
        self.assertTrue(lines[0].endswith(",Input,State"))
        self.assertEqual([line.rsplit(",", 1)[1] for line in lines[1:]], ["Active", "Away", "Active", "Away"])

    def test_exporting_over_a_file_others_can_read_makes_it_private(self):
        target = self.root / "out.csv"
        target.write_text("old")
        os.chmod(target, 0o644)
        history.export(history.load(self.data, "today", DAY), target)
        self.assertEqual(stat.S_IMODE(os.stat(target).st_mode), 0o600)


class ChoiceTests(EngineTestCase):
    def test_an_ignored_window_is_not_recorded(self):
        self.engine = self.make(excluded=["diary"], ignored=["diary"])
        self.show(0, window("1", "Editor", "My diary", True), window("2", "Game", "Level"))
        self.run_until(1, 10)
        self.show(10, window("1", "Editor", "My diary"), window("2", "Game", "Level", True))
        self.run_until(11, 20)
        self.engine.close_row(START + 20)
        self.assertEqual(self.rows(), [(10, 20, "Game", "Level", (), True)])

    def test_an_ignored_word_is_also_an_excluded_one(self):
        settings = config.sanitize({"excluded": ["bank"], "ignored": ["diary"]})
        self.assertEqual((settings["excluded"], settings["ignored"]), (["bank", "diary"], ["diary"]))

    def test_without_idle_time_a_short_break_counts_as_active(self):
        records = [rec(at(9), 600), rec(at(9) + 600, 900, input=False)]
        self.assertEqual([p.state for p in history.classify(records, HOUR)], ["active", "idle"])
        self.assertEqual([p.state for p in history.classify(records, HOUR, idle=False)], ["active", "active"])
        self.assertEqual([p.state for p in history.classify(records, 900, idle=False)], ["active", "away"])

    def test_time_away_is_still_found_when_idle_time_is_off(self):
        settings = config.sanitize({"idleSeconds": 0})
        self.assertEqual((settings["idleSeconds"], config.idle_seconds(settings)), (0, 300))


class RangeTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = config.ensure_private(config.data_dir())
        for back in (0, 2, 5, 9):
            day = DAY - timedelta(days=back)
            store.day_path(self.data, day).write_bytes(store.header() + store.encode(rec(at(9, day=day), 600)))

    def test_a_range_holds_the_recorded_days_between_two_dates(self):
        key = history.range_key(DAY - timedelta(days=6), DAY)
        self.assertEqual(key, "range:2026-11-29:2026-12-05")
        self.assertEqual(history.period_days(self.data, key, DAY), [DAY - timedelta(days=5), DAY - timedelta(days=2), DAY])

    def test_one_date_is_a_single_day(self):
        self.assertEqual(history.range_key(DAY, DAY), "day:2026-12-05")

    def test_the_chart_of_a_range_has_a_column_for_every_day_up_to_today(self):
        key = history.range_key(DAY - timedelta(days=3), DAY + timedelta(days=4))
        days = history.chart_days(self.data, key, DAY)
        self.assertEqual((days[0], days[-1], len(days)), (DAY - timedelta(days=3), DAY, 4))

    def test_the_export_of_a_range_names_both_dates(self):
        self.assertEqual(history.export_name("range:2026-11-29:2026-12-05", DAY), "time-tracker-2026-11-29_to_2026-12-05.csv")

    def test_labels_name_the_year_once_when_it_is_shared(self):
        self.assertEqual(history.range_label(date(2026, 11, 29), date(2026, 12, 5)), "29 Nov to 5 Dec 2026")
        self.assertEqual(history.range_label(date(2025, 12, 29), date(2026, 1, 5)), "29 Dec 2025 to 5 Jan 2026")

    def test_dates_are_read_as_year_month_day_only(self):
        self.assertEqual(history.parse_date(" 2026-12-05 "), DAY)
        for text in ("", "5/12/2026", "2026-13-01", "tomorrow"):
            self.assertIsNone(history.parse_date(text))

    def test_a_broken_range_has_no_days(self):
        self.assertEqual(history.period_days(self.data, "range:nonsense", DAY), [])
        self.assertEqual(history.chart_days(self.data, "range:2026-12-05:2026-11-01", DAY), [])


class RecorderTotalTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = config.ensure_private(config.data_dir())

    def test_the_recorder_credits_no_app_for_time_away_and_includes_the_row_being_recorded(self):
        from timetracker.recorder import Totals
        earlier = [rec(at(9), 600), rec(at(9, 10), 2 * HOUR, "Terminal", input=False)]
        store.day_path(self.data, DAY).write_bytes(store.header() + b"".join(store.encode(r) for r in earlier))
        live = rec(at(11, 10), 0, "Editor", "now")
        apps, entries = Totals(self.data).credit(DAY, history.View(HOUR), live, at(11, 15), reach=HOUR)
        self.assertEqual(apps, {"Editor": 600 + 300})
        self.assertEqual(entries[("Editor", "now")], 300)
        marked = history.View(HOUR, [store.Mark(at(10), at(11), "here")])
        apps, _ = Totals(self.data).credit(DAY, marked, live, at(11, 15), reach=HOUR)
        self.assertEqual(apps, {"Editor": 900, "Terminal": HOUR})

    def test_the_file_copy_of_the_row_being_recorded_is_not_counted_twice(self):
        from timetracker.recorder import Totals
        rows = [rec(at(9), 600), rec(at(9, 10), 120, "Editor", "now")]
        store.day_path(self.data, DAY).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))
        live = rec(at(9, 10), 300, "Editor", "now")
        apps, _ = Totals(self.data).credit(DAY, history.View(HOUR), live, at(9, 15), reach=HOUR)
        self.assertEqual(apps, {"Editor": 900})

    def test_the_window_and_the_recorder_give_the_same_totals_with_away_time_and_marks(self):
        from timetracker.recorder import Totals
        rows = [rec(at(9), 1800, "Editor", "a"), rec(at(9, 30), 3 * HOUR, "Terminal", "t", input=False),
                rec(at(12, 30), 1200, "Editor", "a"), rec(at(12, 50), 900, "Browser", "v", input=False),
                rec(at(13, 5), 600, "Game", "g")]
        store.day_path(self.data, DAY).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))
        store.add_mark(self.data, at(10), at(11), "here")
        view = history.current_view(self.data)
        summary = history.summarize(history.load(self.data, "today", DAY, view=view))
        apps, entries = Totals(self.data).credit(DAY, view, reach=HOUR)
        self.assertEqual(apps, {a["app"]: a["focused"] for a in summary["apps"]})
        self.assertEqual(sum(entries.values()), summary["total"])
        self.assertEqual(summary["away"], 2 * HOUR)
        chart = history.daily_totals(self.data, [DAY], view=view)[0]
        self.assertEqual((chart["total"], chart["idle"], chart["away"]), (summary["total"], summary["idle"], summary["away"]))
        exported = self.root / "all.csv"
        history.export(history.load(self.data, "today", DAY, view=view), exported)
        lines = exported.read_text().splitlines()[1:]
        credited = sum(int(line.split(",")[2]) for line in lines if not line.endswith(",Away"))
        self.assertEqual(credited, summary["total"])

    def test_totals_counted_bit_by_bit_match_totals_counted_at_once(self):
        from timetracker.recorder import Totals
        chance, clock, rows = random.Random(7), at(5), []
        path = store.day_path(self.data, DAY)
        kept = Totals(self.data)
        view = history.View(HOUR, [store.Mark(at(8), at(9, 30), "here"), store.Mark(at(12), at(12, 40), "away")])
        for step in range(400):
            seconds = chance.choice((5, 40, 200, 900, 2000))
            typing = chance.random() < 0.6
            rows.append(rec(clock, seconds, chance.choice(("Editor", "Browser", "Game")), "t", typing))
            clock += seconds + (chance.random() < 0.05) * 600  # Now and then recording pauses.
            if not typing and chance.random() < 0.3 and len(rows) > 2:
                # Idle time is noticed late: rows of the last five minutes lose their input.
                since = rows[-1].end - 300
                rows = [r if r.end <= since else store.Row(r.start, r.end, r.app, r.title, r.also, False) for r in rows]
            path.write_bytes(store.header() + b"".join(store.encode(r) for r in rows))
            if step % 3 == 0 or step > 390:
                self.assertEqual(kept.credit(DAY, view, reach=420), Totals(self.data).credit(DAY, view, reach=10**9), step)

    def test_a_removed_entry_is_no_longer_counted(self):
        from timetracker.recorder import Totals
        rows = [rec(at(9), 600, "Editor"), rec(at(9, 10), 600, "Game"), rec(at(11), 600, "Browser")]
        store.day_path(self.data, DAY).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))
        totals = Totals(self.data)
        self.assertIn("Game", totals.credit(DAY, history.View(HOUR), reach=420)[0])
        store.delete_row(self.data, DAY, at(9, 10), "Game", "")
        self.assertNotIn("Game", totals.credit(DAY, history.View(HOUR), reach=420)[0])

    def test_the_latest_earlier_day_leaves_out_time_away(self):
        from timetracker.recorder import Totals
        rows = [rec(at(9, day=DAY - timedelta(days=1)), 600),
                rec(at(9, 10, day=DAY - timedelta(days=1)), 3 * HOUR, "Terminal", input=False)]
        store.day_path(self.data, DAY - timedelta(days=1)).write_bytes(
            store.header() + b"".join(store.encode(r) for r in rows))
        earlier, apps = Totals(self.data).latest_before(DAY, history.View(HOUR))
        self.assertEqual((earlier, apps), (DAY - timedelta(days=1), {"Editor": 600}))


# What the window draws

TODAY = date(2026, 12, 5)


def plain_row(day, hour, minute, seconds, app, title="", input=True):
    start = int(datetime(day.year, day.month, day.day, hour, minute).timestamp())
    return store.Row(start, start + seconds, app, title, (), input)


class StripTests(unittest.TestCase):
    def setUp(self):
        self.begins = int(datetime(2026, 12, 5, 4).timestamp())

    def test_rows_of_one_app_that_follow_each_other_are_one_stretch(self):
        rows = [plain_row(TODAY, 9, 0, 60, "Editor", "a"), plain_row(TODAY, 9, 1, 60, "Editor", "b"),
                plain_row(TODAY, 9, 2, 60, "Game")]
        self.assertEqual([(s["app"], s["at"], s["seconds"]) for s in history.segments(rows, self.begins)],
                         [("Editor", 5 * 3600, 120), ("Game", 5 * 3600 + 120, 60)])

    def test_a_gap_or_idle_time_starts_a_new_stretch(self):
        rows = [plain_row(TODAY, 9, 0, 60, "Editor"), plain_row(TODAY, 9, 5, 60, "Editor"),
                plain_row(TODAY, 9, 6, 60, "Editor", input=False)]
        self.assertEqual(len(history.segments(rows, self.begins)), 3)


class ChartTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = config.ensure_private(config.data_dir())
        for day, rows in ((TODAY, [plain_row(TODAY, 10, 0, 60, "Editor"), plain_row(TODAY, 10, 1, 30, "Game", input=False)]),
                          (TODAY - timedelta(days=2), [plain_row(TODAY - timedelta(days=2), 10, 0, 90, "Game")])):
            store.day_path(self.data, day).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))

    def test_a_week_has_seven_days_and_a_month_runs_up_to_today(self):
        week = history.chart_days(self.data, "week", TODAY)
        self.assertEqual((len(week), week[0], week[-1]), (7, TODAY - timedelta(days=6), TODAY))
        month = history.chart_days(self.data, "month:2026-12", TODAY)
        self.assertEqual((month[0], month[-1]), (date(2026, 12, 1), TODAY))
        self.assertEqual(len(history.chart_days(self.data, "month:2026-11", TODAY)), 30)

    def test_days_without_records_are_kept_with_zero(self):
        totals = history.daily_totals(self.data, history.chart_days(self.data, "week", TODAY))
        self.assertEqual([t["total"] for t in totals], [0, 0, 0, 0, 90, 0, 90])
        self.assertEqual(totals[-1]["idle"], 30)
        self.assertEqual(totals[-1]["apps"], {"Editor": 60})
        self.assertEqual(totals[-1]["idle_apps"], {"Game": 30})

    def test_a_search_narrows_the_chart(self):
        totals = history.daily_totals(self.data, [TODAY], "game")
        self.assertEqual((totals[0]["apps"], totals[0]["idle_apps"]), ({}, {"Game": 30}))


class CacheTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = config.ensure_private(config.data_dir())
        self.path = store.day_path(self.data, TODAY)

    def write(self, *rows):
        self.path.write_bytes(store.header() + b"".join(store.encode(r) for r in rows))

    def test_an_unchanged_file_is_not_read_again(self):
        self.write(plain_row(TODAY, 10, 0, 60, "Editor"))
        first = history.read_day(self.data, TODAY)
        with patch.object(history.store, "read_day", side_effect=AssertionError("read again")):
            self.assertIs(history.read_day(self.data, TODAY), first)

    def test_a_changed_file_is_read_again(self):
        self.write(plain_row(TODAY, 10, 0, 60, "Editor"))
        history.read_day(self.data, TODAY)
        os.utime(self.path, ns=(1, 1))
        self.write(plain_row(TODAY, 10, 0, 90, "Editor"))
        self.assertEqual([r.seconds for r in history.read_day(self.data, TODAY)], [90])

    def test_a_deleted_file_gives_no_rows(self):
        self.write(plain_row(TODAY, 10, 0, 60, "Editor"))
        history.read_day(self.data, TODAY)
        self.path.unlink()
        self.assertEqual(history.read_day(self.data, TODAY), [])


class ColorTests(TemporaryHome):
    def test_an_app_keeps_its_color_when_the_order_changes(self):
        first = apps.assign_colors({}, ["A", "B", "C"])
        self.assertEqual(first, {"A": 0, "B": 1, "C": 2})
        self.assertEqual(apps.assign_colors(first, ["C", "A", "D"]), {"C": 2, "A": 0, "D": 3})

    def test_only_eight_apps_have_a_color_and_the_desktop_has_none(self):
        result = apps.assign_colors({}, ["Desktop"] + [f"app{i}" for i in range(12)])
        self.assertEqual(len(result), 8)
        self.assertEqual(sorted(result.values()), list(range(8)))
        self.assertNotIn("Desktop", result)

    def test_a_new_app_reuses_the_color_of_one_that_dropped_out(self):
        previous = {f"app{i}": i for i in range(8)}
        result = apps.assign_colors(previous, [f"app{i}" for i in range(1, 8)] + ["new"])
        self.assertEqual(result["new"], 0)

    def test_a_saved_value_that_is_a_list_does_not_stop_the_window(self):
        self.assertEqual(apps.assign_colors({"A": [1], "B": {"x": 1}}, ["A", "B"]), {"A": 0, "B": 1})

    def test_damaged_saved_colors_are_ignored(self):
        self.assertEqual(apps.assign_colors({"A": "x", "B": 99, "C": 0, "D": 0}, ["A", "B", "C", "D"]),
                         {"C": 0, "A": 1, "B": 2, "D": 3})

    def test_colors_are_saved(self):
        apps.update_colors(["A", "B"])
        self.assertEqual(apps.load_colors(), {"A": 0, "B": 1})


class IconTests(TemporaryHome):
    def test_icons_are_found_by_name(self):
        directory = self.root / "applications"
        directory.mkdir()
        (directory / "a.desktop").write_text("[Desktop Entry]\nName=Editor, Pro\nIcon=accessories-text-editor\n")
        (directory / "b.desktop").write_text("[Desktop Entry]\nName=Plain\n")
        icons = apps.AppIcons("own.svg", [directory])
        self.assertEqual(icons.icon("Editor Pro"), "accessories-text-editor")
        self.assertEqual(icons.icon("Plain"), apps.FALLBACK)
        self.assertEqual(icons.icon("Time Tracker"), "own.svg")


# History, app names, the network block and the switches



def row(day, hour, minute, seconds, app, title="", also=(), input=True):
    start = int(datetime(day.year, day.month, day.day, hour, minute).timestamp())
    return store.Row(start, start + seconds, app, title, tuple(also), input)


class HistoryTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = config.ensure_private(config.data_dir())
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
            {"app": "Editor", "focused": 180, "idle": 0},
            {"app": "Game", "focused": 90, "idle": 90}])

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


class ReporterTests(TemporaryHome):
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


class RecorderRequestTests(TemporaryHome):
    """Requests that change files while a row is being recorded."""

    def setUp(self):
        super().setUp()
        from PySide6.QtCore import QCoreApplication
        from timetracker import recorder as module
        from timetracker.engine import Window
        self.application = QCoreApplication.instance() or QCoreApplication([])
        self.recorder = module.Recorder(self.application)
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
        return store.read_day(config.data_dir(), day or self.today)

    def old_day(self, days_ago):
        day = self.today - timedelta(days=days_ago)
        store.day_path(config.data_dir(), day).write_bytes(store.header() + store.encode(row(day, 9, 0, 60, "Game")))
        return day

    def test_deleting_another_day_does_not_count_the_current_row_twice(self):
        old = self.old_day(1)
        self.assertEqual(self.recorder.DeleteDays(f'["{old.isoformat()}"]'), 1)
        self.run_for(10)
        self.recorder.engine.close_row(self.now)
        self.assertEqual([r.seconds for r in self.stored()], [20])

    def test_auto_delete_does_not_count_the_current_row_twice(self):
        self.old_day(40)
        self.recorder.settings["autoDeleteDays"] = 30
        self.recorder.apply_retention()
        self.run_for(10)
        self.recorder.engine.close_row(self.now)
        self.assertEqual([r.seconds for r in self.stored()], [20])

    def test_deleting_an_entry_of_an_older_day(self):
        old = self.old_day(3)
        entry = store.read_day(config.data_dir(), old)[0]
        self.assertTrue(self.recorder.DeleteEntry(json.dumps({"start": entry.start, "app": "Game", "title": ""})))
        self.run_for(10)
        self.recorder.engine.close_row(self.now)
        self.assertEqual(self.stored(old), [])
        self.assertEqual([r.seconds for r in self.stored()], [20])

    def test_deleting_the_entry_being_recorded_starts_a_new_one(self):
        self.now += 0
        current = self.recorder.engine.current
        request = json.dumps({"start": current.start, "app": "Editor", "title": "notes"})
        self.assertTrue(self.recorder.DeleteEntry(request))
        deleted_at = int(self.now)
        self.run_for(10)
        self.recorder.engine.close_row(self.now)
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
        self.assertEqual(engine.due_reminders(wanted, totals, set()), [wanted[0]])
        self.assertEqual(engine.due_reminders(wanted, totals, {engine.reminder_key(wanted[0])}), [])
        self.assertEqual(engine.reminder_message({"match": "<b>&", "minutes": 45}),
                         ("Time limit reached", "&lt;b&gt;&amp;: 45 minutes today"))


class AppearanceTests(TemporaryHome):
    def test_color_schemes_are_read(self):
        light, dark = (app.palette_from(app.SCHEMES[name]) for name in ("light", "dark"))
        self.assertGreater(light.window().color().lightness(), 200)
        self.assertLess(dark.window().color().lightness(), 60)
        self.assertGreater(dark.windowText().color().lightness(), 200)
        self.assertIsNone(app.palette_from(self.root / "missing.colors"))

    def test_zoom_levels(self):
        self.assertEqual([app.nearest_level(z) for z in (0.1, 1.04, 1.2, 9)], [0.7, 1.0, 1.25, 2.0])


class SuggestionTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = config.ensure_private(config.data_dir())
        self.add(TODAY, row(TODAY, 9, 0, 600, "Editor", "notes"), row(TODAY, 10, 0, 60, "Browser", "Cats - VideoSite"),
                 row(TODAY, 11, 0, 60, "Browser", ""), row(TODAY, 12, 0, 30, "Browser", "Dogs - videosite"))
        self.add(TODAY - timedelta(days=29), row(TODAY - timedelta(days=29), 9, 0, 5, "Game", "Level"))
        self.add(TODAY - timedelta(days=30), row(TODAY - timedelta(days=30), 9, 0, 5, "Old App", "Old title"))
        self.known = history.known_choices(self.data, TODAY, [("Chat", "general")])

    def add(self, day, *rows):
        store.day_path(self.data, day).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))

    def test_apps_by_use_then_titles_by_recency(self):
        offered = history.suggest(self.known, "")
        self.assertEqual([c["text"] for c in offered if c["kind"] == "App"], ["Editor", "Browser", "Game", "Chat"])
        self.assertEqual([c["text"] for c in offered if c["kind"] == "Title"],
                         ["general", "Dogs - videosite", "Cats - VideoSite", "notes", "Level"])

    def test_typing_narrows_the_list_without_case(self):
        self.assertEqual([c["text"] for c in history.suggest(self.known, "VIDEO")],
                         ["Dogs - videosite", "Cats - VideoSite"])
        self.assertEqual(history.suggest(self.known, "old"), [])

    def test_the_effect_of_a_word_is_described_before_adding_it(self):
        self.assertEqual(history.describe_match(self.known, "videosite"),
                         "Matches 2 titles in the last 30 days")
        self.assertEqual(history.describe_match(self.known, "Browser", True),
                         "Matches app Browser in the last 30 days · In use now")
        self.assertEqual(history.describe_match(self.known, "o"),
                         "Matches apps Browser, Editor and 3 titles in the last 30 days")
        self.assertEqual(history.describe_match(self.known, "nothing"), "No match in the last 30 days")
        self.assertEqual(history.describe_match(self.known, "  "), "")


class ExclusionStateTests(TemporaryHome):
    def test_matches_are_reported_remembered_and_forgotten_with_their_entry(self):
        from PySide6.QtCore import QCoreApplication
        from timetracker import recorder as module
        from timetracker.engine import Window
        self.application = QCoreApplication.instance() or QCoreApplication([])
        recorder = module.Recorder(self.application)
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
        recorder.settings["ignored"] = ["other"]
        recorder.engine.windows = [Window("1", "Editor", "editor", "An other page", True)]
        self.assertEqual(json.loads(recorder.Now())["focused"], {"app": "Editor", "title": "", "recorded": False})
        recorder.matched_changed = True
        recorder.save_matches()
        self.assertEqual(config.load_state()["matched"], {})
        self.assertEqual(recorder.ExclusionState("not json"), "{}")


class AppNameTests(TemporaryHome):
    def setUp(self):
        super().setUp()
        directory = self.root / "apps"
        directory.mkdir()
        (directory / "org.example.Editor.desktop").write_text(
            "[Desktop Entry]\nName=Editor, Pro\nName[de]=Falsch\n[Desktop Action new]\nName=Wrong\n")
        (directory / "other.desktop").write_text("[Desktop Entry]\nName=Player\nStartupWMClass=PlayerWindow\n")
        self.names = apps.AppNames([directory])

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
from timetracker import recorder
recorder.block_network()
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
        done = subprocess.run([sys.executable, "-c", code, str(SOURCE)], capture_output=True, text=True, check=False)
        self.assertEqual(done.stdout.strip(), ",".join(["blocked"] * 7 + ["open", "blocked", "blocked"]), done.stderr)


class SwitchTests(TemporaryHome):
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
            done = subprocess.run(["desktop-file-validate", str(path)], capture_output=True, text=True, check=False)
            self.assertEqual(done.returncode, 0, done.stdout)


# Times of day and window titles as shown

class ClockTests(unittest.TestCase):
    def test_both_formats(self):
        evening, night = datetime(2026, 12, 5, 21, 5, 9), datetime(2026, 12, 5, 0, 30)
        self.assertEqual((config.time_text(evening, False), config.time_text(evening, True)), ("21:05", "9:05 PM"))
        self.assertEqual((config.time_text(night, False), config.time_text(night, True)), ("00:30", "12:30 AM"))
        self.assertEqual(config.time_text(evening, True, seconds=True), "9:05:09 PM")

    def test_a_saved_value_fills_a_field_and_its_period(self):
        self.assertEqual(config.time_parts("04:00", True), ("4:00", "AM"))
        self.assertEqual(config.time_parts("12:00", True), ("12:00", "PM"))
        self.assertEqual(config.time_parts("00:15", True), ("12:15", "AM"))
        self.assertEqual(config.time_parts("21:05", False), ("21:05", ""))

    def test_typed_times_become_saved_values(self):
        self.assertEqual(config.parse_time("9"), "09:00")
        self.assertEqual(config.parse_time("0915"), "09:15")
        self.assertEqual(config.parse_time(" 21.05 "), "21:05")
        self.assertEqual(config.parse_time("12:00", "AM"), "00:00")
        self.assertEqual(config.parse_time("12:00", "PM"), "12:00")
        self.assertEqual(config.parse_time("9:30", "PM"), "21:30")

    def test_times_that_do_not_exist_are_refused(self):
        for typed, period in (("24:00", ""), ("9:60", ""), ("13:00", "PM"), ("0:00", "AM"), ("noon", ""), ("", "")):
            self.assertIsNone(config.parse_time(typed, period), (typed, period))

    def test_the_choice_overrides_the_desktop(self):
        self.assertTrue(config.twelve_hours("12"))
        self.assertFalse(config.twelve_hours("24"))
        self.assertEqual(config.twelve_hours("system"), config.system_uses_12_hours())

    def test_only_known_choices_are_saved(self):
        self.assertEqual(config.sanitize({})["timeFormat"], "system")
        self.assertEqual(config.sanitize({"timeFormat": "12"})["timeFormat"], "12")
        self.assertEqual(config.sanitize({"timeFormat": "13"})["timeFormat"], "system")


class ShownTitleTests(unittest.TestCase):
    def test_the_name_of_the_app_is_left_off_the_end_of_a_title(self):
        for title, name, shown in (
                ("budget.py — household — Kate", "Kate", "budget.py — household"),
                ("~/projects : bash — Konsole", "Konsole", "~/projects : bash"),
                ("Python documentation — Mozilla Firefox", "Firefox", "Python documentation"),
                ("Notes - project - Visual Studio Code", "Visual Studio Code", "Notes - project"),
                ("Konsole", "Konsole", "")):
            self.assertEqual(engine.without_app(title, name), shown, title)

    def test_other_endings_stay(self):
        for title, name in (("Space Quest, level 12", "Space Quest"), ("Inbox - Mail", "Firefox"),
                           ("Chapter 2 - The Quest", "Space Quest"), ("", "Kate")):
            self.assertEqual(engine.without_app(title, name), title)


if __name__ == "__main__":
    unittest.main()
