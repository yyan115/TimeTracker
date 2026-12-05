# Activity Log

A record of the windows used on a KDE Plasma 6 (Wayland) desktop, kept on this
computer only. It is delivered as one AppImage.

## Use

Run `activity-log.appimage`. The window has three tabs.

| Tab | Contents |
|---|---|
| Now | Focused window, other open windows, Pause |
| History | Today, Yesterday, Last 7 days, months and days, with search, totals, timeline, export and delete |
| Settings | Start with PC, Desktop widget, theme, text size, recording hours, day start, idle limit, auto-delete, reminders, excluded titles, data location |

In History, expand an app to see the time of each title. To delete one entry,
point at it in the timeline and choose the delete button, or right-click it.
Exported files are named after the dates they cover.

Text size changes with Ctrl + scroll, Ctrl + plus and Ctrl + minus. Ctrl + 0
restores it. Theme and text size apply to the window. The widget follows the
desktop.

A reminder names an app or a title word and a number of minutes. One
notification appears each day when that time is passed. Idle time counts.

Both fields for Excluded titles and Reminders offer apps and titles from the last
30 days, and show what a word matches before it is added. Each excluded entry
shows **In use now** while an open window matches it, and otherwise when it last
did. A right-click on a History entry can exclude its app or title.

The recorder keeps running after the window is closed.

To remove the program, turn off **Start with PC** and **Desktop widget**, then
delete the AppImage. Records and settings stay.

## Records

`~/.local/share/activity-log/YYYY-MM-DD.csv`, one file per day.

| Column | Meaning |
|---|---|
| Start, End | Local time, to the second |
| Seconds | Duration |
| App | Application name |
| Title | Window title, empty for excluded windows |
| Also open | Other applications with an open window |
| Input | `No` for idle time: no mouse or keyboard input for the idle limit (5 minutes by default) |

A day starts at 04:00 by default. Settings are in
`~/.config/activity-log/settings.json`, and theme and text size in `window.json`
beside it.

## Privacy

- The recorder cannot open network connections. A kernel filter (seccomp)
  allows local sockets only, and the recorder refuses to start without it.
- Records are readable by their owner only.
- Titles containing an excluded phrase are not saved. The default phrase is
  `Private Browsing`.
- Titles are saved as shown by each window. They can include private text such
  as search terms or message subjects.

## Limits

- Only the visible tab of each window is seen.
- Private windows of Brave, Vivaldi and Chromium are not detected, because they
  look the same as normal windows. Their titles are saved. Firefox and Zen write
  "Private Browsing" in the title, so the default exclusion covers them.
- Game controller input may not count as input.
- The AppImage uses the system's Python 3 and PySide6.

## Design

| Part | File | Task |
|---|---|---|
| Window reporter | `kwin/windows.js` | Runs in KWin and sends the window list on each change |
| Recorder | `recorder.py`, `engine.py`, `store.py` | The only writer of records |
| Window | `app.py`, `appearance.py`, `qml/` | Reads records and sends requests to the recorder |
| Reminders | `reminders.py` | Decides which limits are passed. The recorder sends them with `notify-send` |
| Choices | `suggestions.py` | Apps and titles offered for exclusions and reminders |
| Widget | `widget/` | Reads the recorder's status file |
| Switches | `integration.py` | Autostart entry, menu entry and widget placement |

## Development

```sh
./build.sh                                              # build/activity-log.appimage
python3 -m unittest discover -s tests -t tests          # unit tests
python3 tests/e2e/session.py tests/e2e/record.py        # recording
python3 tests/e2e/session.py tests/e2e/apps.py --no-lockscreen
python3 tests/e2e/session.py tests/e2e/ui.py            # AL_THEME=dark for dark
python3 tests/e2e/session.py tests/e2e/widget.py --outputs 3
python3 tests/e2e/session.py tests/e2e/system.py --xwayland
python3 tests/e2e/session.py tests/e2e/scripts.py
```

The end-to-end tests use the built AppImage inside a hidden KDE desktop with its
own home folder, session bus and system bus.
