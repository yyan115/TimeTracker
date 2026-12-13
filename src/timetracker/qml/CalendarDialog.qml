pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// A calendar for a period between two dates: click the first day, then the last one.
KDialog {
    id: dialog
    objectName: "rangeDialog"

    required property var logic

    signal chosen(string key, string label)

    readonly property var monthNames: ["January", "February", "March", "April", "May", "June", "July",
                                       "August", "September", "October", "November", "December"]
    readonly property int cell: Math.round(Theme.unit * 2.2)
    readonly property int dayNameHeight: Math.round(Theme.unit * 1.4)
    readonly property int calendarWidth: Theme.unit * 31
    readonly property int daysPerWeek: 7
    readonly property int weeksShown: 6
    // Dates are written as YYYY-MM-DD, so that they compare as text.
    property string today: ""
    property string first: ""
    property string last: ""
    property int shownYear: 2000
    property int shownMonth: 0  // 0 is January.

    function written(date) {
        function two(number) { return (number < 10 ? "0" : "") + number; }
        return date.getFullYear() + "-" + two(date.getMonth() + 1) + "-" + two(date.getDate());
    }

    // Noon, so that a change of the clock never moves a date to its neighbor.
    function dateOf(text) {
        let parts = text.split("-");
        return new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]), 12);
    }

    function daysBefore(count) {
        let date = dateOf(today);
        date.setDate(date.getDate() - count);
        return written(date);
    }

    function label(text) {
        let date = dateOf(text);
        return date.getDate() + " " + monthNames[date.getMonth()].substring(0, 3) + " " + date.getFullYear();
    }

    function showMonth(text) {
        let date = dateOf(text);
        shownYear = date.getFullYear();
        shownMonth = date.getMonth();
    }

    function turn(months) {
        let date = new Date(shownYear, shownMonth + months, 1, 12);
        shownYear = date.getFullYear();
        shownMonth = date.getMonth();
    }

    function select(from, until) {
        first = from;
        last = until;
        showMonth(until);
    }

    function pick(day) {
        if (first === "" || last !== "") {
            first = day;
            last = "";
        } else if (day < first) {
            last = first;
            first = day;
        } else {
            last = day;
        }
    }

    // The date in one of the cells of the shown month, or "" outside it.
    function dayAt(index) {
        let start = new Date(shownYear, shownMonth, 1, 12);
        let offset = (start.getDay() + daysPerWeek - 1) % daysPerWeek;  // Weeks start on Monday.
        let date = new Date(shownYear, shownMonth, index - offset + 1, 12);
        return date.getMonth() === shownMonth ? written(date) : "";
    }

    title: "Custom range"
    confirmText: "Apply"
    confirmName: "applyRangeButton"
    cancelName: "cancelRangeButton"
    destructive: false
    checksInput: true
    width: parent ? Math.min(calendarWidth, parent.width - Theme.pad * 2) : calendarWidth

    onAboutToShow: {
        let defaults = logic.rangeDefaults();
        today = defaults.to;
        select(defaults.from, defaults.to);
    }
    onConfirmRequested: {
        if (first === "") {
            return;
        }
        let result = logic.customRange(first, last || first);
        if (result.ok) {
            accept();
            chosen(result.key, result.label);
        }
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Theme.pad

        ColumnLayout {
            Layout.alignment: Qt.AlignTop
            spacing: 2
            Repeater {
                // `from` and `to` count days back from today.
                model: [
                    { name: "quickToday", text: "Today", from: 0, to: 0 },
                    { name: "quickYesterday", text: "Yesterday", from: 1, to: 1 },
                    { name: "quickWeek", text: "Last 7 days", from: 6, to: 0 },
                    { name: "quickMonthLong", text: "Last 30 days", from: 29, to: 0 },
                    { name: "quickThisMonth", text: "This month", monthStart: true, to: 0 }
                ]
                delegate: KButton {
                    required property var modelData
                    objectName: modelData.name
                    Layout.fillWidth: true
                    variant: "ghost"
                    text: modelData.text
                    onClicked: {
                        let from = modelData.monthStart ? dialog.today.substring(0, 8) + "01"
                                                        : dialog.daysBefore(modelData.from);
                        dialog.select(from, dialog.daysBefore(modelData.to));
                    }
                }
            }
        }

        Rectangle {
            Layout.fillHeight: true
            implicitWidth: 1
            color: Theme.border
        }

        ColumnLayout {
            Layout.alignment: Qt.AlignTop | Qt.AlignHCenter
            spacing: Theme.gap

            RowLayout {
                Layout.fillWidth: true
                KButton {
                    objectName: "previousMonth"
                    variant: "ghost"
                    glyph: "arrow-left"
                    text: "Previous month"
                    display: T.AbstractButton.IconOnly
                    onClicked: dialog.turn(-1)
                }
                KText {
                    objectName: "shownMonth"
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: dialog.monthNames[dialog.shownMonth] + " " + dialog.shownYear
                    font.bold: true
                }
                KButton {
                    objectName: "nextMonth"
                    variant: "ghost"
                    glyph: "arrow-right"
                    text: "Next month"
                    display: T.AbstractButton.IconOnly
                    // Days after today have no records.
                    enabled: dialog.written(new Date(dialog.shownYear, dialog.shownMonth + 1, 1, 12)) <= dialog.today
                    onClicked: dialog.turn(1)
                }
            }

            // Always six weeks, so that the dialog keeps its height from month to month.
            Grid {
                columns: dialog.daysPerWeek
                Repeater {
                    model: ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
                    delegate: KText {
                        required property string modelData
                        width: dialog.cell
                        height: dialog.dayNameHeight
                        horizontalAlignment: Text.AlignHCenter
                        text: modelData
                        color: Theme.muted
                        font.pointSize: Theme.smallText
                    }
                }
                Repeater {
                    model: dialog.daysPerWeek * dialog.weeksShown
                    delegate: T.AbstractButton {
                        id: day
                        required property int index
                        readonly property string date: dialog.dayAt(index)
                        readonly property bool end: date !== "" && (date === dialog.first || date === dialog.last)
                        readonly property bool inside: date !== "" && dialog.last !== "" && date > dialog.first
                                                       && date < dialog.last

                        objectName: date !== "" ? "day_" + date : ""
                        implicitWidth: dialog.cell
                        implicitHeight: dialog.cell
                        enabled: date !== "" && date <= dialog.today
                        hoverEnabled: true
                        text: date === "" ? "" : String(Number(date.substring(8)))
                        Accessible.name: date === "" ? "" : dialog.label(date)
                        onClicked: dialog.pick(date)

                        background: Rectangle {
                            radius: Theme.smallRadius
                            color: day.end ? Theme.accent : day.inside ? Theme.accentSoft
                                 : day.hovered && day.enabled ? Theme.hover : "transparent"
                            border.width: day.visualFocus || (day.date !== "" && day.date === dialog.today) ? 1 : 0
                            border.color: Theme.accent
                        }
                        contentItem: KText {
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            text: day.text
                            color: day.end ? Theme.accentText : Theme.text
                            opacity: day.enabled ? 1 : Theme.disabledOpacity
                        }
                    }
                }
            }
        }
    }
    KText {
        objectName: "rangeSummary"
        Layout.fillWidth: true
        horizontalAlignment: Text.AlignRight
        text: dialog.first === "" ? ""
            : dialog.last === "" || dialog.last === dialog.first ? dialog.label(dialog.first)
            : dialog.label(dialog.first) + " to " + dialog.label(dialog.last)
    }
}
