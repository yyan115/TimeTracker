import QtQuick

// The chart color of an app.
Rectangle {
    property int slot: -1

    implicitWidth: Math.round(Theme.unit * 0.6)
    implicitHeight: implicitWidth
    radius: 3
    color: Theme.seriesColor(slot)
}
