import QtQuick
import QtQuick.Templates as T

T.ScrollBar {
    id: control

    implicitWidth: orientation === Qt.Vertical ? Math.round(Theme.unit * 0.6) : 100
    implicitHeight: orientation === Qt.Horizontal ? Math.round(Theme.unit * 0.6) : 100
    padding: 2
    visible: policy !== T.ScrollBar.AlwaysOff && size < 1.0
    minimumSize: 0.08

    contentItem: Rectangle {
        implicitWidth: 6
        implicitHeight: 6
        radius: Math.min(width, height) / 2
        color: control.pressed || control.hovered ? Theme.muted : Theme.strongBorder
    }
}
