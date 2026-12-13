import QtQuick

// The chart color of an app.
Rectangle {
    property int slot: -1

    implicitWidth: Theme.dot
    implicitHeight: implicitWidth
    radius: width / 3
    color: Theme.seriesColor(slot)
}
