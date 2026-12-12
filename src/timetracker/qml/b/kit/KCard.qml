import QtQuick
import QtQuick.Layouts

Rectangle {
    id: card

    default property alias content: column.data
    property string title: ""
    property string detail: ""
    property string detailName: ""
    // A short action beside the title, drawn as a link so that the title row keeps its height.
    property string actionText: ""
    property string actionName: ""
    signal actionTriggered()
    property int padding: Theme.pad
    property alias spacing: column.spacing

    color: Theme.surface
    radius: Theme.radius
    border.color: Theme.border
    implicitHeight: column.implicitHeight + padding * 2
    implicitWidth: column.implicitWidth + padding * 2

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: card.padding
        spacing: Math.round(Theme.unit * 0.35)

        RowLayout {
            visible: card.title !== ""
            Layout.fillWidth: true
            Layout.bottomMargin: Math.round(Theme.unit * 0.2)
            spacing: Theme.gap
            KText {
                text: card.title
                font.bold: true
                elide: Text.ElideRight
            }
            KText {
                objectName: card.actionName
                visible: text !== ""
                text: card.actionText
                color: Theme.accent
                Accessible.role: Accessible.Link
                Accessible.name: text
                TapHandler { onTapped: card.actionTriggered() }
                HoverHandler { cursorShape: Qt.PointingHandCursor }
            }
            Item { Layout.fillWidth: true }
            KText {
                objectName: card.detailName
                visible: text !== ""
                text: card.detail
                color: Theme.muted
            }
        }
    }
}
