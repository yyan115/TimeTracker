import QtQuick
import QtQuick.Templates as T

T.TextField {
    id: control

    implicitWidth: Theme.unit * 10
    implicitHeight: Theme.control
    leftPadding: Math.round(Theme.unit * 0.65)
    rightPadding: leftPadding
    font.pointSize: Theme.size
    color: Theme.text
    selectionColor: Theme.accent
    selectedTextColor: Theme.accentText
    placeholderTextColor: Theme.muted
    verticalAlignment: TextInput.AlignVCenter
    selectByMouse: true
    opacity: enabled ? 1 : 0.45
    clip: true

    Text {
        x: control.leftPadding
        width: control.width - control.leftPadding - control.rightPadding
        height: control.height
        visible: control.length === 0 && control.preeditText === ""
        text: control.placeholderText
        color: control.placeholderTextColor
        font: control.font
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }

    background: Rectangle {
        radius: Theme.smallRadius
        color: control.readOnly ? Theme.raised : Theme.surface
        border.width: control.activeFocus ? 2 : 1
        border.color: control.activeFocus ? Theme.accent : Theme.strongBorder
    }
}
