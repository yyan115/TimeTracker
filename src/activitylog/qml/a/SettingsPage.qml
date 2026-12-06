import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "parts"

// Settings in four tabs.
ColumnLayout {
    id: page

    required property var logic
    property bool compact: false
    signal menuRequested()

    readonly property int unit: appearance.unit
    readonly property int gap: Kirigami.Units.largeSpacing
    readonly property var values: logic.values
    readonly property var sections: ["general", "recording", "reminders", "privacy"]
    readonly property int formWidth: Math.min(width - unit * 2, unit * 44)
    readonly property bool narrow: formWidth < unit * 30

    spacing: 0

    PageHeader {
        Layout.fillWidth: true
        compact: page.compact
        onMenuRequested: page.menuRequested()
        title: "Settings"
    }

    TabBar {
        id: tabs
        Layout.fillWidth: true
        Repeater {
            model: ["General", "Recording", "Reminders", "Privacy"]
            TabButton {
                required property string modelData
                required property int index
                objectName: "section_" + page.sections[index]
                text: modelData
                implicitHeight: Math.round(page.unit * 1.8)
            }
        }
    }

    Label {
        objectName: "settingsError"
        Layout.fillWidth: true
        Layout.margins: page.gap
        visible: page.logic.error !== ""
        text: page.logic.error
        color: Kirigami.Theme.textColor
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        background: Rectangle {
            color: Qt.alpha(Kirigami.Theme.negativeTextColor, 0.15)
            radius: Kirigami.Units.cornerRadius
        }
        padding: Kirigami.Units.smallSpacing
    }

    StackLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        currentIndex: tabs.currentIndex

        // General
        Tab {
            Kirigami.FormLayout {
                Layout.fillWidth: true
                wideMode: !page.narrow
                visible: page.values !== null

                Switch {
                    objectName: "startWithPcSwitch"
                    Kirigami.FormData.label: page.logic.words.launch + ":"
                    enabled: backend.preview === ""
                    checked: page.logic.startWithPc
                    onToggled: {
                        page.logic.setStartWithPc(checked);
                        checked = Qt.binding(function () { return page.logic.startWithPc; });
                    }
                }
                Switch {
                    objectName: "widgetSwitch"
                    Kirigami.FormData.label: page.logic.words.widget + ":"
                    enabled: backend.preview === ""
                    checked: page.logic.widget
                    onToggled: {
                        page.logic.setWidget(checked);
                        checked = Qt.binding(function () { return page.logic.widget; });
                    }
                }
                Label {
                    visible: backend.preview !== ""
                    text: "Not available in a preview"
                    opacity: 0.75
                }

                Kirigami.Separator {
                    Kirigami.FormData.isSection: true
                    Kirigami.FormData.label: "Appearance"
                }
                ComboBox {
                    objectName: "themeCombo"
                    Kirigami.FormData.label: "Theme:"
                    Layout.preferredWidth: page.unit * 12
                    model: page.logic.themeLabels
                    currentIndex: page.logic.themeKeys.indexOf(appearance.theme)
                    onActivated: function (index) {
                        appearance.setTheme(page.logic.themeKeys[index]);
                        currentIndex = Qt.binding(function () { return page.logic.themeKeys.indexOf(appearance.theme); });
                    }
                }
                ComboBox {
                    objectName: "designCombo"
                    visible: appearance.layoutChoice
                    Kirigami.FormData.label: "Layout:"
                    Layout.preferredWidth: page.unit * 12
                    model: page.logic.designLabels
                    currentIndex: page.logic.designKeys.indexOf(appearance.design)
                    onActivated: function (index) {
                        // The window starts again with the new layout.
                        appearance.setDesign(page.logic.designKeys[index]);
                    }
                }
                ComboBox {
                    objectName: "zoomCombo"
                    Kirigami.FormData.label: "Text size:"
                    Layout.preferredWidth: page.unit * 12
                    model: page.logic.zoomLabels
                    currentIndex: appearance.zoomLevels.indexOf(appearance.zoom)
                    onActivated: function (index) {
                        appearance.setZoom(appearance.zoomLevels[index]);
                        currentIndex = Qt.binding(function () { return appearance.zoomLevels.indexOf(appearance.zoom); });
                    }
                }
                Label {
                    Layout.maximumWidth: page.unit * 24
                    text: page.logic.zoomHint
                    wrapMode: Text.Wrap
                    opacity: 0.75
                }

                Kirigami.Separator {
                    Kirigami.FormData.isSection: true
                    Kirigami.FormData.label: page.logic.words.data
                }
                ComboBox {
                    objectName: "autoDeleteCombo"
                    Kirigami.FormData.label: page.logic.words.deleteOld + ":"
                    Layout.preferredWidth: page.unit * 12
                    model: page.logic.deleteLabels
                    currentIndex: page.values ? page.logic.deleteChoices.indexOf(page.values.autoDeleteDays) : 0
                    displayText: currentIndex < 0 && page.values ? page.values.autoDeleteDays + " days" : currentText
                    onActivated: function (index) {
                        page.logic.chooseAutoDelete(index);
                        currentIndex = Qt.binding(function () {
                            return page.values ? page.logic.deleteChoices.indexOf(page.values.autoDeleteDays) : 0;
                        });
                    }
                }
                TextField {
                    objectName: "dataPathField"
                    property bool elidable: true
                    horizontalAlignment: Text.AlignLeft
                    Kirigami.FormData.label: page.logic.words.location + ":"
                    Layout.preferredWidth: page.unit * 20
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
        }

        // Recording
        Tab {
            Kirigami.FormLayout {
                Layout.fillWidth: true
                wideMode: !page.narrow
                visible: page.values !== null

                Repeater {
                    model: 7
                    delegate: GridLayout {
                        id: dayRow
                        required property int index
                        readonly property bool hours: !!page.values && page.values.days[index].mode === "hours"
                        Kirigami.FormData.label: page.logic.dayNames[index] + ":"
                        // Hours stand beside the choice, or below it in a narrow window.
                        columns: page.narrow ? 1 : 2
                        columnSpacing: page.gap

                        ComboBox {
                            objectName: "dayMode_" + dayRow.index
                            Layout.preferredWidth: page.unit * 9
                            model: page.logic.modeLabels
                            currentIndex: page.values ? page.logic.modeKeys.indexOf(page.values.days[dayRow.index].mode) : 0
                            onActivated: function (index) {
                                page.logic.setMode(dayRow.index, index);
                                currentIndex = Qt.binding(function () {
                                    return page.values ? page.logic.modeKeys.indexOf(page.values.days[dayRow.index].mode) : 0;
                                });
                            }
                        }
                        RowLayout {
                            // The room is kept, so that rows do not move when hours are chosen.
                            opacity: dayRow.hours ? 1 : 0
                            visible: !page.narrow || dayRow.hours
                            spacing: Kirigami.Units.smallSpacing
                            TextField {
                                objectName: "dayFrom_" + dayRow.index
                                readonly property var source: function () { return page.values ? page.values.days[dayRow.index].from : ""; }
                                Layout.preferredWidth: page.unit * 4.5
                                enabled: dayRow.hours
                                visible: dayRow.hours
                                text: source()
                                horizontalAlignment: Text.AlignHCenter
                                onEditingFinished: page.logic.setHour(this, dayRow.index, "from")
                            }
                            Label { text: "to"; visible: dayRow.hours }
                            TextField {
                                objectName: "dayTo_" + dayRow.index
                                readonly property var source: function () { return page.values ? page.values.days[dayRow.index].to : ""; }
                                Layout.preferredWidth: page.unit * 4.5
                                enabled: dayRow.hours
                                visible: dayRow.hours
                                text: source()
                                horizontalAlignment: Text.AlignHCenter
                                onEditingFinished: page.logic.setHour(this, dayRow.index, "to")
                            }
                            Item { Layout.preferredWidth: page.unit * 11; visible: !dayRow.hours }
                        }
                    }
                }

                Kirigami.Separator { Kirigami.FormData.isSection: true }
                TextField {
                    objectName: "dayStartField"
                    readonly property var source: function () { return page.values ? page.values.dayStart : ""; }
                    Kirigami.FormData.label: "Day starts at:"
                    Layout.preferredWidth: page.unit * 4.5
                    Layout.maximumWidth: page.unit * 4.5
                    horizontalAlignment: Text.AlignHCenter
                    text: source()
                    onEditingFinished: page.logic.setDayStart(this)
                }
                ComboBox {
                    objectName: "idleCombo"
                    Kirigami.FormData.label: "Idle after:"
                    Layout.preferredWidth: page.unit * 9
                    model: page.logic.idleLabels
                    currentIndex: page.values ? page.logic.idleChoices.indexOf(page.values.idleSeconds) : 1
                    displayText: currentIndex < 0 && page.values ? page.logic.idleText(page.values.idleSeconds) : currentText
                    onActivated: function (index) {
                        page.logic.setIdle(index);
                        currentIndex = Qt.binding(function () {
                            return page.values ? page.logic.idleChoices.indexOf(page.values.idleSeconds) : 1;
                        });
                    }
                }
                Label {
                    Layout.maximumWidth: page.unit * 20
                    text: page.logic.words.idleNote
                    wrapMode: Text.Wrap
                    opacity: 0.75
                }
            }
        }

        // Reminders
        Tab {
            Label {
                Layout.fillWidth: true
                text: page.logic.words.reminders
                wrapMode: Text.Wrap
                opacity: 0.75
            }
            Card {
                Layout.fillWidth: true
                padding: Kirigami.Units.smallSpacing
                spacing: 0

                Label {
                    Layout.margins: Kirigami.Units.smallSpacing
                    visible: page.logic.reminders.length === 0
                    text: "No reminders"
                    opacity: 0.75
                }
                Repeater {
                    model: page.logic.reminders
                    delegate: RowLayout {
                        id: reminderRow
                        required property var modelData
                        required property int index
                        Layout.fillWidth: true
                        Layout.minimumHeight: Math.round(page.unit * 2.2)
                        spacing: page.gap
                        Label {
                            objectName: "reminderName"
                            property bool elidable: true
                            horizontalAlignment: Text.AlignLeft
                            Layout.fillWidth: true
                            Layout.leftMargin: Kirigami.Units.smallSpacing
                            text: reminderRow.modelData.match
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }
                        Label {
                            objectName: "reminderLimit"
                            Layout.preferredWidth: page.unit * (page.narrow ? 6 : 10)
                            text: reminderRow.modelData.minutes
                                  + (page.narrow ? " min a day" : reminderRow.modelData.minutes === 1 ? " minute a day" : " minutes a day")
                            horizontalAlignment: Text.AlignRight
                        }
                        ToolButton {
                            objectName: "removeReminder_" + reminderRow.index
                            icon.name: "list-remove"
                            text: "Remove"
                            display: page.narrow ? AbstractButton.IconOnly : AbstractButton.TextBesideIcon
                            onClicked: page.logic.removeReminder(reminderRow.index)
                        }
                    }
                }
            }
            GridLayout {
                Layout.fillWidth: true
                Layout.rightMargin: Kirigami.Units.smallSpacing
                columns: page.narrow ? 2 : 4
                columnSpacing: page.gap
                SuggestField {
                    id: reminderMatch
                    key: "reminderMatch"
                    Layout.fillWidth: true
                    Layout.columnSpan: page.narrow ? 2 : 1
                    placeholder: "App or title word"
                    hint: page.logic.reminderMatch
                    onTextChanged: page.logic.reminderInput = text
                    onAccepted: reminderAdd.clicked()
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
                    Layout.fillWidth: page.narrow
                    text: "minutes a day"
                }
                Button {
                    id: reminderAdd
                    objectName: "addReminderButton"
                    Layout.alignment: Qt.AlignRight
                    Layout.columnSpan: page.narrow ? 2 : 1
                    text: "Add"
                    icon.name: "list-add"
                    onClicked: {
                        if (page.logic.addReminder(reminderMatch.text, reminderMinutes.value)) {
                            reminderMatch.text = "";
                        }
                    }
                }
            }
            Label {
                objectName: "reminderPreview"
                Layout.fillWidth: true
                // The room is kept, so that nothing moves while typing.
                text: page.logic.reminderMatch
                wrapMode: Text.Wrap
                opacity: 0.75
                textFormat: Text.PlainText
            }
        }

        // Privacy
        Tab {
            Card {
                Layout.fillWidth: true
                RowLayout {
                    Layout.fillWidth: true
                    spacing: page.gap
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Label {
                            Layout.fillWidth: true
                            text: page.logic.words.privateWindows
                            font.bold: true
                            wrapMode: Text.Wrap
                        }
                        Label {
                            Layout.fillWidth: true
                            text: page.logic.privateWindows ? page.logic.words.privateOn
                                                            : page.logic.words.privateOff
                            wrapMode: Text.Wrap
                            opacity: 0.75
                        }
                        Label {
                            Layout.fillWidth: true
                            text: page.logic.words.privateScope
                            wrapMode: Text.Wrap
                            opacity: 0.75
                        }
                        RowLayout {
                            visible: page.logic.privateWindows
                            spacing: Kirigami.Units.smallSpacing
                            Rectangle {
                                objectName: "privateDot"
                                implicitWidth: page.unit * 0.6
                                implicitHeight: implicitWidth
                                radius: width / 2
                                color: page.logic.privateState.open ? Kirigami.Theme.positiveTextColor : "transparent"
                                border.color: page.logic.privateState.open ? Kirigami.Theme.positiveTextColor
                                                                           : Qt.alpha(Kirigami.Theme.textColor, 0.5)
                            }
                            Label {
                                objectName: "privateState"
                                text: page.logic.privateState.label
                                font.bold: page.logic.privateState.open
                                opacity: page.logic.privateState.open ? 1 : 0.75
                            }
                        }
                    }
                    Switch {
                        objectName: "privateSwitch"
                        Accessible.name: "Private windows"
                        checked: page.logic.privateWindows
                        onToggled: {
                            page.logic.setPrivateWindows(checked);
                            checked = Qt.binding(function () { return page.logic.privateWindows; });
                        }
                    }
                }
            }

            Kirigami.Heading {
                Layout.topMargin: page.gap
                level: 4
                text: page.logic.words.excluded
            }
            Label {
                Layout.fillWidth: true
                text: page.logic.words.excludedNote
                wrapMode: Text.Wrap
                opacity: 0.75
            }
            Card {
                Layout.fillWidth: true
                padding: Kirigami.Units.smallSpacing
                spacing: 0

                Label {
                    Layout.margins: Kirigami.Units.smallSpacing
                    visible: page.logic.excluded.length === 0
                    text: "No entries"
                    opacity: 0.75
                }
                Repeater {
                    model: page.logic.excluded
                    delegate: RowLayout {
                        id: excludedRow
                        required property string modelData
                        required property int index
                        readonly property var match: page.logic.matchState[index] || ({ open: false, label: "" })
                        Layout.fillWidth: true
                        Layout.minimumHeight: Math.round(page.unit * 2.2)
                        spacing: page.gap
                        Rectangle {
                            objectName: "excludedDot_" + excludedRow.index
                            Layout.leftMargin: Kirigami.Units.smallSpacing
                            implicitWidth: page.unit * 0.6
                            implicitHeight: implicitWidth
                            radius: width / 2
                            color: excludedRow.match.open ? Kirigami.Theme.positiveTextColor : "transparent"
                            border.color: excludedRow.match.open ? Kirigami.Theme.positiveTextColor
                                                                 : Qt.alpha(Kirigami.Theme.textColor, 0.5)
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            Label {
                                objectName: "excludedName"
                                property bool elidable: true
                                horizontalAlignment: Text.AlignLeft
                                Layout.fillWidth: true
                                text: excludedRow.modelData
                                elide: Text.ElideRight
                                textFormat: Text.PlainText
                            }
                            Label {
                                objectName: "excludedState_" + excludedRow.index
                                property bool elidable: true
                                horizontalAlignment: Text.AlignLeft
                                Layout.fillWidth: true
                                visible: page.narrow
                                text: excludedRow.match.label
                                font.bold: excludedRow.match.open
                                opacity: excludedRow.match.open ? 1 : 0.75
                                elide: Text.ElideRight
                            }
                        }
                        Label {
                            objectName: "excludedState_" + excludedRow.index
                            Layout.preferredWidth: page.unit * 12
                            visible: !page.narrow
                            text: excludedRow.match.label
                            font.bold: excludedRow.match.open
                            opacity: excludedRow.match.open ? 1 : 0.75
                        }
                        ToolButton {
                            objectName: "removeExcluded_" + excludedRow.index
                            icon.name: "list-remove"
                            text: "Remove"
                            display: page.narrow ? AbstractButton.IconOnly : AbstractButton.TextBesideIcon
                            onClicked: page.logic.removeExcluded(excludedRow.modelData)
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.rightMargin: Kirigami.Units.smallSpacing
                spacing: page.gap
                SuggestField {
                    id: excludedField
                    key: "excludedField"
                    Layout.fillWidth: true
                    placeholder: "Title or app name"
                    hint: page.logic.excludedMatch
                    onTextChanged: page.logic.excludedInput = text
                    onAccepted: excludedAdd.clicked()
                }
                Button {
                    id: excludedAdd
                    objectName: "addExcludedButton"
                    text: "Add"
                    icon.name: "list-add"
                    onClicked: {
                        if (page.logic.addExcluded(excludedField.text)) {
                            excludedField.text = "";
                        }
                    }
                }
            }
            Label {
                objectName: "exclusionPreview"
                Layout.fillWidth: true
                text: page.logic.excludedMatch
                wrapMode: Text.Wrap
                opacity: 0.75
                textFormat: Text.PlainText
            }
        }
    }

    // One scrolling tab with a centred column.
    component Tab: ScrollView {
        id: tab
        default property alias content: column.data
        objectName: "settingsScroll"
        contentWidth: availableWidth
        clip: true

        Item {
            width: tab.availableWidth
            implicitHeight: column.implicitHeight + page.unit * 4

            ColumnLayout {
                id: column
                anchors.horizontalCenter: parent.horizontalCenter
                y: page.unit
                width: page.formWidth
                spacing: page.gap
            }
        }
    }

    Dialog {
        id: autoDeleteDialog
        objectName: "autoDeleteDialog"
        title: page.logic.words.deleteTitle
        modal: true
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(page.unit * 24, parent.width * 0.9)
        Label {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Records older than " + page.logic.pendingAutoDelete + " days will be deleted now and from then on."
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
        onAccepted: page.logic.confirmAutoDelete()
    }

    Connections {
        target: page.logic
        function onAutoDeleteRequested() {
            autoDeleteDialog.open();
        }
    }
}
