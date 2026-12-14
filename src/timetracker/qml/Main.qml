import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "kit"
import "logic"

// A dashboard: a navigation rail beside pages made of cards.
ApplicationWindow {
    id: window
    objectName: "window"

    // Given by the program when the window is made.
    required property var backend
    required property var appearance

    // Wide enough for the side bar and a page at the text size in use, and never wider than the screen.
    readonly property int smallestWidth: Math.min(Math.round(Theme.unit * 50), Screen.desktopAvailableWidth)
    readonly property int smallestHeight: 480
    // The state is read every second, and the day's totals every few seconds.
    readonly property int refreshMilliseconds: 1000
    readonly property int ticksPerDayRefresh: 5
    property string page: "now"
    property int ticks: 0

    width: 960
    height: 680
    minimumWidth: smallestWidth
    // Never lower than the side bar needs, which grows with the text size.
    minimumHeight: Math.max(smallestHeight, side.minimumNeeded)
    visible: true
    title: Application.displayName
    color: Theme.page
    font.pointSize: appearance.fontSize

    Binding {
        target: Theme
        property: "appearance"
        value: window.appearance
    }

    NowLogic {
        id: nowLogic
        backend: window.backend
    }
    HistoryLogic {
        id: historyLogic
        backend: window.backend
    }
    SettingsLogic {
        id: settingsLogic
        backend: window.backend
        appearance: window.appearance
        active: window.page === "settings" && window.visibility !== Window.Hidden
    }

    // Undo and redo change marks, on the pages that show them. A text field keeps
    // these keys for its own text.
    Shortcut {
        sequences: ["Ctrl+Z"]
        enabled: window.page !== "settings"
        onActivated: (window.page === "now" ? nowLogic : historyLogic).undo()
    }
    Shortcut {
        sequences: ["Ctrl+Shift+Z"]
        enabled: window.page !== "settings"
        onActivated: (window.page === "now" ? nowLogic : historyLogic).redo()
    }

    function showPage(name) {
        page = name;
        if (name === "now") {
            nowLogic.message = "";
            nowLogic.refreshStatus();
            nowLogic.refreshWindows();
            nowLogic.refreshToday();
        } else if (name === "history") {
            historyLogic.reload();
        } else {
            settingsLogic.reload();
        }
    }

    function showPeriod(key, label) {
        if (key === "custom") {
            rangeDialog.open();
            return;
        }
        if (page === "history") {
            historyLogic.select(key, label);
        } else {
            historyLogic.choose(key, label);
            showPage("history");
        }
    }

    Component.onCompleted: {
        historyLogic.showPeriods();
        showPage("now");
    }

    Timer {
        interval: window.refreshMilliseconds
        running: window.visible
        repeat: true
        onTriggered: {
            window.ticks += 1;
            nowLogic.refreshStatus();
            if (window.page === "now") {
                nowLogic.refreshWindows();
                if (window.ticks % window.ticksPerDayRefresh === 0) {
                    nowLogic.refreshToday();
                }
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rail {
            id: side
            // One width, whatever the size of the window.
            Layout.preferredWidth: implicitWidth
            Layout.minimumWidth: implicitWidth
            Layout.fillHeight: true
            page: window.page
            logic: nowLogic
            history: historyLogic
            onChosen: function (name) { window.showPage(name); }
            onPeriodChosen: function (key, label) { window.showPeriod(key, label); }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: ["now", "history", "settings"].indexOf(window.page)

            TodayPage { logic: nowLogic }
            HistoryPage { logic: historyLogic }
            SettingsPage { logic: settingsLogic }
        }
    }

    CalendarDialog {
        id: rangeDialog
        logic: historyLogic
        onChosen: function (key, label) { window.showPeriod(key, label); }
    }
}
