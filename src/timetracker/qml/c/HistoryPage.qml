import QtCore
import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// A chart of the selected period above its apps and timeline.
Item {
    id: page

    required property var logic

    readonly property int unit: Theme.unit
    readonly property var summary: logic.summary
    readonly property bool hasRecords: summary.count > 0
    readonly property int columnWidth: Math.min(width - Theme.pad * 3, unit * 48)
    readonly property bool smallHeader: columnWidth < unit * 36
    // One column: the lists are never side by side.
    readonly property bool wide: false
    // The chart gives way to the lists when the window is low.
    readonly property bool chartShown: hasRecords && height >= unit * 30
    property int view: 0  // Apps or timeline, when only one fits.
    // The current month follows the three fixed periods in the list.
    readonly property string monthKey: logic.periods.count > 3 ? logic.periods.get(3).key : ""

    function askToDelete(chosen) {
        page.logic.entry = chosen;
        entryDialog.open();
    }

    // In a window too low for the lists, the whole page scrolls.
    Flickable {
        id: scroller
        anchors.fill: parent
        contentWidth: width
        contentHeight: Math.max(height, body.implicitHeight + Theme.pad * 2.4)
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        interactive: contentHeight > height
        T.ScrollBar.vertical: KScrollBar {}

    ColumnLayout {
        id: body
        x: Math.round((scroller.width - width) / 2)
        y: Theme.pad * 1.4
        width: page.columnWidth
        height: scroller.contentHeight - Theme.pad * 2.4
        spacing: Theme.gap

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.gap

            // The period is the heading. Pressing it lists every period.
            Item {
                Layout.fillWidth: true
                Layout.minimumWidth: page.unit * 7
                implicitHeight: more.implicitHeight
                T.Button {
                    id: more
                    objectName: "periodMore"
                    width: Math.min(implicitWidth, parent.width)
                    implicitWidth: title.implicitWidth + arrow.width + Math.round(page.unit * 0.9)
                    implicitHeight: Math.round(page.unit * 2.4)
                    hoverEnabled: true
                    Accessible.name: "Periods"
                    onClicked: periodPopup.opened ? periodPopup.close() : periodPopup.open()
                    background: Rectangle {
                        radius: Theme.radius
                        color: more.hovered || periodPopup.visible ? Theme.hover : "transparent"
                        border.width: more.visualFocus ? 2 : 0
                        border.color: Theme.accent
                    }
                    padding: 0
                    contentItem: Item {
                        KText {
                            id: title
                            objectName: "periodHeading"
                            property bool elidable: true
                            anchors.verticalCenter: parent.verticalCenter
                            width: Math.min(implicitWidth, parent.width - arrow.width - Math.round(page.unit * 0.7))
                            text: page.logic.periodLabel
                            font.pointSize: Theme.size * (page.smallHeader ? 1.2 : 1.6)
                            font.bold: true
                            elide: Text.ElideRight
                        }
                        KIcon {
                            id: arrow
                            anchors.verticalCenter: parent.verticalCenter
                            x: title.x + title.width + Math.round(page.unit * 0.4)
                            name: "arrow-down"
                            color: Theme.muted
                        }
                    }

                T.Popup {
                    id: periodPopup
                    focus: true
                    y: parent.height + 4
                    width: page.unit * 14
                    height: Math.min(periodList.contentHeight + 8, page.height - page.unit * 8)
                    padding: 4
                    margins: 6
                    closePolicy: T.Popup.CloseOnEscape | T.Popup.CloseOnPressOutsideParent
                    background: Rectangle {
                        radius: Theme.smallRadius
                        color: Theme.surface
                        border.color: Theme.strongBorder
                    }
                    contentItem: ListView {
                        id: periodList
                        objectName: "periodList"
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        model: page.logic.periods
                        T.ScrollBar.vertical: KScrollBar { id: periodBar }
                        delegate: T.ItemDelegate {
                            id: period
                            required property string key
                            required property string label
                            required property int level
                            required property bool expandable
                            required property bool expanded
                            objectName: "period_" + key
                            text: label
                            highlighted: page.logic.periodKey === key
                            width: periodList.width - periodBar.width
                            height: Theme.control
                            hoverEnabled: true
                            onClicked: {
                                periodPopup.close();
                                page.logic.select(key, label);
                            }
                            background: Rectangle {
                                radius: Theme.smallRadius - 2
                                color: period.highlighted ? Theme.accentSoft : period.hovered ? Theme.hover : "transparent"
                                border.width: period.visualFocus ? 2 : 0
                                border.color: Theme.accent
                            }
                            contentItem: RowLayout {
                                spacing: 2
                                KText {
                                    Layout.fillWidth: true
                                    Layout.leftMargin: Math.round(page.unit * (0.5 + period.level))
                                    text: period.label
                                    font.bold: period.highlighted
                                }
                                KButton {
                                    objectName: "expand_" + period.key
                                    visible: period.expandable
                                    implicitHeight: Math.round(page.unit * 1.5)
                                    implicitWidth: implicitHeight
                                    variant: "ghost"
                                    glyph: period.expanded ? "arrow-down" : "arrow-right"
                                    display: T.AbstractButton.IconOnly
                                    Accessible.name: period.expanded ? "Hide days" : "Show days"
                                    onClicked: page.logic.toggle(period.key)
                                }
                            }
                        }
                    }
                }
                }
            }
            KField {
                id: search
                objectName: "searchField"
                Layout.preferredWidth: page.unit * (page.smallHeader ? 5 : 11)
                placeholderText: "Search"
                onTextChanged: searchDelay.restart()
                Timer {
                    id: searchDelay
                    interval: 250
                    onTriggered: {
                        page.logic.search = search.text;
                        page.logic.load();
                    }
                }
            }
            KButton {
                objectName: "refreshButton"
                variant: "ghost"
                glyph: "view-refresh"
                text: "Refresh"
                tip: "Refresh"
                display: T.AbstractButton.IconOnly
                onClicked: page.logic.reload()
            }
            KButton {
                objectName: "exportButton"
                text: "Export…"
                glyph: "document-export"
                display: page.smallHeader ? T.AbstractButton.IconOnly : T.AbstractButton.TextBesideIcon
                tip: page.smallHeader ? text : ""
                enabled: page.hasRecords
                onClicked: {
                    exportDialog.selectedFile = exportDialog.currentFolder + "/" + page.logic.exportName();
                    exportDialog.open();
                }
            }
            KButton {
                objectName: "deleteButton"
                text: "Delete…"
                glyph: "edit-delete"
                display: page.smallHeader ? T.AbstractButton.IconOnly : T.AbstractButton.TextBesideIcon
                tip: page.smallHeader ? text : ""
                // A search narrows the view; this button always covers the whole period.
                enabled: page.hasRecords && search.text === ""
                onClicked: deleteDialog.open()
            }
        }

        KText {
            objectName: "totalLabel"
            property bool elidable: true
            Layout.fillWidth: true
            text: "Total " + page.summary.total + " · Idle " + page.summary.idle
            color: Theme.muted
            elide: Text.ElideRight
        }
            KText {
                objectName: "historyMessage"
                Layout.fillWidth: true
                visible: page.logic.message !== ""
                text: page.logic.message
                color: Theme.muted
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignLeft
            }
        // Chart
        KCard {
            Layout.fillWidth: true
            Layout.topMargin: Theme.gap
            visible: page.chartShown
            spacing: Theme.gap

            DayStrip {
                Layout.fillWidth: true
                barHeight: Math.round(page.unit * 0.9)
                visible: page.summary.single
                picture: page.summary.picture
            }
            ColumnChart {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(page.unit * 7.5, page.height * 0.2)
                visible: !page.summary.single
                data_: page.summary.chart
                onDayChosen: function (key, title) { page.logic.openDay(key, title); }
            }
            Legend {
                Layout.fillWidth: true
                entries: page.summary.legend
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredHeight: page.unit * 11
            Layout.minimumHeight: page.unit * 11

            RowLayout {
                anchors.fill: parent
                visible: page.hasRecords
                spacing: Theme.gap

                // Apps
                KCard {
                    id: appsCard
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1
                    visible: page.wide || page.view === 0
                    padding: Math.round(page.unit * 0.45)

                    readonly property bool narrow: width < page.unit * 29
                    readonly property bool withBar: width >= page.unit * 36
                    readonly property int appColumn: Math.min(page.unit * 11, width * 0.28)
                    readonly property int timeColumn: Math.min(page.unit * 5.4, width * 0.17)
                    readonly property int toggleColumn: Math.round(page.unit * 1.6)

                    RowLayout {
                        Layout.fillWidth: true
                        visible: !page.wide
                        KSegmented {
                            options: [{ name: "viewApps", text: "Apps" }, { name: "viewTimeline", text: "Timeline" }]
                            current: page.view
                            onChosen: function (index) { page.view = index; }
                        }
                        Item { Layout.fillWidth: true }
                    }
                    KText {
                        visible: page.wide
                        text: "Apps"
                        font.bold: true
                    }

                    RowLayout {
                        id: totalsHeader
                        Layout.fillWidth: true
                        // Rows end before the scroll bar, so the headings do too.
                        Layout.rightMargin: totalsBar.width + 4
                        spacing: Theme.gap
                        Item { Layout.preferredWidth: appsCard.toggleColumn }
                        KText {
                            Layout.preferredWidth: appsCard.appColumn + appsCard.toggleColumn + Theme.gap
                            Layout.fillWidth: !appsCard.withBar
                            text: "App"
                            color: Theme.muted
                            font.pointSize: Theme.size * 0.9
                        }
                        Item { visible: appsCard.withBar; Layout.fillWidth: true }
                        KText {
                            objectName: "headFocused"
                            Layout.preferredWidth: appsCard.timeColumn
                            text: "Focused"
                            color: Theme.muted
                            font.pointSize: Theme.size * 0.9
                            horizontalAlignment: Text.AlignRight
                        }
                        KText {
                            objectName: "headIdle"
                            visible: !appsCard.narrow
                            Layout.preferredWidth: appsCard.timeColumn
                            text: "Idle"
                            color: Theme.muted
                            font.pointSize: Theme.size * 0.9
                            horizontalAlignment: Text.AlignRight
                        }
                        KText {
                            objectName: "headBackground"
                            property bool elidable: true
                            visible: !appsCard.narrow
                            Layout.preferredWidth: appsCard.timeColumn
                            text: "Background"
                            color: Theme.muted
                            font.pointSize: Theme.size * 0.9
                            horizontalAlignment: Text.AlignRight
                            elide: Text.ElideRight
                        }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 1
                        color: Theme.border
                    }

                    ListView {
                        id: totals
                        objectName: "totalsList"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        model: backend.totals
                        T.ScrollBar.vertical: KScrollBar { id: totalsBar; objectName: "totalsBar" }
                        delegate: Item {
                            id: row
                            required property string kind
                            required property string app
                            required property string label
                            required property string focused
                            required property string idle
                            required property string behind
                            required property real share
                            required property bool expandable
                            required property bool expanded
                            required property string icon
                            required property int slot
                            readonly property bool isApp: kind === "app"

                            objectName: isApp ? "appRow_" + app : "titleRow_" + app
                            width: totals.width - totalsBar.width - 4
                            height: Math.round(page.unit * (appsCard.narrow ? 3 : 2))

                            Rectangle {
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: 1
                                color: Theme.border
                                opacity: 0.6
                            }
                            ColumnLayout {
                                anchors.fill: parent
                                spacing: 0
                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    spacing: Theme.gap
                                    Item {
                                        Layout.preferredWidth: appsCard.toggleColumn
                                        Layout.fillHeight: true
                                        KButton {
                                            objectName: "expandApp_" + row.app
                                            anchors.centerIn: parent
                                            width: appsCard.toggleColumn
                                            height: width
                                            visible: row.isApp && row.expandable
                                            variant: "ghost"
                                            glyph: row.expanded ? "arrow-down" : "arrow-right"
                                            display: T.AbstractButton.IconOnly
                                            implicitWidth: appsCard.toggleColumn
                                            implicitHeight: appsCard.toggleColumn
                                            Accessible.name: row.expanded ? "Hide titles" : "Show titles"
                                            onClicked: backend.totals.toggle(row.app)
                                        }
                                    }
                                    Item {
                                        Layout.preferredWidth: appsCard.toggleColumn
                                        Layout.preferredHeight: appsCard.toggleColumn
                                        AppIcon {
                                            anchors.centerIn: parent
                                            visible: row.isApp
                                            app: row.app
                                            icon: row.icon
                                        }
                                    }
                                    KText {
                                        objectName: "rowLabel"
                                        property bool elidable: true
                                        // A title takes the space of the bar as well.
                                        Layout.preferredWidth: appsCard.appColumn
                                        Layout.fillWidth: !row.isApp || !appsCard.withBar
                                        text: row.label
                                        color: row.isApp ? Theme.text : Theme.muted
                                        elide: Text.ElideRight
                                        HoverHandler { id: labelHover }
                                        KToolTip {
                                            text: row.label
                                            visible: parent.truncated && labelHover.hovered
                                        }
                                    }
                                    Item {
                                        visible: row.isApp && appsCard.withBar
                                        Layout.fillWidth: true
                                        implicitHeight: 8
                                        Rectangle {
                                            width: row.share > 0 ? Math.max(height, parent.width * row.share) : 0
                                            height: parent.height
                                            radius: 4
                                            color: Theme.seriesColor(row.slot)
                                        }
                                    }
                                    KText {
                                        objectName: "cellFocused"
                                        Layout.preferredWidth: appsCard.timeColumn
                                        text: row.focused
                                        horizontalAlignment: Text.AlignRight
                                        font.features: { "tnum": 1 }
                                    }
                                    KText {
                                        objectName: "cellIdle"
                                        visible: !appsCard.narrow
                                        Layout.preferredWidth: appsCard.timeColumn
                                        text: row.idle
                                        color: Theme.muted
                                        horizontalAlignment: Text.AlignRight
                                        font.features: { "tnum": 1 }
                                    }
                                    KText {
                                        objectName: "cellBackground"
                                        visible: !appsCard.narrow
                                        Layout.preferredWidth: appsCard.timeColumn
                                        text: row.behind
                                        color: Theme.muted
                                        horizontalAlignment: Text.AlignRight
                                        font.features: { "tnum": 1 }
                                    }
                                }
                                // In a narrow window idle and background time take a second line.
                                RowLayout {
                                    visible: appsCard.narrow
                                    Layout.fillWidth: true
                                    Layout.leftMargin: (appsCard.toggleColumn + Theme.gap) * 2
                                    spacing: Math.round(page.unit * 0.3)
                                    KText { visible: row.idle !== ""; text: "Idle"; color: Theme.muted }
                                    KText { objectName: "cellIdle"; visible: appsCard.narrow; text: row.idle; color: Theme.muted }
                                    KText { visible: row.behind !== ""; text: "Background"; color: Theme.muted }
                                    KText { objectName: "cellBackground"; visible: appsCard.narrow; text: row.behind; color: Theme.muted }
                                    Item { Layout.fillWidth: true }
                                }
                            }
                        }
                    }
                }

                // Timeline
                KCard {
                    id: timelineCard
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredWidth: 1
                    visible: page.wide || page.view === 1
                    padding: Math.round(page.unit * 0.45)

                    readonly property bool narrow: width < page.unit * 30
                    readonly property int clockColumn: Math.round(page.unit * 6.4)
                    readonly property int iconColumn: Math.round(page.unit * 1.5)
                    readonly property int durationColumn: Math.round(page.unit * 4.6)
                    readonly property int deleteColumn: Math.round(page.unit * 1.7)

                    RowLayout {
                        Layout.fillWidth: true
                        visible: !page.wide
                        KSegmented {
                            options: [{ name: "viewApps", text: "Apps" }, { name: "viewTimeline", text: "Timeline" }]
                            current: page.view
                            onChosen: function (index) { page.view = index; }
                        }
                        Item { Layout.fillWidth: true }
                    }
                    KText {
                        visible: page.wide
                        text: "Timeline"
                        font.bold: true
                    }

                    ListView {
                        id: timeline
                        objectName: "timelineList"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        model: backend.timeline
                        reuseItems: true
                        T.ScrollBar.vertical: KScrollBar { id: timelineBar; objectName: "timelineBar" }
                        section.property: "day"
                        section.delegate: KText {
                            required property string section
                            text: section
                            font.bold: true
                            color: Theme.muted
                            leftPadding: Math.round(page.unit * 0.4)
                            topPadding: Math.round(page.unit * 0.6)
                            bottomPadding: Math.round(page.unit * 0.2)
                        }
                        delegate: Item {
                            id: line
                            required property string start
                            required property string end
                            required property string startShort
                            required property string endShort
                            required property string app
                            required property string title
                            required property string duration
                            required property bool idle
                            required property bool away
                            required property string also
                            required property string stamp
                            required property string icon
                            required property int slot

                            function chosen() {
                                return page.logic.describe(start, end, app, title, stamp);
                            }

                            objectName: "entry"
                            width: timeline.width - timelineBar.width - 4
                            height: Math.round(page.unit * (timelineCard.narrow ? 4.2 : 2.8))

                            HoverHandler { id: hover }
                            TapHandler {
                                acceptedButtons: Qt.RightButton
                                onTapped: {
                                    page.logic.entry = line.chosen();
                                    entryMenu.popup();
                                }
                            }
                            Rectangle {
                                anchors.fill: parent
                                radius: Theme.smallRadius
                                color: hover.hovered ? Theme.hover : "transparent"
                            }
                            // The app's color along the left edge.
                            Rectangle {
                                x: 1
                                y: 4
                                width: 3
                                height: parent.height - 8
                                radius: 2
                                color: Theme.seriesColor(line.slot)
                                opacity: line.idle ? 0.38 : 1
                            }
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: Math.round(page.unit * 0.55)
                                spacing: Theme.gap

                                KText {
                                    objectName: "entryTime"
                                    visible: !timelineCard.narrow
                                    Layout.preferredWidth: timelineCard.clockColumn
                                    text: line.startShort + " – " + line.endShort
                                    color: Theme.muted
                                    font.features: { "tnum": 1 }
                                    HoverHandler { id: clockHover }
                                    KToolTip {
                                        text: line.start + " – " + line.end
                                        visible: clockHover.hovered
                                    }
                                }
                                AppIcon {
                                    visible: !timelineCard.narrow
                                    app: line.app
                                    icon: line.icon
                                    size: timelineCard.iconColumn
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 0
                                    KText {
                                        objectName: "entryTime"
                                        property bool elidable: true
                                        visible: timelineCard.narrow
                                        Layout.fillWidth: true
                                        text: line.startShort + " – " + line.endShort
                                        color: Theme.muted
                                        elide: Text.ElideRight
                                    }
                                    KText {
                                        property bool elidable: true
                                        Layout.fillWidth: true
                                        text: line.title !== "" ? line.title : line.app
                                        elide: Text.ElideRight
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Math.round(page.unit * 0.5)
                                        KText {
                                            property bool elidable: true
                                            visible: line.title !== ""
                                            Layout.maximumWidth: page.unit * 10
                                            text: line.app
                                            color: Theme.muted
                                            font.pointSize: Theme.size * 0.9
                                            elide: Text.ElideRight
                                        }
                                        KText {
                                            property bool elidable: true
                                            Layout.fillWidth: true
                                            text: line.also !== "" ? "Also open: " + line.also : ""
                                            color: Theme.muted
                                            font.pointSize: Theme.size * 0.9
                                            elide: Text.ElideRight
                                        }
                                    }
                                }
                                IdleBadge { visible: line.idle; text: line.away ? "Away" : "Idle" }
                                KText {
                                    objectName: "entryDuration"
                                    Layout.preferredWidth: timelineCard.durationColumn
                                    text: line.duration
                                    horizontalAlignment: Text.AlignRight
                                    font.features: { "tnum": 1 }
                                }
                                KButton {
                                    objectName: "deleteEntryButton"
                                    implicitHeight: timelineCard.deleteColumn
                                    implicitWidth: timelineCard.deleteColumn
                                    variant: "ghost"
                                    glyph: "edit-delete"
                                    text: "Delete entry"
                                    tip: "Delete entry"
                                    display: T.AbstractButton.IconOnly
                                    // The space is always reserved so that nothing moves.
                                    opacity: hover.hovered ? 1 : 0
                                    enabled: hover.hovered
                                    onClicked: page.askToDelete(line.chosen())
                                }
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                anchors.centerIn: parent
                visible: !page.hasRecords
                spacing: Theme.gap
                KIcon {
                    Layout.alignment: Qt.AlignHCenter
                    name: search.text === "" ? "view-history" : "edit-find"
                    color: Theme.muted
                    implicitWidth: page.unit * 3
                    implicitHeight: page.unit * 3
                }
                KText {
                    objectName: "emptyLabel"
                    Layout.alignment: Qt.AlignHCenter
                    text: search.text === "" ? "No records" : "No matches"
                    color: Theme.muted
                }
            }
        }
    }

    }

    KMenu {
        id: entryMenu
        KMenuItem {
            objectName: "excludeAppMenuItem"
            text: "Exclude this app"
            glyph: "view-hidden"
            onTriggered: page.logic.exclude(page.logic.entry.app)
        }
        KMenuItem {
            objectName: "excludeTitleMenuItem"
            text: "Exclude this title"
            glyph: "view-hidden"
            enabled: page.logic.entry.title !== ""
            onTriggered: page.logic.exclude(page.logic.entry.title)
        }
        KMenuSeparator {}
        KMenuItem {
            objectName: "deleteEntryMenuItem"
            text: "Delete entry"
            glyph: "edit-delete"
            onTriggered: page.askToDelete(page.logic.entry)
        }
    }

    FileDialog {
        id: exportDialog
        objectName: "exportDialog"
        title: "Export records"
        fileMode: FileDialog.SaveFile
        defaultSuffix: "csv"
        nameFilters: ["CSV files (*.csv)"]
        currentFolder: StandardPaths.writableLocation(StandardPaths.DocumentsLocation)
        onAccepted: page.logic.exportTo(selectedFile)
    }

    KDialog {
        id: deleteDialog
        objectName: "deleteDialog"
        title: "Delete records"
        confirmName: "confirmDeleteButton"
        cancelName: "cancelDeleteButton"
        KText {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: "All records for “" + page.logic.periodLabel + "” will be deleted. This cannot be undone."
        }
        onAccepted: page.logic.deletePeriod()
    }

    KDialog {
        id: entryDialog
        objectName: "entryDialog"
        title: "Delete entry"
        confirmName: "confirmEntryButton"
        cancelName: "cancelEntryButton"
        KText {
            objectName: "entryText"
            property bool elidable: true
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            maximumLineCount: 4
            elide: Text.ElideRight
            text: page.logic.entry.text
        }
        KText {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: "This entry will be deleted. This cannot be undone."
        }
        onAccepted: page.logic.deleteEntry()
    }
}
