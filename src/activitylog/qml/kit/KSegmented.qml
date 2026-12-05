import QtQuick
import QtQuick.Templates as T

// One choice out of a few, shown side by side.
Rectangle {
    id: segmented

    // Each is {name: objectName, text: label}.
    property var options: []
    property int current: 0
    signal chosen(int index)

    implicitWidth: row.implicitWidth + 6
    implicitHeight: Theme.control
    radius: Theme.smallRadius + 2
    color: Theme.raised
    border.color: Theme.border

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 2
        Repeater {
            model: segmented.options
            delegate: T.Button {
                id: option
                required property var modelData
                required property int index
                readonly property bool selected: segmented.current === index
                objectName: modelData.name
                implicitWidth: label.implicitWidth + Math.round(Theme.unit * 1.4)
                implicitHeight: segmented.height - 6
                hoverEnabled: true
                Accessible.name: modelData.text
                onClicked: segmented.chosen(index)
                contentItem: Text {
                    id: label
                    text: option.modelData.text
                    color: option.selected ? Theme.text : Theme.muted
                    font.pointSize: Theme.size
                    font.bold: option.selected
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    radius: Theme.smallRadius
                    color: option.selected ? Theme.surface : option.hovered ? Theme.hover : "transparent"
                    border.width: option.visualFocus ? 2 : 1
                    border.color: option.visualFocus ? Theme.accent : option.selected ? Theme.strongBorder : "transparent"
                }
            }
        }
    }
}
