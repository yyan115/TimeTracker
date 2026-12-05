# Activity Log

A record of the windows used on a KDE Plasma 6 (Wayland) desktop, kept on this
computer only. It is delivered as one AppImage.

## Use

Run `activity-log.appimage`. The window has three tabs.

| Tab | Contents |
|---|---|
| Now | Focused window, other open windows, Pause |
| History | Today, Yesterday, Last 7 days, months and days, with search, totals, timeline, export and delete |
| Settings | Start with PC, Desktop widget, recording hours, day start, auto-delete, excluded titles, data location |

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
| Input | `No` when there was no mouse or keyboard input for five minutes |

A day starts at 04:00 by default. Settings are in
`~/.config/activity-log/settings.json`.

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
- Game controller input may not count as input.
- The AppImage uses the system's Python 3 and PySide6.

## Design

| Part | File | Task |
|---|---|---|
| Window reporter | `kwin/windows.js` | Runs in KWin and sends the window list on each change |
| Recorder | `recorder.py`, `engine.py`, `store.py` | The only writer of records |
| Window | `app.py`, `qml/` | Reads records and sends requests to the recorder |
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
