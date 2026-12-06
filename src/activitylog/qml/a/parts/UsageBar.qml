import QtQuick
import org.kde.kirigami as Kirigami

// Time of one row compared with the longest row.
Item {
    property real share: 0

    implicitHeight: appearance.unit * 0.45

    Rectangle {
        height: parent.height
        width: parent.share > 0 ? Math.max(height, parent.width * parent.share) : 0
        radius: height / 2
        color: Kirigami.Theme.highlightColor
    }
}
