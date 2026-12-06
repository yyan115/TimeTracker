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

    implicitWidth: iconOnly ? Theme.control : implicitContentWidth + leftPadding + rightPadding
    implicitHeight: Theme.control
    leftPadding: iconOnly ? 0 : Math.round(Theme.unit * 0.7)
    rightPadding: leftPadding
    font.pointSize: Theme.size
    hoverEnabled: true
    opacity: enabled ? 1 : 0.45
    Accessible.name: text !== "" ? text : tip

    contentItem: Item {
        implicitWidth: row.implicitWidth
        implicitHeight: row.implicitHeight
        Row {
            id: row
            anchors.centerIn: parent
            spacing: Math.round(Theme.unit * 0.35)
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
        color: control.variant === "primary" ? (control.down ? Qt.darker(Theme.accent, 1.15)
                                                : control.hovered ? Qt.darker(Theme.accent, 1.07) : Theme.accent)
             : control.variant === "ghost" ? (control.down || control.hovered ? Theme.hover : "transparent")
             : (control.down ? Theme.border : control.hovered ? Theme.raised : Theme.surface)
        border.width: control.visualFocus ? 2 : 1
        border.color: control.visualFocus ? Theme.accent
                    : control.variant === "secondary" || control.variant === "danger" ? Theme.strongBorder : "transparent"
    }

    KToolTip {
        text: control.tip
        visible: control.tip !== "" && control.hovered
    }
}
