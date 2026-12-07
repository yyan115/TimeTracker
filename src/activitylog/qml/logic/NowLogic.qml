import QtQuick

// The current activity and today's summary, independent of their layout.
QtObject {
    id: logic

    property var status: ({ state: "stopped", paused: false, current: null, problem: "" })
    property var windows: ({ focused: null, others: [] })
    property var today: ({ date: "", total: "0s", totalSeconds: 0, idle: "0s", away: "0s", awaySeconds: 0, count: 0,
                           apps: [], legend: [],
                           picture: { segments: [], ticks: [], from: 0, to: 0, longest: null, begins: 0, marks: [] } })

    readonly property string state_: status.state || "stopped"
    readonly property var stateLabels: ({
        recording: "Recording", paused: "Paused", locked: "Screen locked", asleep: "Suspended",
        off: "Outside recording hours", waiting: "Starting", error: "Unavailable",
        stopped: "Recorder not running"
    })
    readonly property string stateLabel: stateLabels[state_] || state_
    // "good", "warn" or "bad", for the color of the state mark.
    readonly property string stateKind: state_ === "recording" ? "good"
        : state_ === "error" || state_ === "stopped" ? "bad" : "warn"
    readonly property var current: status.current || null
    readonly property string sinceText: current
        ? "Since " + current.sinceText + " · " + current.duration + (current.input ? "" : " · Idle") : ""

    function refreshStatus() {
        status = backend.status();
    }

    // Replacing a model resets its scroll position, so only on change.
    function refreshWindows() {
        var next = backend.now();
        if (JSON.stringify(next) !== JSON.stringify(windows)) {
            windows = next;
        }
    }

    function refreshToday() {
        var next = backend.today();
        if (JSON.stringify(next) !== JSON.stringify(today)) {
            today = next;
        }
    }

    // Marks a time range as present or away, or takes a mark away again.
    function mark(start, end, kind) {
        backend.addMark(start, end, kind);
        refreshToday();
    }

    function unmark(start, end, kind) {
        backend.removeMark(start, end, kind);
        refreshToday();
    }

    function togglePause() {
        backend.setPaused(!status.paused);
        refreshStatus();
        refreshWindows();
    }

    function startRecorder() {
        backend.startRecorder();
    }
}
