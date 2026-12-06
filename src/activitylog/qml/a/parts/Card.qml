import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// A titled group of content on the page background.
Rectangle {
    id: card

    default property alias content: column.data
    property string title: ""
    property string detail: ""
    property string detailName: ""
    property real padding: Kirigami.Units.largeSpacing
    property alias spacing: column.spacing

    Kirigami.Theme.colorSet: Kirigami.Theme.View
    Kirigami.Theme.inherit: false

    color: Kirigami.Theme.backgroundColor
    radius: Kirigami.Units.cornerRadius
    border.color: Qt.alpha(Kirigami.Theme.textColor, 0.14)
    implicitHeight: column.implicitHeight + padding * 2
    implicitWidth: column.implicitWidth + padding * 2

    ColumnLayout {
        id: column
        anchors.fill: parent
        anchors.margins: card.padding
        spacing: Kirigami.Units.smallSpacing

        RowLayout {
            visible: card.title !== ""
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing
            Kirigami.Heading {
                Layout.fillWidth: true
                level: 4
                text: card.title
                elide: Text.ElideRight
            }
            Label {
                objectName: card.detailName
                visible: text !== ""
                text: card.detail
                opacity: 0.75
                textFormat: Text.PlainText
            }
        }
    }
}
