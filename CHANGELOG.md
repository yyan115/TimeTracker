# Changelog

All notable changes to Time Tracker are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-07

### Added

- A recorder that saves the app, the window title and the other open apps, with the time each was in front. Records are one CSV file per day in `~/.local/share/time-tracker/`.
- A window with Today, History and Settings. Today shows the window in front, the day as a colored bar and the apps used. History lists Today, Yesterday, Last 7 days, a custom range, months and days, with a chart, totals per app and title, a timeline, search, export and delete.
- Active, idle and away time. Time without input counts as idle after a set time, and as away after a longer one. Away time is credited to no app and shown apart.
- A selection on the day bar. Dragging across it offers Zoom in, I was here and I was away. Marks are kept in `marks.csv` beside the records, and a right click removes one.
- A desktop widget for Plasma with the recording state, the top apps, Pause and Open.
- Recording hours for each weekday, the start of the day, reminders for an app or a title, automatic deletion of old records, excluded titles and a private windows switch for Firefox and Zen.
- Light and dark themes and text size from 70% to 200%.
- A recorder that cannot open network connections. A kernel filter allows local sockets only.
- One AppImage that uses the system's Python 3 and PySide6.
