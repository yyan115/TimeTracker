import QtQuick
import QtQuick.Layouts
import "kit"

// Marks a part of a block: from one time to another.
KDialog {
    id: dialog

    required property var logic
    property real start: 0  // Moments since 1970.
    property real end: 0
    property string fromDate: ""
    property string toDate: ""
    property string fromDay: ""
    property string toDay: ""
    // The days are named only when the block crosses midnight.
    readonly property bool twoDays: fromDate !== toDate

    function openFor(from, until) {
        start = from;
        end = until;
        let first = logic.timeField(from);
        let last = logic.timeField(until);
        let twelve = first.period !== "";
        fromField.twelve = twelve;
        toField.twelve = twelve;
        fromDate = first.date;
        toDate = last.date;
        fromDay = first.day;
        toDay = last.day;
        fromField.show(twentyFour(first));
        toField.show(twentyFour(last));
        problem.text = "";
        open();
    }

    function twentyFour(parts) {
        return logic.parseTime(parts.text, parts.period);
    }

    function apply(kind) {
        let first = logic.momentNear(start, fromDate, fromField.text, fromField.shownPeriod);
        let last = logic.momentNear(end, toDate, toField.text, toField.shownPeriod);
        if (first < 0 || last < 0) {
            problem.text = "Enter both times.";
            return;
        }
        if (last <= first) {
            problem.text = "From must be before To.";
            return;
        }
        accept();
        logic.mark(first, last, kind);
    }

    title: "Choose times"
    confirmText: "I was here"
    confirmName: "timesHereButton"
    alternativeText: "I was away"
    alternativeName: "timesAwayButton"
    cancelName: "cancelTimesButton"
    destructive: false
    checksInput: true
    onConfirmRequested: apply("here")
    onAlternativeRequested: apply("away")

    GridLayout {
        Layout.fillWidth: true
        columns: 3
        columnSpacing: Theme.gap
        rowSpacing: Theme.gap

        KText { text: "From" }
        TimeField { id: fromField; fieldName: "timesFrom"; logic: dialog.logic }
        KText { text: dialog.twoDays ? dialog.fromDay : ""; color: Theme.muted; Layout.fillWidth: true }

        KText { text: "To" }
        TimeField { id: toField; fieldName: "timesTo"; logic: dialog.logic }
        KText { text: dialog.twoDays ? dialog.toDay : ""; color: Theme.muted; Layout.fillWidth: true }
    }
    KText {
        id: problem
        objectName: "timesProblem"
        Layout.fillWidth: true
        visible: text !== ""
        color: Theme.bad
        wrapMode: Text.Wrap
    }
}
