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
    font.pointSize: appearance.fontSize

    property var recorderStatus: ({ state: "stopped", paused: false, current: null, problem: "" })

    function refreshStatus() {
        recorderStatus = backend.status();
        if (tabs.currentIndex === 0) {
            nowPage.refresh();
        }
    }

    // Some native style items keep their old drawing after the text size or
    // the colors change, so each is told to draw again.
    function redraw(item) {
        if (typeof item.updateItem === "function") {
            item.updateSizeHint();
            item.updateItem();
        }
        for (var i = 0; i < item.children.length; i++) {
            redraw(item.children[i]);
        }
    }

    Connections {
        target: appearance
        function onChanged() {
            Qt.callLater(window.redraw, window.contentItem.parent);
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
        TabButton { objectName: "tabNow"; text: "Now"; implicitHeight: appearance.unit * 1.7 }
        TabButton { objectName: "tabHistory"; text: "History"; implicitHeight: appearance.unit * 1.7 }
        TabButton { objectName: "tabSettings"; text: "Settings"; implicitHeight: appearance.unit * 1.7 }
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
