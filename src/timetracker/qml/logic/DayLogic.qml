import QtQuick

// Reading and marking the time of a day, shared by the pages that draw one.
QtObject {
    required property var backend
    // A day with nothing to draw.
    readonly property var emptyPicture: ({ segments: [], ticks: [], from: 0, to: 0, begins: 0, marks: [], twelve: false })

    // The period on screen.
    property string shownKey: "today"

    // A mark was added or removed. The message is what to tell the user.
    signal marked(string message)

    function hasMarks(start, end) {
        return backend.hasMarks(start, end);
    }

    function mark(start, end, kind) {
        marked(backend.addMark(start, end, kind).message);
    }

    function unmark(start, end) {
        marked(backend.removeMarks(start, end).message);
    }

    function undo() {
        report(backend.undoMark(shownKey));
    }

    function redo() {
        report(backend.redoMark(shownKey));
    }

    // Nothing to undo or redo leaves the page as it is.
    function report(result) {
        if (result.ok || result.message !== "") {
            marked(result.message);
        }
    }

    function timeParts(saved, twelve) {
        return backend.timeParts(saved, twelve);
    }

    function parseTime(text, period) {
        return backend.parseTime(text, period);
    }

    function appIcon(app) {
        return backend.appIcon(app);
    }
}
