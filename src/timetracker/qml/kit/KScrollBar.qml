import QtQuick
import QtQuick.Templates as T

T.ScrollBar {
    id: control

    // The length is set by what the bar belongs to.
    readonly property int length: 100

    implicitWidth: orientation === Qt.Vertical ? Theme.dot : length
    implicitHeight: orientation === Qt.Horizontal ? Theme.dot : length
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
