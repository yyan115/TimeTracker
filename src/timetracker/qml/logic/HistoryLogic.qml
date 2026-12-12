import QtQuick

// The selected period and the actions on its records, independent of layout.
QtObject {
    id: logic

    property string periodKey: "today"
    property string periodLabel: "Today"
    property string search: ""
    property var expanded: []
    property var summary: ({ count: 0, total: "0s", idle: "0s", away: "0s", awaySeconds: 0, totalSeconds: 0, apps: 0,
                             single: true, legend: [],
                             picture: { segments: [], ticks: [], from: 0, to: 0, longest: null, begins: 0, marks: [] },
                             chart: { days: [], highest: 0 } })
    property string message: ""
    // The timeline entry that a delete or exclude request refers to.
    property var entry: ({ stamp: "", app: "", title: "", text: "", shownTitle: "", when: "", startTime: 0, endTime: 0 })

    readonly property ListModel periods: ListModel {}

    // Updates the list in place. Rebuilding it would move keyboard focus to the
    // first entry, which then looks selected.
    function showPeriods() {
        var next = backend.periods(expanded);
        for (var i = 0; i < next.length; i++) {
            if (i < periods.count && periods.get(i).key === next[i].key) {
                periods.set(i, next[i]);
                continue;
            }
            var later = i + 1;
            while (later < periods.count && periods.get(later).key !== next[i].key) {
                later++;
            }
            if (later < periods.count) {
                periods.remove(i, later - i);
                periods.set(i, next[i]);
            } else {
                periods.insert(i, next[i]);
            }
        }
        if (periods.count > next.length) {
            periods.remove(next.length, periods.count - next.length);
        }
    }

    function load() {
        summary = backend.loadHistory(periodKey, search);
    }

    function reload() {
        showPeriods();
        load();
    }

    function select(key, label) {
        periodKey = key;
        periodLabel = label;
        message = "";
        load();
    }

    // Opens or closes the days of a month.
    function toggle(key) {
        var next = expanded.slice();
        var position = next.indexOf(key);
        if (position < 0) {
            next.push(key);
        } else {
            next.splice(position, 1);
        }
        expanded = next;
        showPeriods();
    }

    // Opens one day of a chart.
    function openDay(key, label) {
        select(key, label);
        var month = "month:" + key.substring(4, 11);
        if (expanded.indexOf(month) < 0) {
            toggle(month);
        }
    }

    // Marks a time range as present or away, or takes a mark away again.
    function mark(start, end, kind) {
        message = backend.addMark(start, end, kind).message;
        load();
    }

    function unmark(start, end) {
        message = backend.removeMarks(start, end).message;
        load();
    }

    function exportName() {
        return backend.exportName(periodKey);
    }

    function exportTo(url) {
        message = backend.exportPeriod(periodKey, search, url).message;
    }

    function deletePeriod() {
        var result = backend.deletePeriod(periodKey);
        reload();
        message = result.message;
    }

    function deleteEntry() {
        var result = backend.deleteEntry(entry.stamp, entry.app, entry.title);
        reload();
        message = result.message;
    }

    function exclude(phrase) {
        message = backend.addExclusion(phrase).message;
    }

    // What a timeline entry's menu and delete dialog need. A layout adds what only it shows as `more`.
    function describe(start, end, app, title, stamp, more) {
        var entry = { stamp: stamp, app: app, title: title,
                      text: start + " to " + end + ", " + app + (title ? ": " + title : "") };
        for (var key in more) {
            entry[key] = more[key];
        }
        return entry;
    }
}
