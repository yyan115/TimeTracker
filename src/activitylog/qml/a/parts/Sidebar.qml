import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Pages and, under History, its periods.
Rectangle {
    id: sidebar

    required property var history
    property string page: "now"
    signal chosen(string name)
    signal periodChosen(string key, string label)

    Kirigami.Theme.colorSet: Kirigami.Theme.View
    Kirigami.Theme.inherit: false
    color: Kirigami.Theme.backgroundColor

    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: Kirigami.Units.smallSpacing
        anchors.bottomMargin: Kirigami.Units.smallSpacing
        spacing: 2

        NavItem {
            objectName: "tabNow"
            Layout.fillWidth: true
            text: "Now"
            iconName: "chronometer"
            selected: sidebar.page === "now"
            onClicked: sidebar.chosen("now")
        }
        NavItem {
            objectName: "tabHistory"
            Layout.fillWidth: true
            text: "History"
            iconName: "view-history"
            onClicked: sidebar.chosen("history")
        }
        ListView {
            id: periodList
            objectName: "periodList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 2
            boundsBehavior: Flickable.StopAtBounds
            model: sidebar.history.periods
            ScrollBar.vertical: ScrollBar { id: periodBar }
            delegate: NavItem {
                required property string key
                required property string label
                required property int level
                // These roles fill the properties the entry already has.
                required expandable
                required expanded
                objectName: "period_" + key
                width: periodList.width - (periodList.contentHeight > periodList.height ? periodBar.width : 0)
                text: label
                depth: level + 1
                selected: sidebar.page === "history" && sidebar.history.periodKey === key
                expandName: "expand_" + key
                onClicked: sidebar.periodChosen(key, label)
                onExpandRequested: sidebar.history.toggle(key)
            }
        }
        Kirigami.Separator { Layout.fillWidth: true }
        NavItem {
            objectName: "tabSettings"
            Layout.fillWidth: true
            text: "Settings"
            iconName: "configure"
            selected: sidebar.page === "settings"
            onClicked: sidebar.chosen("settings")
        }
    }
}
