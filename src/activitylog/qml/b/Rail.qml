import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// Pages, and the recorder's state with its pause button.
Rectangle {
    id: rail

    required property var logic
    required property var history
    property bool compact: false
    property string page: "now"
    signal chosen(string name)
    signal periodChosen(string key, string label)

    color: Theme.surface

    Rectangle {
        anchors.right: parent.right
        width: 1
        height: parent.height
        color: Theme.border
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Math.round(Theme.unit * 0.5)
        spacing: Math.round(Theme.unit * 0.2)

        Repeater {
            model: [
                { name: "now", tab: "tabNow", text: "Today", glyph: "view-calendar-day" },
                { name: "history", tab: "tabHistory", text: "History", glyph: "view-history" }
            ]
            delegate: T.Button {
                id: entry
                required property var modelData
                readonly property bool selected: rail.page === modelData.name
                objectName: modelData.tab
                Layout.fillWidth: true
                implicitHeight: Math.round(Theme.unit * 2.2)
                hoverEnabled: true
                Accessible.name: modelData.text
                onClicked: rail.chosen(modelData.name)
                background: Rectangle {
                    radius: Theme.smallRadius
                    color: entry.selected ? Theme.accentSoft : entry.hovered ? Theme.hover : "transparent"
                    border.width: entry.visualFocus ? 2 : 0
                    border.color: Theme.accent
                }
                contentItem: Item {
                    Row {
                        x: rail.compact ? (parent.width - width) / 2 : Math.round(Theme.unit * 0.6)
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: Math.round(Theme.unit * 0.65)
                        KIcon {
                            anchors.verticalCenter: parent.verticalCenter
                            name: entry.modelData.glyph
                            color: entry.selected ? Theme.accent : Theme.muted
                        }
                        KText {
                            visible: !rail.compact
                            anchors.verticalCenter: parent.verticalCenter
                            text: entry.modelData.text
                            color: entry.selected ? Theme.accent : Theme.text
                            font.bold: entry.selected
                        }
                    }
                }
                KToolTip {
                    text: entry.modelData.text
                    visible: rail.compact && entry.hovered
                }
            }
        }

        ListView {
            id: periodList
            objectName: "periodList"
            visible: !rail.compact
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 2
            boundsBehavior: Flickable.StopAtBounds
            model: rail.history.periods
            T.ScrollBar.vertical: KScrollBar { id: periodBar }
            delegate: PeriodItem {
                required property string key
                required label
                required level
                required expandable
                required expanded
                objectName: "period_" + key
                width: periodList.width - (periodList.contentHeight > periodList.height ? periodBar.width : 0)
                selected: rail.page === "history" && rail.history.periodKey === key
                expandName: "expand_" + key
                onClicked: rail.periodChosen(key, label)
                onExpandRequested: rail.history.toggle(key)
            }
        }
        Item {
            visible: rail.compact
            Layout.fillHeight: true
        }
        Repeater {
            model: [
                { name: "settings", tab: "tabSettings", text: "Settings", glyph: "configure" }
            ]
            delegate: T.Button {
                id: entry
                required property var modelData
                readonly property bool selected: rail.page === modelData.name
                objectName: modelData.tab
                Layout.fillWidth: true
                implicitHeight: Math.round(Theme.unit * 2.2)
                hoverEnabled: true
                Accessible.name: modelData.text
                onClicked: rail.chosen(modelData.name)
                background: Rectangle {
                    radius: Theme.smallRadius
                    color: entry.selected ? Theme.accentSoft : entry.hovered ? Theme.hover : "transparent"
                    border.width: entry.visualFocus ? 2 : 0
                    border.color: Theme.accent
                }
                contentItem: Item {
                    Row {
                        x: rail.compact ? (parent.width - width) / 2 : Math.round(Theme.unit * 0.6)
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: Math.round(Theme.unit * 0.65)
                        KIcon {
                            anchors.verticalCenter: parent.verticalCenter
                            name: entry.modelData.glyph
                            color: entry.selected ? Theme.accent : Theme.muted
                        }
                        KText {
                            visible: !rail.compact
                            anchors.verticalCenter: parent.verticalCenter
                            text: entry.modelData.text
                            color: entry.selected ? Theme.accent : Theme.text
                            font.bold: entry.selected
                        }
                    }
                }
                KToolTip {
                    text: entry.modelData.text
                    visible: rail.compact && entry.hovered
                }
            }
        }
        // Recorder
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: recorder.implicitHeight + Math.round(Theme.unit * (rail.compact ? 0.4 : 1.1))
            radius: Theme.radius
            color: rail.compact ? "transparent" : Theme.raised

            ColumnLayout {
                id: recorder
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.margins: rail.compact ? 0 : Math.round(Theme.unit * 0.55)
                spacing: Math.round(Theme.unit * 0.4)

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.maximumWidth: recorder.width
                    spacing: Math.round(Theme.unit * 0.45)
                    StateDot {
                        Layout.alignment: Qt.AlignVCenter
                        kind: rail.logic.stateKind
                    }
                    KText {
                        objectName: "stateLabel"
                        visible: !rail.compact
                        Layout.maximumWidth: recorder.width - Math.round(Theme.unit * 1.2)
                        text: rail.logic.stateLabel
                        font.bold: true
                        wrapMode: Text.Wrap
                        horizontalAlignment: Text.AlignHCenter
                    }
                }
                KText {
                    Layout.fillWidth: true
                    visible: !rail.compact && text !== ""
                    text: rail.logic.state_ === "off" && rail.logic.status.nextStart
                          ? "Next start: " + rail.logic.status.nextStart : ""
                    color: Theme.muted
                    font.pointSize: Theme.size * 0.9
                    wrapMode: Text.Wrap
                    horizontalAlignment: Text.AlignHCenter
                }
                KButton {
                    objectName: "startButton"
                    Layout.fillWidth: !rail.compact
                    Layout.alignment: Qt.AlignHCenter
                    visible: rail.logic.state_ === "stopped"
                    text: "Start recorder"
                    glyph: "media-record"
                    variant: "primary"
                    display: rail.compact ? T.AbstractButton.IconOnly : T.AbstractButton.TextBesideIcon
                    tip: rail.compact ? text : ""
                    onClicked: rail.logic.startRecorder()
                }
                KButton {
                    objectName: "pauseButton"
                    Layout.fillWidth: !rail.compact
                    Layout.alignment: Qt.AlignHCenter
                    visible: rail.logic.state_ !== "stopped"
                    text: rail.logic.status.paused ? "Resume" : "Pause"
                    glyph: rail.logic.status.paused ? "media-playback-start" : "media-playback-pause"
                    display: rail.compact ? T.AbstractButton.IconOnly : T.AbstractButton.TextBesideIcon
                    tip: rail.compact ? text : ""
                    onClicked: rail.logic.togglePause()
                }
            }
        }
    }
}
