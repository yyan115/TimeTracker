import QtQuick
import QtQuick.Templates as T

T.Switch {
    id: control

    implicitWidth: indicator.width + (text !== "" ? spacing + label.implicitWidth : 0)
    implicitHeight: Theme.control
    spacing: Math.round(Theme.unit * 0.6)
    font.pointSize: Theme.size
    opacity: enabled ? 1 : 0.45

    indicator: Rectangle {
        implicitWidth: Math.round(Theme.unit * 2.2)
        implicitHeight: Math.round(Theme.unit * 1.2)
        y: Math.round((control.height - height) / 2)
        radius: height / 2
        color: control.checked ? Theme.accent : Theme.raised
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? Theme.text : control.checked ? Theme.accent : Theme.muted

        Rectangle {
            width: parent.height - 6
            height: width
            radius: width / 2
            y: 3
            x: control.checked ? parent.width - width - 3 : 3
            color: control.checked ? Theme.accentText : Theme.muted
            Behavior on x { NumberAnimation { duration: 90 } }
        }
    }
    contentItem: Text {
        id: label
        visible: control.text !== ""
        leftPadding: control.indicator.width + control.spacing
        verticalAlignment: Text.AlignVCenter
        text: control.text
        color: Theme.text
        font: control.font
    }
}
