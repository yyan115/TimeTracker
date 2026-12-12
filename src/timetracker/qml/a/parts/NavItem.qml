import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// One entry of the sidebar.
ItemDelegate {
    id: item

    property string iconName: ""
    property int depth: 0
    property bool selected: false
    property bool expandable: false
    property bool expanded: false
    property string expandName: ""
    signal expandRequested()

    readonly property int unit: appearance.unit

    highlighted: selected
    implicitHeight: Math.round(unit * 1.9)
    leftPadding: Kirigami.Units.largeSpacing + depth * Math.round(unit * 1.4)
    rightPadding: Kirigami.Units.smallSpacing
    topPadding: 0
    bottomPadding: 0

    background: Item {
        Rectangle {
            anchors.fill: parent
            anchors.leftMargin: Kirigami.Units.smallSpacing
            anchors.rightMargin: Kirigami.Units.smallSpacing
            radius: Kirigami.Units.cornerRadius
            color: item.selected ? Qt.alpha(Kirigami.Theme.highlightColor, 0.22)
                 : item.hovered ? Qt.alpha(Kirigami.Theme.textColor, 0.07) : "transparent"
            border.color: item.selected || item.visualFocus ? Kirigami.Theme.highlightColor : "transparent"
        }
    }

    contentItem: RowLayout {
        spacing: Kirigami.Units.largeSpacing
        Kirigami.Icon {
            visible: item.iconName !== ""
            source: item.iconName
            implicitWidth: item.unit
            implicitHeight: item.unit
        }
        Label {
            property bool elidable: true
            horizontalAlignment: Text.AlignLeft
            Layout.fillWidth: true
            text: item.text
            elide: Text.ElideRight
            color: Kirigami.Theme.textColor
        }
        ToolButton {
            objectName: item.expandName
            visible: item.expandable
            implicitWidth: Math.round(item.unit * 1.5)
            implicitHeight: implicitWidth
            icon.name: item.expanded ? "arrow-down" : "arrow-right"
            icon.width: item.unit
            icon.height: item.unit
            Accessible.name: item.expanded ? "Hide days" : "Show days"
            onClicked: item.expandRequested()
        }
    }
}
