import QtQuick
import QtQuick.Templates as T

T.Menu {
    id: menu

    readonly property int usualWidth: Theme.unit * 13

    implicitWidth: usualWidth
    implicitHeight: contentItem.implicitHeight + topPadding + bottomPadding
    padding: Theme.inset
    margins: Theme.popupMargin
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
