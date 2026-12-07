import QtCore
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "parts"

// Totals per app and the timeline of the selected period.
ColumnLayout {
    id: page

    required property var logic
    property bool compact: false
    signal menuRequested()

    readonly property int unit: appearance.unit
    readonly property bool smallHeader: width < unit * 36
    // Totals and timeline side by side.
    readonly property bool wide: width >= unit * 82
    readonly property int gap: Kirigami.Units.largeSpacing
    readonly property bool hasRecords: logic.summary.count > 0

    function askToDelete(chosen) {
        page.logic.entry = chosen;
        entryDialog.open();
    }

    spacing: 0

    PageHeader {
        Layout.fillWidth: true
        compact: page.compact
        onMenuRequested: page.menuRequested()
        title: page.logic.periodLabel
        titleName: "periodHeading"

        TextField {
            id: search
            objectName: "searchField"
            Layout.preferredWidth: page.unit * (page.smallHeader ? 6 : 12)
            placeholderText: "Search"
            placeholderTextColor: Qt.alpha(Kirigami.Theme.textColor, 0.75)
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
        ToolButton {
            objectName: "refreshButton"
            icon.name: "view-refresh"
            icon.width: page.unit
            icon.height: page.unit
            Accessible.name: "Refresh"
            ToolTip.text: "Refresh"
            ToolTip.visible: hovered
            onClicked: page.logic.reload()
        }
        Button {
            objectName: "exportButton"
            text: "Export…"
            icon.name: "document-export"
            icon.width: page.unit
            icon.height: page.unit
            display: page.smallHeader ? AbstractButton.IconOnly : AbstractButton.TextBesideIcon
            ToolTip.text: text
            ToolTip.visible: page.smallHeader && hovered
            enabled: page.hasRecords
            onClicked: {
                exportDialog.selectedFile = exportDialog.currentFolder + "/" + page.logic.exportName();
                exportDialog.open();
            }
        }
        Button {
            objectName: "deleteButton"
            text: "Delete…"
            icon.name: "edit-delete"
            icon.width: page.unit
            icon.height: page.unit
            display: page.smallHeader ? AbstractButton.IconOnly : AbstractButton.TextBesideIcon
            ToolTip.text: text
            ToolTip.visible: page.smallHeader && hovered
            // A search narrows the view; this button always covers the whole period.
            enabled: page.hasRecords && search.text === ""
            onClicked: deleteDialog.open()
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Layout.margins: page.gap
        Layout.bottomMargin: 0
        spacing: page.gap * 2
        Label {
            objectName: "totalLabel"
            text: "Total " + page.logic.summary.total + " · Idle " + page.logic.summary.idle
        }
        Label {
            objectName: "historyMessage"
            Layout.fillWidth: true
            visible: page.logic.message !== ""
            text: page.logic.message
            wrapMode: Text.Wrap
            horizontalAlignment: Text.AlignRight
            textFormat: Text.PlainText
        }
    }

    Item {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.margins: page.gap

        SplitView {
            id: split
            anchors.fill: parent
            orientation: page.wide ? Qt.Horizontal : Qt.Vertical
            visible: page.hasRecords
            handle: Item {
                implicitWidth: page.gap
                implicitHeight: page.gap
                Rectangle {
                    anchors.centerIn: parent
                    width: page.wide ? 2 : Math.round(page.unit * 2)
                    height: page.wide ? Math.round(page.unit * 2) : 2
                    radius: 1
                    color: Qt.alpha(Kirigami.Theme.textColor, parent.SplitHandle.hovered || parent.SplitHandle.pressed ? 0.5 : 0.18)
                }
            }

            Card {
                id: appsCard
                SplitView.preferredWidth: split.width * 0.48
                SplitView.preferredHeight: Math.min(totals.contentHeight + totalsHeader.height + padding * 2
                                                    + spacing * 2 + 2, split.height * 0.48)
                SplitView.minimumHeight: page.unit * 4.5
                SplitView.minimumWidth: page.unit * 30
                padding: Kirigami.Units.smallSpacing

                // Columns follow the text size, within a share of the card.
                readonly property bool narrow: width < page.unit * 30
                readonly property bool withBar: width >= page.unit * 34
                readonly property int appColumn: Math.min(page.unit * 12, width * 0.3)
                readonly property int timeColumn: Math.min(page.unit * 5.6, width * 0.17)
                readonly property int toggleColumn: Math.round(page.unit * 1.7)

                RowLayout {
                    id: totalsHeader
                    Layout.fillWidth: true
                    // Rows end before the scroll bar, so the headings do too.
                    Layout.rightMargin: totalsBar.width + Kirigami.Units.smallSpacing
                    spacing: page.gap
                    Item { Layout.preferredWidth: appsCard.toggleColumn }
                    Label {
                        Layout.preferredWidth: appsCard.appColumn + appsCard.toggleColumn + page.gap
                        Layout.fillWidth: !appsCard.withBar
                        text: "App"
                        font.bold: true
                    }
                    Item { visible: appsCard.withBar; Layout.fillWidth: true }
                    Label {
                        objectName: "headFocused"
                        Layout.preferredWidth: appsCard.timeColumn
                        text: "Focused"
                        font.bold: true
                        horizontalAlignment: Text.AlignRight
                    }
                    Label {
                        objectName: "headIdle"
                        visible: !appsCard.narrow
                        Layout.preferredWidth: appsCard.timeColumn
                        text: "Idle"
                        font.bold: true
                        horizontalAlignment: Text.AlignRight
                    }
                    Label {
                        objectName: "headBackground"
                        property bool elidable: true
                        visible: !appsCard.narrow
                        Layout.preferredWidth: appsCard.timeColumn
                        text: "Background"
                        font.bold: true
                        horizontalAlignment: Text.AlignRight
                        elide: Text.ElideRight
                    }
                }
                Kirigami.Separator { Layout.fillWidth: true }

                ListView {
                    id: totals
                    objectName: "totalsList"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    model: backend.totals
                    ScrollBar.vertical: ScrollBar { id: totalsBar; objectName: "totalsBar" }
                    delegate: Item {
                        id: row
                        required property int index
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
                        readonly property bool isApp: kind === "app"

                        objectName: isApp ? "appRow_" + app : "titleRow_" + app
                        width: totals.width - totalsBar.width
                        height: Math.round(page.unit * (appsCard.narrow ? 2.8 : 1.8))

                        Rectangle {
                            anchors.fill: parent
                            color: Kirigami.Theme.textColor
                            opacity: row.index % 2 === 1 ? 0.04 : 0
                        }
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.rightMargin: Kirigami.Units.smallSpacing
                            spacing: 0
                            RowLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                spacing: page.gap
                                Item {
                                    Layout.preferredWidth: appsCard.toggleColumn
                                    Layout.fillHeight: true
                                    ToolButton {
                                        objectName: "expandApp_" + row.app
                                        anchors.centerIn: parent
                                        width: appsCard.toggleColumn
                                        height: width
                                        visible: row.isApp && row.expandable
                                        icon.name: row.expanded ? "arrow-down" : "arrow-right"
                                        icon.width: page.unit
                                        icon.height: page.unit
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
                                Label {
                                    objectName: "rowLabel"
                                    property bool elidable: true
                                    horizontalAlignment: Text.AlignLeft
                                    // A title takes the space of the bar as well.
                                    Layout.preferredWidth: appsCard.appColumn
                                    Layout.fillWidth: !row.isApp || !appsCard.withBar
                                    text: row.label
                                    elide: Text.ElideRight
                                    opacity: row.isApp ? 1 : 0.8
                                    textFormat: Text.PlainText
                                    ToolTip.text: row.label
                                    ToolTip.visible: truncated && labelHover.hovered
                                    HoverHandler { id: labelHover }
                                }
                                UsageBar {
                                    visible: row.isApp && appsCard.withBar
                                    Layout.fillWidth: true
                                    share: row.share
                                }
                                Label {
                                    objectName: "cellFocused"
                                    Layout.preferredWidth: appsCard.timeColumn
                                    text: row.focused
                                    horizontalAlignment: Text.AlignRight
                                    font.features: { "tnum": 1 }
                                }
                                Label {
                                    objectName: "cellIdle"
                                    visible: !appsCard.narrow
                                    Layout.preferredWidth: appsCard.timeColumn
                                    text: row.idle
                                    horizontalAlignment: Text.AlignRight
                                    opacity: 0.8
                                    font.features: { "tnum": 1 }
                                }
                                Label {
                                    objectName: "cellBackground"
                                    visible: !appsCard.narrow
                                    Layout.preferredWidth: appsCard.timeColumn
                                    text: row.behind
                                    horizontalAlignment: Text.AlignRight
                                    opacity: 0.8
                                    font.features: { "tnum": 1 }
                                }
                            }
                            // In a narrow window idle and background time take a second line.
                            RowLayout {
                                visible: appsCard.narrow
                                Layout.fillWidth: true
                                Layout.leftMargin: (appsCard.toggleColumn + page.gap) * 2
                                spacing: Kirigami.Units.smallSpacing
                                Label { visible: row.idle !== ""; text: "Idle"; opacity: 0.75 }
                                Label { objectName: "cellIdle"; visible: appsCard.narrow; text: row.idle; opacity: 0.75 }
                                Item { implicitWidth: Kirigami.Units.largeSpacing }
                                Label { visible: row.behind !== ""; text: "Background"; opacity: 0.75 }
                                Label { objectName: "cellBackground"; visible: appsCard.narrow; text: row.behind; opacity: 0.75 }
                                Item { Layout.fillWidth: true }
                            }
                        }
                    }
                }
            }

            Card {
                id: timelineCard
                SplitView.fillHeight: true
                SplitView.fillWidth: true
                SplitView.minimumHeight: page.unit * 6
                SplitView.minimumWidth: page.unit * 30
                padding: Kirigami.Units.smallSpacing

                readonly property bool narrow: width < page.unit * 40
                readonly property int clockColumn: Math.round(page.unit * 8.6)
                readonly property int nameColumn: Math.min(page.unit * 10, width * 0.2)
                readonly property int iconColumn: Math.round(page.unit * 1.3)
                readonly property int durationColumn: Math.round(page.unit * 4.6)
                readonly property int deleteColumn: Math.round(page.unit * 1.6)

                Kirigami.Heading {
                    Layout.leftMargin: Kirigami.Units.smallSpacing
                    level: 4
                    text: "Timeline"
                }
                Kirigami.Separator { Layout.fillWidth: true }

                ListView {
                    id: timeline
                    objectName: "timelineList"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    model: backend.timeline
                    reuseItems: true
                    ScrollBar.vertical: ScrollBar { id: timelineBar; objectName: "timelineBar" }
                    section.property: "day"
                    section.delegate: Label {
                        required property string section
                        text: section
                        font.bold: true
                        leftPadding: Kirigami.Units.smallSpacing
                        topPadding: Kirigami.Units.largeSpacing
                        bottomPadding: Kirigami.Units.smallSpacing
                    }
                    delegate: Item {
                        id: line
                        required property string start
                        required property string end
                        required property string app
                        required property string title
                        required property string duration
                        required property bool idle
                        required property bool away
                        required property string also
                        required property string stamp
                        required property string icon

                        function chosen() {
                            return page.logic.describe(start, end, app, title, stamp);
                        }

                        objectName: "entry"
                        width: timeline.width - timelineBar.width
                        // Every entry is equally tall, with or without other apps.
                        height: Math.round(page.unit * (timelineCard.narrow ? 4 : 2.7))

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
                            radius: Kirigami.Units.cornerRadius
                            color: Kirigami.Theme.textColor
                            opacity: hover.hovered ? 0.06 : 0
                        }

                        ColumnLayout {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.leftMargin: Kirigami.Units.smallSpacing
                            spacing: 0

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: page.gap
                                Label {
                                    objectName: "entryTime"
                                    property bool elidable: true
                                    horizontalAlignment: Text.AlignLeft
                                    Layout.preferredWidth: timelineCard.narrow ? implicitWidth : timelineCard.clockColumn
                                    Layout.fillWidth: timelineCard.narrow
                                    text: line.start + " to " + line.end
                                    elide: Text.ElideRight
                                    font.features: { "tnum": 1 }
                                }
                                AppIcon {
                                    visible: !timelineCard.narrow
                                    app: line.app
                                    icon: line.icon
                                    size: timelineCard.iconColumn
                                }
                                Label {
                                    property bool elidable: true
                                    horizontalAlignment: Text.AlignLeft
                                    visible: !timelineCard.narrow
                                    Layout.preferredWidth: timelineCard.nameColumn
                                    text: line.app
                                    elide: Text.ElideRight
                                    textFormat: Text.PlainText
                                }
                                Label {
                                    property bool elidable: true
                                    horizontalAlignment: Text.AlignLeft
                                    visible: !timelineCard.narrow
                                    Layout.fillWidth: true
                                    text: line.title
                                    elide: Text.ElideRight
                                    textFormat: Text.PlainText
                                }
                                IdleBadge { visible: line.idle; text: line.away ? "Away" : "Idle" }
                                Label {
                                    objectName: "entryDuration"
                                    Layout.preferredWidth: timelineCard.durationColumn
                                    text: line.duration
                                    horizontalAlignment: Text.AlignRight
                                    font.features: { "tnum": 1 }
                                }
                                ToolButton {
                                    objectName: "deleteEntryButton"
                                    implicitHeight: timelineCard.deleteColumn
                                    implicitWidth: timelineCard.deleteColumn
                                    icon.width: page.unit
                                    icon.height: page.unit
                                    // The space is always reserved so that nothing moves.
                                    opacity: hover.hovered ? 1 : 0
                                    enabled: hover.hovered
                                    icon.name: "edit-delete"
                                    Accessible.name: "Delete entry"
                                    ToolTip.text: "Delete entry"
                                    ToolTip.visible: hovered
                                    onClicked: page.askToDelete(line.chosen())
                                }
                            }
                            Label {
                                property bool elidable: true
                                horizontalAlignment: Text.AlignLeft
                                visible: timelineCard.narrow
                                Layout.fillWidth: true
                                text: line.title ? line.app + ": " + line.title : line.app
                                elide: Text.ElideRight
                                textFormat: Text.PlainText
                            }
                            Label {
                                property bool elidable: true
                                horizontalAlignment: Text.AlignLeft
                                Layout.fillWidth: true
                                // Under the app name.
                                Layout.leftMargin: timelineCard.narrow ? 0
                                    : timelineCard.clockColumn + timelineCard.iconColumn + page.gap * 2
                                text: line.also !== "" ? "Also open: " + line.also : ""
                                elide: Text.ElideRight
                                font.pointSize: appearance.fontSize * 0.9
                                opacity: 0.75
                                textFormat: Text.PlainText
                            }
                        }
                    }
                }
            }
        }
        Kirigami.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - page.unit * 4
            visible: !page.hasRecords
            icon.name: search.text === "" ? "view-history" : "edit-find"
            Label {
                objectName: "emptyLabel"
                Layout.alignment: Qt.AlignHCenter
                text: search.text === "" ? "No records" : "No matches"
                opacity: 0.75
            }
        }
    }

    Menu {
        id: entryMenu
        MenuItem {
            objectName: "excludeAppMenuItem"
            text: "Exclude this app"
            icon.name: "view-hidden"
            onTriggered: page.logic.exclude(page.logic.entry.app)
        }
        MenuItem {
            objectName: "excludeTitleMenuItem"
            text: "Exclude this title"
            icon.name: "view-hidden"
            enabled: page.logic.entry.title !== ""
            onTriggered: page.logic.exclude(page.logic.entry.title)
        }
        MenuSeparator {}
        MenuItem {
            objectName: "deleteEntryMenuItem"
            text: "Delete entry"
            icon.name: "edit-delete"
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

    Dialog {
        id: deleteDialog
        objectName: "deleteDialog"
        title: "Delete records"
        modal: true
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(page.unit * 24, parent.width * 0.9)
        Label {
            width: parent.width
            wrapMode: Text.Wrap
            text: "All records for “" + page.logic.periodLabel + "” will be deleted. This cannot be undone."
        }
        footer: DialogButtonBox {
            Button {
                objectName: "confirmDeleteButton"
                text: "Delete"
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
            Button {
                objectName: "cancelDeleteButton"
                text: "Cancel"
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
        }
        onAccepted: page.logic.deletePeriod()
    }

    Dialog {
        id: entryDialog
        objectName: "entryDialog"
        title: "Delete entry"
        modal: true
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(page.unit * 28, parent.width * 0.9)
        ColumnLayout {
            width: parent.width
            Label {
                objectName: "entryText"
                property bool elidable: true
                horizontalAlignment: Text.AlignLeft
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                maximumLineCount: 4
                elide: Text.ElideRight
                text: page.logic.entry.text
                textFormat: Text.PlainText
            }
            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: "This entry will be deleted. This cannot be undone."
            }
        }
        footer: DialogButtonBox {
            Button {
                objectName: "confirmEntryButton"
                text: "Delete"
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
            Button {
                objectName: "cancelEntryButton"
                text: "Cancel"
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
        }
        onAccepted: page.logic.deleteEntry()
    }
}
