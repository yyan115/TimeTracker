import QtQuick

// The icon of an app. An app without one that can be drawn has its first letter
// on a color of its own.
Item {
    id: tile

    // A theme name, a file path, or "tile:N" for the letter on color N.
    property string icon: ""
    property string app: ""
    property int size: Math.round(Theme.unit * 1.2)
    // The letter's tile and letter as shares of the size.
    readonly property real tileMargin: 0.06
    readonly property real cornerShare: 0.24
    readonly property real letterShare: 0.55
    readonly property int smallestLetter: 8
    readonly property int pixels: Math.round(size * Screen.devicePixelRatio)
    readonly property int shade: icon.indexOf("tile:") === 0 ? Number(icon.substring(5)) : -1
    readonly property bool lettered: app !== "" && (icon === "" || shade >= 0 || picture.status === Image.Error)

    implicitWidth: size
    implicitHeight: size

    Image {
        id: picture
        anchors.fill: parent
        visible: !tile.lettered
        source: tile.icon === "" || tile.shade >= 0 ? "" : "image://icon/" + tile.icon
        sourceSize: Qt.size(tile.pixels, tile.pixels)
    }
    Rectangle {
        objectName: "letterTile"
        readonly property int shade: tile.shade
        readonly property string app: tile.app
        anchors.fill: parent
        anchors.margins: Math.round(tile.size * tile.tileMargin)
        visible: tile.lettered
        radius: width * tile.cornerShare
        color: Theme.seriesColor(tile.shade)

        Text {
            property bool decorative: true
            anchors.centerIn: parent
            text: tile.app.charAt(0).toUpperCase()
            color: Theme.inkOn(parent.color)
            font.pixelSize: Math.max(tile.smallestLetter, Math.round(tile.size * tile.letterShare))
            font.bold: true
            textFormat: Text.PlainText
        }
    }
}
