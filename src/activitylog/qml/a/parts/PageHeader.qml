import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// The title and actions of a page, in one bar.
Rectangle {
    id: header

    default property alias actions: row.data
    property string title: ""
    property string titleName: ""
    property bool compact: false
    signal menuRequested()

    Kirigami.Theme.colorSet: Kirigami.Theme.Header
    Kirigami.Theme.inherit: false
    color: Kirigami.Theme.backgroundColor

    implicitHeight: Math.max(row.implicitHeight, Math.round(appearance.unit * 1.8)) + Kirigami.Units.largeSpacing * 2

    RowLayout {
        id: row
        anchors.fill: parent
        anchors.leftMargin: Kirigami.Units.largeSpacing
        anchors.rightMargin: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.smallSpacing

        ToolButton {
            objectName: "menuButton"
            visible: header.compact
            icon.name: "application-menu"
            icon.width: appearance.unit
            icon.height: appearance.unit
            Accessible.name: "Pages"
            onClicked: header.menuRequested()
        }
        Kirigami.Heading {
            objectName: header.titleName
            property bool elidable: true
            horizontalAlignment: Text.AlignLeft
            visible: header.title !== ""
            Layout.fillWidth: true
            Layout.minimumWidth: appearance.unit * 4
            level: 2
            text: header.title
            elide: Text.ElideRight
            textFormat: Text.PlainText
        }
    }

    Kirigami.Separator {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
    }
}
