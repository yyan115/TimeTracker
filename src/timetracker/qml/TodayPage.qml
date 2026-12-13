pragma ComponentBehavior: Bound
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
    readonly property int minimumWidth: Theme.pageMinimum
    readonly property int widestBody: unit * 78
    readonly property int focusedIconSize: Math.round(unit * 2.6)
    readonly property int shareBarHeight: 5

    contentWidth: Math.max(width, minimumWidth)
    contentHeight: body.implicitHeight + Theme.pad * 3
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    T.ScrollBar.vertical: KScrollBar {}
    T.ScrollBar.horizontal: KScrollBar {}

    ColumnLayout {
        id: body
        x: (page.contentWidth - width) / 2
        y: Theme.pad * 1.5
        width: Math.min(page.contentWidth - Theme.pad * 3, page.widestBody)
        spacing: Theme.pad

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.gap
            KText {
                text: "Today"
                font.pointSize: Theme.titleText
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

        KText {
            objectName: "todayMessage"
            Layout.fillWidth: true
            visible: text !== ""
            text: page.logic.message
            color: Theme.muted
            wrapMode: Text.Wrap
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
                    icon: app ? page.logic.appIcon(app) : ""
                    size: page.focusedIconSize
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
                        text: page.logic.windows.focused ? page.logic.windows.focused.shownTitle || "" : ""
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
            detail: page.today.totalSeconds > 0
                ? page.today.total + " · Idle " + page.today.idle + (page.today.awaySeconds > 0 ? " · Away " + page.today.away : "")
                : ""
            detailName: "todayTotal"
            actionText: dayStrip.zoomed ? "Whole day" : ""
            actionName: "zoomResetButton"
            onActionTriggered: dayStrip.resetZoom()
            spacing: Theme.gap

            DayStrip {
                id: dayStrip
                Layout.fillWidth: true
                visible: page.today.picture.segments.length > 0
                picture: page.today.picture
                onMenuRequested: function (start, end) { markMenu.openFor(start, end); }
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
                        id: appRow
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: Theme.listRow
                        spacing: Theme.gap
                        AppIcon { app: appRow.modelData.app; icon: appRow.modelData.icon }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 3
                            RowLayout {
                                Layout.fillWidth: true
                                KText {
                                    property bool elidable: true
                                    Layout.fillWidth: true
                                    text: appRow.modelData.app
                                    elide: Text.ElideRight
                                }
                                KText {
                                    text: appRow.modelData.text
                                    color: Theme.muted
                                    font.features: { "tnum": 1 }
                                }
                            }
                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: page.shareBarHeight
                                radius: height / 2
                                color: Theme.raised
                                Rectangle {
                                    width: Math.max(height, parent.width * appRow.modelData.share)
                                    height: parent.height
                                    radius: height / 2
                                    color: Theme.seriesColor(appRow.modelData.slot)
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
                            id: windowRow
                            required property var modelData
                            width: parent ? parent.width : 0
                            height: Theme.listRow
                            spacing: Theme.gap
                            AppIcon { app: windowRow.modelData.app; icon: page.logic.appIcon(windowRow.modelData.app) }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                KText {
                                    property bool elidable: true
                                    Layout.fillWidth: true
                                    text: windowRow.modelData.app
                                    elide: Text.ElideRight
                                }
                                KText {
                                    property bool elidable: true
                                    Layout.fillWidth: true
                                    visible: text !== ""
                                    text: windowRow.modelData.shownTitle || ""
                                    color: Theme.muted
                                    font.pointSize: Theme.smallText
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

    MarkMenu {
        id: markMenu
        objectName: "markMenu"
        logic: page.logic
        onTimesRequested: function (start, end) { timesDialog.openFor(start, end); }
    }

    TimesDialog {
        id: timesDialog
        logic: page.logic
    }
}
