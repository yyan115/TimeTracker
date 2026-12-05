import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ApplicationWindow {
    id: window
    objectName: "window"
    width: 960
    height: 680
    minimumWidth: 720
    minimumHeight: 480
    visible: true
    title: "Activity Log"
    color: Kirigami.Theme.backgroundColor

    property var recorderStatus: ({ state: "stopped", paused: false, current: null, problem: "" })

    function refreshStatus() {
        recorderStatus = backend.status();
        if (tabs.currentIndex === 0) {
            nowPage.refresh();
        }
    }

    Component.onCompleted: refreshStatus()

    Timer {
        interval: 1000
        running: window.visible
        repeat: true
        onTriggered: window.refreshStatus()
    }

    header: TabBar {
        id: tabs
        objectName: "tabs"
        onCurrentIndexChanged: {
            if (currentIndex === 1) {
                historyPage.reload();
            } else if (currentIndex === 2) {
                settingsPage.reload();
            }
        }
        TabButton { objectName: "tabNow"; text: "Now" }
        TabButton { objectName: "tabHistory"; text: "History" }
        TabButton { objectName: "tabSettings"; text: "Settings" }
    }

    StackLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        currentIndex: tabs.currentIndex

        NowPage {
            id: nowPage
            recorderStatus: window.recorderStatus
            onChanged: window.refreshStatus()
        }
        HistoryPage { id: historyPage }
        SettingsPage { id: settingsPage }
    }
}
