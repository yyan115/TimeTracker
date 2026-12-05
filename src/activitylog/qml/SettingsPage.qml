import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ScrollView {
    id: page
    objectName: "settingsScroll"

    property var values: null
    property string error: ""
    property bool startWithPc: false
    property bool widget: false
    property int pendingAutoDelete: 0

    readonly property var dayNames: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    readonly property var modeKeys: ["all", "hours", "off"]
    readonly property var deleteChoices: [0, 7, 30, 90, 365]
    readonly property var deleteLabels: ["Off", "After 7 days", "After 30 days", "After 90 days", "After 1 year"]

    function reload() {
        values = backend.settings();
        startWithPc = backend.startWithPc();
        widget = backend.widgetEnabled();
        error = "";
    }

    // Applies a change to a copy of the settings and saves it.
    function change(edit) {
        var next = JSON.parse(JSON.stringify(values));
        edit(next);
        var result = backend.saveSettings(next);
        values = backend.settings();
        error = result.message;
    }

    function setTime(field, current, edit) {
        var text = field.text.trim();
        if (text === current) {
            return;
        }
        if (!backend.isTime(text)) {
            error = "Times use the 24-hour format HH:MM.";
            field.text = Qt.binding(field.source);
            return;
        }
        change(function (next) { edit(next, text); });
    }

    function addExcluded() {
        var phrase = excludedField.text.trim();
        if (phrase === "") {
            return;
        }
        change(function (next) { next.excluded.push(phrase); });
        excludedField.text = "";
    }

    contentWidth: availableWidth
    clip: true

    ColumnLayout {
        width: page.availableWidth
        spacing: Kirigami.Units.largeSpacing
        visible: page.values !== null

        Label {
            objectName: "settingsError"
            Layout.fillWidth: true
            visible: page.error !== ""
            text: page.error
            color: Kirigami.Theme.negativeTextColor
            wrapMode: Text.Wrap
        }

        Kirigami.Heading { level: 4; text: "General" }
        Switch {
            objectName: "startWithPcSwitch"
            text: "Start with PC"
            checked: page.startWithPc
            onToggled: {
                var result = backend.setStartWithPc(checked);
                page.error = result.message;
                page.startWithPc = backend.startWithPc();
                checked = Qt.binding(function () { return page.startWithPc; });
            }
        }
        Switch {
            objectName: "widgetSwitch"
            text: "Desktop widget"
            checked: page.widget
            onToggled: {
                var result = backend.setWidget(checked);
                page.error = result.message;
                page.widget = backend.widgetEnabled();
                checked = Qt.binding(function () { return page.widget; });
            }
        }

        Kirigami.Separator { Layout.fillWidth: true }
        Kirigami.Heading { level: 4; text: "Recording hours" }
        GridLayout {
            columns: 5
            columnSpacing: Kirigami.Units.largeSpacing
            Repeater {
                model: 7 * 5
                delegate: Loader {
                    required property int index
                    readonly property int day: Math.floor(index / 5)
                    readonly property int column: index % 5
                    sourceComponent: [dayLabel, modeBox, fromField, toLabel, toField][column]
                    onLoaded: item.day = day
                }
            }
        }

        RowLayout {
            Label { text: "Day starts at" }
            TextField {
                objectName: "dayStartField"
                readonly property var source: function () { return page.values ? page.values.dayStart : ""; }
                Layout.preferredWidth: Kirigami.Units.gridUnit * 5
                text: source()
                onEditingFinished: page.setTime(this, page.values.dayStart, function (next, value) { next.dayStart = value; })
            }
        }

        Kirigami.Separator { Layout.fillWidth: true }
        Kirigami.Heading { level: 4; text: "Records" }
        RowLayout {
            Label { text: "Auto-delete" }
            ComboBox {
                id: autoDelete
                objectName: "autoDeleteCombo"
                Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                model: page.deleteLabels
                currentIndex: page.values ? page.deleteChoices.indexOf(page.values.autoDeleteDays) : 0
                displayText: currentIndex < 0 && page.values ? "After " + page.values.autoDeleteDays + " days" : currentText
                onActivated: function (index) {
                    var days = page.deleteChoices[index];
                    var current = page.values.autoDeleteDays;
                    // A shorter limit deletes records at once, so it is confirmed.
                    if (days > 0 && (current === 0 || days < current)) {
                        page.pendingAutoDelete = days;
                        autoDeleteDialog.open();
                    } else {
                        page.change(function (next) { next.autoDeleteDays = days; });
                    }
                    currentIndex = Qt.binding(function () {
                        return page.values ? page.deleteChoices.indexOf(page.values.autoDeleteDays) : 0;
                    });
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Label { text: "Data location" }
            TextField {
                objectName: "dataPathField"
                Layout.fillWidth: true
                readOnly: true
                text: backend.dataPath
            }
            Button {
                objectName: "openFolderButton"
                text: "Open folder"
                icon.name: "document-open-folder"
                onClicked: backend.openDataFolder()
            }
        }

        Kirigami.Separator { Layout.fillWidth: true }
        Kirigami.Heading { level: 4; text: "Excluded titles" }
        Label {
            Layout.fillWidth: true
            text: "Windows whose title or app name contains an entry are recorded by app name only."
            wrapMode: Text.Wrap
            opacity: 0.7
        }
        Repeater {
            model: page.values ? page.values.excluded : []
            delegate: RowLayout {
                required property string modelData
                required property int index
                Label {
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 18
                    text: modelData
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                }
                ToolButton {
                    objectName: "removeExcluded_" + index
                    icon.name: "list-remove"
                    text: "Remove"
                    onClicked: {
                        var position = index;
                        page.change(function (next) { next.excluded.splice(position, 1); });
                    }
                }
            }
        }
        RowLayout {
            TextField {
                id: excludedField
                objectName: "excludedField"
                Layout.preferredWidth: Kirigami.Units.gridUnit * 18
                placeholderText: "Title or app name"
                onAccepted: page.addExcluded()
            }
            Button {
                objectName: "addExcludedButton"
                text: "Add"
                icon.name: "list-add"
                onClicked: page.addExcluded()
            }
        }
        Item { Layout.preferredHeight: Kirigami.Units.largeSpacing }
    }

    Component {
        id: dayLabel
        Label {
            property int day
            text: page.dayNames[day]
        }
    }
    Component {
        id: modeBox
        ComboBox {
            property int day
            objectName: "dayMode_" + day
            implicitWidth: Kirigami.Units.gridUnit * 9
            model: ["All day", "Set hours", "Off"]
            currentIndex: page.values ? page.modeKeys.indexOf(page.values.days[day].mode) : 0
            onActivated: function (index) {
                var target = day;
                page.change(function (next) { next.days[target].mode = page.modeKeys[index]; });
                currentIndex = Qt.binding(function () {
                    return page.values ? page.modeKeys.indexOf(page.values.days[day].mode) : 0;
                });
            }
        }
    }
    Component {
        id: fromField
        TextField {
            property int day
            objectName: "dayFrom_" + day
            readonly property var source: function () { return page.values ? page.values.days[day].from : ""; }
            implicitWidth: Kirigami.Units.gridUnit * 5
            enabled: !!page.values && page.values.days[day].mode === "hours"
            text: source()
            onEditingFinished: {
                var target = day;
                page.setTime(this, page.values.days[day].from, function (next, value) { next.days[target].from = value; });
            }
        }
    }
    Component {
        id: toLabel
        Label {
            property int day
            text: "to"
        }
    }
    Component {
        id: toField
        TextField {
            property int day
            objectName: "dayTo_" + day
            readonly property var source: function () { return page.values ? page.values.days[day].to : ""; }
            implicitWidth: Kirigami.Units.gridUnit * 5
            enabled: !!page.values && page.values.days[day].mode === "hours"
            text: source()
            onEditingFinished: {
                var target = day;
                page.setTime(this, page.values.days[day].to, function (next, value) { next.days[target].to = value; });
            }
        }
    }

    Dialog {
        id: autoDeleteDialog
        objectName: "autoDeleteDialog"
        title: "Auto-delete"
        modal: true
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Kirigami.Units.gridUnit * 24
        Label {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Records older than " + page.pendingAutoDelete + " days will be deleted now and from then on."
        }
        footer: DialogButtonBox {
            Button {
                objectName: "confirmAutoDeleteButton"
                text: "Turn on"
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
            Button {
                text: "Cancel"
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
        }
        onAccepted: page.change(function (next) { next.autoDeleteDays = page.pendingAutoDelete; })
    }
}
