import QtQuick
import QtQuick.Layouts
import "kit"

// A heading above a card of settings.
ColumnLayout {
    id: section

    default property alias items: card.content
    property string title: ""

    Layout.fillWidth: true
    spacing: Theme.gap

    KText {
        text: section.title
        font.bold: true
        font.pointSize: Theme.size * 1.15
    }
    KCard {
        id: card
        Layout.fillWidth: true
        spacing: Theme.gap
    }
}
