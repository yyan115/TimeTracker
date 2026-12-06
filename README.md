# Activity Log

A record of the windows used on a KDE Plasma 6 (Wayland) desktop, kept on this
computer only. It is delivered as one AppImage.

## Use

Run `activity-log.appimage`. The window comes in three layouts. **Settings, Layout**
chooses one, and the window starts again with it. The command
`activity-log.appimage layout a|b|c` does the same. The desktop widget follows the
layout. The pages are the same in all three.

| Page | Contents |
|---|---|
| Today (Now in the KDE style) | Focused time, idle time, longest stretch, apps, the window in front, other open windows, today's apps |
| History | Today, Yesterday, Last 7 days, months and days; a chart of the days; apps and timeline; search, export and delete |
| Settings | General, recording hours, reminders, records, privacy |

| Layout | Look |
|---|---|
| Dashboard (b, the default) | A side bar with the recording state and Pause, large figures, a colored strip of the day, a chart of each day, cards |
| KDE style (a) | A sidebar with the periods in it, cards and settings tabs. It uses the controls and colors of the desktop |
| Compact (c) | One narrow column with the pages named at the top, a large total and few lines |

In the chart of several days, a column opens its day. Point at the day strip to
see the app and its times.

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

**Private windows** is a switch in Settings, on by default. While it is on,
windows with "Private Browsing" in their title are recorded by app name only.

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
`~/.config/activity-log/settings.json`. Beside it, `window.json` holds theme and
text size, and `colors.json` the chart color of each app.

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
| Window | `app.py`, `appearance.py`, `qml/a`, `qml/b`, `qml/c` | Reads records and sends requests to the recorder. One folder of screens for each layout |
| Page logic | `qml/logic/` | State and actions of the pages, shared by the three layouts |
| Icons and colors | `appicons.py`, `appcolors.py` | Icon of each app name, and a lasting chart color |
| Reminders | `reminders.py` | Decides which limits are passed. The recorder sends them with `notify-send` |
| Choices | `suggestions.py` | Apps and titles offered for exclusions and reminders |
| Widget | `widget/` | Reads the recorder's status file |
| Switches | `integration.py` | Autostart entry, menu entry and widget placement |

## Development

```sh
./build.sh                                              # build/activity-log.appimage
./build.sh --preview A                                  # a copy that only opens the window
AL_DESIGN=a python3 tests/e2e/session.py tests/e2e/ui.py  # a, b or c: the layout under test
./tests/run-all.sh                                      # build and every test, about 40 minutes
python3 -m unittest discover -s tests -t tests          # unit tests
python3 tests/e2e/session.py tests/e2e/record.py        # recording
python3 tests/e2e/session.py tests/e2e/apps.py --no-lockscreen
python3 tests/e2e/session.py tests/e2e/ui.py            # AL_THEME=dark for dark
python3 tests/e2e/session.py tests/e2e/widget.py --outputs 3
python3 tests/e2e/session.py tests/e2e/system.py --xwayland
python3 tests/e2e/session.py tests/e2e/scripts.py
python3 tests/e2e/session.py tests/e2e/layout.py --width 3440 --height 1920 --timeout 1800
```

`layout.py` measures every screen at four window sizes, three text sizes and
both themes. `preview.py` checks a preview beside an installed version, and
`gallery.py` and `gallery_widget.py` take the pictures for `packaging/gallery.py`.

The end-to-end tests use the built AppImage inside a hidden KDE desktop with its
own home folder, session bus and system bus.
