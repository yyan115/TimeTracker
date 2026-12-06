import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "parts"

// The recorder's state, the window in front, today's totals and other windows.
ColumnLayout {
    id: page

    required property var logic
    property bool compact: false
    signal menuRequested()

    readonly property int unit: appearance.unit
    // Two columns when there is room for both.
    readonly property bool wide: width >= unit * 68

    spacing: 0

    PageHeader {
        Layout.fillWidth: true
        compact: page.compact
        onMenuRequested: page.menuRequested()

        StateDot { kind: page.logic.stateKind }
        Kirigami.Heading {
            objectName: "stateLabel"
            level: 2
            text: page.logic.stateLabel
        }
        Label {
            property bool elidable: true
            horizontalAlignment: Text.AlignLeft
            Layout.fillWidth: true
            Layout.leftMargin: Kirigami.Units.largeSpacing
            text: page.logic.state_ === "off" && page.logic.status.nextStart
                  ? "Next start: " + page.logic.status.nextStart : ""
            opacity: 0.75
            elide: Text.ElideRight
        }
        Button {
            objectName: "startButton"
            visible: page.logic.state_ === "stopped"
            text: "Start recorder"
            icon.name: "media-record"
            onClicked: page.logic.startRecorder()
        }
        Button {
            objectName: "pauseButton"
            visible: page.logic.state_ !== "stopped"
            text: page.logic.status.paused ? "Resume" : "Pause"
            icon.name: page.logic.status.paused ? "media-playback-start" : "media-playback-pause"
            icon.width: page.unit
            icon.height: page.unit
            onClicked: page.logic.togglePause()
        }
    }

    ScrollView {
        id: scroll
        objectName: "nowScroll"
        Layout.fillWidth: true
        Layout.fillHeight: true
        contentWidth: availableWidth
        clip: true

        Item {
            width: scroll.availableWidth
            implicitHeight: body.implicitHeight + Kirigami.Units.gridUnit * 2

            ColumnLayout {
                id: body
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.top
                anchors.topMargin: Kirigami.Units.gridUnit
                width: Math.min(parent.width - Kirigami.Units.gridUnit * 2, page.unit * (page.wide ? 90 : 48))
                spacing: Kirigami.Units.largeSpacing

                Kirigami.InlineMessage {
                    Layout.fillWidth: true
                    type: Kirigami.MessageType.Error
                    visible: !!page.logic.status.problem
                    text: page.logic.status.problem || ""
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: page.wide ? 2 : 1
                    columnSpacing: Kirigami.Units.largeSpacing
                    rowSpacing: Kirigami.Units.largeSpacing
                    uniformCellWidths: page.wide

                    Card {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop
                        Layout.row: 0
                        Layout.column: 0
                        title: "Focused window"

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Kirigami.Units.largeSpacing
                            AppIcon {
                                Layout.alignment: Qt.AlignTop
                                visible: !!page.logic.windows.focused
                                app: page.logic.windows.focused ? page.logic.windows.focused.app : ""
                                icon: app ? backend.appIcon(app) : ""
                                size: page.unit * 2.4
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                Label {
                                    objectName: "focusedApp"
                                    property bool elidable: true
                                    horizontalAlignment: Text.AlignLeft
                                    Layout.fillWidth: true
                                    text: page.logic.windows.focused ? page.logic.windows.focused.app : "None"
                                    font.bold: true
                                    elide: Text.ElideRight
                                    textFormat: Text.PlainText
                                }
                                Label {
                                    objectName: "focusedTitle"
                                    property bool elidable: true
                                    horizontalAlignment: Text.AlignLeft
                                    Layout.fillWidth: true
                                    visible: text !== ""
                                    text: page.logic.windows.focused ? page.logic.windows.focused.title : ""
                                    elide: Text.ElideRight
                                    textFormat: Text.PlainText
                                }
                                Label {
                                    property bool elidable: true
                                    horizontalAlignment: Text.AlignLeft
                                    Layout.fillWidth: true
                                    visible: text !== ""
                                    text: page.logic.sinceText
                                    opacity: 0.75
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }

                    Card {
                        id: todayCard
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop
                        Layout.row: page.wide ? 0 : 1
                        Layout.column: page.wide ? 1 : 0
                        Layout.rowSpan: page.wide ? 2 : 1
                        title: "Today"
                        detailName: "todayTotal"
                        detail: page.logic.today.totalSeconds > 0
                                ? page.logic.today.total + " · Idle " + page.logic.today.idle : ""

                        Repeater {
                            model: page.logic.today.apps
                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                Layout.preferredHeight: Math.round(page.unit * 1.7)
                                spacing: Kirigami.Units.largeSpacing
                                AppIcon { app: modelData.app; icon: modelData.icon }
                                Label {
                                    property bool elidable: true
                                    horizontalAlignment: Text.AlignLeft
                                    Layout.preferredWidth: Math.min(page.unit * 10, todayCard.width * 0.35)
                                    text: modelData.app
                                    elide: Text.ElideRight
                                    textFormat: Text.PlainText
                                }
                                UsageBar {
                                    Layout.fillWidth: true
                                    share: modelData.share
                                }
                                Label {
                                    Layout.preferredWidth: page.unit * 4.5
                                    text: modelData.text
                                    horizontalAlignment: Text.AlignRight
                                    font.features: { "tnum": 1 }
                                }
                            }
                        }
                        Label {
                            visible: page.logic.today.apps.length === 0
                            text: "No records today"
                            opacity: 0.75
                        }
                    }

                    Card {
                        id: otherCard
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop
                        Layout.row: page.wide ? 1 : 2
                        Layout.column: 0
                        title: "Other open windows"

                        Column {
                            objectName: "otherWindows"
                            Layout.fillWidth: true
                            Repeater {
                                model: page.logic.windows.others
                                delegate: RowLayout {
                                    required property var modelData
                                    width: parent ? parent.width : 0
                                    height: Math.round(page.unit * 1.7)
                                    spacing: Kirigami.Units.largeSpacing
                                    AppIcon { app: modelData.app; icon: backend.appIcon(modelData.app) }
                                    Label {
                                        property bool elidable: true
                                        horizontalAlignment: Text.AlignLeft
                                        Layout.preferredWidth: Math.min(page.unit * 10, otherCard.width * 0.35)
                                        text: modelData.app
                                        elide: Text.ElideRight
                                        textFormat: Text.PlainText
                                    }
                                    Label {
                                        property bool elidable: true
                                        horizontalAlignment: Text.AlignLeft
                                        Layout.fillWidth: true
                                        text: modelData.title
                                        elide: Text.ElideRight
                                        opacity: 0.75
                                        textFormat: Text.PlainText
                                    }
                                }
                            }
                        }
                        Label {
                            visible: page.logic.windows.others.length === 0
                            text: "No other windows"
                            opacity: 0.75
                        }
                    }
                }
            }
        }
    }
}
