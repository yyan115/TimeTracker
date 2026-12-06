import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../logic"
import "parts"

// A sidebar with the pages, like other KDE applications.
ApplicationWindow {
    id: window
    objectName: "window"
    width: 960
    height: 680
    minimumWidth: 720
    minimumHeight: 480
    visible: true
    title: Qt.application.displayName
    color: Kirigami.Theme.backgroundColor
    font.pointSize: appearance.fontSize

    property string page: "now"
    readonly property int unit: appearance.unit
    // The sidebar moves behind a button when it would take too much room.
    readonly property bool compact: width < unit * 44
    property int ticks: 0

    NowLogic { id: nowLogic }
    HistoryLogic { id: historyLogic }
    SettingsLogic {
        id: settingsLogic
        active: window.page === "settings" && window.visibility !== Window.Hidden
    }

    function show(name) {
        page = name;
        drawer.close();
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
        drawer.close();
        if (page === "history") {
            historyLogic.select(key, label);
        } else {
            historyLogic.periodKey = key;
            historyLogic.periodLabel = label;
            historyLogic.message = "";
            show("history");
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

    onCompactChanged: drawer.close()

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

        Sidebar {
            visible: !window.compact
            Layout.preferredWidth: window.unit * 12
            Layout.fillHeight: true
            history: historyLogic
            page: window.page
            onChosen: function (name) { window.show(name); }
            onPeriodChosen: function (key, label) { window.showPeriod(key, label); }
        }
        Kirigami.Separator {
            visible: !window.compact
            Layout.fillHeight: true
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: ["now", "history", "settings"].indexOf(window.page)

            NowPage {
                logic: nowLogic
                compact: window.compact
                onMenuRequested: drawer.open()
            }
            HistoryPage {
                logic: historyLogic
                compact: window.compact
                onMenuRequested: drawer.open()
            }
            SettingsPage {
                logic: settingsLogic
                compact: window.compact
                onMenuRequested: drawer.open()
            }
        }
    }

    Drawer {
        id: drawer
        width: Math.min(window.unit * 13, window.width * 0.8)
        height: window.height
        interactive: window.compact
        padding: 0

        Sidebar {
            anchors.fill: parent
            history: historyLogic
            page: window.page
            onChosen: function (name) { window.show(name); }
            onPeriodChosen: function (key, label) { window.showPeriod(key, label); }
        }
    }
}
