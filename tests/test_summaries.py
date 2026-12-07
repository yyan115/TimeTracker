"""The summaries the window draws from, app icons, chart colors and preview builds."""
from datetime import date, datetime, timedelta
import json
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

import support
from activitylog import appcolors, appicons, cli, client, history, integration, paths, store

TODAY = date(2026, 12, 5)


def row(day, hour, minute, seconds, app, title="", input=True):
    start = int(datetime(day.year, day.month, day.day, hour, minute).timestamp())
    return store.Row(start, start + seconds, app, title, (), input)


class StripTests(unittest.TestCase):
    def setUp(self):
        self.begins = int(datetime(2026, 12, 5, 4).timestamp())

    def test_rows_of_one_app_that_follow_each_other_are_one_stretch(self):
        rows = [row(TODAY, 9, 0, 60, "Editor", "a"), row(TODAY, 9, 1, 60, "Editor", "b"),
                row(TODAY, 9, 2, 60, "Game")]
        self.assertEqual([(s["app"], s["at"], s["seconds"]) for s in history.segments(rows, self.begins)],
                         [("Editor", 5 * 3600, 120), ("Game", 5 * 3600 + 120, 60)])

    def test_a_gap_or_idle_time_starts_a_new_stretch(self):
        rows = [row(TODAY, 9, 0, 60, "Editor"), row(TODAY, 9, 5, 60, "Editor"),
                row(TODAY, 9, 6, 60, "Editor", input=False)]
        self.assertEqual(len(history.segments(rows, self.begins)), 3)

    def test_the_longest_stretch_counts_only_time_with_input(self):
        stretches = [{"app": "A", "seconds": 100, "state": "active"}, {"app": "B", "seconds": 900, "state": "idle"}]
        self.assertEqual(history.longest_stretch(stretches)["app"], "A")
        self.assertIsNone(history.longest_stretch([]))


class ChartTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = paths.ensure_private(paths.data_dir())
        for day, rows in ((TODAY, [row(TODAY, 10, 0, 60, "Editor"), row(TODAY, 10, 1, 30, "Game", input=False)]),
                          (TODAY - timedelta(days=2), [row(TODAY - timedelta(days=2), 10, 0, 90, "Game")])):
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


class CacheTests(support.TemporaryHome):
    def setUp(self):
        super().setUp()
        self.data = paths.ensure_private(paths.data_dir())
        self.path = store.day_path(self.data, TODAY)

    def write(self, *rows):
        self.path.write_bytes(store.header() + b"".join(store.encode(r) for r in rows))

    def test_an_unchanged_file_is_not_read_again(self):
        self.write(row(TODAY, 10, 0, 60, "Editor"))
        first = history.read_day(self.data, TODAY)
        with patch.object(history.store, "read_day", side_effect=AssertionError("read again")):
            self.assertIs(history.read_day(self.data, TODAY), first)

    def test_a_changed_file_is_read_again(self):
        self.write(row(TODAY, 10, 0, 60, "Editor"))
        history.read_day(self.data, TODAY)
        os.utime(self.path, ns=(1, 1))
        self.write(row(TODAY, 10, 0, 90, "Editor"))
        self.assertEqual([r.seconds for r in history.read_day(self.data, TODAY)], [90])

    def test_a_deleted_file_gives_no_rows(self):
        self.write(row(TODAY, 10, 0, 60, "Editor"))
        history.read_day(self.data, TODAY)
        self.path.unlink()
        self.assertEqual(history.read_day(self.data, TODAY), [])


class ColorTests(support.TemporaryHome):
    def test_an_app_keeps_its_color_when_the_order_changes(self):
        first = appcolors.assign({}, ["A", "B", "C"])
        self.assertEqual(first, {"A": 0, "B": 1, "C": 2})
        self.assertEqual(appcolors.assign(first, ["C", "A", "D"]), {"C": 2, "A": 0, "D": 3})

    def test_only_eight_apps_have_a_color_and_the_desktop_has_none(self):
        result = appcolors.assign({}, ["Desktop"] + [f"app{i}" for i in range(12)])
        self.assertEqual(len(result), 8)
        self.assertEqual(sorted(result.values()), list(range(8)))
        self.assertNotIn("Desktop", result)

    def test_a_new_app_reuses_the_color_of_one_that_dropped_out(self):
        previous = {f"app{i}": i for i in range(8)}
        result = appcolors.assign(previous, [f"app{i}" for i in range(1, 8)] + ["new"])
        self.assertEqual(result["new"], 0)

    def test_a_saved_value_that_is_a_list_does_not_stop_the_window(self):
        self.assertEqual(appcolors.assign({"A": [1], "B": {"x": 1}}, ["A", "B"]), {"A": 0, "B": 1})

    def test_damaged_saved_colors_are_ignored(self):
        self.assertEqual(appcolors.assign({"A": "x", "B": 99, "C": 0, "D": 0}, ["A", "B", "C", "D"]),
                         {"C": 0, "A": 1, "B": 2, "D": 3})

    def test_colors_are_saved(self):
        appcolors.update(["A", "B"])
        self.assertEqual(appcolors.load(), {"A": 0, "B": 1})


class IconTests(support.TemporaryHome):
    def test_icons_are_found_by_name(self):
        directory = self.root / "applications"
        directory.mkdir()
        (directory / "a.desktop").write_text("[Desktop Entry]\nName=Editor, Pro\nIcon=accessories-text-editor\n")
        (directory / "b.desktop").write_text("[Desktop Entry]\nName=Plain\n")
        icons = appicons.AppIcons("own.svg", [directory])
        self.assertEqual(icons.icon("Editor Pro"), "accessories-text-editor")
        self.assertEqual(icons.icon("Plain"), appicons.FALLBACK)
        self.assertEqual(icons.icon("Activity Log"), "own.svg")


class DayPictureTests(support.TemporaryHome):
    def test_the_bare_desktop_is_never_the_longest_stretch(self):
        from activitylog import app
        rows = [row(TODAY, 9, 0, 3600, "Desktop"), row(TODAY, 10, 0, 60, "Editor")]
        picture = app.Backend()._day_picture(rows, TODAY)
        self.assertEqual(picture["longest"]["app"], "Editor")
        self.assertEqual([s["app"] for s in picture["segments"]], ["Desktop", "Editor"])


class LayoutTests(support.TemporaryHome):
    def test_the_layout_defaults_to_b_and_ignores_unknown_values(self):
        from activitylog import appearance
        self.assertEqual(appearance.saved_design(), "b")
        appearance.save_design("c")
        self.assertEqual(appearance.saved_design(), "c")
        (paths.config_dir() / "window.json").write_text('{"design": "x"}')
        self.assertEqual(appearance.saved_design(), "b")
        (paths.config_dir() / "window.json").write_text("[1]")
        self.assertEqual(appearance.saved_design(), "b")

    def test_saving_the_layout_keeps_the_theme_and_the_text_size(self):
        from activitylog import appearance
        paths.ensure_private(paths.config_dir())
        (paths.config_dir() / "window.json").write_text('{"theme": "dark", "zoom": 1.5}')
        appearance.save_design("a")
        self.assertEqual(json.loads((paths.config_dir() / "window.json").read_text()),
                         {"theme": "dark", "zoom": 1.5, "design": "a"})

    def test_choosing_a_layout_asks_for_a_restart_once(self):
        from PySide6.QtGui import QFont
        from activitylog import appearance

        class Stub:
            def font(self):
                return QFont()

            def setFont(self, font):
                pass

        window = appearance.Appearance(Stub())
        asked = []
        window.restartRequested.connect(lambda: asked.append(window.design))
        self.assertEqual(window.design, "b")
        window.setDesign("b")  # Already in use.
        window.setDesign("nonsense")
        window.setDesign("a")
        window.setDesign("a")
        self.assertEqual((asked, appearance.saved_design()), (["a"], "a"))

    def test_settings_does_not_offer_the_choice_of_layout_unless_asked(self):
        from activitylog import appearance
        self.assertFalse(appearance.OFFER_LAYOUTS)
        done = subprocess.run([sys.executable, "-P", "-c", "from activitylog import appearance; print(appearance.OFFER_LAYOUTS)"],
                              capture_output=True, text=True,
                              env={**os.environ, "ACTIVITY_LOG_LAYOUTS": "1", "PYTHONPATH": str(support.SOURCE)})
        self.assertEqual(done.stdout.strip(), "True", done.stderr)

    def test_the_command_line_switch_changes_only_known_layouts(self):
        from activitylog import appearance
        done = subprocess.run([sys.executable, "-P", str(support.SOURCE / "main.py"), "layout", "x"],
                              capture_output=True, text=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        self.assertEqual(done.returncode, 2)
        done = subprocess.run([sys.executable, "-P", str(support.SOURCE / "main.py"), "layout", "a"],
                              capture_output=True, text=True, env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
        self.assertEqual((done.returncode, appearance.saved_design()), (0, "a"), done.stderr)


class PreviewTests(support.TemporaryHome):
    def test_a_preview_changes_no_entry_and_no_widget(self):
        with patch.object(integration, "PREVIEW", "A"):
            with self.assertRaises(integration.IntegrationError):
                integration.set_autostart(True)
            with self.assertRaises(integration.IntegrationError):
                integration.set_widget(True)
            integration.refresh()
            integration.sync_menu()
        self.assertFalse(integration.autostart_file().exists())
        self.assertFalse(integration.menu_file().exists())

    def test_a_preview_never_runs_as_the_recorder(self):
        with patch.object(cli, "PREVIEW", "A"):
            for command in (["recorder"], ["autostart", "on"], ["widget", "off"], ["stop"]):
                self.assertEqual(cli.main(command), 2)

    def test_a_preview_starts_only_the_installed_recorder(self):
        with patch.object(client, "PREVIEW", "A"), patch.dict(os.environ, {"HOME": str(self.root)}):
            self.assertIsNone(client.recorder_command())
            program = self.root / "AppImages" / "activity-log.appimage"
            program.parent.mkdir()
            program.write_text("")
            self.assertEqual(client.recorder_command(), [str(program), "recorder"])


if __name__ == "__main__":
    unittest.main()
