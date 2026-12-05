import QtQuick
import QtQuick.Layouts
import "kit"

// A setting's name and note on the left, its controls on the right.
GridLayout {
    id: row

    default property alias controls: right.data
    property string title: ""
    property string note: ""
    property bool narrow: false

    Layout.fillWidth: true
    Layout.minimumHeight: Math.round(Theme.unit * 2.4)
    columns: narrow ? 1 : 2
    columnSpacing: Theme.pad
    rowSpacing: Theme.gap

    ColumnLayout {
        Layout.fillWidth: true
        spacing: 0
        KText {
            objectName: "settingName"
            Layout.fillWidth: true
            text: row.title
            wrapMode: Text.Wrap
        }
        KText {
            Layout.fillWidth: true
            visible: text !== ""
            text: row.note
            color: Theme.muted
            font.pointSize: Theme.size * 0.9
            wrapMode: Text.Wrap
        }
    }
    RowLayout {
        id: right
        // Below the name in a narrow window, still against the right edge.
        Layout.alignment: Qt.AlignRight
        spacing: Theme.gap
    }
}
