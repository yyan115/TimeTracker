pragma ComponentBehavior: Bound
import QtQuick

Flow {
    id: legend

    property var entries: []
    readonly property int longestName: Theme.unit * 11

    spacing: Theme.pad

    Repeater {
        model: legend.entries
        delegate: Row {
            id: entry
            required property var modelData
            spacing: Theme.smallGap
            Swatch {
                anchors.verticalCenter: parent.verticalCenter
                slot: entry.modelData.slot
            }
            KText {
                property bool elidable: true
                width: Math.min(implicitWidth, legend.longestName)
                text: entry.modelData.app
                color: Theme.muted
                font.pointSize: Theme.smallText
                elide: Text.ElideRight
            }
        }
    }
}
