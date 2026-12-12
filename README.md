<p align="center">
  <img src="src/timetracker/icon.svg" width="96" alt="Time Tracker icon">
</p>

<h1 align="center">Time Tracker</h1>

<p align="center">A simple, privacy-friendly, open source time tracker for KDE Plasma.</p>

Time Tracker records which apps you use and for how long, so you can see where your time goes and stay accountable. You can set a daily limit for an app or a site such as YouTube, and it notifies you when you reach it. It is light enough to run all day, and everything it records stays on your computer.

<p align="center">
  <img src="docs/screenshots/today.png" width="48%" alt="Today, with the day as a colored bar and the apps used">
  <img src="docs/screenshots/history-day.png" width="48%" alt="A past day with time away and its timeline">
</p>
<p align="center">
  <img src="docs/screenshots/history-week.png" width="48%" alt="The last 7 days, with a chart of the time per day">
  <img src="docs/screenshots/calendar.png" width="48%" alt="The calendar for a custom range of dates">
</p>

## Install

Download `time-tracker.appimage` from the newest release, make it executable and run it. Time Tracker needs KDE Plasma 6 on Wayland, Python 3 with PySide6 (`python3-pyside6` on Fedora) and libseccomp. It is tested on Fedora.

```sh
chmod +x time-tracker.appimage
./time-tracker.appimage
```

Turn on **Launch at login** in Settings to record after every sign-in. **Desktop widget** adds a small widget to the top right of the rightmost screen, and you can move it like any other Plasma widget.

Keep the file in one place, such as `~/AppImages`. If you move it, turn both settings off and on again. To remove Time Tracker, turn both settings off and delete the file.

## Features

**Your day**

- The Today page shows the window in front, the day as a colored bar, the apps you used and your other open windows.
- Time without mouse or keyboard input counts as idle. After an hour it counts as away, and no app gets the credit.
- Hold Ctrl and scroll over the bar to zoom into it. Right-click a block to say that you were here or away.

**History**

- Look at today, yesterday, the last 7 days, a month or any range of dates from a calendar.
- A chart shows each day. A table adds up the time per app and window title, and a timeline lists every entry.
- You can search, export to a CSV file and delete records.

**Reminders and widget**

- A reminder notifies you once a day when an app or a window title has been in front for the time you set.
- The desktop widget shows whether it is recording and your top apps, with buttons to pause and to open the window.

**Your settings**

- You choose the recording hours for each weekday and when a new day starts.
- Words such as `bank` hide matching window titles. Private windows of Firefox and Zen are hidden too. Private windows of Chromium browsers look like any other window, so their titles are saved.
- You can delete old records automatically and choose the theme, text size and 12 or 24-hour times.

Records are one CSV file per day in `~/.local/share/time-tracker/`.

## Build

```sh
./build.sh
```

The AppImage is written to `build/time-tracker.appimage`. The first build downloads the AppImage tools and checks them against fixed checksums. The unit tests run with `python3 -m unittest discover -s tests`.

## Contributing

If you find a bug or have an idea for a feature, please open an issue. Code contributions are not accepted at the moment.

## License

[MIT](LICENSE)
