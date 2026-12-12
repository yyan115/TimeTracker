import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// Today's total in large figures, the day as a thin strip, then the lists.
Flickable {
    id: page
    objectName: "nowScroll"

    required property var logic
    readonly property int unit: Theme.unit
    readonly property var today: logic.today
    readonly property var current: logic.current

    contentWidth: width
    contentHeight: body.implicitHeight + Theme.pad * 4
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    T.ScrollBar.vertical: KScrollBar {}

    ColumnLayout {
        id: body
        x: (page.width - width) / 2
        y: Theme.pad * 2
        width: Math.min(page.width - Theme.pad * 3, Theme.column)
        spacing: Theme.pad * 1.8

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0
            Caption { text: "Focused today" }
            KText {
                objectName: "todayTotal"
                text: page.today.total
                font.pointSize: Theme.size * 3.2
                font.bold: true
            }
            KText {
                property bool elidable: true
                Layout.fillWidth: true
                text: page.today.date + " · Idle " + page.today.idle
                      + (page.today.picture.longest
                         ? " · Longest " + page.today.picture.longest.text + " in " + page.today.picture.longest.app : "")
                color: Theme.muted
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
            }
        }

        Rectangle {
            Layout.fillWidth: true
            visible: !!page.logic.status.problem
            implicitHeight: problem.implicitHeight + Theme.pad
            radius: Theme.radius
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

        ColumnLayout {
            Layout.fillWidth: true
            visible: page.today.picture.segments.length > 0
            spacing: Theme.gap
            DayStrip {
                Layout.fillWidth: true
                barHeight: Math.round(page.unit * 0.9)
                picture: page.today.picture
            }
            Legend {
                Layout.fillWidth: true
                entries: page.today.legend
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Theme.gap
            Caption { text: "Focused window" }
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.pad
                AppIcon {
                    visible: !!page.logic.windows.focused
                    app: page.logic.windows.focused ? page.logic.windows.focused.app : ""
                    icon: app ? backend.appIcon(app) : ""
                    size: Math.round(page.unit * 2.4)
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

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2
            Caption {
                Layout.bottomMargin: Theme.gap
                text: "Apps"
            }
            Repeater {
                model: page.today.apps
                delegate: BarRow {
                    required property var modelData
                    app: modelData.app
                    icon: modelData.icon
                    slot: modelData.slot
                    share: modelData.share
                    value: modelData.text
                }
            }
            KText {
                visible: page.today.apps.length === 0
                text: "No records today"
                color: Theme.muted
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0
            Caption {
                Layout.bottomMargin: Theme.gap
                text: "Other open windows"
            }
            Column {
                objectName: "otherWindows"
                Layout.fillWidth: true
                Repeater {
                    model: page.logic.windows.others
                    delegate: Item {
                        required property var modelData
                        width: parent ? parent.width : 0
                        height: Math.round(page.unit * 2)
                        Rectangle {
                            width: parent.width
                            height: 1
                            color: Theme.border
                        }
                        RowLayout {
                            anchors.fill: parent
                            spacing: Theme.gap
                            AppIcon { app: modelData.app; icon: backend.appIcon(modelData.app) }
                            KText {
                                property bool elidable: true
                                Layout.preferredWidth: Math.min(page.unit * 9, body.width * 0.32)
                                text: modelData.app
                                elide: Text.ElideRight
                            }
                            KText {
                                property bool elidable: true
                                Layout.fillWidth: true
                                text: modelData.title
                                color: Theme.muted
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
        }
    }
}
