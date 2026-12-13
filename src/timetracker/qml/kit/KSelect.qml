pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Templates as T

T.ComboBox {
    id: control

    readonly property int usualWidth: Theme.unit * 10
    readonly property int arrowRoom: Math.round(Theme.unit * 1.8)
    readonly property int arrowSize: Math.round(Theme.unit * 0.85)
    readonly property int tallestList: Theme.unit * 16

    implicitWidth: usualWidth
    implicitHeight: Theme.control
    leftPadding: Theme.mediumGap
    rightPadding: arrowRoom
    font.pointSize: Theme.size
    hoverEnabled: true

    contentItem: Text {
        property bool elidable: true
        text: control.displayText
        color: Theme.text
        font: control.font
        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter
    }
    background: Rectangle {
        radius: Theme.smallRadius
        color: control.hovered ? Theme.raised : Theme.surface
        border.width: control.visualFocus ? Theme.focusBorder : 1
        border.color: control.visualFocus || control.popup.visible ? Theme.accent : Theme.strongBorder
    }
    indicator: KIcon {
        x: control.width - width - Theme.mediumGap
        y: Math.round((control.height - height) / 2)
        width: control.arrowSize
        height: width
        name: "arrow-down"
        color: Theme.muted
    }
    delegate: T.ItemDelegate {
        id: option
        required property var modelData
        required property int index
        objectName: "option"
        width: ListView.view ? ListView.view.width : 0
        height: Theme.control
        text: modelData
        highlighted: control.highlightedIndex === index
        hoverEnabled: true
        contentItem: Text {
            leftPadding: Theme.smallGap
            text: option.text
            color: Theme.text
            font.pointSize: Theme.size
            font.bold: control.currentIndex === option.index
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: Theme.smallRadius - 2
            color: option.highlighted ? Theme.accentSoft : "transparent"
        }
    }
    popup: T.Popup {
        y: control.height + Theme.inset
        width: control.width
        height: Math.min(contentItem.implicitHeight + topPadding + bottomPadding, control.tallestList)
        padding: Theme.inset
        margins: Theme.popupMargin
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.popup.visible ? control.delegateModel : null
            currentIndex: control.highlightedIndex
            T.ScrollBar.vertical: KScrollBar {}
        }
        background: Rectangle {
            radius: Theme.smallRadius
            color: Theme.surface
            border.color: Theme.strongBorder
        }
    }
}
