"""The engine and the CSV files, driven with a controlled clock."""
from datetime import date, datetime
import unittest

import support
from timetracker import config, paths, store
from timetracker.engine import Engine, Window

DAY = date(2026, 12, 5)
START = datetime(2026, 12, 5, 19, 0, 0).timestamp()


def window(identifier, app, title, active=False, **extra):
    return Window(identifier, app, app.lower(), title, active, **extra)


class EngineTestCase(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        self.finals = []
        self.engine = self.make()

    def make(self, **settings):
        values = config.defaults()
        values.update(settings)
        self.writer = store.Writer(paths.data_dir())
        return Engine(self.writer, values, on_final=lambda day, row: self.finals.append(row),
                      on_reopen=lambda day, row: self.finals.remove(row))

    def show(self, offset, *windows):
        self.engine.set_windows(START + offset, windows)

    def run_until(self, first, last):
        for second in range(first, last + 1):
            self.engine.tick(START + second)

    def rows(self, day=DAY):
        return [(r.start - int(START), r.end - int(START), r.app, r.title, r.also, r.input)
                for r in store.read_day(paths.data_dir(), day)]


class RecordingTests(EngineTestCase):
    def test_focus_changes_are_recorded_to_the_second(self):
        editor, game = window("1", "Editor", "notes", True), window("2", "Game", "Level 1")
        self.show(0, editor, game)
        self.show(65.9, window("1", "Editor", "notes"), window("2", "Game", "Level 1", True))
        self.engine.shutdown(START + 100)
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
        self.engine.shutdown(START + 10)
        self.assertEqual(self.rows(), [(0, 10, "Terminal", "task", (), True)])

    def test_fast_timer_title_adds_one_change_not_one_per_second(self):
        self.show(0, window("1", "Player", "Song - 00:00", True))
        for second in range(1, 120):
            self.show(second, window("1", "Player", f"Song - 00:{second:02d}", True))
        self.engine.shutdown(START + 120)
        self.assertLessEqual(len(self.rows()), 2)
        self.assertEqual(self.rows()[-1][1], 120)

    def test_real_title_changes_are_separate_rows(self):
        self.show(0, window("1", "Browser", "First page", True))
        self.show(1, window("1", "Browser", "Second page", True))
        self.show(2, window("1", "Browser", "Third article", True))
        self.show(60, window("1", "Browser", "Episode 1", True))
        self.show(900, window("1", "Browser", "Episode 2", True))
        self.engine.shutdown(START + 1000)
        self.assertEqual([r[3] for r in self.rows()],
                         ["First page", "Second page", "Third article", "Episode 1", "Episode 2"])

    def test_background_title_changes_do_not_add_rows(self):
        self.show(0, window("1", "Editor", "notes", True), window("2", "Game", "Gold 1"))
        for second in range(1, 20):
            self.show(second, window("1", "Editor", "notes", True), window("2", "Game", f"Gold {second}"))
        self.engine.shutdown(START + 20)
        self.assertEqual(len(self.rows()), 1)

    def test_switches_shorter_than_a_second_are_merged_away(self):
        first = [window("1", "Editor", "notes", True), window("2", "Chat", "room")]
        second = [window("1", "Editor", "notes"), window("2", "Chat", "room", True)]
        self.show(0, *first)
        self.show(10.1, *second)
        self.show(10.4, *first)
        self.engine.shutdown(START + 20)
        self.assertEqual(self.rows(), [(0, 20, "Editor", "notes", ("Chat",), True)])
        self.assertEqual([r.seconds for r in self.finals], [20])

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
        self.engine.shutdown(START + 510)
        self.assertEqual([r[:2] for r in self.rows()], [(0, 10), (20, 30), (40, 50), (500, 510)])
        self.assertNotIn("Lock screen", [r[2] for r in self.rows()])

    def test_unannounced_suspend_is_not_counted(self):
        self.show(0, window("1", "Editor", "notes", True))
        self.run_until(1, 10)
        self.run_until(3000, 3005)
        self.engine.shutdown(START + 3005)
        self.assertEqual([r[:2] for r in self.rows()], [(0, 10), (3000, 3005)])

    def test_only_configured_hours_are_recorded(self):
        days = [{"mode": "hours", "from": "19:01", "to": "19:02"} for _ in range(7)]
        self.engine = self.make(days=days)
        self.show(0, window("1", "Editor", "notes", True))
        self.run_until(1, 200)
        self.engine.shutdown(START + 200)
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
        self.engine.shutdown(START + 500)
        self.assertEqual([(r[0], r[1], r[2], r[5]) for r in self.rows()], [
            (0, 60, "Editor", True), (60, 100, "Editor", False), (100, 450, "Video", False),
            (450, 480, "Video", False), (480, 500, "Video", True)])
        self.assertEqual(sum(r.seconds for r in self.finals), 500)

    def test_idle_splits_the_row_being_recorded(self):
        self.show(0, window("1", "Editor", "notes", True))
        self.run_until(1, 400)
        self.engine.set_idle(START + 400, START + 100)
        self.engine.shutdown(START + 410)
        self.assertEqual([(r[0], r[1], r[5]) for r in self.rows()], [(0, 100, True), (100, 410, False)])
        self.assertEqual(sum(r.seconds for r in self.finals), 410)

    def test_excluded_window_keeps_only_the_app_name(self):
        self.show(0, window("1", "Browser", "Secret — Browser Private Browsing", True))
        self.engine.shutdown(START + 10)
        self.assertEqual(self.rows(), [(0, 10, "Browser", "", (), True)])
        self.assertNotIn("Secret", store.day_path(paths.data_dir(), DAY).read_text())

    def test_desktop_and_unlisted_windows(self):
        shell = window("0", "Shell", "panel", True, shell=True, listed=False)
        popup = window("5", "Popup", "tooltip", listed=False)
        self.show(0, shell, popup, window("1", "Editor", "notes"))
        self.engine.shutdown(START + 10)
        self.assertEqual(self.rows(), [(0, 10, "Desktop", "", ("Editor",), True)])

    def test_rows_are_split_at_the_day_start(self):
        night = datetime(2026, 12, 6, 3, 59, 50).timestamp()
        self.engine.set_windows(night, [window("1", "Editor", "notes", True)])
        for second in range(1, 21):
            self.engine.tick(night + second)
        self.engine.shutdown(night + 20)
        before = store.read_day(paths.data_dir(), DAY)
        after = store.read_day(paths.data_dir(), date(2026, 12, 6))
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
        self.engine.shutdown(START + 20)
        self.assertEqual([r.seconds for r in store.read_day(paths.data_dir(), DAY)], [10])
        self.assertEqual([r.seconds for r in store.read_day(paths.data_dir(), date(2026, 12, 4))], [10])


class StoreTests(EngineTestCase):
    def test_file_is_private_readable_csv(self):
        self.show(0, window("1", "Editor", 'a, "quoted" title', True), window("2", "Game", "g"))
        self.engine.shutdown(START + 61)
        path = store.day_path(paths.data_dir(), DAY)
        self.assertEqual(path.name, "2026-12-05.csv")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(paths.data_dir().stat().st_mode & 0o777, 0o700)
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
        self.engine.shutdown(START + 5)
        path = store.day_path(paths.data_dir(), DAY)
        with open(path, "ab") as handle:
            handle.write(b'2026-12-05 19:00:06,2026-12')  # Cut off by a power failure.
        self.engine = self.make()
        self.show(10, window("1", "Editor", "two", True))
        self.engine.shutdown(START + 15)
        self.assertEqual([r[3] for r in self.rows()], ["one", "two"])

    def test_external_edit_is_not_overwritten(self):
        self.show(0, window("1", "Editor", "one", True))
        self.run_until(1, 10)
        path = store.day_path(paths.data_dir(), DAY)
        path.write_bytes(store.header())  # Emptied by hand while recording.
        self.run_until(11, 20)
        self.engine.shutdown(START + 20)
        self.assertEqual(path.read_text().splitlines()[0], ",".join(store.COLUMNS))
        self.assertEqual(len(self.rows()), 1)


if __name__ == "__main__":
    unittest.main()
