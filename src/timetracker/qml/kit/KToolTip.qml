import QtQuick
import QtQuick.Templates as T

T.ToolTip {
    id: tip

    x: parent ? (parent.width - implicitWidth) / 2 : 0
    y: -implicitHeight - Theme.inset
    implicitWidth: label.implicitWidth + leftPadding + rightPadding
    implicitHeight: label.implicitHeight + topPadding + bottomPadding
    readonly property int waitMilliseconds: 300

    padding: Theme.smallGap
    margins: Theme.popupMargin
    delay: waitMilliseconds
    contentItem: Text {
        id: label
        text: tip.text
        color: Theme.surface
        font.pointSize: Theme.size
        textFormat: Text.PlainText
    }
    background: Rectangle {
        radius: Theme.smallRadius
        color: Theme.text
    }
}
