import QtQuick
import QtQuick.Templates as T

T.TextField {
    id: control

    readonly property int usualWidth: Theme.unit * 10

    implicitWidth: usualWidth
    implicitHeight: Theme.control
    leftPadding: Theme.mediumGap
    rightPadding: leftPadding
    font.pointSize: Theme.size
    color: Theme.text
    selectionColor: Theme.accent
    selectedTextColor: Theme.accentText
    placeholderTextColor: Theme.muted
    verticalAlignment: TextInput.AlignVCenter
    selectByMouse: true
    opacity: enabled ? 1 : Theme.disabledOpacity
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
        border.width: control.activeFocus ? Theme.focusBorder : 1
        border.color: control.activeFocus ? Theme.accent : Theme.strongBorder
    }
}
