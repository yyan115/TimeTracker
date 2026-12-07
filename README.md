<p align="center">
  <img src="src/activitylog/icon.svg" width="96" alt="Activity Log icon">
</p>

<h1 align="center">Activity Log</h1>

<p align="center">A private record of the windows you use on a KDE Plasma desktop.</p>

Activity Log saves which app and window title were in front, for how long, and which other apps were open. Everything stays on your computer. The recorder cannot open network connections, and there is no account, analytics or browser extension.

<p align="center">
  <img src="docs/screenshots/today.png" width="48%" alt="Today, with the day as a colored bar and the apps used">
  <img src="docs/screenshots/history-day.png" width="48%" alt="A day with time away outlined and a range marked as present">
</p>
<p align="center">
  <img src="docs/screenshots/history-week.png" width="48%" alt="Last 7 days, with a chart of the time per day">
  <img src="docs/screenshots/settings.png" width="48%" alt="Settings, with the recording hours of each weekday">
</p>

## Install

Activity Log needs KDE Plasma 6 on Wayland, Python 3 with PySide6 (on Fedora, `python3-pyside6`) and libseccomp. It is tested on Fedora.

Download `activity-log.appimage` from the newest release, make it executable and run it:

```sh
chmod +x activity-log.appimage
./activity-log.appimage
```

The recorder starts with the window and keeps running after the window is closed. To record after every sign-in, turn on **Launch at login** in Settings. **Desktop widget** adds a small status widget to the top right of the rightmost screen. It is an ordinary Plasma widget, so it can be moved afterwards.

Keep the AppImage in one place, such as `~/AppImages`. The login entry and the menu entry remember where it was. If you move the file, turn both settings off and on again.

To remove the program, turn off **Launch at login** and **Desktop widget**, then delete the AppImage. Records and settings stay.

## Use

| Page | Contents |
|---|---|
| Today | The window in front, the day as a colored bar with the total, idle and away time, the apps used today and other open windows |
| History | Today, Yesterday, Last 7 days, a custom range, months and days. A chart of the days, the apps with their titles and the timeline, with search, export and delete |
| Settings | General, recording hours, reminders, data and privacy |

**Idle and away time.** Time without mouse or keyboard input counts as idle after 5 minutes. It stays credited to the app and is shown faded. Time without input for an hour or more counts as away. It is credited to no app, and it is outlined on the day bar and shown apart in the totals. **Mark as idle after** and **Mark as away after** change both limits.

**Marks and zoom.** Drag across the day bar to select a time range. **Zoom in** shows that range, and **Whole day** or a double click goes back. **I was here** counts the range as active time, for example a lesson or a call without any typing. **I was away** takes the range out of the totals. Marks sit under the bar, and a right click removes one.

**History.** A column of the chart opens its day. Expand an app to see the time of each title. A handle under the chart gives the lists more room. **Custom range** takes two dates written as YYYY-MM-DD. To delete one entry, right-click it in the timeline. Exported files are named after the dates they cover and have a State column with Active, Idle or Away.

**Reminders.** A reminder names an app or a word in a window title and a number of minutes. A notification appears once a day when that app or title has been in front for that time. Idle time counts and time away does not.

**Excluded titles.** A window with one of these words in its title or app name is recorded by app name only. The field offers apps and titles from the last 30 days and shows what a word matches before it is added. **Private windows** is a switch for Firefox and Zen, which write "Private Browsing" in the title of a private window.

Text size changes with Ctrl + scroll, Ctrl + plus and Ctrl + minus. Ctrl + 0 restores it.

## Records

`~/.local/share/activity-log/YYYY-MM-DD.csv`, one file per day.

| Column | Meaning |
|---|---|
| Start, End | Local time, to the second |
| Seconds | Duration |
| App | Application name |
| Title | Window title, empty for excluded windows |
| Also open | Other applications with an open window |
| Input | `No` when there was no mouse or keyboard input |

A day starts at 04:00 by default. The marks you set are in `marks.csv` in the same folder. Settings are in `~/.config/activity-log/settings.json`. Beside it, `window.json` holds theme and text size, and `colors.json` the chart color of each app.

## Privacy

- The recorder cannot open network connections. A kernel filter (seccomp) allows local sockets only, and the recorder refuses to start without it.
- Records, marks and exports are readable by their owner only.
- Titles containing an excluded phrase are not saved. The default phrase is `Private Browsing`.
- Titles are saved as shown by each window. They can include private text such as search terms or message subjects.

## Limits

- Only the visible tab of each window is seen.
- Private windows of Brave, Vivaldi and Chromium are not detected, because they look the same as normal windows. Their titles are saved.
- Game controller input may not count as input.
- A lesson or a call without input looks idle, and after an hour it looks away. Mark the time as present to count it.
- Times are saved as local time without an offset. In a place with daylight saving time, the repeated hour in autumn can be misplaced.

## Design

| Part | File | Task |
|---|---|---|
| Window reporter | `kwin/windows.js` | Runs in KWin and sends the window list on each change |
| Recorder | `recorder.py`, `engine.py`, `store.py` | The only writer of records |
| States | `states.py`, `marks.py` | Work out active, idle and away time and apply the marks |
| Window | `app.py`, `appearance.py`, `qml/` | Reads records and sends requests to the recorder |
| Page logic | `qml/logic/` | State and actions of the pages |
| Reminders | `reminders.py` | Decides which limits are passed. The recorder sends them with `notify-send` |
| Widget | `widget/` | Reads the recorder's status file |
| Switches | `integration.py` | Autostart entry, menu entry and widget placement |

The window has three layouts, `qml/a`, `qml/b` and `qml/c`. The dashboard, `b`, is the one in use.

## Development

```sh
./build.sh                                              # build/activity-log.appimage
python3 -m unittest discover -s tests -t tests          # unit tests
./tests/run-all.sh                                      # build and every test, about an hour
python3 tests/e2e/session.py tests/e2e/ui.py            # the window, in a hidden desktop
python3 tests/e2e/session.py tests/e2e/widget.py --outputs 3
python3 tests/e2e/session.py tests/e2e/layout.py --width 3440 --height 1920 --timeout 1800
python3 tests/e2e/session.py tests/e2e/screenshots.py --width 1920 --height 1200
```

The end-to-end tests use the built AppImage inside a hidden KDE desktop with its own home folder, session bus and system bus. `layout.py` measures every screen at five window sizes, three text sizes and both themes.

## License

[Apache-2.0](LICENSE)
