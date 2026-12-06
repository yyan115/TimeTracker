# Layouts

The window has three layouts. Only the dashboard is offered. The other two are
complete and tested, and are kept for a later release.

| Layout | Key | Look |
|---|---|---|
| Dashboard | `b` | The layout in use. A side bar, a colored strip of the day, a chart of each day and cards |
| KDE style | `a` | A sidebar with the periods in it, cards and settings tabs. It uses the controls and colors of the desktop |
| Compact | `c` | One narrow column with the pages named at the top, a large total and few lines |

## Trying another layout

```sh
activity-log.appimage layout a    # a, b or c. An open window starts again with the layout.
```

The choice is saved as `design` in `~/.config/activity-log/window.json`. The desktop widget
follows it: the dashboard and the KDE style show the same widget, and Compact has its own.

To offer the choice in Settings, under Theme, start the program with
`ACTIVITY_LOG_LAYOUTS=1`. To offer it to everyone, set `OFFER_LAYOUTS` in
`src/activitylog/appearance.py`.

## Where the code is

| Part | Folder |
|---|---|
| Screens of one layout | `src/activitylog/qml/a`, `b`, `c` |
| State and actions of the pages, shared | `src/activitylog/qml/logic` |
| Navigation of the tests for one layout | `tests/e2e/designs/a.py`, `b.py`, `c.py` |

`AL_DESIGN=a` selects the layout under test. The window test shows the choice in Settings when
`AL_LAYOUTS=1`.
