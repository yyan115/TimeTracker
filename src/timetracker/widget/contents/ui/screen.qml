pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasma5support as P5Support

// The widget. It shows the status the recorder answers with.
Item {
    id: root

    readonly property int second: 1000  // In milliseconds, as timers count.
    readonly property int minuteSeconds: 60
    readonly property int hourSeconds: 3600
    // The recorder is asked this often, and a much older answer means it has stopped.
    readonly property int askSeconds: 10
    readonly property int staleSeconds: 35
    // Text that matters less is drawn faded.
    readonly property real secondary: 0.7
    readonly property int barThickness: 3
    property var status: null
    property int now: Math.floor(Date.now() / second)

    readonly property bool running: !!status && now - status.updated < staleSeconds
    readonly property string state_: running ? status.state : "stopped"
    readonly property string recorder: "io.github.yyan115.TimeTracker.Recorder"
    readonly property string call: "busctl --user --auto-start=no --json=short call " + recorder + " /Recorder " + recorder
    readonly property string readCommand: call + " Status 2>/dev/null"
    readonly property string pauseCommand: call + " SetPaused b "

    function duration(seconds) {
        seconds = Math.max(0, Math.floor(seconds));
        const minutes = Math.floor(seconds / minuteSeconds);
        if (seconds >= hourSeconds) {
            return Math.floor(seconds / hourSeconds) + "h " + ("0" + minutes % minuteSeconds).slice(-2) + "m";
        }
        return seconds >= minuteSeconds ? minutes + "m" : seconds + "s";
    }

    // Time that has passed since the answer is added to the app in front.
    function topSeconds(entry) {
        const extra = running && status.current && status.current.app === entry.app && status.topLabel === "Today"
            ? now - status.updated : 0;
        return entry.seconds + Math.max(0, extra);
    }

    function show(output) {
        now = Math.floor(Date.now() / second);
        try {
            // busctl answers with {"type": "s", "data": [the status as JSON]}.
            status = String(output || "").trim() === "" ? null : JSON.parse(JSON.parse(output).data[0]);
        } catch (error) {
            // Keeps the last good reading.
        }
    }

    P5Support.DataSource {
        engine: "executable"
        interval: root.askSeconds * root.second
        connectedSources: [root.readCommand]
        onNewData: function (source, data) { root.show(data.stdout); }
    }

    // Durations count on between readings. No process is started for this.
    Timer {
        interval: root.second
        running: true
        repeat: true
        onTriggered: root.now = Math.floor(Date.now() / root.second)
    }

    P5Support.DataSource {
        id: runner
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source);
            if (source.indexOf(root.readCommand) === 0) {
                root.show(data.stdout);
            } else if (source.indexOf(root.pauseCommand) === 0) {
                // Reads again without waiting, now that the recorder has changed. The
                // number makes the command new, so that it runs at once.
                run(root.readCommand + " # " + Date.now());
            }
        }
        function run(command) { connectSource(command); }
    }

    Item {
        anchors.fill: parent
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.smallSpacing
            spacing: Kirigami.Units.smallSpacing

            RowLayout {
                Layout.fillWidth: true
                Kirigami.Heading {
                    Layout.fillWidth: true
                    level: 3
                    text: "Time Tracker"
                }
                Rectangle {
                    implicitWidth: Kirigami.Units.gridUnit * 0.5
                    implicitHeight: implicitWidth
                    radius: width / 2
                    color: root.state_ === "recording" ? Kirigami.Theme.positiveTextColor
                         : root.state_ === "error" || root.state_ === "stopped" ? Kirigami.Theme.negativeTextColor
                         : Kirigami.Theme.neutralTextColor
                }
                PlasmaComponents.Label {
                    // A recorder that has stopped cannot name its own state.
                    text: root.running ? root.status.stateLabel : "Recorder not running"
                }
            }

            RowLayout {
                Layout.fillWidth: true
                visible: root.running && !!root.status.current
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: visible && root.status.current ? root.status.current.app : ""
                        font.bold: true
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: root.running && root.status.current ? root.status.current.title : ""
                        elide: Text.ElideRight
                        opacity: root.secondary
                        textFormat: Text.PlainText
                    }
                }
                PlasmaComponents.Label {
                    Layout.alignment: Qt.AlignTop
                    text: root.running && root.status.current ? root.duration(root.now - root.status.current.since) : ""
                }
            }

            PlasmaComponents.Label {
                visible: root.state_ === "off" && !!root.status.nextStart
                text: visible ? "Next start: " + root.status.nextStart : ""
            }

            Kirigami.Separator { Layout.fillWidth: true }

            PlasmaComponents.Label {
                visible: root.running
                text: visible ? root.status.topLabel : ""
                opacity: root.secondary
            }

            Repeater {
                model: root.running ? root.status.top : []
                delegate: ColumnLayout {
                    id: used
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 2
                    RowLayout {
                        Layout.fillWidth: true
                        PlasmaComponents.Label {
                            Layout.fillWidth: true
                            text: used.modelData.app
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }
                        PlasmaComponents.Label { text: root.duration(root.topSeconds(used.modelData)) }
                    }
                    Rectangle {
                        Layout.preferredHeight: root.barThickness
                        // The running app's time grows between readings and can pass the first one's.
                        Layout.preferredWidth: parent.width * Math.min(1, root.topSeconds(used.modelData)
                            / Math.max(1, root.topSeconds(root.status.top[0] || used.modelData)))
                        radius: height / 2
                        color: Kirigami.Theme.highlightColor
                    }
                }
            }

            PlasmaComponents.Label {
                visible: root.running && root.status.top.length === 0
                text: "No records"
                opacity: root.secondary
            }

            Item { Layout.fillHeight: true }

            RowLayout {
                Layout.fillWidth: true
                PlasmaComponents.Button {
                    text: root.running && root.status.paused ? "Resume" : "Pause"
                    icon.name: root.running && root.status.paused ? "media-playback-start" : "media-playback-pause"
                    enabled: root.running
                    onClicked: runner.run(root.pauseCommand + (root.status.paused ? "false" : "true"))
                }
                Item { Layout.fillWidth: true }
                PlasmaComponents.Button {
                    text: "Open"
                    icon.name: "window-new"
                    onClicked: runner.run("kstart --application io.github.yyan115.TimeTracker")
                }
            }
        }
    }
}
