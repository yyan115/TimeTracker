import QtQuick

// The current activity and today's summary, independent of their layout.
DayLogic {
    id: logic

    property var status: ({ state: "stopped", stateLabel: "", paused: false, current: null, problem: "" })
    // Why a mark could not be changed.
    property string message: ""
    property var windows: ({ focused: null, others: [] })
    property var today: ({ date: "", total: "0s", totalSeconds: 0, idle: "0s", away: "0s", awaySeconds: 0, count: 0,
                           idleShown: true,
                           apps: [], legend: [],
                           picture: emptyPicture })

    readonly property string state_: status.state || "stopped"
    readonly property string stateLabel: status.stateLabel || ""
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
        let next = backend.now();
        if (JSON.stringify(next) !== JSON.stringify(windows)) {
            windows = next;
        }
    }

    function refreshToday() {
        let next = backend.today();
        if (JSON.stringify(next) !== JSON.stringify(today)) {
            today = next;
        }
    }

    function togglePause() {
        backend.setPaused(!status.paused);
        refreshStatus();
        refreshWindows();
    }

    function startRecorder() {
        backend.startRecorder();
    }

    onMarked: function (text) {
        message = text;
        refreshToday();
    }
}
