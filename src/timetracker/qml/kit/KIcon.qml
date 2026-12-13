import QtQuick

// A single color symbol from the icon theme.
Item {
    id: symbol

    property string name: ""
    property color color: Theme.text
    readonly property int pixels: Math.round(width * Screen.devicePixelRatio)

    implicitWidth: Math.round(Theme.unit * 0.95)
    implicitHeight: implicitWidth

    Image {
        anchors.fill: parent
        source: symbol.name === "" ? "" : "image://icon/" + symbol.name + "?" + String(symbol.color).substring(1)
        sourceSize: Qt.size(symbol.pixels, symbol.pixels)
    }
}
