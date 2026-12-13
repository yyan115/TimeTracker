import QtQuick

// The icon of an app, or its first letter where the app has no icon.
Item {
    id: tile

    property string icon: ""
    property string app: ""
    property int size: Math.round(Theme.unit * 1.2)
    // The letter's tile and letter as shares of the size.
    readonly property real tileMargin: 0.06
    readonly property real cornerShare: 0.24
    readonly property real letterShare: 0.55
    readonly property int smallestLetter: 8
    readonly property int pixels: Math.round(size * Screen.devicePixelRatio)

    implicitWidth: size
    implicitHeight: size

    Image {
        anchors.fill: parent
        visible: tile.icon !== ""
        source: tile.icon === "" ? "" : "image://icon/" + tile.icon
        sourceSize: Qt.size(tile.pixels, tile.pixels)
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: Math.round(tile.size * tile.tileMargin)
        visible: tile.icon === "" && tile.app !== ""
        radius: width * tile.cornerShare
        color: Theme.border

        Text {
            property bool decorative: true
            anchors.centerIn: parent
            text: tile.app.charAt(0).toUpperCase()
            color: Theme.text
            font.pixelSize: Math.max(tile.smallestLetter, Math.round(tile.size * tile.letterShare))
            font.bold: true
            textFormat: Text.PlainText
        }
    }
}
