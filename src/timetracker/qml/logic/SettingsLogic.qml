import QtQuick

// The settings and the actions on them, independent of their layout.
QtObject {
    id: logic

    property var values: null
    property string error: ""
    property bool startWithPc: false
    property bool widget: false
    property int pendingAutoDelete: 0
    // Set by the page while it is shown, so that "In use now" stays current.
    property bool active: false

    // The Private windows switch is the default exclusion. It has its own row, so
    // the list below it holds only the entries that were added.
    readonly property string privatePhrase: backend.privatePhrase
    readonly property bool privateWindows: !values || values.excluded.some(isPrivate)
    readonly property var excluded: values ? values.excluded.filter(function (p) { return !isPrivate(p); }) : []
    readonly property var reminders: values ? values.reminders : []

    // What each entry of `excluded` matches, in the order of that list.
    property var matchState: []
    property var privateState: ({ open: false, label: "" })
    // The words typed into the two input fields, and what they would match.
    property string excludedInput: ""
    property string reminderInput: ""
    property string excludedMatch: ""
    property string reminderMatch: ""

    readonly property var dayNames: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    readonly property var modeKeys: ["all", "hours", "off"]
    readonly property var modeLabels: ["All day", "Set hours", "Off"]
    readonly property var deleteChoices: [0, 7, 30, 90, 365]
    readonly property var deleteLabels: ["Forever", "7 days", "30 days", "90 days", "1 year"]
    readonly property var idleChoices: [180, 300, 600, 900, 1800]
    readonly property var idleLabels: ["3 minutes", "5 minutes", "10 minutes", "15 minutes", "30 minutes"]
    readonly property var awayChoices: [0, 1800, 3600, 7200, 14400]
    readonly property var awayLabels: ["Never", "30 minutes", "1 hour", "2 hours", "4 hours"]
    readonly property var themeKeys: ["system", "light", "dark"]
    readonly property var themeLabels: ["System", "Light", "Dark"]
    readonly property var timeKeys: ["system", "24", "12"]
    readonly property var timeLabels: ["System", "24-hour", "12-hour"]
    readonly property var designKeys: ["a", "b", "c"]
    readonly property var designLabels: ["KDE style", "Dashboard", "Compact"]
    readonly property var zoomLabels: appearance.zoomLevels.map(function (level) { return Math.round(level * 100) + "%"; })
    readonly property string zoomHint: "Shortcuts: Ctrl + scroll, Ctrl + plus, Ctrl + minus, Ctrl + 0"

    // The words of Settings. Names are short phrases. Notes say what a setting does.
    readonly property var words: ({
        timeFormat: "Time format",
        launch: "Launch at login",
        launchNote: "Starts the recorder when you sign in",
        widget: "Desktop widget",
        widgetNote: "Shows the recording status. Placed at the top right of the rightmost screen, and it can be moved afterwards.",
        dayStart: "Start of day",
        dayStartNote: "Activity before this time counts toward the previous day",
        idle: "Mark as idle after",
        idleNote: "No mouse or keyboard input for this long",
        away: "Mark as away after",
        awayNote: "Time without input for this long counts as away and is credited to no app",
        reminders: "A notification appears when an app, or a window title with the word, has been in front for the set time. Each reminder appears once a day. Idle time counts and time away does not.",
        data: "Data",
        deleteOld: "Keep records for",
        deleteOldNote: "Older records are deleted automatically",
        deleteTitle: "Delete old records",
        location: "Storage location",
        locationNote: "Records are saved as one CSV file per day",
        privateWindows: "Private windows",
        privateScope: "Detected in Gecko browsers such as Firefox and Zen. Chromium browsers do not mark private windows, so they are not detected.",
        privateOn: "Recorded by app name only",
        privateOff: "Titles of private windows are saved",
        excluded: "Excluded titles",
        excludedNote: "A window with one of these words in its title or app name is recorded by app name only. For example, “bank” hides the title of every window that has “bank” in it."
    })

    signal autoDeleteRequested()

    onExcludedInputChanged: excludedMatch = backend.matchText(excludedInput)
    onReminderInputChanged: reminderMatch = backend.matchText(reminderInput)

    readonly property Timer refresher: Timer {
        interval: 1000
        repeat: true
        running: logic.active
        onTriggered: logic.refreshMatches()
    }

    function isPrivate(phrase) {
        return phrase.toLowerCase() === privatePhrase.toLowerCase();
    }

    function refreshMatches() {
        if (!values) {
            return;
        }
        var states = backend.exclusionState([privatePhrase].concat(excluded));
        if (JSON.stringify(states[0]) !== JSON.stringify(privateState)) {
            privateState = states[0];
        }
        var rest = states.slice(1);
        if (JSON.stringify(rest) !== JSON.stringify(matchState)) {
            matchState = rest;
        }
        excludedMatch = backend.matchText(excludedInput);
        reminderMatch = backend.matchText(reminderInput);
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

    function setStartWithPc(enabled) {
        error = backend.setStartWithPc(enabled).message;
        startWithPc = backend.startWithPc();
    }

    function setWidget(enabled) {
        error = backend.setWidget(enabled).message;
        widget = backend.widgetEnabled();
    }

    function setPrivateWindows(enabled) {
        change(function (next) {
            next.excluded = next.excluded.filter(function (p) { return !logic.isPrivate(p); });
            if (enabled) {
                next.excluded.unshift(logic.privatePhrase);
            }
        });
    }

    function setMode(day, index) {
        change(function (next) { next.days[day].mode = modeKeys[index]; });
    }

    // `key` is "from" or "to". Restores the field if the time is not valid.
    function setHour(field, day, key) {
        setTime(field, values.days[day][key], function (next, value) { next.days[day][key] = value; });
    }

    function setDayStart(field) {
        setTime(field, values.dayStart, function (next, value) { next.dayStart = value; });
    }

    function setTimeFormat(index) {
        change(function (next) { next.timeFormat = timeKeys[index]; });
    }

    // Reads a field with AM or PM beside it in the 12-hour format, and restores it if the time is not valid.
    function readTimeField(field, current, edit) {
        var value = backend.parseTime(field.text, field.shownPeriod);
        if (value === "") {
            error = field.twelve ? "Enter a time such as 9:00 with AM or PM." : "Times use the 24-hour format HH:MM.";
            field.show(current);
            return;
        }
        if (value === current) {
            field.show(current);
            return;
        }
        change(function (next) { edit(next, value); });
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

    function idleText(seconds) {
        return seconds % 60 === 0 ? seconds / 60 + " minutes" : seconds + " seconds";
    }

    function setIdle(index) {
        change(function (next) { next.idleSeconds = idleChoices[index]; });
    }

    function awayText(seconds) {
        return seconds % 3600 === 0 ? seconds / 3600 + " hours" : seconds / 60 + " minutes";
    }

    function setAway(index) {
        change(function (next) { next.awaySeconds = awayChoices[index]; });
    }

    function chooseAutoDelete(index) {
        var days = deleteChoices[index];
        var current = values.autoDeleteDays;
        // A shorter limit deletes records at once, so it is confirmed.
        if (days > 0 && (current === 0 || days < current)) {
            pendingAutoDelete = days;
            autoDeleteRequested();
        } else {
            change(function (next) { next.autoDeleteDays = days; });
        }
    }

    function confirmAutoDelete() {
        change(function (next) { next.autoDeleteDays = pendingAutoDelete; });
    }

    // Both return whether something was added, so that the field can be cleared.
    function addExcluded(text) {
        var phrase = text.trim();
        if (phrase === "") {
            return false;
        }
        change(function (next) { next.excluded.push(phrase); });
        return true;
    }

    function removeExcluded(phrase) {
        change(function (next) { next.excluded = next.excluded.filter(function (p) { return p !== phrase; }); });
    }

    function addReminder(text, minutes) {
        var match = text.trim();
        if (match === "") {
            return false;
        }
        change(function (next) { next.reminders.push({ match: match, minutes: minutes }); });
        return true;
    }

    function removeReminder(index) {
        change(function (next) { next.reminders.splice(index, 1); });
    }
}
