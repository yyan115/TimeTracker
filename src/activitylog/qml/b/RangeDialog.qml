import QtQuick
import QtQuick.Layouts
import "kit"

// Asks for two dates and gives the period between them.
KDialog {
    id: dialog
    objectName: "rangeDialog"

    signal chosen(string key, string label)

    title: "Custom range"
    confirmText: "Apply"
    confirmName: "applyRangeButton"
    cancelName: "cancelRangeButton"
    destructive: false
    checksInput: true

    function apply() {
        var result = backend.customRange(fromField.text, toField.text);
        if (!result.ok) {
            problem.text = result.message;
            return;
        }
        dialog.accept();
        dialog.chosen(result.key, result.label);
    }

    onAboutToShow: {
        var defaults = backend.rangeDefaults();
        fromField.text = defaults.from;
        toField.text = defaults.to;
        problem.text = "";
        fromField.forceActiveFocus();
        fromField.selectAll();
    }
    onConfirmRequested: apply()

    GridLayout {
        Layout.fillWidth: true
        columns: 2
        columnSpacing: Theme.gap
        rowSpacing: Theme.gap

        KText { text: "From" }
        KField {
            id: fromField
            objectName: "rangeFrom"
            Layout.fillWidth: true
            placeholderText: "YYYY-MM-DD"
            onAccepted: dialog.apply()
        }
        KText { text: "To" }
        KField {
            id: toField
            objectName: "rangeTo"
            Layout.fillWidth: true
            placeholderText: "YYYY-MM-DD"
            onAccepted: dialog.apply()
        }
    }
    KText {
        id: problem
        objectName: "rangeProblem"
        Layout.fillWidth: true
        visible: text !== ""
        color: Theme.bad
        wrapMode: Text.Wrap
    }
}
