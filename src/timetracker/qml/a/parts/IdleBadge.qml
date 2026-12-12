import QtQuick
import QtQuick.Controls
import org.kde.kirigami as Kirigami

// Marks time without mouse or keyboard input.
Rectangle {
    property string text: "Idle"

    implicitWidth: label.implicitWidth + Kirigami.Units.smallSpacing * 3
    implicitHeight: label.implicitHeight
    radius: height / 2
    color: Qt.alpha(Kirigami.Theme.neutralTextColor, 0.2)

    Label {
        id: label
        anchors.centerIn: parent
        text: parent.text
    }
}
