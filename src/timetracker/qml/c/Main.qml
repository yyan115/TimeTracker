import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "kit"
import "../logic"

// One quiet column, with the pages named at the top.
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

    header: TopBar {
        logic: nowLogic
        page: window.page
        onChosen: function (name) { window.show(name); }
    }

    StackLayout {
        anchors.fill: parent
        currentIndex: ["now", "history", "settings"].indexOf(window.page)

        TodayPage { logic: nowLogic }
        HistoryPage { logic: historyLogic }
        SettingsPage { logic: settingsLogic }
    }
}
