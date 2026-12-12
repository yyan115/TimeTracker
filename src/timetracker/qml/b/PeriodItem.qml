import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// One entry of the list of periods. A month can open into its days.
T.ItemDelegate {
    id: item

    property string label: ""
    property int level: 0
    property bool selected: false
    property bool expandable: false
    property bool expanded: false
    property string expandName: ""
    signal expandRequested()

    implicitHeight: Math.round(Theme.unit * 1.9)
    text: label
    highlighted: selected
    hoverEnabled: true
    leftPadding: Math.round(Theme.unit * 0.4)
    rightPadding: Math.round(Theme.unit * 0.2)

    background: Rectangle {
        radius: Theme.smallRadius
        color: item.selected ? Theme.accentSoft : item.hovered ? Theme.hover : "transparent"
        border.width: item.visualFocus ? 2 : 0
        border.color: Theme.accent
    }
    contentItem: RowLayout {
        spacing: 2
        KText {
            property bool elidable: true
            Layout.fillWidth: true
            // The words stand under the text of History.
            Layout.leftMargin: Math.round(Theme.unit * (1.9 + item.level * 0.9))
            text: item.label
            color: item.selected ? Theme.accent : Theme.text
            font.bold: item.selected
            elide: Text.ElideRight
        }
        KButton {
            objectName: item.expandName
            visible: item.expandable
            implicitHeight: Math.round(Theme.unit * 1.5)
            implicitWidth: implicitHeight
            variant: "ghost"
            glyph: item.expanded ? "arrow-down" : "arrow-right"
            display: T.AbstractButton.IconOnly
            Accessible.name: item.expanded ? "Hide days" : "Show days"
            onClicked: item.expandRequested()
        }
    }
}
