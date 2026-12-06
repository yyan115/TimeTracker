import QtQuick
import QtQuick.Layouts
import "kit"

// One figure with its name.
KCard {
    id: tile

    property string label: ""
    property string value: ""
    property string valueName: ""
    property string note: ""

    Layout.fillWidth: true
    Layout.fillHeight: true
    spacing: 0

    KText {
        Layout.fillWidth: true
        text: tile.label
        color: Theme.muted
        elide: Text.ElideRight
    }
    KText {
        property bool elidable: true
        Layout.fillWidth: true
        objectName: tile.valueName
        text: tile.value
        font.pointSize: Theme.size * 1.9
        font.bold: true
        elide: Text.ElideRight
    }
    KText {
        property bool elidable: true
        Layout.fillWidth: true
        text: tile.note
        color: Theme.muted
        font.pointSize: Theme.size * 0.9
        elide: Text.ElideRight
    }
    Item { Layout.fillHeight: true }
}
