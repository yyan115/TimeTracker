import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid

// Shows the status file written by the recorder.
PlasmoidItem {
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
    readonly property string readCommand: "cat -- \"${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/activity-log/status.json\" 2>/dev/null"
    readonly property string pauseCommand: "busctl --user call org.activitylog.Recorder /Recorder org.activitylog.Recorder SetPaused b "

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

    // The layout of the window decides the layout of the widget. It is read from
    // the same file as the window's theme.
    property string design: "b"
    readonly property string designCommand: "cat -- \"${XDG_CONFIG_HOME:-$HOME/.config}/activity-log/window.json\" 2>/dev/null"

    preferredRepresentation: fullRepresentation

    P5Support.DataSource {
        engine: "executable"
        interval: 2000
        connectedSources: [root.readCommand]
        onNewData: function (source, data) {
            root.now = Math.floor(Date.now() / 1000);
            var parsed = null;
            if (data["exit code"] === 0 && data.stdout) {
                try {
                    parsed = JSON.parse(data.stdout);
                } catch (error) {
                    return;  // Keeps the last good reading.
                }
            }
            root.status = parsed;
        }
    }

    P5Support.DataSource {
        engine: "executable"
        interval: 5000
        connectedSources: [root.designCommand]
        onNewData: function (source, data) {
            if (data["exit code"] !== 0 || !data.stdout) {
                root.design = "b";
                return;
            }
            try {
                var saved = JSON.parse(data.stdout);
                root.design = saved.design === "a" || saved.design === "c" ? saved.design : "b";
            } catch (error) {
                // Keeps the last layout.
            }
        }
    }

    P5Support.DataSource {
        id: runner
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) { disconnectSource(source); }
        function run(command) { connectSource(command); }
    }

    fullRepresentation: Loader {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 14
        Layout.minimumHeight: Kirigami.Units.gridUnit * 13
        Layout.preferredWidth: Kirigami.Units.gridUnit * 20
        Layout.preferredHeight: Kirigami.Units.gridUnit * 17
        sourceComponent: root.design === "a" ? layoutA : root.design === "c" ? layoutC : layoutB
    }

    // Layout A, the KDE style.
    Component {
        id: layoutA
        Item {
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Kirigami.Units.smallSpacing
                spacing: Kirigami.Units.smallSpacing

                RowLayout {
                    Layout.fillWidth: true
                    Rectangle {
                        implicitWidth: Kirigami.Units.gridUnit * 0.5
                        implicitHeight: implicitWidth
                        radius: width / 2
                        color: root.state_ === "recording" ? Kirigami.Theme.positiveTextColor
                             : root.state_ === "error" || root.state_ === "stopped" ? Kirigami.Theme.negativeTextColor
                             : Kirigami.Theme.neutralTextColor
                    }
                    Kirigami.Heading {
                        Layout.fillWidth: true
                        level: 4
                        text: root.stateLabels[root.state_] || root.state_
                        elide: Text.ElideRight
                    }
                    PlasmaComponents.Label {
                        text: root.running && root.status.current ? root.duration(root.now - root.status.current.since) : ""
                        font.features: { "tnum": 1 }
                    }
                }

                PlasmaComponents.Label {
                    visible: root.state_ === "off" && !!root.status.nextStart
                    text: visible ? "Next start: " + root.status.nextStart : ""
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    visible: root.running && !!root.status.current
                    spacing: 0
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.running && root.status.current ? root.status.current.app : ""
                        font.bold: true
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: root.running && root.status.current ? root.status.current.title : ""
                        elide: Text.ElideRight
                        opacity: 0.75
                        textFormat: Text.PlainText
                    }
                }

                Kirigami.Separator { Layout.fillWidth: true }

                PlasmaComponents.Label {
                    visible: root.running
                    text: visible ? root.status.topLabel : ""
                    opacity: 0.75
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
                            PlasmaComponents.Label {
                                text: root.duration(root.topSeconds(modelData))
                                font.features: { "tnum": 1 }
                            }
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
                    opacity: 0.7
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
                        onClicked: runner.run("kstart --application activity-log")
                    }
                }
            }
        }
    }

    // Layout B, the dashboard.
    Component {
        id: layoutB
        Item {
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Kirigami.Units.smallSpacing
                spacing: Kirigami.Units.smallSpacing

                RowLayout {
                    Layout.fillWidth: true
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.running && root.status.current ? root.status.current.app : "Activity Log"
                        font.bold: true
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                    }
                    Rectangle {
                        implicitWidth: Kirigami.Units.gridUnit * 0.5
                        implicitHeight: implicitWidth
                        radius: width / 2
                        color: root.state_ === "recording" ? Kirigami.Theme.positiveTextColor
                             : root.state_ === "error" || root.state_ === "stopped" ? Kirigami.Theme.negativeTextColor
                             : Kirigami.Theme.neutralTextColor
                    }
                    PlasmaComponents.Label { text: root.stateLabels[root.state_] || root.state_ }
                }
                PlasmaComponents.Label {
                    visible: root.running && !!root.status.current
                    text: root.running && root.status.current ? root.duration(root.now - root.status.current.since) : ""
                    font.pointSize: Kirigami.Theme.defaultFont.pointSize * 2.3
                    font.bold: true
                    Layout.topMargin: -Kirigami.Units.smallSpacing
                }
                PlasmaComponents.Label {
                    Layout.fillWidth: true
                    visible: text !== ""
                    text: root.running && root.status.current ? root.status.current.title : ""
                    elide: Text.ElideRight
                    opacity: 0.75
                    textFormat: Text.PlainText
                    Layout.topMargin: -Kirigami.Units.smallSpacing
                }

                PlasmaComponents.Label {
                    visible: root.state_ === "off" && !!root.status.nextStart
                    text: visible ? "Next start: " + root.status.nextStart : ""
                }

                Kirigami.Separator { Layout.fillWidth: true }

                PlasmaComponents.Label {
                    visible: root.running
                    text: visible ? root.status.topLabel : ""
                    font.bold: true
                }

                Repeater {
                    model: root.running ? root.status.top : []
                    delegate: RowLayout {
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.largeSpacing
                        PlasmaComponents.Label {
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 6
                            text: modelData.app
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }
                        Rectangle {
                            id: track
                            Layout.fillWidth: true
                            implicitHeight: 8
                            radius: 4
                            color: Qt.alpha(Kirigami.Theme.textColor, 0.1)
                            Rectangle {
                                height: parent.height
                                width: Math.max(height, track.width * root.topSeconds(modelData)
                                                / Math.max(1, root.topSeconds(root.status.top[0] || modelData)))
                                radius: 4
                                color: Kirigami.Theme.highlightColor
                            }
                        }
                        PlasmaComponents.Label {
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 3.5
                            text: root.duration(root.topSeconds(modelData))
                            horizontalAlignment: Text.AlignRight
                            font.features: { "tnum": 1 }
                        }
                    }
                }

                PlasmaComponents.Label {
                    visible: root.running && root.status.top.length === 0
                    text: "No records"
                    opacity: 0.7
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
                        onClicked: runner.run("kstart --application activity-log")
                    }
                }
            }
        }
    }

    // Layout C, the compact column.
    Component {
        id: layoutC
        Item {
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Kirigami.Units.smallSpacing
                spacing: Kirigami.Units.smallSpacing

                RowLayout {
                    Layout.fillWidth: true
                    Rectangle {
                        implicitWidth: Kirigami.Units.gridUnit * 0.5
                        implicitHeight: implicitWidth
                        radius: width / 2
                        color: root.state_ === "recording" ? Kirigami.Theme.positiveTextColor
                             : root.state_ === "error" || root.state_ === "stopped" ? Kirigami.Theme.negativeTextColor
                             : Kirigami.Theme.neutralTextColor
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.stateLabels[root.state_] || root.state_
                        opacity: 0.75
                        elide: Text.ElideRight
                    }
                    PlasmaComponents.Label {
                        text: root.running && root.status.current ? root.duration(root.now - root.status.current.since) : ""
                        font.features: { "tnum": 1 }
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: root.running && !!root.status.current
                    spacing: 0
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        text: root.running && root.status.current ? root.status.current.app : ""
                        font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.5
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                    }
                    PlasmaComponents.Label {
                        Layout.fillWidth: true
                        visible: text !== ""
                        text: root.running && root.status.current ? root.status.current.title : ""
                        elide: Text.ElideRight
                        opacity: 0.75
                        textFormat: Text.PlainText
                    }
                }

                PlasmaComponents.Label {
                    visible: root.state_ === "off" && !!root.status.nextStart
                    text: visible ? "Next start: " + root.status.nextStart : ""
                }

                PlasmaComponents.Label {
                    Layout.topMargin: Kirigami.Units.largeSpacing
                    visible: root.running
                    text: visible ? root.status.topLabel.toUpperCase() : ""
                    opacity: 0.75
                    font.pointSize: Kirigami.Theme.defaultFont.pointSize * 0.85
                    font.letterSpacing: 1.2
                }

                Repeater {
                    model: root.running ? root.status.top : []
                    delegate: Item {
                        required property var modelData
                        Layout.fillWidth: true
                        implicitHeight: Kirigami.Units.gridUnit * 1.5
                        Rectangle {
                            height: parent.height
                            width: parent.width * root.topSeconds(modelData)
                                   / Math.max(1, root.topSeconds(root.status.top[0] || modelData))
                            radius: 4
                            color: Qt.alpha(Kirigami.Theme.highlightColor, 0.22)
                        }
                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: Kirigami.Units.smallSpacing
                            anchors.rightMargin: Kirigami.Units.smallSpacing
                            PlasmaComponents.Label {
                                Layout.fillWidth: true
                                text: modelData.app
                                elide: Text.ElideRight
                                textFormat: Text.PlainText
                            }
                            PlasmaComponents.Label {
                                text: root.duration(root.topSeconds(modelData))
                                font.features: { "tnum": 1 }
                            }
                        }
                    }
                }

                PlasmaComponents.Label {
                    visible: root.running && root.status.top.length === 0
                    text: "No records"
                    opacity: 0.7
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
                        onClicked: runner.run("kstart --application activity-log")
                    }
                }
            }
        }
    }
}
