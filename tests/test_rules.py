"""Title cleanup, exclusion, schedule and settings."""
from datetime import date, datetime
import unittest

import support
from activitylog import config, schedule, titles


class TitleTests(unittest.TestCase):
    def test_spinners_and_status_symbols_are_removed(self):
        for raw in ("⠂ Fix the bug", "⠐ Fix the bug", "✳ Fix the bug", "● Fix the bug", "• Fix the bug",
                    "* Fix the bug", "✳️ Fix the bug", "Fix the bug ⠋"):
            self.assertEqual(titles.normalize(raw), "Fix the bug", repr(raw))

    def test_counters_are_removed(self):
        self.assertEqual(titles.normalize("(3) Inbox"), "Inbox")
        self.assertEqual(titles.normalize("[12+] Chat"), "Chat")
        self.assertEqual(titles.normalize("● (2) Chat"), "Chat")

    def test_ordinary_text_is_kept(self):
        for title in ("Episode 12 - Show", "report (final).pdf", "[1/3] Building", "~/code : bash — Konsole",
                      "日本語のページ", "2026 plans"):
            self.assertEqual(titles.normalize(title), title)

    def test_window_number_suffix_and_control_characters(self):
        self.assertEqual(titles.normalize("Notes <2>"), "Notes")
        self.assertEqual(titles.normalize("a\nb\tc"), "a b c")
        self.assertEqual(len(titles.normalize("x" * 1000)), titles.MAX_LENGTH)

    def test_exclusion_matches_title_or_app_without_case(self):
        phrases = ["Private Browsing", "keepass"]
        self.assertTrue(titles.is_excluded(phrases, "Page — Mozilla Firefox private browsing", "Browser"))
        self.assertTrue(titles.is_excluded(phrases, "Passwords", "KeePassXC"))
        self.assertTrue(titles.is_excluded(phrases, "Passwords", "Vault", "org.keepassxc.KeePassXC"))
        self.assertFalse(titles.is_excluded(phrases, "Page — Mozilla Firefox", "Browser"))
        self.assertFalse(titles.is_excluded([""], "Page", "Browser"))


def hours(day_start="04:00", mode="hours", first="19:00", last="23:05"):
    settings = config.defaults()
    settings["dayStart"] = day_start
    for rule in settings["days"]:
        rule.update({"mode": mode, "from": first, "to": last})
    return settings


class ScheduleTests(unittest.TestCase):
    def test_time_after_midnight_belongs_to_the_previous_day(self):
        self.assertEqual(schedule.logical_date(datetime(2026, 12, 6, 3, 59), "04:00"), date(2026, 12, 5))
        self.assertEqual(schedule.logical_date(datetime(2026, 12, 6, 4, 0), "04:00"), date(2026, 12, 6))

    def test_default_records_all_day(self):
        for hour in range(24):
            self.assertTrue(schedule.is_recording_time(datetime(2026, 12, 5, hour, 30), config.defaults()))

    def test_set_hours(self):
        settings = hours()
        self.assertFalse(schedule.is_recording_time(datetime(2026, 12, 5, 18, 59, 59), settings))
        self.assertTrue(schedule.is_recording_time(datetime(2026, 12, 5, 19, 0), settings))
        self.assertTrue(schedule.is_recording_time(datetime(2026, 12, 5, 23, 4, 59), settings))
        self.assertFalse(schedule.is_recording_time(datetime(2026, 12, 5, 23, 5), settings))

    def test_hours_that_cross_midnight(self):
        settings = hours(first="22:00", last="02:00")
        self.assertTrue(schedule.is_recording_time(datetime(2026, 12, 6, 1, 59), settings))
        self.assertFalse(schedule.is_recording_time(datetime(2026, 12, 6, 2, 0), settings))
        self.assertFalse(schedule.is_recording_time(datetime(2026, 12, 6, 21, 59), settings))

    def test_hours_that_cross_the_day_start(self):
        settings = hours(first="02:00", last="06:00")
        for hour, expected in ((1, False), (2, True), (3, True), (4, True), (5, True), (6, False)):
            self.assertEqual(schedule.is_recording_time(datetime(2026, 12, 6, hour), settings), expected, hour)

    def test_weekday_rules_follow_the_logical_day(self):
        settings = config.defaults()
        settings["days"][5]["mode"] = "off"  # Saturday
        self.assertFalse(schedule.is_recording_time(datetime(2026, 12, 5, 12), settings))
        self.assertFalse(schedule.is_recording_time(datetime(2026, 12, 6, 1), settings))  # Still Saturday.
        self.assertTrue(schedule.is_recording_time(datetime(2026, 12, 6, 4), settings))

    def test_next_start(self):
        self.assertEqual(schedule.next_start(datetime(2026, 12, 5, 12), hours()), datetime(2026, 12, 5, 19))
        self.assertEqual(schedule.next_start(datetime(2026, 12, 5, 23, 30), hours()), datetime(2026, 12, 6, 19))
        settings = config.defaults()
        settings["days"][5]["mode"] = "off"
        self.assertEqual(schedule.next_start(datetime(2026, 12, 5, 12), settings), datetime(2026, 12, 6, 4))
        for rule in settings["days"]:
            rule["mode"] = "off"
        self.assertIsNone(schedule.next_start(datetime(2026, 12, 5, 12), settings))


class SettingsTests(support.TemporaryHome):
    def test_defaults_match_the_agreed_behaviour(self):
        settings = config.load()
        self.assertEqual(settings["dayStart"], "04:00")
        self.assertEqual(settings["autoDeleteDays"], 0)
        self.assertEqual(settings["idleSeconds"], 300)
        self.assertEqual(settings["excluded"], ["Private Browsing"])
        self.assertTrue(all(rule["mode"] == "all" for rule in settings["days"]))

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


if __name__ == "__main__":
    unittest.main()
