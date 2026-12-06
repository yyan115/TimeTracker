import QtQuick
import QtQuick.Templates as T

T.ToolTip {
    id: tip

    x: parent ? (parent.width - implicitWidth) / 2 : 0
    y: -implicitHeight - 4
    implicitWidth: label.implicitWidth + leftPadding + rightPadding
    implicitHeight: label.implicitHeight + topPadding + bottomPadding
    padding: Math.round(Theme.unit * 0.4)
    margins: 6
    delay: 300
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
