pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// Settings as cards.
Item {
    id: page

    required property var logic

    readonly property int unit: Theme.unit
    readonly property var values: logic.values
    readonly property int minimumWidth: Theme.pageMinimum
    readonly property int column: Math.min(Math.max(width, minimumWidth) - Theme.pad * 3, unit * 44)
    readonly property bool twelve: values ? logic.twelveHours(values.timeFormat) : false
    readonly property int choiceWidth: unit * 10
    readonly property int reminderLimitWidth: unit * 9
    readonly property int matchStateWidth: unit * 11
    // Remove and Add are equally wide in every list, so that the columns before them line up.
    readonly property int listButtonWidth: unit * 6
    // Knobs slide this long when a switch is turned.
    readonly property int slideMilliseconds: 90

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        ColumnLayout {
            // The same width and place as the cards below.
            Layout.leftMargin: (Math.max(page.width, page.minimumWidth) - page.column) / 2
            Layout.preferredWidth: page.column
            Layout.maximumWidth: page.column
            Layout.topMargin: Theme.pad * 1.2
            Layout.bottomMargin: Theme.gap
            spacing: Theme.gap

            KText {
                text: "Settings"
                font.pointSize: Theme.titleText
                font.bold: true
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
            contentWidth: Math.max(width, page.minimumWidth)
            contentHeight: body.implicitHeight + Theme.pad * 3
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            T.ScrollBar.vertical: KScrollBar {}
            T.ScrollBar.horizontal: KScrollBar {}

            ColumnLayout {
                id: body
                x: (flick.contentWidth - width) / 2
                y: Theme.gap
                width: page.column
                spacing: Theme.pad * 1.4
                visible: page.values !== null

                Section {
                    id: generalSection
                    key: "general"
                    title: "General"

                    SettingRow {
                        title: page.logic.words.launch
                        note: page.logic.words.launchNote
                        KSwitch {
                            objectName: "startWithPcSwitch"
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
                        note: page.logic.words.widgetNote
                        KSwitch {
                            objectName: "widgetSwitch"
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
                        KSelect {
                            objectName: "themeCombo"
                            Layout.preferredWidth: page.choiceWidth
                            model: page.logic.themeLabels
                            currentIndex: page.logic.themeKeys.indexOf(page.logic.appearance.theme)
                            onActivated: function (index) {
                                page.logic.appearance.setTheme(page.logic.themeKeys[index]);
                                currentIndex = Qt.binding(function () {
                                    return page.logic.themeKeys.indexOf(page.logic.appearance.theme);
                                });
                            }
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: page.logic.words.timeFormat
                        KSelect {
                            objectName: "timeFormatCombo"
                            Layout.preferredWidth: page.choiceWidth
                            model: page.logic.timeLabels
                            currentIndex: page.values ? page.logic.timeKeys.indexOf(page.values.timeFormat) : 0
                            onActivated: function (index) {
                                page.logic.setTimeFormat(index);
                                currentIndex = Qt.binding(function () {
                                    return page.values ? page.logic.timeKeys.indexOf(page.values.timeFormat) : 0;
                                });
                            }
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: "Text size"
                        note: page.logic.zoomHint
                        KSelect {
                            objectName: "zoomCombo"
                            Layout.preferredWidth: page.choiceWidth
                            model: page.logic.zoomLabels
                            currentIndex: page.logic.appearance.zoomLevels.indexOf(page.logic.appearance.zoom)
                            onActivated: function (index) {
                                page.logic.appearance.setZoom(page.logic.appearance.zoomLevels[index]);
                                currentIndex = Qt.binding(function () {
                                    return page.logic.appearance.zoomLevels.indexOf(page.logic.appearance.zoom);
                                });
                            }
                        }
                    }
                }

                Section {
                    id: recordingSection
                    key: "recording"
                    title: "Recording hours"

                    Repeater {
                        model: page.logic.dayNames.length
                        delegate: SettingRow {
                            id: dayRow
                            required property int index
                            readonly property bool hours: !!page.values && page.values.days[index].mode === "hours"
                            title: page.logic.dayNames[index]
                            Layout.minimumHeight: Theme.control

                            // The hours stand to the left of the choice, so that the choice keeps its place.
                            RowLayout {
                                visible: dayRow.hours
                                spacing: Theme.smallGap
                                TimeField {
                                    id: fromHour
                                    logic: page.logic
                                    fieldName: "dayFrom_" + dayRow.index
                                    twelve: page.twelve
                                    value: page.values ? page.values.days[dayRow.index].from : ""
                                    onEdited: page.logic.readTimeField(fromHour, value, function (next, time) {
                                        next.days[dayRow.index].from = time;
                                    })
                                }
                                KText {
                                    text: "to"
                                    color: Theme.muted
                                }
                                TimeField {
                                    id: toHour
                                    logic: page.logic
                                    fieldName: "dayTo_" + dayRow.index
                                    twelve: page.twelve
                                    value: page.values ? page.values.days[dayRow.index].to : ""
                                    onEdited: page.logic.readTimeField(toHour, value, function (next, time) {
                                        next.days[dayRow.index].to = time;
                                    })
                                }
                            }
                            KSelect {
                                objectName: "dayMode_" + dayRow.index
                                Layout.preferredWidth: page.choiceWidth
                                model: page.logic.modeLabels
                                currentIndex: page.values ? page.logic.modeKeys.indexOf(page.values.days[dayRow.index].mode) : 0
                                onActivated: function (index) {
                                    page.logic.setMode(dayRow.index, index);
                                    currentIndex = Qt.binding(function () {
                                        return page.values ? page.logic.modeKeys.indexOf(page.values.days[dayRow.index].mode) : 0;
                                    });
                                }
                            }
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: page.logic.words.dayStart
                        note: page.logic.words.dayStartNote
                        TimeField {
                            id: dayStart
                            logic: page.logic
                            fieldName: "dayStartField"
                            twelve: page.twelve
                            value: page.values ? page.values.dayStart : ""
                            onEdited: page.logic.readTimeField(dayStart, value, function (next, time) {
                                next.dayStart = time;
                            })
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: page.logic.words.idle
                        note: page.logic.words.idleNote
                        KSelect {
                            objectName: "idleCombo"
                            Layout.preferredWidth: page.choiceWidth
                            model: page.logic.idleLabels
                            currentIndex: page.values ? page.logic.idleChoices.indexOf(page.values.idleSeconds) : -1
                            displayText: currentIndex < 0 && page.values ? page.logic.idleText(page.values.idleSeconds) : currentText
                            onActivated: function (index) {
                                page.logic.setIdle(index);
                                currentIndex = Qt.binding(function () {
                                    return page.values ? page.logic.idleChoices.indexOf(page.values.idleSeconds) : -1;
                                });
                            }
                        }
                    }
                    Divider {}
                    SettingRow {
                        title: page.logic.words.away
                        note: page.logic.words.awayNote
                        KSelect {
                            objectName: "awayCombo"
                            Layout.preferredWidth: page.choiceWidth
                            model: page.logic.awayLabels
                            currentIndex: page.values ? page.logic.awayChoices.indexOf(page.values.awaySeconds) : -1
                            displayText: currentIndex < 0 && page.values ? page.logic.awayText(page.values.awaySeconds) : currentText
                            onActivated: function (index) {
                                page.logic.setAway(index);
                                currentIndex = Qt.binding(function () {
                                    return page.values ? page.logic.awayChoices.indexOf(page.values.awaySeconds) : -1;
                                });
                            }
                        }
                    }
                }

                Section {
                    id: reminderSection
                    key: "reminders"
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
                                Layout.preferredWidth: page.reminderLimitWidth
                                text: reminderRow.modelData.minutes + (reminderRow.modelData.minutes === 1 ? " minute a day" : " minutes a day")
                                color: Theme.muted
                                horizontalAlignment: Text.AlignRight
                            }
                            KButton {
                                objectName: "removeReminder_" + reminderRow.index
                                Layout.preferredWidth: page.listButtonWidth
                                variant: "ghost"
                                glyph: "list-remove"
                                text: "Remove"
                                onClicked: page.logic.removeReminder(reminderRow.index)
                            }
                        }
                    }
                    Divider {}
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 4
                        columnSpacing: Theme.gap
                        rowSpacing: Theme.gap
                        SuggestField {
                            id: reminderMatch
                            logic: page.logic
                            maximumLength: page.logic.longestPhrase
                            key: "reminderMatch"
                            Layout.fillWidth: true
                            placeholder: "App or window title"
                            hint: page.logic.reminderMatch
                            onTextChanged: page.logic.reminderInput = text
                            onAccepted: reminderAdd.clicked()
                        }
                        KStepper {
                            id: reminderMinutes
                            objectName: "reminderMinutes"
                            from: 1
                            to: page.logic.longestReminder
                            value: page.logic.usualReminder
                            stepSize: page.logic.reminderStep
                            editable: true
                        }
                        KText {
                            text: "minutes a day"
                            color: Theme.muted
                        }
                        KButton {
                            id: reminderAdd
                            objectName: "addReminderButton"
                            Layout.alignment: Qt.AlignRight
                            Layout.preferredWidth: page.listButtonWidth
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
                    key: "records"
                    title: page.logic.words.data

                    SettingRow {
                        title: page.logic.words.deleteOld
                        KSelect {
                            objectName: "autoDeleteCombo"
                            Layout.preferredWidth: page.choiceWidth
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
                            font.pointSize: Theme.smallText
                        }
                    }
                    GridLayout {
                        Layout.fillWidth: true
                        columns: 2
                        columnSpacing: Theme.gap
                        KField {
                            objectName: "dataPathField"
                            property bool elidable: true
                            Layout.fillWidth: true
                            readOnly: true
                            text: page.logic.dataPath
                        }
                        KButton {
                            objectName: "openFolderButton"
                            Layout.alignment: Qt.AlignRight
                            text: "Open folder"
                            glyph: "document-open-folder"
                            onClicked: page.logic.openDataFolder()
                        }
                    }
                }

                Section {
                    id: privacySection
                    key: "privacy"
                    title: "Privacy"

                    RowLayout {
                        Layout.fillWidth: true
                        // Three lines of text need more air than a name and its note.
                        Layout.topMargin: Theme.hairGap
                        Layout.bottomMargin: Theme.hairGap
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
                                font.pointSize: Theme.smallText
                                wrapMode: Text.Wrap
                            }
                            RowLayout {
                                visible: page.logic.privateWindows
                                // The state stands apart from the note.
                                Layout.topMargin: Theme.smallGap
                                spacing: Theme.smallGap
                                Rectangle {
                                    objectName: "privateDot"
                                    implicitWidth: Theme.dot
                                    implicitHeight: implicitWidth
                                    radius: width / 2
                                    color: page.logic.privateState.open ? Theme.good : "transparent"
                                    border.color: page.logic.privateState.open ? Theme.good : Theme.muted
                                }
                                KText {
                                    objectName: "privateState"
                                    text: page.logic.privateState.label
                                    color: page.logic.privateState.open ? Theme.good : Theme.muted
                                    font.pointSize: Theme.smallText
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
                            font.pointSize: Theme.smallText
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
                                implicitWidth: Theme.dot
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
                            }
                            KText {
                                objectName: "excludedState_" + excludedRow.index
                                Layout.preferredWidth: page.matchStateWidth
                                horizontalAlignment: Text.AlignRight
                                text: excludedRow.match.label
                                color: excludedRow.match.open ? Theme.good : Theme.muted
                                font.bold: excludedRow.match.open
                            }
                            KSelect {
                                objectName: "excludedMode_" + excludedRow.index
                                Layout.preferredWidth: page.choiceWidth
                                Accessible.name: excludedRow.modelData
                                model: page.logic.excludedLabels
                                currentIndex: page.logic.excludedMode(excludedRow.modelData)
                                onActivated: function (index) {
                                    page.logic.setExcludedMode(excludedRow.modelData, index);
                                }
                            }
                            KButton {
                                objectName: "removeExcluded_" + excludedRow.index
                                Layout.preferredWidth: page.listButtonWidth
                                variant: "ghost"
                                glyph: "list-remove"
                                text: "Remove"
                                onClicked: page.logic.removeExcluded(excludedRow.modelData)
                            }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.gap
                        SuggestField {
                            id: excludedField
                            logic: page.logic
                            maximumLength: page.logic.longestPhrase
                            key: "excludedField"
                            Layout.fillWidth: true
                            placeholder: "App or window title"
                            hint: page.logic.excludedMatch
                            onTextChanged: page.logic.excludedInput = text
                            onAccepted: excludedAdd.clicked()
                        }
                        KSelect {
                            id: excludedMode
                            objectName: "excludedModeAdd"
                            Layout.preferredWidth: page.choiceWidth
                            model: page.logic.excludedLabels
                        }
                        KButton {
                            id: excludedAdd
                            objectName: "addExcludedButton"
                            Layout.preferredWidth: page.listButtonWidth
                            text: "Add"
                            glyph: "list-add"
                            variant: "primary"
                            onClicked: {
                                if (page.logic.addExcluded(excludedField.text, excludedMode.currentIndex)) {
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

    // A heading above a card of settings.
    component Section: ColumnLayout {
        id: section

        default property alias items: card.content
        property string title: ""
        property string key: ""

        objectName: "section_" + key
        Layout.fillWidth: true
        spacing: Theme.gap

        KText {
            text: section.title
            font.bold: true
            font.pointSize: Theme.headingText
        }
        KCard {
            id: card
            Layout.fillWidth: true
            spacing: Theme.gap
        }
    }

    // A setting's name and note on the left, its controls on the right.
    component SettingRow: GridLayout {
        id: row

        default property alias controls: right.data
        property string title: ""
        property string note: ""

        Layout.fillWidth: true
        Layout.minimumHeight: Theme.control
        columns: 2
        columnSpacing: Theme.pad
        rowSpacing: Theme.gap

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0
            KText {
                objectName: "settingName"
                Layout.fillWidth: true
                text: row.title
                wrapMode: Text.Wrap
            }
            KText {
                Layout.fillWidth: true
                visible: text !== ""
                text: row.note
                color: Theme.muted
                font.pointSize: Theme.smallText
                wrapMode: Text.Wrap
            }
        }
        RowLayout {
            id: right
            Layout.alignment: Qt.AlignRight
            spacing: Theme.gap
        }
    }

    component Divider: Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: Theme.border
    }

    component KSwitch: T.Switch {
        id: control

        readonly property int knobMargin: 3

        implicitWidth: indicator.width + (text !== "" ? spacing + label.implicitWidth : 0)
        implicitHeight: Theme.control
        spacing: Theme.mediumGap
        font.pointSize: Theme.size
        opacity: enabled ? 1 : Theme.disabledOpacity

        indicator: Rectangle {
            implicitWidth: trackWidth
            readonly property int trackWidth: Math.round(Theme.unit * 2.2)
            implicitHeight: knobHeight
            readonly property int knobHeight: Math.round(Theme.unit * 1.2)
            y: Math.round((control.height - height) / 2)
            radius: height / 2
            color: control.checked ? Theme.accent : Theme.raised
            border.width: control.visualFocus ? Theme.focusBorder : 1
            border.color: control.visualFocus ? Theme.text : control.checked ? Theme.accent : Theme.muted

            Rectangle {
                width: parent.height - control.knobMargin * 2
                height: width
                radius: width / 2
                y: control.knobMargin
                x: control.checked ? parent.width - width - control.knobMargin : control.knobMargin
                color: control.checked ? Theme.accentText : Theme.muted
                Behavior on x { NumberAnimation { duration: page.slideMilliseconds } }
            }
        }
        contentItem: Text {
            id: label
            visible: control.text !== ""
            leftPadding: control.indicator.width + control.spacing
            verticalAlignment: Text.AlignVCenter
            text: control.text
            color: Theme.text
            font: control.font
        }
    }

    component KStepper: T.SpinBox {
        id: control

        readonly property int buttonWidth: Math.round(Theme.unit * 1.4)
        readonly property int symbolSize: Math.round(Theme.unit * 0.8)

        readonly property int usualWidth: Theme.unit * 6

        implicitWidth: usualWidth
        implicitHeight: Theme.control
        leftPadding: down.indicator.width
        rightPadding: up.indicator.width
        font.pointSize: Theme.size
        validator: IntValidator {
            bottom: control.from
            top: control.to
        }

        contentItem: TextInput {
            text: control.displayText
            color: Theme.text
            selectionColor: Theme.accent
            selectedTextColor: Theme.accentText
            font: control.font
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            readOnly: !control.editable
            validator: control.validator
            inputMethodHints: Qt.ImhDigitsOnly
            selectByMouse: true
        }
        down.indicator: Rectangle {
            x: 1
            y: 1
            width: control.buttonWidth
            height: control.height - 2
            radius: Theme.smallRadius
            color: control.down.pressed ? Theme.border : control.down.hovered ? Theme.raised : "transparent"
            KIcon {
                anchors.centerIn: parent
                width: control.symbolSize
                height: width
                name: "value-decrease"
                color: Theme.muted
            }
        }
        up.indicator: Rectangle {
            x: control.width - width - 1
            y: 1
            width: control.buttonWidth
            height: control.height - 2
            radius: Theme.smallRadius
            color: control.up.pressed ? Theme.border : control.up.hovered ? Theme.raised : "transparent"
            KIcon {
                anchors.centerIn: parent
                width: control.symbolSize
                height: width
                name: "value-increase"
                color: Theme.muted
            }
        }
        background: Rectangle {
            radius: Theme.smallRadius
            color: Theme.surface
            border.width: control.activeFocus ? Theme.focusBorder : 1
            border.color: control.activeFocus ? Theme.accent : Theme.strongBorder
        }
    }
}
