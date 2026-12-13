pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T

// A question with a confirm button and a cancel button.
T.Dialog {
    id: dialog

    property string confirmText: "Delete"
    property string confirmName: ""
    property string cancelName: ""
    property bool destructive: true
    // A dialog that checks its input asks for confirmation through a signal and closes itself.
    property bool checksInput: false
    signal confirmRequested()
    // A second choice beside the confirm button, for dialogs that offer two.
    property string alternativeText: ""
    property string alternativeName: ""
    signal alternativeRequested()
    default property alias body: bodyColumn.data
    readonly property int usualWidth: Theme.unit * 26
    // How dark the window behind the dialog is drawn.
    readonly property real shade: Theme.dark ? 0.6 : 0.35

    modal: true
    focus: true
    parent: T.Overlay.overlay
    anchors.centerIn: parent
    width: parent ? Math.min(usualWidth, parent.width - Theme.pad * 2) : usualWidth
    implicitHeight: implicitHeaderHeight + implicitContentHeight + implicitFooterHeight + topPadding + bottomPadding
    padding: Theme.pad
    topPadding: 0

    T.Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, dialog.shade) }

    header: Item {
        implicitHeight: heading.implicitHeight + Theme.pad * 2
        KText {
            id: heading
            x: Theme.pad
            y: Theme.pad
            width: parent.width - Theme.pad * 2
            text: dialog.title
            font.pointSize: Theme.headingText
            font.bold: true
            wrapMode: Text.Wrap
        }
    }
    contentItem: ColumnLayout {
        id: bodyColumn
        spacing: Theme.gap
    }
    footer: Item {
        implicitHeight: buttons.implicitHeight + Theme.pad * 2
        Row {
            id: buttons
            anchors.right: parent.right
            anchors.rightMargin: Theme.pad
            anchors.verticalCenter: parent.verticalCenter
            spacing: Theme.gap
            KButton {
                objectName: dialog.cancelName
                text: "Cancel"
                onClicked: dialog.reject()
            }
            KButton {
                objectName: dialog.alternativeName
                visible: dialog.alternativeText !== ""
                text: dialog.alternativeText
                onClicked: dialog.alternativeRequested()
            }
            KButton {
                objectName: dialog.confirmName
                text: dialog.confirmText
                variant: dialog.destructive ? "danger" : "primary"
                onClicked: dialog.checksInput ? dialog.confirmRequested() : dialog.accept()
            }
        }
    }
    background: Rectangle {
        radius: Theme.radius
        color: Theme.surface
        border.color: Theme.strongBorder
    }
}
