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

Time Tracker requires KDE Plasma 6 with Wayland. Download the Flatpak or the AppImage from the [releases page](https://github.com/yyan115/TimeTracker/releases) and open it.

Turn on **Launch at login** in Settings to record after every sign-in. **Desktop widget** adds a small widget to the top right of the rightmost screen, and you can move it like any other Plasma widget afterwards.

## Features

- Track the time you spend in each active window
- Look back at your history to see which apps you used on any day and for how long
- Set daily time limits for apps and websites and get notified when you reach them
- Export your history as an easy to read spreadsheet
- Add a small widget to your desktop to see your time for today without opening the app

## Build

```sh
./build.sh
```

The AppImage is written to `build/time-tracker.appimage`. The first build downloads Python, Qt and the AppImage tools at fixed versions and checks them against fixed checksums. The Flatpak is written to `build/time-tracker.flatpak` and uses KDE's runtime from Flathub.

`tests/run.py` builds both and runs every test in a hidden desktop of its own, which needs a KDE Plasma system and Flatpak, and takes about an hour and a half. `tests/run.py unit` runs the unit tests alone.

## Contributing

If you find a bug or have an idea for a feature, please open an issue. Code contributions are not accepted.

## License

[MIT](LICENSE)
