"""Every control of the window, driven by mouse and keyboard events.

AL_THEME=dark switches the colour scheme. Screenshots go to the output folder.
"""
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import shutil
import sys

from PySide6.QtWidgets import QApplication

THEME = os.environ.get("AL_THEME", "light")
config_home = Path(os.environ["XDG_CONFIG_HOME"])
config_home.mkdir(parents=True, exist_ok=True)
scheme = "BreezeDark" if THEME == "dark" else "BreezeLight"
shutil.copy(f"/usr/share/color-schemes/{scheme}.colors", config_home / "kdeglobals")
qt_application = QApplication(sys.argv[:1])

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from lib import (APPIMAGE, OUT, Pointer, TestWindow, close_window, screenshot, activate, check, client, config, desktop_entry, finish,  # noqa: E402
                 install_appimage, paths, pump, start_recorder, status, stop_recorder, store, today,
                 wait_for, windows)
from activitylog import app as gui, integration  # noqa: E402

os.environ["APPIMAGE"] = str(APPIMAGE)
install_appimage()
for identifier, name in (("test.editor", "Editor"), ("test.game", "Game"), ("test.chat", "Chat"),
                         ("test.browser", "Browser")):
    desktop_entry(identifier, name)


def seed(day, entries, hour=9):
    clock = int(datetime(day.year, day.month, day.day, hour).timestamp())
    rows = []
    for app, title, minutes, also, active in entries:
        rows.append(store.Row(clock, clock + int(minutes * 60), app, title, tuple(also), active))
        clock += int(minutes * 60)
    paths.ensure_private(paths.data_dir())
    store.day_path(paths.data_dir(), day).write_bytes(store.header() + b"".join(store.encode(r) for r in rows))
    return rows


SAMPLE = [
    ("Editor", "Quarterly report.odt — Editor", 42, ["Browser", "Chat"], True),
    ("Browser", "Train times to the airport — Browser", 8, ["Editor", "Chat"], True),
    ("Game", "Space Quest, level 12", 65, ["Chat"], True),
    ("Browser", "How to cook rice — Video — Browser", 34, ["Chat", "Game"], False),
    ("Chat", "# general — Chat", 6, ["Browser", "Game"], True),
    ("Editor", "Quarterly report.odt — Editor", 15, ["Browser"], True),
]
base = today()
seed(base - timedelta(days=1), SAMPLE)
seed(base - timedelta(days=3), SAMPLE[:3])
seed(base - timedelta(days=45), SAMPLE[:2])
old_month = (base - timedelta(days=45))

editor = TestWindow("test.editor", "Quarterly report.odt — Editor")
game = TestWindow("test.game", "Space Quest, level 12")
chat = TestWindow("test.chat", "# general — Chat")
start_recorder()
activate("Quarterly report")
pump(6)
activate("Space Quest")
pump(3)
activate("Quarterly report")
pump(2)

gui.configure(qt_application)
engine, backend = gui.create(qt_application)
window = engine.rootObjects()[0]
window.setWidth(960)
window.setHeight(680)
pump(3)


def items(item=None):
    item = item or window.contentItem()
    yield item
    for child in item.childItems():
        yield from items(child)


def find(name):
    return next((i for i in items() if i.objectName() == name and i.isVisible()), None)


def anywhere(name):
    return next((i for i in items() if i.objectName() == name), None)


def texts():
    return [i.property("text") for i in items() if i.isVisible() and isinstance(i.property("text"), str)]


def click(name_or_item):
    item = find(name_or_item) if isinstance(name_or_item, str) else name_or_item
    assert item is not None, f"{name_or_item} is not visible"
    point = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    pump(0.7)


def press(key, modifier=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(window, key, modifier)
    pump(0.1)


def type_into(name, value, submit=True):
    click(name)
    press(Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    press(Qt.Key.Key_Backspace)
    for character in value:
        QTest.keyClick(window, character)
    pump(0.2)
    if submit:
        press(Qt.Key.Key_Return)
    pump(0.7)


def choose(name, target):
    """Opens a combo box and clicks one of its entries."""
    combo = find(name)
    wanted = combo.property("model")
    wanted = (wanted.toVariant() if hasattr(wanted, "toVariant") else wanted)[target]
    click(combo)
    pump(0.5)
    entries = [i for i in items() if i.isVisible() and i.property("text") == wanted
               and ("MenuItem" in i.metaObject().className() or "ItemDelegate" in i.metaObject().className())]
    if not entries:
        seen = sorted({(i.metaObject().className(), i.property("text")) for i in items()
                       if i.isVisible() and i.property("text") == wanted})
        raise AssertionError(f"no entry {wanted!r} in the list of {name}: {seen}")
    click(entries[-1])
    pump(1)


def shot(name):
    pump(0.8)
    window.grabWindow().save(str(OUT / f"{THEME}-{name}.png"))


def label(name):
    item = find(name)
    return item.property("text") if item else None


timeline = backend.timeline

print("== Now")
check("7 state reads Recording", label("stateLabel") == "Recording", label("stateLabel"))
# The Activity Log window itself has focus once it opens.
check("7 the focused window is shown", label("focusedApp") == "Activity Log", label("focusedApp"))
shown = texts()
check("7 other open windows are listed",
      all(t in shown for t in ("Editor", "Game", "Chat", "Space Quest, level 12")), str(shown)[:300])
shot("now")
click("pauseButton")
check("7 Pause pauses the recorder", status()["paused"] and wait_for(lambda: label("stateLabel") == "Paused", 5))
check("7 the button reads Resume", label("pauseButton") == "Resume")
shot("now-paused")
click("pauseButton")
check("7 Resume resumes", not status()["paused"] and wait_for(lambda: label("stateLabel") == "Recording", 5))

print("== History")
click("tabHistory")
entries = sorted((i for i in items() if i.objectName().startswith("period_")), key=lambda i: i.y())
periods = [i.property("text") for i in entries]
check("7 periods are listed like a browser history",
      periods[:4] == ["Today", "Yesterday", "Last 7 days", "This month"]
      and f"{old_month:%B %Y}" in periods, str(periods))
check("7 today shows the recorded rows", timeline.rowCount() > 0 and label("periodHeading") == "Today",
      f"{timeline.rowCount()} rows")
click("period_yesterday")
check("7 Yesterday shows its rows", timeline.rowCount() == len(SAMPLE), f"{timeline.rowCount()} rows")
check("7 totals include time without input", label("totalLabel") == "Total 2h 50m · No input 34m 00s",
      label("totalLabel"))
shot("history-yesterday")
click("period_week")
today_rows = len([r for r in store.read_day(paths.data_dir(), base) if r.seconds > 0])
check("7 Last 7 days adds the days together", abs(timeline.rowCount() - len(SAMPLE) - 3 - today_rows) <= 1,
      f"{timeline.rowCount()} rows, {today_rows} of them today")
shot("history-week")
month_key = f"month:{old_month:%Y-%m}"
click("period_" + month_key)
check("7 an older month shows its rows",
      timeline.rowCount() == 2 and label("periodHeading") == f"{old_month:%B %Y}", label("periodHeading"))
click("expand_" + month_key)
day_key = f"period_day:{old_month.isoformat()}"
check("7 a month expands into days", find(day_key) is not None)
stray = [i.objectName() for i in items() if i.objectName().startswith("period_") and i.objectName() != "period_" + month_key
         and (i.property("activeFocus") or i.property("highlighted"))]
check("7 opening a month leaves only that month marked", not stray, str(stray))
click(day_key)
check("7 a single day can be opened", timeline.rowCount() == 2)
shot("history-day")
click("expand_" + month_key)
check("7 a month collapses again", find(day_key) is None)

click("period_yesterday")
type_into("searchField", "rice", submit=False)
pump(0.8)
check("7 search filters the timeline and totals",
      timeline.rowCount() == 1 and label("totalLabel").startswith("Total 34m"), f"{timeline.rowCount()} {label('totalLabel')}")
check("7 Delete is disabled during a search", not find("deleteButton").property("enabled"))
shot("history-search")
type_into("searchField", "nothing like this", submit=False)
pump(0.8)
check("7 a search without matches says so", label("emptyLabel") == "No matches")
type_into("searchField", "", submit=False)
pump(0.8)
check("7 clearing the search restores the rows", timeline.rowCount() == len(SAMPLE))

documents = Path.home() / "Documents"
documents.mkdir(exist_ok=True)
target = documents / "activity-yesterday.csv"
before = {w["title"] for w in windows()}
click("exportButton")
dialog = wait_for(lambda: [w for w in windows() if w["title"] not in before], 20)
check("7 Export opens a save dialog", dialog, str([w["title"] for w in windows()]))
pump(1.5)
screenshot(f"{THEME}-history-export-dialog")
Pointer().key(28)  # Enter accepts the suggested name.
wait_for(target.exists, 10)
pump(1)
lines = target.read_text().splitlines() if target.exists() else []
check("7 export writes the period to one CSV file",
      len(lines) == len(SAMPLE) + 1 and lines[0] == "Start,End,Seconds,App,Title,Also open,Input", f"{len(lines)} lines")
check("7 the result of the export is reported", (label("historyMessage") or "").startswith("Exported 6 rows"),
      label("historyMessage"))
window.requestActivate()
pump(1)

yesterday_file = store.day_path(paths.data_dir(), base - timedelta(days=1))
click("deleteButton")
check("7 Delete asks for confirmation", find("confirmDeleteButton") is not None)
shot("history-delete")
click("cancelDeleteButton")
check("7 Cancel keeps the records", yesterday_file.exists())
click("deleteButton")
click("confirmDeleteButton")
check("7 confirming deletes the period", not yesterday_file.exists() and timeline.rowCount() == 0
      and label("emptyLabel") == "No records", label("historyMessage"))
shot("history-empty")

print("== Settings")
click("tabSettings")
shot("settings")
check("7 the data location is shown", find("dataPathField").property("text") == str(paths.data_dir()))
click("startWithPcSwitch")
entry = integration.autostart_file()
check("7 Start with PC adds the autostart entry",
      entry.exists() and f'"{APPIMAGE}" "recorder"' in entry.read_text() and integration.menu_file().exists())
click("startWithPcSwitch")
check("7 Start with PC off removes it", not entry.exists() and not integration.menu_file().exists())
click("widgetSwitch")
check("7 without a Plasma desktop the widget switch reports why and stays off",
      "Plasma" in (label("settingsError") or "") and not find("widgetSwitch").property("checked"),
      label("settingsError"))
integration.widget_dir().exists() and shutil.rmtree(integration.widget_dir())
integration.sync_menu()

click("tabNow")
click("tabSettings")
choose("dayMode_0", 2)
check("7 a weekday can be set to Off", config.load()["days"][0]["mode"] == "off", str(config.load()["days"][0]))
choose("dayMode_0", 1)
check("7 a weekday can be set to hours",
      config.load()["days"][0]["mode"] == "hours" and find("dayFrom_0").property("enabled"))
type_into("dayFrom_0", "19:00")
type_into("dayTo_0", "23:05")
rule = config.load()["days"][0]
check("7 hours are saved", (rule["from"], rule["to"]) == ("19:00", "23:05"), str(rule))
type_into("dayFrom_0", "25:99")
check("7 an invalid time is refused and the field restored",
      config.load()["days"][0]["from"] == "19:00" and find("dayFrom_0").property("text") == "19:00"
      and "HH:MM" in label("settingsError"))
shot("settings-hours")
choose("dayMode_0", 0)
check("7 a weekday returns to All day", config.load()["days"][0]["mode"] == "all")
check("7 other weekdays were not changed", all(d["mode"] == "all" for d in config.load()["days"]))
type_into("dayStartField", "05:30")
check("7 the day start is saved", config.load()["dayStart"] == "05:30")
type_into("dayStartField", "04:00")


def scroll_to_end():
    flickable = anywhere("settingsScroll").property("contentItem")
    flickable.setProperty("contentY", flickable.property("contentHeight") - flickable.height())
    pump(0.5)


scroll_to_end()
old_file = store.day_path(paths.data_dir(), old_month)
choose("autoDeleteCombo", 2)
check("7 turning on auto-delete asks first", find("confirmAutoDeleteButton") is not None and old_file.exists())
shot("settings-auto-delete")
click("confirmAutoDeleteButton")
check("7 confirming applies auto-delete",
      config.load()["autoDeleteDays"] == 30 and wait_for(lambda: not old_file.exists(), 5))
choose("autoDeleteCombo", 0)
check("7 auto-delete can be turned off", config.load()["autoDeleteDays"] == 0)
scroll_to_end()
type_into("excludedField", "diary")
check("7 an excluded title is added", config.load()["excluded"] == ["Private Browsing", "diary"],
      str(config.load()["excluded"]))
scroll_to_end()
shot("settings-bottom")
click("removeExcluded_1")
check("7 an excluded title is removed", config.load()["excluded"] == ["Private Browsing"])
scroll_to_end()
type_into("excludedField", "notes", submit=False)
click("addExcludedButton")
check("7 the Add button adds an entry", "notes" in config.load()["excluded"])
scroll_to_end()
click("removeExcluded_1")
scroll_to_end()
before = {w["title"] for w in windows()}
click("openFolderButton")
opened = wait_for(lambda: [w for w in windows() if w["title"] not in before], 20)
check("7 Open folder opens the data location", opened and "activity-log" in opened[0]["title"],
      str([w["title"] for w in opened or []]))
for item in opened or []:
    close_window(item["title"])

print("== Recorder not running")
window.requestActivate()
click("tabNow")
stop_recorder()
pump(2)
check("7 a stopped recorder is reported", label("stateLabel") == "Recorder not running"
      and find("startButton") is not None and find("pauseButton") is None, label("stateLabel"))
shot("now-stopped")
click("startButton")
check("7 Start recorder starts it", wait_for(client.running, 20) and wait_for(lambda: label("stateLabel") == "Recording", 10))

stop_recorder()
for other in (editor, game, chat):
    other.close()
del engine
finish()
