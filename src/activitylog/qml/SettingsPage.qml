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
    readonly property var idleChoices: [180, 300, 600, 900, 1800]
    readonly property var idleLabels: ["3 minutes", "5 minutes", "10 minutes", "15 minutes", "30 minutes"]
    readonly property var themeKeys: ["system", "light", "dark"]
    readonly property int unit: appearance.unit

    // What each excluded entry matches, in the order of the list.
    property var matchState: []
    property string excludedMatch: ""
    property string reminderMatchText: ""

    function refreshMatches() {
        if (!values) {
            return;
        }
        var next = backend.exclusionState(values.excluded);
        if (JSON.stringify(next) !== JSON.stringify(matchState)) {
            matchState = next;
        }
        excludedMatch = backend.matchText(excludedField.text);
        reminderMatchText = backend.matchText(reminderMatch.text);
    }

    Timer {
        interval: 1000
        repeat: true
        running: page.visible && page.Window.visibility !== Window.Hidden
        onTriggered: page.refreshMatches()
    }

    function reload() {
        backend.loadSuggestions();
        values = backend.settings();
        startWithPc = backend.startWithPc();
        widget = backend.widgetEnabled();
        error = "";
        refreshMatches();
    }

    // Applies a change to a copy of the settings and saves it.
    function change(edit) {
        var next = JSON.parse(JSON.stringify(values));
        edit(next);
        var result = backend.saveSettings(next);
        values = backend.settings();
        error = result.message;
        refreshMatches();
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

    function addReminder() {
        var match = reminderMatch.text.trim();
        if (match === "") {
            return;
        }
        var minutes = reminderMinutes.value;
        change(function (next) { next.reminders.push({ match: match, minutes: minutes }); });
        reminderMatch.text = "";
    }

    function idleText(seconds) {
        return seconds % 60 === 0 ? seconds / 60 + " minutes" : seconds + " seconds";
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
        Kirigami.Heading { level: 4; text: "Appearance" }
        RowLayout {
            Label { text: "Theme" }
            ComboBox {
                objectName: "themeCombo"
                Layout.preferredWidth: page.unit * 9
                model: ["System", "Light", "Dark"]
                currentIndex: page.themeKeys.indexOf(appearance.theme)
                onActivated: function (index) {
                    appearance.setTheme(page.themeKeys[index]);
                    currentIndex = Qt.binding(function () { return page.themeKeys.indexOf(appearance.theme); });
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Label { text: "Text size" }
            ComboBox {
                objectName: "zoomCombo"
                Layout.preferredWidth: page.unit * 7
                model: appearance.zoomLevels.map(function (level) { return Math.round(level * 100) + "%"; })
                currentIndex: appearance.zoomLevels.indexOf(appearance.zoom)
                onActivated: function (index) {
                    appearance.setZoom(appearance.zoomLevels[index]);
                    currentIndex = Qt.binding(function () { return appearance.zoomLevels.indexOf(appearance.zoom); });
                }
            }
            Label {
                Layout.fillWidth: true
                text: "Ctrl + scroll, Ctrl + plus, Ctrl + minus, Ctrl + 0"
                wrapMode: Text.Wrap
                opacity: 0.7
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
                Layout.preferredWidth: page.unit * 5
                text: source()
                onEditingFinished: page.setTime(this, page.values.dayStart, function (next, value) { next.dayStart = value; })
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Label { text: "Idle after" }
            ComboBox {
                objectName: "idleCombo"
                Layout.preferredWidth: page.unit * 9
                model: page.idleLabels
                currentIndex: page.values ? page.idleChoices.indexOf(page.values.idleSeconds) : 1
                displayText: currentIndex < 0 && page.values ? page.idleText(page.values.idleSeconds) : currentText
                onActivated: function (index) {
                    page.change(function (next) { next.idleSeconds = page.idleChoices[index]; });
                    currentIndex = Qt.binding(function () {
                        return page.values ? page.idleChoices.indexOf(page.values.idleSeconds) : 1;
                    });
                }
            }
            Label {
                Layout.fillWidth: true
                text: "without mouse or keyboard input"
                wrapMode: Text.Wrap
                opacity: 0.7
            }
        }

        Kirigami.Separator { Layout.fillWidth: true }
        Kirigami.Heading { level: 4; text: "Records" }
        RowLayout {
            Label { text: "Auto-delete" }
            ComboBox {
                id: autoDelete
                objectName: "autoDeleteCombo"
                Layout.preferredWidth: page.unit * 10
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
        Kirigami.Heading { level: 4; text: "Reminders" }
        Label {
            Layout.fillWidth: true
            text: "One notification a day when an app or title has been in front for the set time. Idle time is included."
            wrapMode: Text.Wrap
            opacity: 0.7
        }
        Repeater {
            model: page.values ? page.values.reminders : []
            delegate: RowLayout {
                required property var modelData
                required property int index
                Label {
                    Layout.preferredWidth: Math.min(page.unit * 18, page.width * 0.5)
                    text: modelData.match + " · " + modelData.minutes + (modelData.minutes === 1 ? " minute" : " minutes") + " a day"
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                }
                ToolButton {
                    objectName: "removeReminder_" + index
                    icon.name: "list-remove"
                    text: "Remove"
                    onClicked: {
                        var position = index;
                        page.change(function (next) { next.reminders.splice(position, 1); });
                    }
                }
            }
        }
        Flow {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            SuggestField {
                id: reminderMatch
                objectName: "reminderMatch"
                width: Math.min(page.unit * 18, page.width * 0.5)
                placeholder: "App name or title word"
                hint: page.reminderMatchText
                onAccepted: page.addReminder()
                onTextChanged: page.reminderMatchText = backend.matchText(text)
            }
            SpinBox {
                id: reminderMinutes
                objectName: "reminderMinutes"
                from: 1
                to: 1440
                value: 45
                stepSize: 5
                editable: true
            }
            Label {
                height: reminderMinutes.height
                verticalAlignment: Text.AlignVCenter
                text: "minutes a day"
            }
            Button {
                objectName: "addReminderButton"
                text: "Add"
                icon.name: "list-add"
                onClicked: page.addReminder()
            }
        }

        Label {
            objectName: "reminderPreview"
            Layout.fillWidth: true
            visible: text !== ""
            text: page.reminderMatchText
            wrapMode: Text.Wrap
            opacity: 0.7
            textFormat: Text.PlainText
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
                id: excludedRow
                required property string modelData
                required property int index
                readonly property var match: page.matchState[index] || ({ open: false, label: "" })
                spacing: Kirigami.Units.largeSpacing
                Rectangle {
                    objectName: "excludedDot_" + excludedRow.index
                    implicitWidth: page.unit * 0.6
                    implicitHeight: implicitWidth
                    radius: width / 2
                    color: excludedRow.match.open ? Kirigami.Theme.positiveTextColor : "transparent"
                    border.color: excludedRow.match.open ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.disabledTextColor
                }
                Label {
                    Layout.preferredWidth: Math.min(page.unit * 16, page.width * 0.36)
                    text: excludedRow.modelData
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                }
                Label {
                    objectName: "excludedState_" + excludedRow.index
                    Layout.preferredWidth: Math.min(page.unit * 12, page.width * 0.28)
                    text: excludedRow.match.label
                    color: excludedRow.match.open ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.textColor
                    font.bold: excludedRow.match.open
                    opacity: excludedRow.match.open ? 1 : 0.7
                    elide: Text.ElideRight
                }
                ToolButton {
                    objectName: "removeExcluded_" + excludedRow.index
                    icon.name: "list-remove"
                    text: "Remove"
                    onClicked: {
                        var position = excludedRow.index;
                        page.change(function (next) { next.excluded.splice(position, 1); });
                    }
                }
            }
        }
        RowLayout {
            SuggestField {
                id: excludedField
                objectName: "excludedField"
                Layout.preferredWidth: Math.min(page.unit * 18, page.width * 0.5)
                placeholder: "Title or app name"
                hint: page.excludedMatch
                onAccepted: page.addExcluded()
                onTextChanged: page.excludedMatch = backend.matchText(text)
            }
            Button {
                objectName: "addExcludedButton"
                text: "Add"
                icon.name: "list-add"
                onClicked: page.addExcluded()
            }
        }
        Label {
            objectName: "exclusionPreview"
            Layout.fillWidth: true
            visible: text !== ""
            text: page.excludedMatch
            wrapMode: Text.Wrap
            opacity: 0.7
            textFormat: Text.PlainText
        }
        // Room below the last field for its list of choices.
        Item { Layout.preferredHeight: page.unit * 2 }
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
            implicitWidth: page.unit * 9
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
            implicitWidth: page.unit * 5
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
            implicitWidth: page.unit * 5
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
        width: Math.min(page.unit * 24, parent.width * 0.9)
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
