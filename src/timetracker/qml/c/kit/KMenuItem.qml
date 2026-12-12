import QtQuick
import QtQuick.Templates as T

T.MenuItem {
    id: item

    property string glyph: ""

    implicitWidth: Theme.unit * 12
    implicitHeight: Theme.control
    leftPadding: Math.round(Theme.unit * 0.5)
    rightPadding: leftPadding
    font.pointSize: Theme.size
    opacity: enabled ? 1 : 0.45

    contentItem: Row {
        spacing: Math.round(Theme.unit * 0.5)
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
