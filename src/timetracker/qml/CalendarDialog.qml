pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// A calendar for a period between two dates: click the first day, then the last one,
// or type the dates into From and To. The month and the year can be chosen from lists,
// and days without records are drawn muted. In a low window the days are drawn lower,
// and below their least height the dialog scrolls.
KDialog {
    id: dialog
    objectName: "rangeDialog"

    required property var logic

    signal chosen(string key, string label)

    readonly property var monthNames: ["January", "February", "March", "April", "May", "June", "July",
                                       "August", "September", "October", "November", "December"]
    readonly property int cell: Math.round(Theme.unit * 2.5)
    readonly property int lowestCell: Math.round(Theme.unit * 1.4)
    // The height there is for the content, and what it takes besides the weeks.
    readonly property real room: parent ? parent.height - Theme.pad * 2 - implicitHeaderHeight - implicitFooterHeight
                                          - topPadding - bottomPadding : cell * weeksShown * 2
    readonly property real beside: ends.implicitHeight + months.implicitHeight + dayNameHeight + content.spacing * 2
    readonly property int cellHeight: Math.max(lowestCell, Math.min(cell, Math.floor((room - beside) / weeksShown)))
    readonly property int dayNameHeight: Math.round(Theme.unit * 1.4)
    readonly property int daysPerWeek: 7
    readonly property int weeksShown: 6
    // Dates are written as YYYY-MM-DD, so that they compare as text.
    property string today: ""
    property string first: ""
    property string last: ""
    property int shownYear: 2000
    property int shownMonth: 0  // 0 is January.
    // The end that the next click sets, and whether the other end stays.
    property string editing: "from"
    property bool keepOther: false
    // Days that have records, as the names of an object.
    property var recorded: ({})
    property var years: []
    // The two fields, set by their boxes.
    property var fromField: null
    property var toField: null

    function written(date) {
        function two(number) { return (number < 10 ? "0" : "") + number; }
        return date.getFullYear() + "-" + two(date.getMonth() + 1) + "-" + two(date.getDate());
    }

    // Noon, so that a change of the clock never moves a date to its neighbor.
    function dateOf(text) {
        let parts = text.split("-");
        return new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]), 12);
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

    // Shows a month, no later than the current one and no earlier than the first year listed.
    function show(year, month) {
        let wanted = new Date(year, month, 1, 12);
        let earliest = new Date(years.length ? years[0] : year, 0, 1, 12);
        let latest = dateOf(today);
        latest.setDate(1);
        let date = wanted < earliest ? earliest : wanted > latest ? latest : wanted;
        shownYear = date.getFullYear();
        shownMonth = date.getMonth();
    }

    // Takes what was typed into one end. An end that is then before From or after To
    // empties the other one.
    function typed(end, field) {
        if (field.text === field.shown) {
            field.invalid = false;
            return true;
        }
        let day = logic.readDate(field.text);
        field.invalid = field.text.trim() === "" || day === "" || day > today;
        if (field.invalid) {
            return false;
        }
        if (end === "from") {
            first = day;
            if (last !== "" && last < day) {
                last = "";
            }
        } else {
            last = day;
            if (first !== "" && first > day) {
                first = "";
            }
        }
        editing = end === "from" ? "to" : "from";
        keepOther = false;
        field.show();
        showMonth(day);
        return true;
    }

    function select(from, until) {
        first = from;
        last = until;
        editing = "from";
        keepOther = false;
        showMonth(until);
    }

    function chooseEnd(end) {
        editing = end;
        keepOther = true;
        let date = end === "from" ? first : last || first;
        if (date !== "") {
            showMonth(date);
        }
    }

    function pick(day) {
        // A field that was being typed into gives way to the calendar.
        fromField.focus = false;
        toField.focus = false;
        if (first === "") {
            editing = "from";
        }
        if (editing === "from") {
            let complete = keepOther && last !== "" && day <= last;
            first = day;
            if (!complete) {
                last = "";
                editing = "to";
            }
        } else {
            if (day < first) {
                last = first;
                first = day;
            } else {
                last = day;
            }
            editing = "from";
        }
        keepOther = false;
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
    // A scroll bar gets room of its own beside the days.
    readonly property int barRoom: scroller.interactive ? bar.width : 0
    width: parent ? Math.min(cell * daysPerWeek + Theme.pad * 2 + barRoom, parent.width - Theme.pad * 2)
                  : cell * daysPerWeek + Theme.pad * 2

    onAboutToShow: {
        fromField.focus = false;
        toField.focus = false;
        fromField.invalid = false;
        toField.invalid = false;
        let defaults = logic.rangeDefaults();
        today = defaults.to;
        let days = {};
        defaults.recorded.forEach(function (day) { days[day] = true; });
        recorded = days;
        let oldest = Number((defaults.recorded.length ? defaults.recorded[0] : defaults.from).substring(0, 4));
        let list = [];
        for (let year = Math.min(oldest, dateOf(defaults.from).getFullYear()); year <= dateOf(today).getFullYear(); year++) {
            list.push(year);
        }
        years = list;
        select(defaults.from, defaults.to);
        fromField.show();
        toField.show();
    }
    onConfirmRequested: {
        // What is still being typed counts.
        let fromRead = typed("from", fromField);
        let toRead = typed("to", toField);
        if (!fromRead || !toRead || first === "" && last === "") {
            return;
        }
        let result = logic.customRange(first || last, last || first);
        if (result.ok) {
            accept();
            chosen(result.key, result.label);
        }
    }

    Flickable {
        id: scroller
        objectName: "rangeScroll"
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(content.implicitHeight, Math.max(0, dialog.room))
        contentWidth: width
        contentHeight: content.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        interactive: contentHeight > height
        clip: true
        T.ScrollBar.vertical: KScrollBar { id: bar }

        ColumnLayout {
            id: content
            width: scroller.width - dialog.barRoom
            spacing: Theme.gap

            RowLayout {
                id: ends
                Layout.fillWidth: true
                spacing: Theme.gap

                DateBox {
                    objectName: "rangeFrom"
                    title: "From"
                    end: "from"
                    date: dialog.first
                    Component.onCompleted: dialog.fromField = input
                }
                DateBox {
                    objectName: "rangeTo"
                    title: "To"
                    end: "to"
                    date: dialog.last
                    Component.onCompleted: dialog.toField = input
                }
            }

            RowLayout {
                id: months
                Layout.fillWidth: true
                spacing: Theme.smallGap

                KButton {
                    objectName: "previousMonth"
                    variant: "ghost"
                    glyph: "arrow-left"
                    text: "Previous month"
                    display: T.AbstractButton.IconOnly
                    enabled: dialog.years.length > 0
                             && (dialog.shownYear > dialog.years[0] || dialog.shownMonth > 0)
                    onClicked: dialog.show(dialog.shownYear, dialog.shownMonth - 1)
                }
                KSelect {
                    objectName: "monthCombo"
                    implicitWidth: Theme.unit * 7
                    Layout.fillWidth: true
                    Accessible.name: "Month"
                    model: dialog.monthNames
                    currentIndex: dialog.shownMonth
                    onActivated: function (index) {
                        dialog.show(dialog.shownYear, index);
                        currentIndex = Qt.binding(function () { return dialog.shownMonth; });
                    }
                }
                KSelect {
                    objectName: "yearCombo"
                    implicitWidth: Theme.unit * 5
                    Accessible.name: "Year"
                    model: dialog.years
                    currentIndex: dialog.years.indexOf(dialog.shownYear)
                    onActivated: function (index) {
                        dialog.show(dialog.years[index], dialog.shownMonth);
                        currentIndex = Qt.binding(function () { return dialog.years.indexOf(dialog.shownYear); });
                    }
                }
                KButton {
                    objectName: "nextMonth"
                    variant: "ghost"
                    glyph: "arrow-right"
                    text: "Next month"
                    display: T.AbstractButton.IconOnly
                    // Days after today have no records.
                    enabled: dialog.today !== ""
                             && dialog.written(new Date(dialog.shownYear, dialog.shownMonth + 1, 1, 12)) <= dialog.today
                    onClicked: dialog.show(dialog.shownYear, dialog.shownMonth + 1)
                }
            }

            // Always six weeks, so that the dialog keeps its height from month to month.
            Grid {
                Layout.alignment: Qt.AlignHCenter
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
                        implicitHeight: dialog.cellHeight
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
                            color: day.end ? Theme.accentText : dialog.recorded[day.date] ? Theme.text : Theme.muted
                            opacity: day.enabled ? 1 : Theme.disabledOpacity
                        }
                    }
                }
            }
        }
    }

    // One end of the range, typed or chosen in the calendar.
    component DateBox: ColumnLayout {
        id: box

        property string title: ""
        property string end: ""
        property string date: ""
        readonly property alias input: field

        Layout.fillWidth: true
        Layout.preferredWidth: 1
        spacing: 2
        onDateChanged: field.show()

        KText {
            text: box.title
            color: Theme.muted
            font.pointSize: Theme.smallText
        }
        KField {
            id: field

            // The chosen date as this desktop writes dates.
            property string shown: ""

            function show() {
                shown = box.date === "" ? "" : dialog.logic.dateText(box.date);
                text = shown;
                invalid = false;
            }

            objectName: box.objectName + "Field"
            Layout.fillWidth: true
            placeholderText: dialog.logic.datePlaceholder()
            Accessible.name: box.title
            marked: dialog.editing === box.end
            onActiveFocusChanged: {
                if (activeFocus) {
                    dialog.chooseEnd(box.end);
                    Qt.callLater(selectAll);  // Typing replaces the date.
                } else if (text !== shown) {
                    dialog.typed(box.end, field);
                }
            }
            // Enter goes on to the other end, and leaves the fields after To.
            onAccepted: {
                if (dialog.typed(box.end, field)) {
                    if (box.end === "from") {
                        dialog.toField.forceActiveFocus();
                    } else {
                        field.focus = false;
                    }
                }
            }
        }
    }
}
