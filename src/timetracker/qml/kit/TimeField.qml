import QtQuick
import QtQuick.Layouts

// A time of day: one field, with AM or PM beside it in the 12-hour format.
RowLayout {
    id: field

    // Splits a saved time for the format in use, with its function `timeParts`.
    required property var logic
    property bool twelve: false
    property alias text: input.text
    property alias period: periods.currentText
    property string fieldName: ""
    property int inputWidth: Math.round(Theme.unit * 4.4)
    readonly property int periodWidth: Math.round(Theme.unit * 4.8)
    readonly property string shownPeriod: twelve ? period : ""
    property string value: ""  // The saved time, "HH:MM".

    signal edited()

    function show(saved) {
        if (saved === "") {
            return;
        }
        let parts = logic.timeParts(saved, twelve);
        input.text = parts.text;
        periods.currentIndex = parts.period === "PM" ? 1 : 0;
    }

    onValueChanged: show(value)
    onTwelveChanged: show(value)

    spacing: Theme.gap

    KField {
        id: input
        objectName: field.fieldName
        Layout.preferredWidth: field.inputWidth
        horizontalAlignment: Text.AlignHCenter
        onEditingFinished: field.edited()
    }
    KSelect {
        id: periods
        objectName: field.fieldName + "Period"
        visible: field.twelve
        Layout.preferredWidth: field.periodWidth
        model: ["AM", "PM"]
        onActivated: field.edited()
    }
}
