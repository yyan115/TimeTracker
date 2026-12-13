import QtQuick
import QtQuick.Templates as T

T.MenuItem {
    id: item

    property string glyph: ""

    readonly property int usualWidth: Theme.unit * 12

    implicitWidth: usualWidth
    implicitHeight: Theme.control
    leftPadding: Theme.mediumGap
    rightPadding: leftPadding
    font.pointSize: Theme.size
    opacity: enabled ? 1 : Theme.disabledOpacity

    contentItem: Row {
        spacing: Theme.mediumGap
        KIcon {
            anchors.verticalCenter: parent.verticalCenter
            name: item.glyph
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: item.text
            color: Theme.text
            font: item.font
        }
    }
    background: Rectangle {
        radius: Theme.smallRadius - 2
        color: item.highlighted ? Theme.accentSoft : "transparent"
    }
}
