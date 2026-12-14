# Changelog

All notable changes to Time Tracker are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [1.2.0] - 2026-12-15

### Added

- Ctrl+Z undoes a mark or its removal and Ctrl+Shift+Z redoes it.
- From and To in the custom range calendar can be typed, in the order of the system's date format.
- A double click on a month in History shows or hides its days.
- An app without a readable icon has its first letter on a color of its own, which it keeps.

### Changed

- The custom range calendar draws its days lower in a low window.
- Remove mark is red.
- New wording for the Private windows and Excluded apps and titles notes.
- The Add buttons in Settings have the same width and the Private windows setting has more room.

### Fixed

- The Flatpak showed a blank space for an app whose icon it cannot read.
- The custom range calendar reached past a low window.

## [1.1.0] - 2026-12-14

### Added

- Excluded apps and titles can be set to Don't record, which saves nothing for their windows.
- Dragging with the right button on the day bar selects a time range to mark as present or away.
- Idle after can be set to Never.

### Changed

- The day bar zooms in to 30 seconds, and marks are saved to the second.
- Ctrl and the mouse wheel zoom the day bar only. The text size changes with Ctrl and plus, minus or 0.
- The custom range calendar shows From and To dates and has lists for the month and the year.
- Settings uses shorter wording. Launch at login is now Start at login.

### Removed

- Choose times in the menu of the day bar.
- The list of periods beside the calendar.

## [1.0.0] - 2026-12-14

### Added

- A recorder that saves the app, the window title and the other open apps, with the time each was in front. Records are one CSV file per day in `~/.local/share/time-tracker/`.
- A window with Today, History and Settings. History lists today, yesterday, the last 7 days, months, days and any range of dates from a calendar, with a chart, totals per app and title, a timeline, search, export and delete.
- Active, idle and away time. Time without input counts as idle after a set time and as away after a longer one. Away time is credited to no app.
- A day bar that zooms with Ctrl and the mouse wheel. A right click marks a block or a timeline entry as present or away.
- A desktop widget for Plasma with the recording state, the top apps, Pause and Open.
- Recording hours for each weekday, the start of the day, daily reminders for an app or a title, automatic deletion of old records, excluded titles and hidden private windows for Firefox and Zen.
- Light and dark themes, text size from 70% to 200% and 12 or 24-hour times.
- A Flatpak on KDE's runtime and an AppImage with its own Python and Qt.
