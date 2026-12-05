import QtQuick
import QtQuick.Templates as T

T.SpinBox {
    id: control

    implicitWidth: Theme.unit * 6
    implicitHeight: Theme.control
    leftPadding: down.indicator.width
    rightPadding: up.indicator.width
    font.pointSize: Theme.size
    validator: IntValidator {
        bottom: control.from
        top: control.to
    }

    contentItem: TextInput {
        text: control.displayText
        color: Theme.text
        selectionColor: Theme.accent
        selectedTextColor: Theme.accentText
        font: control.font
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        readOnly: !control.editable
        validator: control.validator
        inputMethodHints: Qt.ImhDigitsOnly
        selectByMouse: true
    }
    down.indicator: Rectangle {
        x: 1
        y: 1
        width: Math.round(Theme.unit * 1.4)
        height: control.height - 2
        radius: Theme.smallRadius
        color: control.down.pressed ? Theme.border : control.down.hovered ? Theme.raised : "transparent"
        KIcon {
            anchors.centerIn: parent
            width: Math.round(Theme.unit * 0.8)
            height: width
            name: "list-remove"
            color: Theme.muted
        }
    }
    up.indicator: Rectangle {
        x: control.width - width - 1
        y: 1
        width: Math.round(Theme.unit * 1.4)
        height: control.height - 2
        radius: Theme.smallRadius
        color: control.up.pressed ? Theme.border : control.up.hovered ? Theme.raised : "transparent"
        KIcon {
            anchors.centerIn: parent
            width: Math.round(Theme.unit * 0.8)
            height: width
            name: "list-add"
            color: Theme.muted
        }
    }
    background: Rectangle {
        radius: Theme.smallRadius
        color: Theme.surface
        border.width: control.activeFocus ? 2 : 1
        border.color: control.activeFocus ? Theme.accent : Theme.strongBorder
    }
}
