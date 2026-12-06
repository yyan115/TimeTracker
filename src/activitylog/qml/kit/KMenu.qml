import QtQuick
import QtQuick.Templates as T

T.Menu {
    id: menu

    implicitWidth: Theme.unit * 13
    implicitHeight: contentItem.implicitHeight + topPadding + bottomPadding
    padding: 4
    margins: 6
    delegate: KMenuItem {}

    contentItem: ListView {
        implicitHeight: contentHeight
        model: menu.contentModel
        interactive: false
        currentIndex: menu.currentIndex
    }
    background: Rectangle {
        radius: Theme.smallRadius
        color: Theme.surface
        border.color: Theme.strongBorder
    }
}
