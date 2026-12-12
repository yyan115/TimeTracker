import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasma5support as P5Support

// The widget. It shows the status file written by the recorder.
Item {
    id: root

    property var status: null
    property int now: Math.floor(Date.now() / 1000)

    // The recorder rewrites the file at least every ten seconds.
    readonly property bool running: !!status && now - status.updated < 35
    readonly property string state_: running ? status.state : "stopped"
    readonly property var stateLabels: ({
        recording: "Recording", paused: "Paused", locked: "Screen locked", asleep: "Suspended",
        off: "Outside recording hours", waiting: "Starting", error: "Unavailable",
        stopped: "Recorder not running"
    })
    readonly property string readCommand: "cat -- \"${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/time-tracker/status.json\" 2>/dev/null"
    readonly property string pauseCommand: "busctl --user call org.timetracker.Recorder /Recorder org.timetracker.Recorder SetPaused b "

    function duration(seconds) {
        seconds = Math.max(0, Math.floor(seconds));
        var minutes = Math.floor(seconds / 60);
        if (seconds >= 3600) {
            return Math.floor(seconds / 3600) + "h " + ("0" + minutes % 60).slice(-2) + "m";
        }
        return seconds >= 60 ? minutes + "m" : seconds + "s";
    }

    // Time that has passed since the file was written is added to the app in front.
    function topSeconds(entry) {
        var extra = running && status.current && status.current.app === entry.app && status.topLabel === "Today"
            ? now - status.updated : 0;
        return entry.seconds + Math.max(0, extra);
    }

    function show(output) {
        now = Math.floor(Date.now() / 1000);
        try {
            status = String(output || "").trim() === "" ? null : JSON.parse(output);
        } catch (error) {
            // Keeps the last good reading.
        }
    }

    P5Support.DataSource {
        engine: "executable"
        interval: 10000  // The recorder writes its status this often.
        connectedSources: [root.readCommand]
        onNewData: function (source, data) { root.show(data.stdout); }
    }

    // Durations count on between readings. No process is started for this.
    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.now = Math.floor(Date.now() / 1000)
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
                    text: root.stateLabels[root.state_] || root.state_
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
                        opacity: 0.7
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
                opacity: 0.7
            }

            Repeater {
                model: root.running ? root.status.top : []
                delegate: ColumnLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 2
                    RowLayout {
                        Layout.fillWidth: true
                        PlasmaComponents.Label {
                            Layout.fillWidth: true
                            text: modelData.app
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }
                        PlasmaComponents.Label { text: root.duration(root.topSeconds(modelData)) }
                    }
                    Rectangle {
                        Layout.preferredHeight: 3
                        Layout.preferredWidth: parent.width * root.topSeconds(modelData)
                            / Math.max(1, root.topSeconds(root.status.top[0] || modelData))
                        radius: 2
                        color: Kirigami.Theme.highlightColor
                    }
                }
            }

            PlasmaComponents.Label {
                visible: root.running && root.status.top.length === 0
                text: "No records"
                opacity: 0.6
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
                    onClicked: runner.run("kstart --application time-tracker")
                }
            }
        }
    }
}
