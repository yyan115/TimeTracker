# Changelog

All notable changes to Time Tracker are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-13

### Added

- A recorder that saves the app, the window title and the other open apps, with the time each was in front. Records are one CSV file per day in `~/.local/share/time-tracker/`.
- A window with Today, History and Settings. History lists today, yesterday, the last 7 days, months, days and any range of dates from a calendar, with a chart, totals per app and title, a timeline, search, export and delete.
- Active, idle and away time. Time without input counts as idle after a set time and as away after a longer one. Away time is credited to no app.
- A day bar that zooms with Ctrl and the mouse wheel. A right click marks a block or a timeline entry as present or away.
- A desktop widget for Plasma with the recording state, the top apps, Pause and Open.
- Recording hours for each weekday, the start of the day, daily reminders for an app or a title, automatic deletion of old records, excluded titles and hidden private windows for Firefox and Zen.
- Light and dark themes, text size from 70% to 200% and 12 or 24-hour times.
- One AppImage with its own Python and Qt, so that a system update does not affect it.
