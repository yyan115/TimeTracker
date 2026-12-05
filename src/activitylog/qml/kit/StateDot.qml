import QtQuick

// The recorder's state as a color. It always stands beside the state in words.
Rectangle {
    property string kind: "good"

    implicitWidth: Math.round(Theme.unit * 0.6)
    implicitHeight: implicitWidth
    radius: width / 2
    color: Theme.stateColor(kind)
}
