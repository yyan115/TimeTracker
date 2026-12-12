import QtQuick
import QtQuick.Templates as T

T.MenuSeparator {
    implicitWidth: 100
    implicitHeight: 9
    contentItem: Item {
        Rectangle {
            anchors.centerIn: parent
            width: parent.width
            height: 1
            color: Theme.border
        }
    }
}
