import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// Today at a glance: figures, the window in front, the day as a strip and apps.
Flickable {
    id: page
    objectName: "nowScroll"

    required property var logic
    readonly property int unit: Theme.unit
    readonly property bool wide: width >= unit * 44
    readonly property var today: logic.today

    contentWidth: width
    contentHeight: body.implicitHeight + Theme.pad * 3
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    T.ScrollBar.vertical: KScrollBar {}

    ColumnLayout {
        id: body
        x: (page.width - width) / 2
        y: Theme.pad * 1.5
        width: Math.min(page.width - Theme.pad * 3, page.unit * 78)
        spacing: Theme.pad

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.gap
            KText {
                text: "Today"
                font.pointSize: Theme.size * 1.6
                font.bold: true
            }
            KText {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignBaseline
                text: page.today.date
                color: Theme.muted
                elide: Text.ElideRight
            }
        }

        Rectangle {
            Layout.fillWidth: true
            visible: !!page.logic.status.problem
            implicitHeight: problem.implicitHeight + Theme.pad
            radius: Theme.smallRadius
            color: Theme.badSoft
            KText {
                id: problem
                x: Theme.pad
                y: Theme.pad / 2
                width: parent.width - Theme.pad * 2
                text: page.logic.status.problem || ""
                wrapMode: Text.Wrap
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: body.width >= page.unit * 36 ? 4 : 2
            columnSpacing: Theme.pad
            rowSpacing: Theme.pad
            uniformCellWidths: true

            StatTile {
                label: "Focused"
                valueName: "todayTotal"
                value: page.today.total
                note: "Time in front"
            }
            StatTile {
                label: "Idle"
                value: page.today.idle
                note: "Without input"
            }
            StatTile {
                label: "Longest stretch"
                value: page.today.picture.longest ? page.today.picture.longest.text : "0s"
                note: page.today.picture.longest ? page.today.picture.longest.app : "None yet"
            }
            StatTile {
                label: "Apps used"
                value: page.today.count
                note: page.today.apps.length > 0 ? "Most: " + page.today.apps[0].app : "None yet"
            }
        }

        KCard {
            Layout.fillWidth: true
            title: "Focused window"

            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.pad
                AppIcon {
                    visible: !!page.logic.windows.focused
                    app: page.logic.windows.focused ? page.logic.windows.focused.app : ""
                    icon: app ? backend.appIcon(app) : ""
                    size: Math.round(page.unit * 2.6)
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    KText {
                        objectName: "focusedApp"
                        property bool elidable: true
                        Layout.fillWidth: true
                        text: page.logic.windows.focused ? page.logic.windows.focused.app : "None"
                        font.bold: true
                        elide: Text.ElideRight
                    }
                    KText {
                        objectName: "focusedTitle"
                        property bool elidable: true
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: page.logic.windows.focused ? page.logic.windows.focused.title : ""
                        elide: Text.ElideRight
                    }
                    KText {
                        property bool elidable: true
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: page.logic.sinceText
                        color: Theme.muted
                        elide: Text.ElideRight
                    }
                }
            }
        }

        KCard {
            Layout.fillWidth: true
            title: "Day"
            detail: page.today.picture.segments.length > 0 ? "Idle shown faded" : ""
            spacing: Theme.gap

            DayStrip {
                Layout.fillWidth: true
                visible: page.today.picture.segments.length > 0
                picture: page.today.picture
            }
            Legend {
                Layout.fillWidth: true
                visible: page.today.picture.segments.length > 0
                entries: page.today.legend
            }
            KText {
                visible: page.today.picture.segments.length === 0
                text: "No records today"
                color: Theme.muted
            }
        }

        GridLayout {
            Layout.fillWidth: true
            columns: page.wide ? 2 : 1
            columnSpacing: Theme.pad
            rowSpacing: Theme.pad
            uniformCellWidths: page.wide

            KCard {
                id: appsCard
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.alignment: Qt.AlignTop
                title: "Apps"

                Repeater {
                    model: page.today.apps
                    delegate: RowLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.round(page.unit * 2.1)
                        spacing: Theme.gap
                        AppIcon { app: modelData.app; icon: modelData.icon }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 3
                            RowLayout {
                                Layout.fillWidth: true
                                KText {
                                    property bool elidable: true
                                    Layout.fillWidth: true
                                    text: modelData.app
                                    elide: Text.ElideRight
                                }
                                KText {
                                    text: modelData.text
                                    color: Theme.muted
                                    font.features: { "tnum": 1 }
                                }
                            }
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: 5
                                radius: 3
                                color: Theme.raised
                                Rectangle {
                                    width: Math.max(height, parent.width * modelData.share)
                                    height: parent.height
                                    radius: 3
                                    color: Theme.seriesColor(modelData.slot)
                                }
                            }
                        }
                    }
                }
                KText {
                    visible: page.today.apps.length === 0
                    text: "No records today"
                    color: Theme.muted
                }
                Item { Layout.fillHeight: true }
            }

            KCard {
                id: others
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.alignment: Qt.AlignTop
                title: "Other open windows"

                Column {
                    objectName: "otherWindows"
                    Layout.fillWidth: true
                    Repeater {
                        model: page.logic.windows.others
                        delegate: RowLayout {
                            required property var modelData
                            width: parent ? parent.width : 0
                            height: Math.round(page.unit * 2.1)
                            spacing: Theme.gap
                            AppIcon { app: modelData.app; icon: backend.appIcon(modelData.app) }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                KText {
                                    property bool elidable: true
                                    Layout.fillWidth: true
                                    text: modelData.app
                                    elide: Text.ElideRight
                                }
                                KText {
                                    property bool elidable: true
                                    Layout.fillWidth: true
                                    visible: text !== ""
                                    text: modelData.title
                                    color: Theme.muted
                                    font.pointSize: Theme.size * 0.9
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }
                }
                KText {
                    visible: page.logic.windows.others.length === 0
                    text: "No other windows"
                    color: Theme.muted
                }
                Item { Layout.fillHeight: true }
            }
        }
    }
}
