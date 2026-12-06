import QtQuick
import QtQuick.Layouts

Rectangle {
    id: card

    default property alias content: column.data
    property string title: ""
    property string detail: ""
    property string detailName: ""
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
                Layout.fillWidth: true
                text: card.title
                font.bold: true
                elide: Text.ElideRight
            }
            KText {
                objectName: card.detailName
                visible: text !== ""
                text: card.detail
                color: Theme.muted
            }
        }
    }
}
