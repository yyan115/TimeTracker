import QtQuick

Flow {
    id: legend

    property var entries: []

    spacing: Math.round(Theme.unit * 0.9)

    Repeater {
        model: legend.entries
        delegate: Row {
            required property var modelData
            spacing: Math.round(Theme.unit * 0.35)
            Swatch {
                anchors.verticalCenter: parent.verticalCenter
                slot: modelData.slot
            }
            KText {
                property bool elidable: true
                width: Math.min(implicitWidth, Theme.unit * 11)
                text: modelData.app
                color: Theme.muted
                font.pointSize: Theme.size * 0.9
                elide: Text.ElideRight
            }
        }
    }

    // The chart color of an app.
    component Swatch: Rectangle {
        property int slot: -1

        implicitWidth: Math.round(Theme.unit * 0.6)
        implicitHeight: implicitWidth
        radius: 3
        color: Theme.seriesColor(slot)
    }
}
