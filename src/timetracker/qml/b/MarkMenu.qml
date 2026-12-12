import QtQuick
import "kit"

// Says whether the computer was in use during a time range.
KMenu {
    id: menu

    required property var logic
    property real start: 0  // Moments since 1970.
    property real end: 0
    property bool marked: false

    signal timesRequested(real start, real end)

    function openFor(from, until) {
        start = from;
        end = until;
        marked = backend.hasMarks(from, until);
        popup();
    }

    KMenuItem {
        objectName: "hereMenuItem"
        text: "I was here"
        glyph: "user-online"
        onTriggered: menu.logic.mark(menu.start, menu.end, "here")
    }
    KMenuItem {
        objectName: "awayMenuItem"
        text: "I was away"
        glyph: "user-away"
        onTriggered: menu.logic.mark(menu.start, menu.end, "away")
    }
    KMenuItem {
        objectName: "timesMenuItem"
        text: "Choose times…"
        glyph: "clock"
        onTriggered: menu.timesRequested(menu.start, menu.end)
    }
    KMenuItem {
        objectName: "removeMarkMenuItem"
        text: "Remove mark"
        glyph: "edit-delete"
        visible: menu.marked
        height: visible ? implicitHeight : 0
        onTriggered: menu.logic.unmark(menu.start, menu.end)
    }
}
