import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "kit"
import "../logic"

// A dashboard: a navigation rail beside pages made of cards.
ApplicationWindow {
    id: window
    objectName: "window"
    width: 960
    height: 680
    // Wide enough for the side bar and a page at the text size in use, and never wider than the screen.
    minimumWidth: Math.min(Math.max(720, Math.round(Theme.unit * 36)), Screen.desktopAvailableWidth)
    // Never lower than the side bar needs, which grows with the text size.
    minimumHeight: Math.max(480, side.minimumNeeded)
    visible: true
    title: Qt.application.displayName
    color: Theme.page
    font.pointSize: appearance.fontSize

    property string page: "now"
    property int ticks: 0

    NowLogic { id: nowLogic }
    HistoryLogic { id: historyLogic }
    SettingsLogic {
        id: settingsLogic
        active: window.page === "settings" && window.visibility !== Window.Hidden
    }

    function show(name) {
        page = name;
        if (name === "now") {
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
            historyLogic.periodKey = key;
            historyLogic.periodLabel = label;
            historyLogic.message = "";
            show("history");
        }
    }

    Component.onCompleted: {
        historyLogic.showPeriods();
        show("now");
    }

    Timer {
        interval: 1000
        running: window.visible
        repeat: true
        onTriggered: {
            window.ticks += 1;
            nowLogic.refreshStatus();
            if (window.page === "now") {
                nowLogic.refreshWindows();
                if (window.ticks % 5 === 0) {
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
            // Wide enough for its words, and never more than a third of the window.
            Layout.preferredWidth: Math.min(Math.round(Theme.unit * 11.5), Math.round(window.width * 0.33))
            Layout.fillHeight: true
            page: window.page
            logic: nowLogic
            history: historyLogic
            onChosen: function (name) { window.show(name); }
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

    RangeDialog {
        id: rangeDialog
        onChosen: function (key, label) { window.showPeriod(key, label); }
    }
}
