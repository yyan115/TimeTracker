import QtQuick
import QtQuick.Controls
import org.kde.kirigami as Kirigami

// The icon of an app, or its first letter where the app has no icon.
Item {
    id: tile

    property string icon: ""
    property string app: ""
    property real size: appearance.unit * 1.2

    implicitWidth: size
    implicitHeight: size

    Kirigami.Icon {
        anchors.fill: parent
        visible: tile.icon !== ""
        source: tile.icon.startsWith("/") ? "file://" + tile.icon : tile.icon
        fallback: "application-x-executable"
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: Math.round(tile.size * 0.06)
        visible: tile.icon === "" && tile.app !== ""
        radius: width * 0.22
        color: Qt.alpha(Kirigami.Theme.textColor, 0.14)

        Label {
            property bool decorative: true
            anchors.centerIn: parent
            text: tile.app.charAt(0).toUpperCase()
            font.pixelSize: Math.max(8, Math.round(tile.size * 0.55))
            font.bold: true
            textFormat: Text.PlainText
        }
    }
}
