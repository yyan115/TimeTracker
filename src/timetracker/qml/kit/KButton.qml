import QtQuick
import QtQuick.Templates as T

T.Button {
    id: control

    // "primary", "secondary", "ghost" or "danger".
    property string variant: "secondary"
    property string glyph: ""
    property string tip: ""
    readonly property bool iconOnly: display === T.AbstractButton.IconOnly
    readonly property color ink: variant === "primary" ? Theme.accentText : variant === "danger" ? Theme.bad : Theme.text
    // How much darker the accent is drawn under the pointer and while pressed.
    readonly property real hoverShade: 1.07
    readonly property real pressShade: 1.15

    implicitWidth: iconOnly ? Theme.control : implicitContentWidth + leftPadding + rightPadding
    implicitHeight: Theme.control
    leftPadding: iconOnly ? 0 : Theme.gap
    rightPadding: leftPadding
    font.pointSize: Theme.size
    hoverEnabled: true
    opacity: enabled ? 1 : Theme.disabledOpacity
    Accessible.name: text !== "" ? text : tip

    contentItem: Item {
        implicitWidth: row.implicitWidth
        implicitHeight: row.implicitHeight
        Row {
            id: row
            anchors.centerIn: parent
            spacing: Theme.smallGap
            KIcon {
                visible: control.glyph !== ""
                anchors.verticalCenter: parent.verticalCenter
                name: control.glyph
                color: control.ink
            }
            Text {
                visible: !control.iconOnly && text !== ""
                anchors.verticalCenter: parent.verticalCenter
                text: control.text
                color: control.ink
                font: control.font
                textFormat: Text.PlainText
            }
        }
    }
    background: Rectangle {
        radius: Theme.smallRadius
        color: control.variant === "primary" ? (control.down ? Qt.darker(Theme.accent, control.pressShade)
                                                : control.hovered ? Qt.darker(Theme.accent, control.hoverShade)
                                                : Theme.accent)
             : control.variant === "ghost" ? (control.down || control.hovered ? Theme.hover : "transparent")
             : (control.down ? Theme.border : control.hovered ? Theme.raised : Theme.surface)
        border.width: control.visualFocus ? Theme.focusBorder : 1
        border.color: control.visualFocus ? Theme.accent
                    : control.variant === "secondary" || control.variant === "danger" ? Theme.strongBorder : "transparent"
    }

    KToolTip {
        text: control.tip
        visible: control.tip !== "" && control.hovered
    }
}
