import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// Settings as cards, with buttons that scroll to each.
Item {
    id: page

    required property var logic

    readonly property int unit: Theme.unit
    readonly property var values: logic.values
    readonly property int column: Math.min(width - Theme.pad * 3, Theme.column)
    readonly property bool narrow: column < unit * 33
    readonly property var sections: [
        { key: "general", text: "General" }, { key: "recording", text: "Recording" },
        { key: "reminders", text: "Reminders" }, { key: "records", text: "Data" },
        { key: "privacy", text: "Privacy" }
    ]

    function scrollTo(key) {
        var target = { general: generalSection, recording: recordingSection, reminders: reminderSection,
                       records: recordsSection, privacy: privacySection }[key];
        var top = target.mapToItem(body, 0, 0).y;
        flick.contentY = Math.max(0, Math.min(top, flick.contentHeight - flick.height));
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        ColumnLayout {
            // The same width and place as the cards below.
            Layout.leftMargin: (page.width - page.column) / 2
            Layout.preferredWidth: page.column
            Layout.maximumWidth: page.column
            Layout.topMargin: Theme.pad * 1.2
            Layout.bottomMargin: Theme.gap
            spacing: Theme.gap

            KText {
                text: "Settings"
                font.pointSize: Theme.size * 1.6
                font.bold: true
            }
            Flow {
                Layout.fillWidth: true
                // The words, not the buttons around them, start on the page's edge.
                Layout.leftMargin: -Math.round(page.unit * 0.7)
                spacing: Math.round(page.unit * 0.3)
                Repeater {
                    model: page.sections
                    delegate: KButton {
                        required property var modelData
                        variant: "ghost"
                        objectName: "section_" + modelData.key
                        text: modelData.text
                        onClicked: page.scrollTo(modelData.key)
                    }
                }
            }
            Rectangle {
                Layout.fillWidth: true
                visible: page.logic.error !== ""
                implicitHeight: errorText.implicitHeight + Theme.gap
                radius: Theme.smallRadius
                color: Theme.badSoft
                KText {
                    id: errorText
                    objectName: "settingsError"
                    x: Theme.gap
                    y: Theme.gap / 2
                    width: parent.width - Theme.gap * 2
                    text: page.logic.error
                    wrapMode: Text.Wrap
                }
            }
        }

        Flickable {
            id: flick
            objectName: "settingsScroll"
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: body.implicitHeight + Theme.pad * 3
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            T.ScrollBar.vertical: KScrollBar {}

            ColumnLayout {
                id: body
                x: (flick.width - width) / 2
                y: Theme.gap
                width: page.column
                spacing: Theme.pad * 1.4
                visible: page.values !== null

                Section {
                    id: generalSection
                    title: "General"

                    SettingRow {
                        title: page.logic.words.launch
                        note: backend.preview !== "" ? page.logic.words.previewNote : page.logic.words.launchNote
                        KSwitch {
                            objectName: "startWithPcSwitch"
                            enabled: backend.preview === ""
                            Accessible.name: page.logic.words.launch
                            checked: page.logic.startWithPc
                            onToggled: {
                                page.logic.setStartWithPc(checked);
                                checked = Qt.binding(function () { return page.logic.startWithPc; });
                            }
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: page.logic.words.widget
                        note: backend.preview !== "" ? page.logic.words.previewNote : page.logic.words.widgetNote
                        KSwitch {
                            objectName: "widgetSwitch"
                            enabled: backend.preview === ""
                            Accessible.name: page.logic.words.widget
                            checked: page.logic.widget
                            onToggled: {
                                page.logic.setWidget(checked);
                                checked = Qt.binding(function () { return page.logic.widget; });
                            }
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: "Theme"
                        narrow: page.narrow
                        KSelect {
                            objectName: "themeCombo"
                            Layout.preferredWidth: page.unit * 10
                            model: page.logic.themeLabels
                            currentIndex: page.logic.themeKeys.indexOf(appearance.theme)
                            onActivated: function (index) {
                                appearance.setTheme(page.logic.themeKeys[index]);
                                currentIndex = Qt.binding(function () { return page.logic.themeKeys.indexOf(appearance.theme); });
                            }
                        }
                    }
                    Divider { visible: appearance.layoutChoice }
                    SettingRow {
                        visible: appearance.layoutChoice
                        title: "Layout"
                        note: "The window starts again"
                        narrow: page.narrow
                        KSelect {
                            objectName: "designCombo"
                            Layout.preferredWidth: page.unit * 10
                            model: page.logic.designLabels
                            currentIndex: page.logic.designKeys.indexOf(appearance.design)
                            onActivated: function (index) {
                                appearance.setDesign(page.logic.designKeys[index]);
                            }
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: "Text size"
                        note: page.logic.zoomHint
                        narrow: page.narrow
                        KSelect {
                            objectName: "zoomCombo"
                            Layout.preferredWidth: page.unit * 10
                            model: page.logic.zoomLabels
                            currentIndex: appearance.zoomLevels.indexOf(appearance.zoom)
                            onActivated: function (index) {
                                appearance.setZoom(appearance.zoomLevels[index]);
                                currentIndex = Qt.binding(function () { return appearance.zoomLevels.indexOf(appearance.zoom); });
                            }
                        }
                    }
                }

                Section {
                    id: recordingSection
                    title: "Recording hours"

                    Repeater {
                        model: 7
                        delegate: SettingRow {
                            id: dayRow
                            required property int index
                            readonly property bool hours: !!page.values && page.values.days[index].mode === "hours"
                            title: page.logic.dayNames[index]
                            narrow: page.narrow
                            Layout.minimumHeight: Theme.control

                            KSelect {
                                objectName: "dayMode_" + dayRow.index
                                Layout.preferredWidth: page.unit * 10
                                model: page.logic.modeLabels
                                currentIndex: page.values ? page.logic.modeKeys.indexOf(page.values.days[dayRow.index].mode) : 0
                                onActivated: function (index) {
                                    page.logic.setMode(dayRow.index, index);
                                    currentIndex = Qt.binding(function () {
                                        return page.values ? page.logic.modeKeys.indexOf(page.values.days[dayRow.index].mode) : 0;
                                    });
                                }
                            }
                            // The room is kept, so that rows do not move when hours are chosen.
                            Item {
                                visible: !page.narrow || dayRow.hours
                                implicitWidth: hourFields.implicitWidth
                                implicitHeight: Theme.control
                                RowLayout {
                                    id: hourFields
                                    anchors.fill: parent
                                    spacing: Math.round(page.unit * 0.4)
                                    opacity: dayRow.hours ? 1 : 0
                                    KField {
                                        objectName: "dayFrom_" + dayRow.index
                                        readonly property var source: function () { return page.values ? page.values.days[dayRow.index].from : ""; }
                                        Layout.preferredWidth: page.unit * 4.4
                                        visible: dayRow.hours || !page.narrow
                                        enabled: dayRow.hours
                                        text: source()
                                        horizontalAlignment: Text.AlignHCenter
                                        onEditingFinished: page.logic.setHour(this, dayRow.index, "from")
                                    }
                                    KText {
                                        text: "to"
                                        color: Theme.muted
                                        visible: dayRow.hours
                                        Layout.preferredWidth: page.unit * 0.9
                                    }
                                    Item { visible: !dayRow.hours; Layout.preferredWidth: page.unit * 0.9 }
                                    KField {
                                        objectName: "dayTo_" + dayRow.index
                                        readonly property var source: function () { return page.values ? page.values.days[dayRow.index].to : ""; }
                                        Layout.preferredWidth: page.unit * 4.4
                                        visible: dayRow.hours || !page.narrow
                                        enabled: dayRow.hours
                                        text: source()
                                        horizontalAlignment: Text.AlignHCenter
                                        onEditingFinished: page.logic.setHour(this, dayRow.index, "to")
                                    }
                                }
                            }
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: page.logic.words.dayStart
                        note: page.logic.words.dayStartNote
                        narrow: page.narrow
                        KField {
                            objectName: "dayStartField"
                            readonly property var source: function () { return page.values ? page.values.dayStart : ""; }
                            Layout.preferredWidth: page.unit * 4.4
                            horizontalAlignment: Text.AlignHCenter
                            text: source()
                            onEditingFinished: page.logic.setDayStart(this)
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: page.logic.words.idle
                        note: page.logic.words.idleNote
                        narrow: page.narrow
                        KSelect {
                            objectName: "idleCombo"
                            Layout.preferredWidth: page.unit * 10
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
                    }
                }

                Section {
                    id: reminderSection
                    title: "Reminders"

                    KText {
                        Layout.fillWidth: true
                        text: page.logic.words.reminders
                        color: Theme.muted
                        wrapMode: Text.Wrap
                    }
                    Repeater {
                        model: page.logic.reminders
                        delegate: RowLayout {
                            id: reminderRow
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            spacing: Theme.gap
                            KText {
                                objectName: "reminderName"
                                property bool elidable: true
                                Layout.fillWidth: true
                                text: reminderRow.modelData.match
                                elide: Text.ElideRight
                            }
                            KText {
                                objectName: "reminderLimit"
                                Layout.preferredWidth: page.unit * (page.narrow ? 6 : 9)
                                text: reminderRow.modelData.minutes
                                      + (page.narrow ? " min a day" : reminderRow.modelData.minutes === 1 ? " minute a day" : " minutes a day")
                                color: Theme.muted
                                horizontalAlignment: Text.AlignRight
                            }
                            KButton {
                                objectName: "removeReminder_" + reminderRow.index
                                variant: "ghost"
                                glyph: "list-remove"
                                text: "Remove"
                                display: page.narrow ? T.AbstractButton.IconOnly : T.AbstractButton.TextBesideIcon
                                onClicked: page.logic.removeReminder(reminderRow.index)
                            }
                        }
                    }
                    Divider {}
                    GridLayout {
                        Layout.fillWidth: true
                        columns: page.narrow ? 2 : 4
                        columnSpacing: Theme.gap
                        rowSpacing: Theme.gap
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
                        KStepper {
                            id: reminderMinutes
                            objectName: "reminderMinutes"
                            from: 1
                            to: 1440
                            value: 45
                            stepSize: 5
                            editable: true
                        }
                        KText {
                            Layout.fillWidth: page.narrow
                            text: "minutes a day"
                            color: Theme.muted
                        }
                        KButton {
                            id: reminderAdd
                            objectName: "addReminderButton"
                            Layout.alignment: Qt.AlignRight
                            Layout.columnSpan: page.narrow ? 2 : 1
                            text: "Add"
                            glyph: "list-add"
                            variant: "primary"
                            onClicked: {
                                if (page.logic.addReminder(reminderMatch.text, reminderMinutes.value)) {
                                    reminderMatch.text = "";
                                }
                            }
                        }
                    }
                    KText {
                        objectName: "reminderPreview"
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: page.logic.reminderMatch
                        color: Theme.muted
                        wrapMode: Text.Wrap
                    }
                }

                Section {
                    id: recordsSection
                    title: page.logic.words.data

                    SettingRow {
                        title: page.logic.words.deleteOld
                        note: page.logic.words.deleteOldNote
                        narrow: page.narrow
                        KSelect {
                            objectName: "autoDeleteCombo"
                            Layout.preferredWidth: page.unit * 10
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
                    }
                    Divider {}
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        KText { text: page.logic.words.location }
                        KText {
                            text: page.logic.words.locationNote
                            color: Theme.muted
                            font.pointSize: Theme.size * 0.9
                        }
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: page.narrow ? 1 : 2
                        columnSpacing: Theme.gap
                        KField {
                            objectName: "dataPathField"
                            property bool elidable: true
                            Layout.fillWidth: true
                            readOnly: true
                            text: backend.dataPath
                        }
                        KButton {
                            objectName: "openFolderButton"
                            Layout.alignment: Qt.AlignRight
                            text: "Open folder"
                            glyph: "document-open-folder"
                            onClicked: backend.openDataFolder()
                        }
                    }
                }

                Section {
                    id: privacySection
                    title: "Privacy"

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.pad
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 0
                            KText {
                                Layout.fillWidth: true
                                text: page.logic.words.privateWindows
                                wrapMode: Text.Wrap
                            }
                            KText {
                                Layout.fillWidth: true
                                text: page.logic.privateWindows ? page.logic.words.privateOn : page.logic.words.privateOff
                                color: Theme.muted
                                font.pointSize: Theme.size * 0.9
                                wrapMode: Text.Wrap
                            }
                            KText {
                                Layout.fillWidth: true
                                text: page.logic.words.privateScope
                                color: Theme.muted
                                font.pointSize: Theme.size * 0.9
                                wrapMode: Text.Wrap
                            }
                            RowLayout {
                                visible: page.logic.privateWindows
                                spacing: Math.round(page.unit * 0.35)
                                Rectangle {
                                    objectName: "privateDot"
                                    implicitWidth: Math.round(page.unit * 0.6)
                                    implicitHeight: implicitWidth
                                    radius: width / 2
                                    color: page.logic.privateState.open ? Theme.good : "transparent"
                                    border.color: page.logic.privateState.open ? Theme.good : Theme.muted
                                }
                                KText {
                                    objectName: "privateState"
                                    text: page.logic.privateState.label
                                    color: page.logic.privateState.open ? Theme.good : Theme.muted
                                    font.pointSize: Theme.size * 0.9
                                    font.bold: page.logic.privateState.open
                                }
                            }
                        }
                        KSwitch {
                            objectName: "privateSwitch"
                            Accessible.name: "Private windows"
                            checked: page.logic.privateWindows
                            onToggled: {
                                page.logic.setPrivateWindows(checked);
                                checked = Qt.binding(function () { return page.logic.privateWindows; });
                            }
                        }
                    }
                    Divider {}
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        KText { text: page.logic.words.excluded }
                        KText {
                            Layout.fillWidth: true
                            text: page.logic.words.excludedNote
                            color: Theme.muted
                            font.pointSize: Theme.size * 0.9
                            wrapMode: Text.Wrap
                        }
                    }
                    Repeater {
                        model: page.logic.excluded
                        delegate: RowLayout {
                            id: excludedRow
                            required property string modelData
                            required property int index
                            readonly property var match: page.logic.matchState[index] || ({ open: false, label: "" })
                            Layout.fillWidth: true
                            spacing: Theme.gap
                            Rectangle {
                                objectName: "excludedDot_" + excludedRow.index
                                implicitWidth: Math.round(page.unit * 0.6)
                                implicitHeight: implicitWidth
                                radius: width / 2
                                color: excludedRow.match.open ? Theme.good : "transparent"
                                border.color: excludedRow.match.open ? Theme.good : Theme.muted
                            }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 0
                                KText {
                                    objectName: "excludedName"
                                    property bool elidable: true
                                    Layout.fillWidth: true
                                    text: excludedRow.modelData
                                    elide: Text.ElideRight
                                }
                                KText {
                                    objectName: "excludedState_" + excludedRow.index
                                    Layout.fillWidth: true
                                    visible: page.narrow
                                    text: excludedRow.match.label
                                    color: excludedRow.match.open ? Theme.good : Theme.muted
                                    font.pointSize: Theme.size * 0.9
                                    font.bold: excludedRow.match.open
                                    wrapMode: Text.Wrap
                                }
                            }
                            KText {
                                objectName: "excludedState_" + excludedRow.index
                                Layout.preferredWidth: page.unit * 11
                                visible: !page.narrow
                                horizontalAlignment: Text.AlignRight
                                text: excludedRow.match.label
                                color: excludedRow.match.open ? Theme.good : Theme.muted
                                font.bold: excludedRow.match.open
                            }
                            KButton {
                                objectName: "removeExcluded_" + excludedRow.index
                                variant: "ghost"
                                glyph: "list-remove"
                                text: "Remove"
                                display: page.narrow ? T.AbstractButton.IconOnly : T.AbstractButton.TextBesideIcon
                                onClicked: page.logic.removeExcluded(excludedRow.modelData)
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.gap
                        SuggestField {
                            id: excludedField
                            key: "excludedField"
                            Layout.fillWidth: true
                            placeholder: "Title or app name"
                            hint: page.logic.excludedMatch
                            onTextChanged: page.logic.excludedInput = text
                            onAccepted: excludedAdd.clicked()
                        }
                        KButton {
                            id: excludedAdd
                            objectName: "addExcludedButton"
                            text: "Add"
                            glyph: "list-add"
                            variant: "primary"
                            onClicked: {
                                if (page.logic.addExcluded(excludedField.text)) {
                                    excludedField.text = "";
                                }
                            }
                        }
                    }
                    KText {
                        objectName: "exclusionPreview"
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: page.logic.excludedMatch
                        color: Theme.muted
                        wrapMode: Text.Wrap
                    }
                }
                // Room below the last field for its list of choices.
                Item { Layout.preferredHeight: page.unit }
            }
        }
    }

    KDialog {
        id: autoDeleteDialog
        objectName: "autoDeleteDialog"
        title: page.logic.words.deleteTitle
        confirmText: "Turn on"
        confirmName: "confirmAutoDeleteButton"
        KText {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: "Records older than " + page.logic.pendingAutoDelete + " days will be deleted now and from then on."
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
