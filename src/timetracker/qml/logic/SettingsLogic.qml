import QtQuick

// The settings and the actions on them, independent of their layout.
QtObject {
    id: logic

    required property var backend
    required property var appearance

    property var values: null
    property string error: ""
    property bool startWithPc: false
    property bool widget: false
    property int pendingAutoDelete: 0
    // Set by the page while it is shown, so that "In use now" stays current.
    property bool active: false
    readonly property int refreshMilliseconds: 1000
    readonly property int minuteSeconds: 60
    readonly property int hourSeconds: 3600

    // The Private windows switch is the default exclusion. It has its own row, so
    // the list below it holds only the entries that were added.
    readonly property string privatePhrase: backend.privatePhrase
    readonly property bool privateWindows: !values || values.excluded.some(isPrivate)
    readonly property var excluded: values ? values.excluded.filter(function (p) { return !isPrivate(p); }) : []
    // For each excluded entry, what happens to its windows.
    readonly property var excludedLabels: ["Hide title", "Don't record"]
    readonly property var ignored: values ? values.ignored : []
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
    readonly property var deleteLabels: ["Never", "7 days", "30 days", "90 days", "1 year"]
    readonly property var idleChoices: [0, 180, 300, 600, 900, 1800]
    readonly property var idleLabels: ["Never", "3 minutes", "5 minutes", "10 minutes", "15 minutes", "30 minutes"]
    readonly property var awayChoices: [0, 1800, 3600, 7200, 14400]
    readonly property var awayLabels: ["Never", "30 minutes", "1 hour", "2 hours", "4 hours"]
    readonly property var themeKeys: ["system", "light", "dark"]
    readonly property var themeLabels: ["System", "Light", "Dark"]
    readonly property var timeKeys: ["system", "24", "12"]
    readonly property var timeLabels: ["System", "24-hour", "12-hour"]
    readonly property var zoomLabels: appearance.zoomLevels.map(function (level) { return Math.round(level * 100) + "%"; })
    readonly property string dataPath: backend.dataPath
    // Limits of a reminder, in minutes a day, and of what can be added.
    readonly property int longestReminder: backend.longestReminder
    readonly property int mostReminders: backend.mostReminders
    readonly property int longestPhrase: backend.longestPhrase
    readonly property int usualReminder: 45
    readonly property int reminderStep: 5
    readonly property string zoomHint: "Shortcuts: Ctrl + plus, Ctrl + minus, Ctrl + 0"

    // The words of Settings. Names are short phrases. Notes say what a setting does.
    readonly property var words: ({
        timeFormat: "Time format",
        launch: "Start at login",
        launchNote: "Starts the recorder when you sign in.",
        widget: "Desktop widget",
        widgetNote: "Placed at the top right of the rightmost screen by default.",
        dayStart: "Start of day",
        dayStartNote: "Activity before this time counts toward the previous day.",
        idle: "Idle after",
        idleNote: "Time without mouse or keyboard input for this long counts as idle.",
        away: "Away after",
        awayNote: "Time without input for this long counts as away and is credited to no app.",
        reminders: "A notification appears when an app or a matching window title has been active for longer than the set time.",
        data: "Data",
        deleteOld: "Delete records after",
        deleteTitle: "Delete old records",
        location: "Storage location",
        locationNote: "Records are saved as one CSV file per day.",
        privateWindows: "Private windows",
        privateOn: "Private windows in Gecko browsers like Firefox and Zen are saved by app name only. Chromium browsers are currently not supported.",
        privateOff: "Titles of private windows are saved.",
        excluded: "Excluded apps and titles",
        excludedNote: "Matching windows are saved by app name only or not recorded entirely."
    })

    signal autoDeleteRequested()

    onExcludedInputChanged: excludedMatch = backend.matchText(excludedInput)
    onReminderInputChanged: reminderMatch = backend.matchText(reminderInput)

    readonly property Timer refresher: Timer {
        interval: logic.refreshMilliseconds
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
        let states = backend.exclusionState([privatePhrase].concat(excluded));
        if (JSON.stringify(states[0]) !== JSON.stringify(privateState)) {
            privateState = states[0];
        }
        let rest = states.slice(1);
        if (JSON.stringify(rest) !== JSON.stringify(matchState)) {
            matchState = rest;
        }
        excludedMatch = backend.matchText(excludedInput);
        reminderMatch = backend.matchText(reminderInput);
    }

    function suggest(typed) {
        return backend.suggest(typed);
    }

    function timeParts(saved, twelve) {
        return backend.timeParts(saved, twelve);
    }

    function twelveHours(format) {
        return backend.twelveHours(format);
    }

    function openDataFolder() {
        backend.openDataFolder();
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
        let next = JSON.parse(JSON.stringify(values));
        edit(next);
        let result = backend.saveSettings(next);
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
            next.ignored = next.ignored.filter(function (p) { return !logic.isPrivate(p); });
            if (enabled) {
                next.excluded.unshift(logic.privatePhrase);
            }
        });
    }

    function setMode(day, index) {
        change(function (next) { next.days[day].mode = modeKeys[index]; });
    }

    function setTimeFormat(index) {
        change(function (next) { next.timeFormat = timeKeys[index]; });
    }

    // Reads a field with AM or PM beside it in the 12-hour format, and restores it if the time is not valid.
    function readTimeField(field, current, edit) {
        let value = backend.parseTime(field.text, field.shownPeriod);
        if (value === "") {
            error = field.twelve ? "Enter a time such as 9:00 with AM or PM." : "Times use the 24-hour format HH:MM.";
            field.show(current);
            return;
        }
        error = "";
        if (value !== current) {
            change(function (next) { edit(next, value); });
        }
        // The saved time, which is the old one if saving failed.
        field.show(field.value);
    }

    function idleText(seconds) {
        return seconds % minuteSeconds === 0 ? seconds / minuteSeconds + " minutes" : seconds + " seconds";
    }

    function setIdle(index) {
        change(function (next) { next.idleSeconds = idleChoices[index]; });
    }

    function awayText(seconds) {
        return seconds % hourSeconds === 0 ? seconds / hourSeconds + " hours" : seconds / minuteSeconds + " minutes";
    }

    function setAway(index) {
        change(function (next) { next.awaySeconds = awayChoices[index]; });
    }

    function chooseAutoDelete(index) {
        let days = deleteChoices[index];
        let current = values.autoDeleteDays;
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
    // `mode` is an index of excludedLabels.
    function addExcluded(text, mode) {
        let phrase = text.trim();
        if (phrase === "") {
            return false;
        }
        change(function (next) {
            next.excluded.push(phrase);
            next.ignored = next.ignored.filter(function (p) { return p !== phrase; });
            if (mode === 1 && !logic.isPrivate(phrase)) {
                next.ignored.push(phrase);
            }
        });
        return true;
    }

    function excludedMode(phrase) {
        return ignored.indexOf(phrase) < 0 ? 0 : 1;
    }

    function setExcludedMode(phrase, mode) {
        change(function (next) {
            next.ignored = next.ignored.filter(function (p) { return p !== phrase; });
            if (mode === 1) {
                next.ignored.push(phrase);
            }
        });
    }

    function removeExcluded(phrase) {
        change(function (next) {
            next.excluded = next.excluded.filter(function (p) { return p !== phrase; });
            next.ignored = next.ignored.filter(function (p) { return p !== phrase; });
        });
    }

    function addReminder(text, minutes) {
        let match = text.trim();
        if (match === "") {
            return false;
        }
        if (reminders.length >= mostReminders) {
            error = "No more than " + mostReminders + " reminders can be set.";
            return false;
        }
        change(function (next) { next.reminders.push({ match: match, minutes: minutes }); });
        return true;
    }

    function removeReminder(index) {
        change(function (next) { next.reminders.splice(index, 1); });
    }
}
