import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// The recorder's state on the left, the pages in the middle.
Rectangle {
    id: bar

    required property var logic
    property string page: "now"
    signal chosen(string name)

    // The state's words give way when the window is narrow.
    readonly property bool compact: width < Theme.unit * 44

    implicitHeight: Math.round(Theme.unit * 2.7)
    color: Theme.page

    Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: 1
        color: Theme.border
    }

    RowLayout {
        anchors.left: parent.left
        anchors.leftMargin: Theme.pad
        anchors.verticalCenter: parent.verticalCenter
        spacing: Math.round(Theme.unit * 0.45)

        StateDot { kind: bar.logic.stateKind }
        ColumnLayout {
            visible: !bar.compact
            spacing: 0
            KText {
                objectName: "stateLabel"
                text: bar.logic.stateLabel
            }
            KText {
                visible: text !== ""
                text: bar.logic.state_ === "off" && bar.logic.status.nextStart
                      ? "Next start: " + bar.logic.status.nextStart : ""
                color: Theme.muted
                font.pointSize: Theme.size * 0.85
            }
        }
        KButton {
            objectName: "startButton"
            visible: bar.logic.state_ === "stopped"
            text: "Start recorder"
            tip: "Start recorder"
            glyph: "media-record"
            variant: "ghost"
            display: T.AbstractButton.IconOnly
            onClicked: bar.logic.startRecorder()
        }
        KButton {
            objectName: "pauseButton"
            visible: bar.logic.state_ !== "stopped"
            text: bar.logic.status.paused ? "Resume" : "Pause"
            tip: text
            glyph: bar.logic.status.paused ? "media-playback-start" : "media-playback-pause"
            variant: "ghost"
            display: T.AbstractButton.IconOnly
            onClicked: bar.logic.togglePause()
        }
    }

    Row {
        id: pages
        anchors.verticalCenter: parent.verticalCenter
        // In the middle, or against the right edge when the middle is taken.
        x: bar.compact ? bar.width - width - Theme.pad : Math.round((bar.width - width) / 2)
        spacing: Theme.gap
        Repeater {
            model: [
                { name: "now", tab: "tabNow", text: "Today" },
                { name: "history", tab: "tabHistory", text: "History" },
                { name: "settings", tab: "tabSettings", text: "Settings" }
            ]
            delegate: T.Button {
                id: entry
                required property var modelData
                readonly property bool selected: bar.page === modelData.name
                objectName: modelData.tab
                implicitWidth: label.implicitWidth + Math.round(Theme.unit * 1.2)
                implicitHeight: bar.height - 1
                hoverEnabled: true
                Accessible.name: modelData.text
                onClicked: bar.chosen(modelData.name)
                contentItem: Text {
                    id: label
                    text: entry.modelData.text
                    color: entry.selected ? Theme.text : Theme.muted
                    font.pointSize: Theme.size * 1.05
                    font.bold: entry.selected
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Item {
                    Rectangle {
                        anchors.fill: parent
                        anchors.topMargin: 6
                        anchors.bottomMargin: 6
                        radius: Theme.radius
                        color: entry.hovered && !entry.selected ? Theme.hover : "transparent"
                        border.width: entry.visualFocus ? 2 : 0
                        border.color: Theme.accent
                    }
                    Rectangle {
                        visible: entry.selected
                        anchors.bottom: parent.bottom
                        x: Math.round(Theme.unit * 0.5)
                        width: parent.width - x * 2
                        height: 3
                        radius: 2
                        color: Theme.accent
                    }
                }
            }
        }
    }
}
