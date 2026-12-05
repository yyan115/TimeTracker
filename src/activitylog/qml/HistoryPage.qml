import QtCore
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

RowLayout {
    id: page

    property string periodKey: "today"
    property string periodLabel: "Today"
    property var expanded: []
    property var summary: ({ count: 0, total: "0s", idle: "0s" })
    property string message: ""
    // The timeline entry that a delete request refers to.
    property var entry: ({ stamp: "", app: "", title: "", text: "" })

    // Column widths follow the text size, within a share of the window.
    readonly property int unit: appearance.unit
    // Taken from the window. The page's own width depends on these columns, so
    // using it here would make the layout chase itself.
    readonly property int basis: Window.width
    readonly property int appColumn: Math.min(unit * 11, basis * 0.18)
    readonly property int timeColumn: Math.min(unit * 6, basis * 0.14)
    readonly property int clockColumn: unit * 8.5
    readonly property int nameColumn: unit * 7
    // With large text for the window, a timeline entry takes two lines.
    readonly property bool narrow: basis < unit * 49

    // Updates the list in place. Rebuilding it would move keyboard focus to the
    // first entry, which then looks selected.
    function showPeriods() {
        var next = backend.periods(expanded);
        for (var i = 0; i < next.length; i++) {
            if (i < periods.count && periods.get(i).key === next[i].key) {
                periods.set(i, next[i]);
                continue;
            }
            var later = i + 1;
            while (later < periods.count && periods.get(later).key !== next[i].key) {
                later++;
            }
            if (later < periods.count) {
                periods.remove(i, later - i);
                periods.set(i, next[i]);
            } else {
                periods.insert(i, next[i]);
            }
        }
        if (periods.count > next.length) {
            periods.remove(next.length, periods.count - next.length);
        }
    }

    ListModel { id: periods }

    function reload() {
        showPeriods();
        load();
    }

    function load() {
        summary = backend.loadHistory(periodKey, search.text);
    }

    function select(key, label) {
        periodKey = key;
        periodLabel = label;
        message = "";
        load();
    }

    function toggle(key) {
        var next = expanded.slice();
        var position = next.indexOf(key);
        if (position < 0) {
            next.push(key);
        } else {
            next.splice(position, 1);
        }
        expanded = next;
        showPeriods();
    }

    function askToDelete(chosen) {
        entry = chosen;
        entryDialog.open();
    }

    spacing: Kirigami.Units.largeSpacing

    Frame {
        Layout.fillHeight: true
        Layout.preferredWidth: Math.min(page.unit * 12, page.basis * 0.25)
        padding: 1

        ListView {
            id: periodList
            objectName: "periodList"
            anchors.fill: parent
            clip: true
            model: periods
            ScrollBar.vertical: ScrollBar {}
            delegate: ItemDelegate {
                required property string key
                required property string label
                required property int level
                required property bool expandable
                required property bool expanded
                objectName: "period_" + key
                text: label
                width: periodList.width
                leftPadding: Kirigami.Units.largeSpacing + level * page.unit
                highlighted: page.periodKey === key
                onClicked: page.select(key, label)
                contentItem: RowLayout {
                    Label {
                        Layout.fillWidth: true
                        text: label
                        elide: Text.ElideRight
                        color: highlighted ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.textColor
                    }
                    ToolButton {
                        objectName: "expand_" + key
                        visible: expandable
                        implicitHeight: page.unit * 1.4
                        implicitWidth: implicitHeight
                        icon.name: expanded ? "arrow-down" : "arrow-right"
                        Accessible.name: expanded ? "Hide days" : "Show days"
                        onClicked: page.toggle(key)
                    }
                }
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: Kirigami.Units.smallSpacing

        RowLayout {
            Layout.fillWidth: true
            Kirigami.Heading {
                objectName: "periodHeading"
                Layout.fillWidth: true
                level: 2
                text: page.periodLabel
                elide: Text.ElideRight
            }
            TextField {
                id: search
                objectName: "searchField"
                Layout.preferredWidth: Math.min(page.unit * 12, page.basis * 0.18)
                placeholderText: "Search"
                onTextChanged: searchDelay.restart()
                Timer {
                    id: searchDelay
                    interval: 250
                    onTriggered: page.load()
                }
            }
            ToolButton {
                objectName: "refreshButton"
                icon.name: "view-refresh"
                Accessible.name: "Refresh"
                ToolTip.text: "Refresh"
                ToolTip.visible: hovered
                onClicked: page.reload()
            }
            Button {
                objectName: "exportButton"
                text: "Export…"
                icon.name: "document-export"
                enabled: page.summary.count > 0
                onClicked: {
                    exportDialog.selectedFile = exportDialog.currentFolder + "/" + backend.exportName(page.periodKey);
                    exportDialog.open();
                }
            }
            Button {
                objectName: "deleteButton"
                text: "Delete…"
                icon.name: "edit-delete"
                // A search narrows the view; this button always covers the whole period.
                enabled: page.summary.count > 0 && search.text === ""
                onClicked: deleteDialog.open()
            }
        }

        Label {
            objectName: "totalLabel"
            text: "Total " + page.summary.total + " · Idle " + page.summary.idle
        }
        Label {
            objectName: "historyMessage"
            Layout.fillWidth: true
            visible: page.message !== ""
            text: page.message
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            SplitView {
                id: split
                anchors.fill: parent
                orientation: Qt.Vertical
                visible: page.summary.count > 0

                ColumnLayout {
                    SplitView.preferredHeight: Math.min(totals.contentHeight + totalsHeader.height + Kirigami.Units.largeSpacing,
                                                        split.height * 0.45)
                    SplitView.minimumHeight: page.unit * 4
                    spacing: Kirigami.Units.smallSpacing

                    RowLayout {
                        id: totalsHeader
                        Layout.fillWidth: true
                        // Rows end before the scroll bar, so the headings do too.
                        Layout.rightMargin: totalsBar.width + Kirigami.Units.smallSpacing
                        spacing: Kirigami.Units.largeSpacing
                        Item { Layout.preferredWidth: page.unit * 1.2 }
                        Label { Layout.preferredWidth: page.appColumn; text: "App"; font.bold: true }
                        Item { Layout.fillWidth: true }
                        Label { Layout.preferredWidth: page.timeColumn; text: "Focused"; font.bold: true; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight }
                        Label { Layout.preferredWidth: page.timeColumn; text: "Idle"; font.bold: true; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight }
                        Label { Layout.preferredWidth: page.timeColumn; text: "Background"; font.bold: true; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight }
                    }

                    ListView {
                        id: totals
                        objectName: "totalsList"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: backend.totals
                        ScrollBar.vertical: ScrollBar { id: totalsBar; objectName: "totalsBar" }
                        delegate: RowLayout {
                            required property string kind
                            required property string app
                            required property string label
                            required property string focused
                            required property string idle
                            required property string behind
                            required property real share
                            required property bool expandable
                            required property bool expanded
                            readonly property bool isApp: kind === "app"
                            objectName: isApp ? "appRow_" + app : "titleRow_" + app
                            width: totals.width - totalsBar.width - Kirigami.Units.smallSpacing
                            height: page.unit * 1.4
                            spacing: Kirigami.Units.largeSpacing

                            Item {
                                Layout.preferredWidth: page.unit * 1.2
                                Layout.fillHeight: true
                                ToolButton {
                                    objectName: "expandApp_" + app
                                    anchors.centerIn: parent
                                    width: page.unit * 1.2
                                    height: width
                                    visible: expandable
                                    icon.name: expanded ? "arrow-down" : "arrow-right"
                                    Accessible.name: expanded ? "Hide titles" : "Show titles"
                                    onClicked: backend.totals.toggle(app)
                                }
                            }
                            Label {
                                objectName: "rowLabel"
                                // A title takes the space of the bar as well.
                                Layout.preferredWidth: isApp ? page.appColumn : page.appColumn * 2
                                Layout.fillWidth: !isApp
                                leftPadding: isApp ? 0 : page.unit
                                text: label
                                elide: Text.ElideRight
                                opacity: isApp ? 1 : 0.8
                                textFormat: Text.PlainText
                                ToolTip.text: label
                                ToolTip.visible: truncated && labelHover.hovered
                                HoverHandler { id: labelHover }
                            }
                            Item {
                                visible: isApp
                                Layout.fillWidth: true
                                implicitHeight: page.unit * 0.5
                                Rectangle {
                                    height: parent.height
                                    width: parent.width * share
                                    radius: height / 2
                                    color: Kirigami.Theme.highlightColor
                                }
                            }
                            Label { objectName: "cellFocused"; Layout.preferredWidth: page.timeColumn; text: focused; horizontalAlignment: Text.AlignRight }
                            Label { objectName: "cellIdle"; Layout.preferredWidth: page.timeColumn; text: idle; horizontalAlignment: Text.AlignRight; opacity: 0.7 }
                            Label { objectName: "cellBackground"; Layout.preferredWidth: page.timeColumn; text: behind; horizontalAlignment: Text.AlignRight; opacity: 0.7 }
                        }
                    }
                }

                ColumnLayout {
                    SplitView.fillHeight: true
                    SplitView.minimumHeight: page.unit * 5
                    spacing: Kirigami.Units.smallSpacing

                    Kirigami.Heading { level: 4; text: "Timeline" }

                    ListView {
                        id: timeline
                        objectName: "timelineList"
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: backend.timeline
                        reuseItems: true
                        ScrollBar.vertical: ScrollBar { id: timelineBar; objectName: "timelineBar" }
                        section.property: "day"
                        section.delegate: Label {
                            required property string section
                            text: section
                            font.bold: true
                            topPadding: Kirigami.Units.smallSpacing
                            bottomPadding: Kirigami.Units.smallSpacing
                        }
                        delegate: ColumnLayout {
                            id: line
                            required property string start
                            required property string end
                            required property string app
                            required property string title
                            required property string duration
                            required property bool idle
                            required property string also
                            required property string stamp

                            function chosen() {
                                return { stamp: stamp, app: app, title: title,
                                         text: start + " to " + end + ", " + app + (title ? ": " + title : "") };
                            }

                            objectName: "entry"
                            width: timeline.width - timelineBar.width - Kirigami.Units.smallSpacing
                            spacing: 0

                            HoverHandler { id: hover }
                            TapHandler {
                                acceptedButtons: Qt.RightButton
                                onTapped: {
                                    page.entry = line.chosen();
                                    entryMenu.popup();
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: Kirigami.Units.largeSpacing
                                Label {
                                    objectName: "entryTime"
                                    Layout.preferredWidth: page.narrow ? implicitWidth : page.clockColumn
                                    Layout.fillWidth: page.narrow
                                    text: start + " to " + end
                                    elide: Text.ElideRight
                                    font.features: { "tnum": 1 }
                                }
                                Label {
                                    visible: !page.narrow
                                    Layout.preferredWidth: page.nameColumn
                                    text: app
                                    elide: Text.ElideRight
                                    textFormat: Text.PlainText
                                }
                                Label {
                                    visible: !page.narrow
                                    Layout.fillWidth: true
                                    text: title
                                    elide: Text.ElideRight
                                    textFormat: Text.PlainText
                                }
                                Label {
                                    visible: idle
                                    text: "Idle"
                                    color: Kirigami.Theme.neutralTextColor
                                }
                                Label {
                                    objectName: "entryDuration"
                                    Layout.preferredWidth: page.timeColumn
                                    text: duration
                                    horizontalAlignment: Text.AlignRight
                                }
                                ToolButton {
                                    objectName: "deleteEntryButton"
                                    implicitHeight: page.unit * 1.3
                                    implicitWidth: implicitHeight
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
                                visible: page.narrow
                                Layout.fillWidth: true
                                text: title ? app + ": " + title : app
                                elide: Text.ElideRight
                                textFormat: Text.PlainText
                            }
                            Label {
                                Layout.fillWidth: true
                                Layout.leftMargin: page.narrow ? 0 : page.clockColumn + Kirigami.Units.largeSpacing
                                Layout.bottomMargin: Kirigami.Units.smallSpacing
                                visible: line.also !== ""
                                text: "Also open: " + line.also
                                elide: Text.ElideRight
                                font.pointSize: appearance.fontSize * 0.85
                                opacity: 0.6
                                textFormat: Text.PlainText
                            }
                        }
                    }
                }
            }
            Label {
                objectName: "emptyLabel"
                anchors.centerIn: parent
                visible: page.summary.count === 0
                text: search.text === "" ? "No records" : "No matches"
                opacity: 0.6
            }
        }
    }

    Menu {
        id: entryMenu
        MenuItem {
            objectName: "excludeAppMenuItem"
            text: "Exclude this app"
            icon.name: "view-hidden"
            onTriggered: page.message = backend.addExclusion(page.entry.app).message
        }
        MenuItem {
            objectName: "excludeTitleMenuItem"
            text: "Exclude this title"
            icon.name: "view-hidden"
            enabled: page.entry.title !== ""
            onTriggered: page.message = backend.addExclusion(page.entry.title).message
        }
        MenuSeparator {}
        MenuItem {
            objectName: "deleteEntryMenuItem"
            text: "Delete entry"
            icon.name: "edit-delete"
            onTriggered: page.askToDelete(page.entry)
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
        onAccepted: page.message = backend.exportPeriod(page.periodKey, search.text, selectedFile).message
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
            text: "All records for “" + page.periodLabel + "” will be deleted. This cannot be undone."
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
        onAccepted: {
            var result = backend.deletePeriod(page.periodKey);
            page.message = result.message;
            page.reload();
        }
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
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                maximumLineCount: 4
                elide: Text.ElideRight
                text: page.entry.text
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
        onAccepted: {
            var result = backend.deleteEntry(page.entry.stamp, page.entry.app, page.entry.title);
            page.message = result.message;
            page.reload();
        }
    }
}
