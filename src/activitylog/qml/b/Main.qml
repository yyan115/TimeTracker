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
    minimumWidth: 720
    minimumHeight: 480
    visible: true
    title: Qt.application.displayName
    color: Theme.page
    font.pointSize: appearance.fontSize

    property string page: "now"
    readonly property bool compact: width < Theme.unit * 44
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

    Component.onCompleted: show("now")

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
            Layout.preferredWidth: window.compact ? Math.round(Theme.unit * 3.6) : Math.round(Theme.unit * 11.5)
            Layout.fillHeight: true
            compact: window.compact
            page: window.page
            logic: nowLogic
            onChosen: function (name) { window.show(name); }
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
}
