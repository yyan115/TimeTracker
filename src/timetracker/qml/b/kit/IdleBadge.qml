import QtQuick

// Marks time without mouse or keyboard input.
Rectangle {
    property string text: "Idle"

    implicitWidth: label.implicitWidth + Math.round(Theme.unit * 0.7)
    implicitHeight: label.implicitHeight
    radius: height / 2
    color: Theme.warnSoft

    KText {
        id: label
        anchors.centerIn: parent
        text: parent.text
        color: Theme.warn
        font.pointSize: Theme.size * 0.9
    }
}
