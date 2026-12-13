pragma ComponentBehavior: Bound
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
    // Apps and timeline side by side. Nothing else changes with the size of the window.
    readonly property bool wide: width >= unit * 76
    readonly property int minimumWidth: Theme.pageMinimum
    // The height of the chart of several days changes with the handle under it only.
    property bool chartAdjusted: false
    property real chartOverride: 0
    readonly property real chartMinimum: Math.round(unit * 4.5)
    readonly property real chartDefault: unit * 10
    readonly property real chartMaximum: unit * 30
    readonly property real chartHeight: !chartAdjusted ? chartDefault
        : Math.max(chartMinimum, Math.min(chartOverride, chartMaximum))
    readonly property int headingMinimum: unit * 6
    readonly property int searchWidth: unit * 11
    // A search starts once typing has paused.
    readonly property int searchDelayMilliseconds: 250
    readonly property int dividerHeight: Math.round(unit * 0.6)
    readonly property int handleWidth: unit * 3
    readonly property int listsHeight: unit * 11
    readonly property int totalRowHeight: unit * 2
    readonly property int entryRowHeight: Math.round(unit * 2.8)
    readonly property int emptyIconSize: unit * 3
    // Width of the bar of an app's color and the height of the bar of its share.
    readonly property int colorBarWidth: 3
    readonly property int shareBarHeight: 8
    // Room between a row and the list's scroll bar.
    readonly property int barRoom: Theme.inset
    // The line under each row of the table is fainter than a border.
    readonly property real rowLineOpacity: 0.6
    property int view: 0  // Apps or timeline, when only one fits.

    function adjustChart(height) {
        chartOverride = height;
        chartAdjusted = true;
    }

    function askToDelete(chosen) {
        page.logic.entry = chosen;
        entryDialog.open();
    }

    // In a window too low for the lists, the whole page scrolls.
    Flickable {
        id: scroller
        anchors.fill: parent
        contentWidth: Math.max(width, page.minimumWidth)
        contentHeight: Math.max(height, body.implicitHeight + Theme.pad * 2)
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        interactive: contentHeight > height || contentWidth > width
        T.ScrollBar.vertical: KScrollBar {}
        T.ScrollBar.horizontal: KScrollBar {}

    ColumnLayout {
        id: body
        x: Theme.pad
        y: Theme.pad * 1.2
        width: scroller.contentWidth - Theme.pad * 2
        height: scroller.contentHeight - Theme.pad * 2
        spacing: Theme.gap

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.gap

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: page.headingMinimum
                spacing: 0
                KText {
                    objectName: "periodHeading"
                    property bool elidable: true
                    Layout.fillWidth: true
                    text: page.logic.periodLabel
                    font.pointSize: Theme.titleText
                    font.bold: true
                    elide: Text.ElideRight
                }
            }
            KField {
                id: search
                objectName: "searchField"
                Layout.preferredWidth: page.searchWidth
                placeholderText: "Search"
                onTextChanged: searchDelay.restart()
                Timer {
                    id: searchDelay
                    interval: page.searchDelayMilliseconds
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
                // A search narrows the view. This button always covers the whole period.
                enabled: page.hasRecords && search.text === ""
                onClicked: deleteDialog.open()
            }
        }

        KText {
            objectName: "totalLabel"
            Layout.fillWidth: true
            text: "Total " + page.summary.total + " · Idle " + page.summary.idle
                  + (page.summary.awaySeconds > 0 ? " · Away " + page.summary.away : "")
            color: Theme.muted
            wrapMode: Text.Wrap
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
            visible: page.hasRecords
            title: page.summary.single ? "Day" : "Focused time per day"
            actionText: page.summary.single && historyStrip.zoomed ? "Whole day" : ""
            actionName: "zoomResetButton"
            onActionTriggered: historyStrip.resetZoom()
            spacing: Theme.gap

            DayStrip {
                id: historyStrip
                Layout.fillWidth: true
                visible: page.summary.single
                picture: page.summary.picture
                onMenuRequested: function (start, end) { markMenu.openFor(start, end); }
            }
            ColumnChart {
                objectName: "columnChart"
                Layout.fillWidth: true
                Layout.preferredHeight: page.chartHeight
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
            id: chartDivider
            objectName: "chartDivider"
            Layout.fillWidth: true
            Layout.preferredHeight: page.dividerHeight
            visible: page.hasRecords && !page.summary.single
            activeFocusOnTab: true
            Accessible.role: Accessible.Splitter
            Accessible.name: "Chart height"
            Keys.onUpPressed: page.adjustChart(page.chartHeight - page.unit)
            Keys.onDownPressed: page.adjustChart(page.chartHeight + page.unit)

            Rectangle {
                anchors.centerIn: parent
                width: page.handleWidth
                height: 4
                radius: 2
                color: handle.pressed || handle.containsMouse || chartDivider.activeFocus ? Theme.accent : Theme.strongBorder
            }
            MouseArea {
                id: handle
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.SplitVCursor
                property real startY: 0
                property real startHeight: 0
                function at(mouse) { return mapToItem(page, mouse.x, mouse.y).y; }
                onPressed: function (mouse) {
                    startY = at(mouse);
                    startHeight = page.chartHeight;
                    chartDivider.forceActiveFocus();
                }
                onPositionChanged: function (mouse) {
                    if (pressed) {
                        page.adjustChart(startHeight + at(mouse) - startY);
                    }
                }
                onDoubleClicked: page.chartAdjusted = false
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.preferredHeight: page.listsHeight
            Layout.minimumHeight: page.listsHeight

            RowLayout {
                anchors.fill: parent
                visible: page.hasRecords
                spacing: Theme.gap
                uniformCellSizes: true

                // Apps
                KCard {
                    id: appsCard
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: page.wide || page.view === 0
                    padding: Theme.smallGap

                    readonly property int appColumn: page.unit * 10
                    // Wide enough for the longest time, such as 19h 27m, at any text size.
                    readonly property int timeColumn: Math.round(page.unit * 5.8)
                    readonly property int toggleColumn: Math.round(page.unit * 1.6)

                    ViewSwitch {}
                    KText {
                        visible: page.wide
                        text: "Apps"
                        font.bold: true
                    }

                    RowLayout {
                        id: totalsHeader
                        Layout.fillWidth: true
                        // Rows end before the scroll bar, so the headings do too.
                        Layout.rightMargin: totalsBar.width + page.barRoom
                        spacing: Theme.gap
                        Item { Layout.preferredWidth: appsCard.toggleColumn }
                        KText {
                            Layout.preferredWidth: appsCard.appColumn + appsCard.toggleColumn + Theme.gap
                            text: "App"
                            color: Theme.muted
                            font.pointSize: Theme.smallText
                        }
                        Item { Layout.fillWidth: true }
                        KText {
                            objectName: "headFocused"
                            Layout.preferredWidth: appsCard.timeColumn
                            text: "Focused"
                            color: Theme.muted
                            font.pointSize: Theme.smallText
                            horizontalAlignment: Text.AlignRight
                        }
                        KText {
                            objectName: "headIdle"
                            Layout.preferredWidth: appsCard.timeColumn
                            text: "Idle"
                            color: Theme.muted
                            font.pointSize: Theme.smallText
                            horizontalAlignment: Text.AlignRight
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
                        model: page.logic.totals
                        T.ScrollBar.vertical: KScrollBar { id: totalsBar; objectName: "totalsBar" }
                        delegate: Item {
                            id: row
                            required property string kind
                            required property string app
                            required property string label
                            required property string focused
                            required property string idle
                            required property real share
                            required property bool expandable
                            required property bool expanded
                            required property string icon
                            required property int slot
                            readonly property bool isApp: kind === "app"

                            objectName: isApp ? "appRow_" + app : "titleRow_" + app
                            width: totals.width - totalsBar.width - page.barRoom
                            height: page.totalRowHeight

                            Rectangle {
                                anchors.bottom: parent.bottom
                                width: parent.width
                                height: 1
                                color: Theme.border
                                opacity: page.rowLineOpacity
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
                                            onClicked: page.logic.totals.toggle(row.app)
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
                                        id: rowLabel
                                        objectName: "rowLabel"
                                        property bool elidable: true
                                        // A title takes the space of the bar as well.
                                        Layout.preferredWidth: appsCard.appColumn
                                        Layout.fillWidth: !row.isApp
                                        text: row.label
                                        color: row.isApp ? Theme.text : Theme.muted
                                        elide: Text.ElideRight
                                        HoverHandler { id: labelHover }
                                        KToolTip {
                                            text: row.label
                                            visible: rowLabel.truncated && labelHover.hovered
                                        }
                                    }
                                    Item {
                                        visible: row.isApp
                                        Layout.fillWidth: true
                                        implicitHeight: page.shareBarHeight
                                        Rectangle {
                                            width: row.share > 0 ? Math.max(height, parent.width * row.share) : 0
                                            height: parent.height
                                            radius: height / 2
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
                                        Layout.preferredWidth: appsCard.timeColumn
                                        text: row.idle
                                        color: Theme.muted
                                        horizontalAlignment: Text.AlignRight
                                        font.features: { "tnum": 1 }
                                    }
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
                    visible: page.wide || page.view === 1
                    padding: Theme.smallGap

                    // Wide enough for two times with AM and PM.
                    readonly property bool twelve: page.summary.picture.twelve === true
                    readonly property int clockColumn: Math.round(page.unit * (twelve ? 9.4 : 6.4))
                    readonly property int iconColumn: Math.round(page.unit * 1.5)
                    readonly property int durationColumn: Math.round(page.unit * 4.6)
                    readonly property int deleteColumn: Math.round(page.unit * 1.7)

                    ViewSwitch {}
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
                        model: page.logic.timeline
                        reuseItems: true
                        T.ScrollBar.vertical: KScrollBar { id: timelineBar; objectName: "timelineBar" }
                        section.property: "day"
                        section.delegate: KText {
                            required property string section
                            text: section
                            font.bold: true
                            color: Theme.muted
                            leftPadding: Theme.smallGap
                            topPadding: Theme.mediumGap
                            bottomPadding: Theme.hairGap
                        }
                        delegate: Item {
                            id: line
                            required property string start
                            required property string end
                            required property string startShort
                            required property string endShort
                            required property string app
                            required property string title
                            required property string shownTitle
                            required property real startTime
                            required property real endTime
                            required property string duration
                            required property bool idle
                            required property bool away
                            required property string stamp
                            required property string icon
                            required property int slot

                            // What the entry's menu and the delete dialog need.
                            function chosen() {
                                return { stamp: stamp, app: app, title: title, shownTitle: shownTitle,
                                         when: start + " to " + end + " · " + duration,
                                         startTime: startTime, endTime: endTime };
                            }

                            objectName: "entry"
                            width: timeline.width - timelineBar.width - page.barRoom
                            height: page.entryRowHeight

                            HoverHandler { id: hover }
                            TapHandler {
                                acceptedButtons: Qt.RightButton
                                onTapped: {
                                    page.logic.entry = line.chosen();
                                    entryMenu.openFor(line.startTime, line.endTime);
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
                                y: Theme.inset
                                width: page.colorBarWidth
                                height: parent.height - Theme.inset * 2
                                radius: width / 2
                                color: Theme.seriesColor(line.slot)
                                opacity: line.idle ? Theme.idleOpacity : 1
                            }
                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: Theme.mediumGap
                                spacing: Theme.gap

                                KText {
                                    objectName: "entryTime"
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
                                    app: line.app
                                    icon: line.icon
                                    size: timelineCard.iconColumn
                                }
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 0
                                    KText {
                                        objectName: "entryTitle"
                                        property bool elidable: true
                                        Layout.fillWidth: true
                                        text: line.shownTitle !== "" ? line.shownTitle : line.app
                                        elide: Text.ElideRight
                                    }
                                    KText {
                                        objectName: "entryApp"
                                        property bool elidable: true
                                        visible: line.shownTitle !== ""
                                        Layout.fillWidth: true
                                        text: line.app
                                        color: Theme.muted
                                        font.pointSize: Theme.smallText
                                        elide: Text.ElideRight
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
                    implicitWidth: page.emptyIconSize
                    implicitHeight: page.emptyIconSize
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

    MarkMenu {
        id: entryMenu
        logic: page.logic
        onTimesRequested: function (start, end) { timesDialog.openFor(start, end); }

        KMenuSeparator {}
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
        ColumnLayout {
            objectName: "entryText"
            Layout.fillWidth: true
            spacing: 2
            KText {
                objectName: "deleteApp"
                property bool elidable: true
                Layout.fillWidth: true
                text: page.logic.entry.app
                font.bold: true
                elide: Text.ElideRight
            }
            KText {
                objectName: "deleteTitle"
                property bool elidable: true
                Layout.fillWidth: true
                visible: text !== ""
                text: page.logic.entry.shownTitle
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
            }
            KText {
                objectName: "deleteWhen"
                Layout.fillWidth: true
                text: page.logic.entry.when
                color: Theme.muted
                wrapMode: Text.Wrap
                font.features: { "tnum": 1 }
            }
        }
        KText {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: "This entry will be deleted. This cannot be undone."
        }
        onAccepted: page.logic.deleteEntry()
    }

    // Marks time without mouse or keyboard input.
    component IdleBadge: Rectangle {
        property string text: "Idle"

        implicitWidth: label.implicitWidth + Theme.gap
        implicitHeight: label.implicitHeight
        radius: height / 2
        color: Theme.warnSoft

        KText {
            id: label
            anchors.centerIn: parent
            text: parent.text
            color: Theme.warn
            font.pointSize: Theme.smallText
        }
    }

    // One choice out of a few, shown side by side.
    component KSegmented: Rectangle {
        id: segmented

        // Each is {name: objectName, text: label}.
        property var options: []
        property int current: 0
        signal chosen(int index)

        implicitWidth: choices.implicitWidth + 6
        implicitHeight: Theme.control
        radius: Theme.smallRadius + 2
        color: Theme.raised
        border.color: Theme.border

        Row {
            id: choices
            anchors.centerIn: parent
            spacing: 2
            Repeater {
                model: segmented.options
                delegate: T.Button {
                    id: option
                    required property var modelData
                    required property int index
                    readonly property bool selected: segmented.current === index
                    objectName: modelData.name
                    implicitWidth: label.implicitWidth + Theme.pad * 2
                    implicitHeight: segmented.height - 6
                    hoverEnabled: true
                    Accessible.name: modelData.text
                    onClicked: segmented.chosen(index)
                    contentItem: Text {
                        id: label
                        text: option.modelData.text
                        color: option.selected ? Theme.text : Theme.muted
                        font.pointSize: Theme.size
                        font.bold: option.selected
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    background: Rectangle {
                        radius: Theme.smallRadius
                        color: option.selected ? Theme.surface : option.hovered ? Theme.hover : "transparent"
                        border.width: option.visualFocus ? Theme.focusBorder : 1
                        border.color: option.visualFocus ? Theme.accent : option.selected ? Theme.strongBorder : "transparent"
                    }
                }
            }
        }
    }

    component ViewSwitch: RowLayout {
        Layout.fillWidth: true
        visible: !page.wide
        KSegmented {
            options: [{ name: "viewApps", text: "Apps" }, { name: "viewTimeline", text: "Timeline" }]
            current: page.view
            onChosen: function (index) { page.view = index; }
        }
        Item { Layout.fillWidth: true }
    }

    component KMenuSeparator: T.MenuSeparator {
        implicitHeight: Theme.inset * 2 + 1
        contentItem: Item {
            Rectangle {
                anchors.centerIn: parent
                width: parent.width
                height: 1
                color: Theme.border
            }
        }
    }
}
