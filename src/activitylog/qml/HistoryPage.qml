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
    property var summary: ({ count: 0, total: "0s", noInput: "0s", apps: [] })
    property string message: ""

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

    spacing: Kirigami.Units.largeSpacing

    readonly property int appColumn: Kirigami.Units.gridUnit * 11
    readonly property int timeColumn: Kirigami.Units.gridUnit * 6

    Frame {
        Layout.fillHeight: true
        Layout.preferredWidth: Kirigami.Units.gridUnit * 12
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
                leftPadding: Kirigami.Units.largeSpacing + level * Kirigami.Units.gridUnit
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
                        implicitHeight: Kirigami.Units.gridUnit * 1.4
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
                Layout.preferredWidth: Kirigami.Units.gridUnit * 12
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
                    exportDialog.selectedFile = exportDialog.currentFolder + "/activity-"
                        + page.periodKey.replace(/^(day|month):/, "") + ".csv";
                    exportDialog.open();
                }
            }
            Button {
                objectName: "deleteButton"
                text: "Delete…"
                icon.name: "edit-delete"
                // A search narrows the view; deletion always covers the whole period.
                enabled: page.summary.count > 0 && search.text === ""
                onClicked: deleteDialog.open()
            }
        }

        Label {
            objectName: "totalLabel"
            text: "Total " + page.summary.total + " · No input " + page.summary.noInput
        }
        Label {
            objectName: "historyMessage"
            Layout.fillWidth: true
            visible: page.message !== ""
            text: page.message
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: Kirigami.Units.smallSpacing
            spacing: Kirigami.Units.largeSpacing
            visible: page.summary.count > 0
            Label { Layout.preferredWidth: page.appColumn; text: "App"; font.bold: true }
            Item { Layout.fillWidth: true }
            Label { Layout.preferredWidth: page.timeColumn; text: "Focused"; font.bold: true; horizontalAlignment: Text.AlignRight }
            Label { Layout.preferredWidth: page.timeColumn; text: "No input"; font.bold: true; horizontalAlignment: Text.AlignRight }
            Label { Layout.preferredWidth: page.timeColumn; text: "Background"; font.bold: true; horizontalAlignment: Text.AlignRight }
            Item { Layout.preferredWidth: Kirigami.Units.gridUnit * 0.5 }
        }

        ListView {
            id: totals
            objectName: "totalsList"
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(contentHeight, page.height * 0.3)
            clip: true
            model: page.summary.apps
            ScrollBar.vertical: ScrollBar {}
            delegate: RowLayout {
                required property var modelData
                width: totals.width - Kirigami.Units.gridUnit * 0.5
                height: Kirigami.Units.gridUnit * 1.4
                spacing: Kirigami.Units.largeSpacing
                Label {
                    Layout.preferredWidth: page.appColumn
                    text: modelData.app
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                }
                Item {
                    Layout.fillWidth: true
                    implicitHeight: Kirigami.Units.gridUnit * 0.5
                    Rectangle {
                        height: parent.height
                        width: parent.width * modelData.share
                        radius: height / 2
                        color: Kirigami.Theme.highlightColor
                    }
                }
                Label { Layout.preferredWidth: page.timeColumn; text: modelData.focused; horizontalAlignment: Text.AlignRight }
                Label { Layout.preferredWidth: page.timeColumn; text: modelData.noInput; horizontalAlignment: Text.AlignRight; opacity: 0.7 }
                Label { Layout.preferredWidth: page.timeColumn; text: modelData.background; horizontalAlignment: Text.AlignRight; opacity: 0.7 }
            }
        }

        Kirigami.Separator { Layout.fillWidth: true; visible: page.summary.count > 0 }
        Kirigami.Heading { level: 4; text: "Timeline"; visible: page.summary.count > 0 }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            ListView {
                id: timeline
                objectName: "timelineList"
                anchors.fill: parent
                clip: true
                model: backend.timeline
                reuseItems: true
                ScrollBar.vertical: ScrollBar {}
                section.property: "day"
                section.delegate: Label {
                    required property string section
                    text: section
                    font.bold: true
                    topPadding: Kirigami.Units.smallSpacing
                    bottomPadding: Kirigami.Units.smallSpacing
                }
                delegate: ColumnLayout {
                    required property string start
                    required property string end
                    required property string app
                    required property string title
                    required property string duration
                    required property bool noInput
                    required property string also
                    width: timeline.width - Kirigami.Units.gridUnit
                    spacing: 0
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        Label {
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 8
                            text: start + " to " + end
                            font.features: { "tnum": 1 }
                        }
                        Label {
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 7
                            text: app
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }
                        Label {
                            Layout.fillWidth: true
                            text: title
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }
                        Label {
                            visible: noInput
                            text: "No input"
                            color: Kirigami.Theme.neutralTextColor
                        }
                        Label {
                            Layout.preferredWidth: page.timeColumn
                            text: duration
                            horizontalAlignment: Text.AlignRight
                        }
                    }
                    Label {
                        Layout.fillWidth: true
                        Layout.leftMargin: Kirigami.Units.gridUnit * 8 + Kirigami.Units.largeSpacing
                        Layout.bottomMargin: Kirigami.Units.smallSpacing
                        visible: also !== ""
                        text: "Also open: " + also
                        elide: Text.ElideRight
                        font: Kirigami.Theme.smallFont
                        opacity: 0.6
                        textFormat: Text.PlainText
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
        width: Kirigami.Units.gridUnit * 24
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
}
