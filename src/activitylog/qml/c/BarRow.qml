import QtQuick
import QtQuick.Layouts
import "kit"

// One app with its time. A faint bar behind the row shows its share.
Item {
    id: row

    property string app: ""
    property string icon: ""
    property int slot: -1
    property string value: ""
    property real share: 0

    Layout.fillWidth: true
    implicitHeight: Math.round(Theme.unit * 1.9)

    Rectangle {
        y: 2
        height: parent.height - 4
        width: row.share > 0 ? Math.max(4, parent.width * row.share) : 0
        radius: Theme.smallRadius
        color: Theme.seriesColor(row.slot)
        opacity: Theme.dark ? 0.2 : 0.14
    }
    Rectangle {
        y: 2
        height: parent.height - 4
        width: 3
        radius: 2
        color: Theme.seriesColor(row.slot)
    }
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: Math.round(Theme.unit * 0.6)
        anchors.rightMargin: Math.round(Theme.unit * 0.3)
        spacing: Theme.gap
        AppIcon {
            app: row.app
            icon: row.icon
        }
        KText {
            property bool elidable: true
            Layout.fillWidth: true
            text: row.app
            elide: Text.ElideRight
        }
        KText {
            text: row.value
            font.features: { "tnum": 1 }
        }
    }
}
