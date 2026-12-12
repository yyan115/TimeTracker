"""How times of day and window titles are shown."""
from datetime import datetime
import unittest

import support  # noqa: F401  Makes the package importable.
from timetracker import clock, config, titles


class ClockTests(unittest.TestCase):
    def test_both_formats(self):
        evening, night = datetime(2026, 12, 5, 21, 5, 9), datetime(2026, 12, 5, 0, 30)
        self.assertEqual((clock.text(evening, False), clock.text(evening, True)), ("21:05", "9:05 PM"))
        self.assertEqual((clock.text(night, False), clock.text(night, True)), ("00:30", "12:30 AM"))
        self.assertEqual(clock.text(evening, True, seconds=True), "9:05:09 PM")

    def test_a_saved_value_fills_a_field_and_its_period(self):
        self.assertEqual(clock.parts("04:00", True), ("4:00", "AM"))
        self.assertEqual(clock.parts("12:00", True), ("12:00", "PM"))
        self.assertEqual(clock.parts("00:15", True), ("12:15", "AM"))
        self.assertEqual(clock.parts("21:05", False), ("21:05", ""))

    def test_typed_times_become_saved_values(self):
        self.assertEqual(clock.parse("9"), "09:00")
        self.assertEqual(clock.parse("0915"), "09:15")
        self.assertEqual(clock.parse(" 21.05 "), "21:05")
        self.assertEqual(clock.parse("12:00", "AM"), "00:00")
        self.assertEqual(clock.parse("12:00", "PM"), "12:00")
        self.assertEqual(clock.parse("9:30", "PM"), "21:30")

    def test_times_that_do_not_exist_are_refused(self):
        for typed, period in (("24:00", ""), ("9:60", ""), ("13:00", "PM"), ("0:00", "AM"), ("noon", ""), ("", "")):
            self.assertIsNone(clock.parse(typed, period), (typed, period))

    def test_the_choice_overrides_the_desktop(self):
        self.assertTrue(clock.twelve("12"))
        self.assertFalse(clock.twelve("24"))
        self.assertEqual(clock.twelve("system"), clock.system_uses_12_hours())

    def test_only_known_choices_are_saved(self):
        self.assertEqual(config.sanitize({})["timeFormat"], "system")
        self.assertEqual(config.sanitize({"timeFormat": "12"})["timeFormat"], "12")
        self.assertEqual(config.sanitize({"timeFormat": "13"})["timeFormat"], "system")


class TitleTests(unittest.TestCase):
    def test_the_name_of_the_app_is_left_off_the_end_of_a_title(self):
        for title, app, shown in (
                ("budget.py — household — Kate", "Kate", "budget.py — household"),
                ("~/projects : bash — Konsole", "Konsole", "~/projects : bash"),
                ("Python documentation — Mozilla Firefox", "Firefox", "Python documentation"),
                ("Notes - project - Visual Studio Code", "Visual Studio Code", "Notes - project"),
                ("Konsole", "Konsole", "")):
            self.assertEqual(titles.without_app(title, app), shown, title)

    def test_other_endings_stay(self):
        for title, app in (("Space Quest, level 12", "Space Quest"), ("Inbox - Mail", "Firefox"),
                           ("Chapter 2 - The Quest", "Space Quest"), ("", "Kate")):
            self.assertEqual(titles.without_app(title, app), title)


if __name__ == "__main__":
    unittest.main()
