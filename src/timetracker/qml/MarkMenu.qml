import QtQuick
import "kit"

// Says whether the computer was in use during a time range. Items added where it
// is used follow its own.
KMenu {
    id: marks

    required property var logic
    property real start: 0  // Moments since 1970.
    property real end: 0
    property bool marked: false

    function openFor(from, until) {
        start = from;
        end = until;
        marked = logic.hasMarks(from, until);
        popup();
    }

    KMenuItem {
        objectName: "hereMenuItem"
        text: "I was here"
        glyph: "user-online"
        onTriggered: marks.logic.mark(marks.start, marks.end, "here")
    }
    KMenuItem {
        objectName: "awayMenuItem"
        text: "I was away"
        glyph: "user-away"
        onTriggered: marks.logic.mark(marks.start, marks.end, "away")
    }
    KMenuItem {
        objectName: "removeMarkMenuItem"
        text: "Remove mark"
        glyph: "edit-delete"
        ink: Theme.bad
        visible: marks.marked
        height: visible ? implicitHeight : 0
        onTriggered: marks.logic.unmark(marks.start, marks.end)
    }
}
