import QtQuick
import QtQuick.Templates as T

// One choice out of a few, shown as words with the chosen one underlined.
Item {
    id: segmented

    // Each is {name: objectName, text: label}.
    property var options: []
    property int current: 0
    signal chosen(int index)

    implicitWidth: row.implicitWidth
    implicitHeight: Theme.control

    Row {
        id: row
        anchors.verticalCenter: parent.verticalCenter
        spacing: Math.round(Theme.unit * 1.2)
        Repeater {
            model: segmented.options
            delegate: T.Button {
                id: option
                required property var modelData
                required property int index
                readonly property bool selected: segmented.current === index
                objectName: modelData.name
                implicitWidth: label.implicitWidth
                implicitHeight: segmented.height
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
                background: Item {
                    Rectangle {
                        anchors.fill: parent
                        anchors.leftMargin: -Math.round(Theme.unit * 0.4)
                        anchors.rightMargin: -Math.round(Theme.unit * 0.4)
                        radius: Theme.radius
                        color: option.hovered && !option.selected ? Theme.hover : "transparent"
                        border.width: option.visualFocus ? 2 : 0
                        border.color: Theme.accent
                    }
                    Rectangle {
                        visible: option.selected
                        anchors.bottom: parent.bottom
                        width: parent.width
                        height: 2
                        color: Theme.accent
                    }
                }
            }
        }
    }
}
