import QtQuick
import QtQuick.Layouts
import "kit"

// A small heading and a rule above a group of settings.
ColumnLayout {
    id: section

    default property alias items: group.data
    property string title: ""

    Layout.fillWidth: true
    spacing: Theme.gap

    Caption { text: section.title }
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: Theme.strongBorder
    }
    ColumnLayout {
        id: group
        Layout.fillWidth: true
        spacing: Theme.gap
    }
}
