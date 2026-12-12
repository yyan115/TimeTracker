"""Active, idle and away time, the marks that change them, and the totals built on them."""
from datetime import date, datetime, timedelta
import os
from pathlib import Path
import random
import stat
import unittest

import support
from timetracker import config, history, marks, paths, states, store

DAY = date(2026, 12, 5)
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
        self.assertEqual([p.state for p in states.classify(short, HOUR)], ["active", "idle"])
        # The run counts from its first row: 1 second more makes it an hour.
        exact = [rec(at(10), 600), rec(at(10, 10), HOUR, input=False)]
        self.assertEqual([p.state for p in states.classify(exact, HOUR)], ["active", "away"])

    def test_the_whole_run_is_away_not_only_the_time_after_the_first_hour(self):
        rows = [rec(at(22), 1800, input=False), rec(at(22, 30), 3 * HOUR, "Terminal", input=False)]
        pieces = states.classify(rows, HOUR)
        self.assertEqual([p.state for p in pieces], ["away", "away"])
        self.assertEqual(sum(p.seconds for p in pieces), 1800 + 3 * HOUR)

    def test_rows_of_other_apps_without_input_are_part_of_the_same_run(self):
        rows = [rec(at(22), 2400, "Editor", input=False), rec(at(22, 40), 2400, "Player", input=False)]
        self.assertEqual([p.state for p in states.classify(rows, HOUR)], ["away", "away"])

    def test_a_gap_ends_the_run(self):
        rows = [rec(at(22), 2400, input=False), rec(at(23), 2400, input=False)]
        self.assertEqual([p.state for p in states.classify(rows, HOUR)], ["idle", "idle"])

    def test_input_ends_the_run(self):
        rows = [rec(at(22), 2400, input=False), rec(at(22, 40), 60), rec(at(22, 41), 2400, input=False)]
        self.assertEqual([p.state for p in states.classify(rows, HOUR)], ["idle", "active", "idle"])

    def test_a_limit_of_zero_means_never_away(self):
        rows = [rec(at(22), 10 * HOUR, input=False)]
        self.assertEqual([p.state for p in states.classify(rows, 0)], ["idle"])

    def test_a_run_that_crosses_the_start_of_a_day_is_one_run(self):
        late = [rec(at(3, 20), 2400, input=False)]
        early = [rec(at(4), 1800, "Terminal", input=False)]
        # 40 minutes before and 30 after the day starts make 70 minutes together.
        self.assertEqual([p.state for p in states.classify(early, HOUR, before=late)], ["away"])
        self.assertEqual([p.state for p in states.classify(late, HOUR, after=early)], ["away"])
        self.assertEqual([p.state for p in states.classify(early, HOUR)], ["idle"])

    def test_a_row_without_seconds_is_dropped(self):
        self.assertEqual(states.classify([rec(at(10), 0)], HOUR), [])


class MarkTests(unittest.TestCase):
    def setUp(self):
        # A night run from 20:00 to 08:00 after a typed hour.
        self.rows = [rec(at(19), HOUR), rec(at(20), 12 * HOUR, "Terminal", input=False)]

    def test_a_mark_makes_a_part_of_an_away_run_active(self):
        lesson = marks.Mark(at(20, 30), at(22), "here")
        pieces = states.classify(self.rows, HOUR, [lesson])
        self.assertEqual(kinds(pieces), [("Editor", HOUR, "active"), ("Terminal", 1800, "away"),
                                         ("Terminal", 5400, "active"), ("Terminal", 12 * HOUR - 7200, "away")])
        self.assertEqual(sum(p.seconds for p in pieces), 13 * HOUR)

    def test_a_piece_keeps_the_start_of_the_row_it_belongs_to(self):
        pieces = states.classify(self.rows, HOUR, [marks.Mark(at(21), at(22), "here")])
        self.assertEqual({p.origin for p in pieces if p.app == "Terminal"}, {at(20)})

    def test_an_away_mark_takes_active_time_out_of_the_totals(self):
        pieces = states.classify(self.rows, HOUR, [marks.Mark(at(19, 10), at(19, 40), "away")])
        self.assertEqual(kinds(pieces)[:3], [("Editor", 600, "active"), ("Editor", 1800, "away"),
                                             ("Editor", 1200, "active")])

    def test_the_later_mark_wins_where_marks_overlap(self):
        first, second = marks.Mark(at(21), at(23), "here"), marks.Mark(at(22), at(23), "away")
        pieces = states.classify(self.rows, HOUR, [first, second])
        states_by_start = {p.start: p.state for p in pieces if p.app == "Terminal"}
        self.assertEqual(states_by_start[at(21)], "active")
        self.assertEqual(states_by_start[at(22)], "away")

    def test_a_mark_outside_the_rows_changes_nothing(self):
        pieces = states.classify(self.rows, HOUR, [marks.Mark(at(10), at(11), "here")])
        self.assertEqual([p.state for p in pieces], ["active", "away"])


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.rows = [rec(at(9), 3600, "Editor", "a"), rec(at(10), 1200, "Editor", "a", input=False),
                     rec(at(12), 2 * HOUR, "Terminal", input=False)]

    def test_away_time_is_credited_to_no_app_and_counted_apart(self):
        summary = history.summarize(states.classify(self.rows, HOUR))
        self.assertEqual((summary["total"], summary["idle"], summary["away"]), (4800, 1200, 2 * HOUR))
        self.assertEqual([(a["app"], a["focused"], a["idle"]) for a in summary["apps"]], [("Editor", 4800, 1200)])

    def test_a_mark_moves_time_from_away_to_active(self):
        marked = states.classify(self.rows, HOUR, [marks.Mark(at(12), at(13, 30), "here")])
        summary = history.summarize(marked)
        self.assertEqual((summary["total"], summary["idle"], summary["away"]), (4800 + 5400, 1200, 1800))

    def test_away_time_is_one_stretch_in_the_strip(self):
        rows = [rec(at(22), 2400, "Editor", input=False), rec(at(22, 40), 2400, "Player", input=False)]
        stretches = history.segments(states.classify(rows, HOUR), at(4))
        self.assertEqual([(s["app"], s["seconds"], s["state"], s["input"]) for s in stretches],
                         [("Away", 4800, "away", False)])

    def test_a_plain_record_still_counts_by_its_input(self):
        summary = history.summarize([rec(at(9), 60), rec(at(9, 1), 30, input=False)])
        self.assertEqual((summary["total"], summary["idle"], summary["away"]), (90, 30, 0))


class MarkFileTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = paths.ensure_private(paths.data_dir())

    def test_marks_are_kept_in_a_file_only_the_user_can_read(self):
        marks.add(self.data, at(10), at(11), "here")
        self.assertEqual(stat.S_IMODE(os.stat(marks.path(self.data)).st_mode), 0o600)
        self.assertEqual(marks.load(self.data), [marks.Mark(at(10), at(11), "here")])

    def test_a_new_mark_replaces_the_marks_it_covers(self):
        marks.add(self.data, at(10), at(11), "here")
        marks.add(self.data, at(10, 10), at(10, 20), "away")
        marks.add(self.data, at(9), at(12), "here")
        self.assertEqual(marks.load(self.data), [marks.Mark(at(9), at(12), "here")])

    def test_a_mark_can_be_removed(self):
        marks.add(self.data, at(10), at(11), "here")
        self.assertTrue(marks.remove(self.data, at(10), at(11), "here"))
        self.assertFalse(marks.remove(self.data, at(10), at(11), "here"))
        self.assertEqual(marks.load(self.data), [])

    def test_a_mark_needs_a_known_kind_and_a_start_before_its_end(self):
        with self.assertRaises(ValueError):
            marks.add(self.data, at(10), at(10), "here")
        with self.assertRaises(ValueError):
            marks.add(self.data, at(10), at(11), "lunch")

    def test_damaged_lines_are_skipped(self):
        marks.add(self.data, at(10), at(11), "here")
        with open(marks.path(self.data), "a", encoding="utf-8") as handle:
            handle.write("nonsense\n2026-12-05 12:00:00,2026-12-05 11:00:00,Here\n")
        self.assertEqual(len(marks.load(self.data)), 1)

    def test_marks_of_days_without_records_are_removed(self):
        store.day_path(self.data, DAY).write_bytes(store.header())
        marks.add(self.data, at(10), at(11), "here")
        marks.add(self.data, at(10, day=DAY - timedelta(days=20)), at(11, day=DAY - timedelta(days=20)), "away")
        self.assertEqual(marks.prune(self.data), 1)
        self.assertEqual([m.kind for m in marks.load(self.data)], ["here"])


class ViewTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = paths.ensure_private(paths.data_dir())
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
        marks.add(self.data, at(9, 30), at(10, 30), "here")
        summary = history.summarize(history.load(self.data, "today", DAY))
        self.assertEqual((summary["total"], summary["away"]), (600 + HOUR, HOUR))
        totals = history.daily_totals(self.data, [DAY])[0]
        self.assertEqual((totals["total"], totals["away"], totals["idle"]), (600 + HOUR, HOUR, 0))

    def test_the_export_has_a_state_column_and_is_readable_only_by_the_user(self):
        target = self.root / "out.csv"
        marks.add(self.data, at(9, 30), at(10, 30), "here")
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


class ProgramTests(unittest.TestCase):
    def test_the_program_has_no_preview_mode(self):
        import timetracker
        self.assertFalse(hasattr(timetracker, "PREVIEW"))
        self.assertFalse((Path(timetracker.__file__).parent / "preview").exists())


class RangeTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = paths.ensure_private(paths.data_dir())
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


class RecorderTotalTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = paths.ensure_private(paths.data_dir())

    def test_the_recorder_credits_no_app_for_time_away_and_includes_the_row_being_recorded(self):
        from timetracker.recorder import Totals
        earlier = [rec(at(9), 600), rec(at(9, 10), 2 * HOUR, "Terminal", input=False)]
        store.day_path(self.data, DAY).write_bytes(store.header() + b"".join(store.encode(r) for r in earlier))
        live = rec(at(11, 10), 0, "Editor", "now")
        apps, entries = Totals(self.data).credit(DAY, history.View(HOUR), live, at(11, 15))
        self.assertEqual(apps, {"Editor": 600 + 300})
        self.assertEqual(entries[("Editor", "now")], 300)
        marked = history.View(HOUR, [marks.Mark(at(10), at(11), "here")])
        apps, _ = Totals(self.data).credit(DAY, marked, live, at(11, 15))
        self.assertEqual(apps, {"Editor": 900, "Terminal": HOUR})

    def test_the_file_copy_of_the_row_being_recorded_is_not_counted_twice(self):
        from timetracker.recorder import Totals
        rows = [rec(at(9), 600), rec(at(9, 10), 120, "Editor", "now")]
        store.day_path(self.data, DAY).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))
        live = rec(at(9, 10), 300, "Editor", "now")
        apps, _ = Totals(self.data).credit(DAY, history.View(HOUR), live, at(9, 15))
        self.assertEqual(apps, {"Editor": 900})

    def test_the_window_and_the_recorder_give_the_same_totals_with_away_time_and_marks(self):
        from timetracker.recorder import Totals
        rows = [rec(at(9), 1800, "Editor", "a"), rec(at(9, 30), 3 * HOUR, "Terminal", "t", input=False),
                rec(at(12, 30), 1200, "Editor", "a"), rec(at(12, 50), 900, "Browser", "v", input=False),
                rec(at(13, 5), 600, "Game", "g")]
        store.day_path(self.data, DAY).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))
        marks.add(self.data, at(10), at(11), "here")
        view = history.current_view(self.data)
        summary = history.summarize(history.load(self.data, "today", DAY, view=view))
        apps, entries = Totals(self.data).credit(DAY, view)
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
        view = history.View(HOUR, [marks.Mark(at(8), at(9, 30), "here"), marks.Mark(at(12), at(12, 40), "away")])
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


if __name__ == "__main__":
    unittest.main()
