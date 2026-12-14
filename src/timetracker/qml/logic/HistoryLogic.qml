import QtQuick

// The selected period and the actions on its records, independent of layout.
DayLogic {
    id: logic

    readonly property var totals: backend.totals
    readonly property var timeline: backend.timeline

    property string periodKey: "today"
    shownKey: periodKey
    property string periodLabel: "Today"
    property string search: ""
    property var expanded: []
    property var summary: ({ count: 0, total: "0s", idle: "0s", away: "0s", awaySeconds: 0, totalSeconds: 0, apps: 0,
                             idleShown: true,
                             single: true, legend: [],
                             picture: emptyPicture,
                             chart: { days: [], highest: 0 } })
    property string message: ""
    // The timeline entry that a delete or exclude request refers to.
    property var entry: ({ stamp: "", app: "", title: "", shownTitle: "", when: "", startTime: 0, endTime: 0 })

    readonly property ListModel periods: ListModel {}

    // Updates the list in place. Rebuilding it would move keyboard focus to the
    // first entry, which then looks selected.
    function showPeriods() {
        let next = backend.periods(expanded);
        for (let i = 0; i < next.length; i++) {
            if (i < periods.count && periods.get(i).key === next[i].key) {
                periods.set(i, next[i]);
                continue;
            }
            let later = i + 1;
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

    // Makes a period the selected one. Its records are read by `load`.
    function choose(key, label) {
        periodKey = key;
        periodLabel = label;
        message = "";
    }

    function select(key, label) {
        choose(key, label);
        load();
    }

    // Opens or closes the days of a month.
    function toggle(key) {
        let next = expanded.slice();
        let position = next.indexOf(key);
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
        let month = "month:" + key.substring(4, 11);
        if (expanded.indexOf(month) < 0) {
            toggle(month);
        }
    }

    onMarked: function (text) {
        message = text;
        load();
    }

    function rangeDefaults() {
        return backend.rangeDefaults();
    }

    function datePlaceholder() {
        return backend.datePlaceholder;
    }

    function dateText(value) {
        return backend.dateText(value);
    }

    function readDate(text) {
        return backend.readDate(text);
    }

    function customRange(first, last) {
        return backend.customRange(first, last);
    }

    function exportName() {
        return backend.exportName(periodKey);
    }

    function exportTo(url) {
        message = backend.exportPeriod(periodKey, search, url).message;
    }

    function deletePeriod() {
        let result = backend.deletePeriod(periodKey);
        reload();
        message = result.message;
    }

    function deleteEntry() {
        let result = backend.deleteEntry(entry.stamp, entry.app, entry.title);
        reload();
        message = result.message;
    }

    function exclude(phrase) {
        message = backend.addExclusion(phrase).message;
    }
}
