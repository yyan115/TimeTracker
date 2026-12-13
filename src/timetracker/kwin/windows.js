// Reports the open windows to the Time Tracker recorder.
// Loaded into KWin by the recorder and unloaded when it exits.

function describe(window, activeId) {
    return {
        id: String(window.internalId),
        desktopFile: String(window.desktopFileName || ""),
        resourceClass: String(window.resourceClass || ""),
        title: String(window.caption || ""),
        active: String(window.internalId) === activeId,
        shell: Boolean(window.desktopWindow || window.dock || window.appletPopup),
        listed: Boolean(window.normalWindow && !window.skipTaskbar)
    };
}

function report(removed) {
    var active = workspace.activeWindow;
    var activeId = active ? String(active.internalId) : "";
    var removedId = removed && removed.internalId ? String(removed.internalId) : "";
    var windows = [];
    workspace.windowList().forEach(function (window) {
        var id = String(window.internalId);
        if (id !== removedId && ((window.normalWindow && !window.skipTaskbar) || id === activeId)) {
            windows.push(describe(window, activeId));
        }
    });
    callDBus("io.github.yyan115.TimeTracker.Recorder", "/Recorder", "io.github.yyan115.TimeTracker.Recorder",
             "Windows", JSON.stringify(windows));
}

function watch(window) {
    window.captionChanged.connect(function () {
        // Only titles that are reported matter.
        if ((window.normalWindow && !window.skipTaskbar) || window === workspace.activeWindow) {
            report();
        }
    });
}

workspace.windowList().forEach(watch);
workspace.windowAdded.connect(function (window) { watch(window); report(); });
workspace.windowRemoved.connect(report);
workspace.windowActivated.connect(function () { report(); });
report();
