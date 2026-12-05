import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ColumnLayout {
    id: page

    property var recorderStatus: ({})
    property var windows: ({ focused: null, others: [] })
    signal changed()
    readonly property int unit: appearance.unit

    readonly property string state_: recorderStatus.state || "stopped"
    readonly property var stateLabels: ({
        recording: "Recording", paused: "Paused", locked: "Screen locked", asleep: "Suspended",
        off: "Outside recording hours", waiting: "Starting", error: "Unavailable",
        stopped: "Recorder not running"
    })

    function refresh() {
        var next = backend.now();
        // Replacing the model resets the scroll position, so only on change.
        if (JSON.stringify(next) !== JSON.stringify(windows)) {
            windows = next;
        }
    }

    spacing: Kirigami.Units.largeSpacing

    RowLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing

        Rectangle {
            implicitWidth: page.unit * 0.6
            implicitHeight: implicitWidth
            radius: width / 2
            color: page.state_ === "recording" ? Kirigami.Theme.positiveTextColor
                 : page.state_ === "error" || page.state_ === "stopped" ? Kirigami.Theme.negativeTextColor
                 : Kirigami.Theme.neutralTextColor
        }
        Kirigami.Heading {
            objectName: "stateLabel"
            level: 3
            text: page.stateLabels[page.state_] || page.state_
        }
        Label {
            visible: page.state_ === "off" && !!page.recorderStatus.nextStart
            text: "Next start: " + (page.recorderStatus.nextStart || "")
            opacity: 0.7
        }
        Item { Layout.fillWidth: true }
        Button {
            objectName: "startButton"
            visible: page.state_ === "stopped"
            text: "Start recorder"
            icon.name: "media-record"
            onClicked: backend.startRecorder()
        }
        Button {
            objectName: "pauseButton"
            visible: page.state_ !== "stopped"
            text: page.recorderStatus.paused ? "Resume" : "Pause"
            icon.name: page.recorderStatus.paused ? "media-playback-start" : "media-playback-pause"
            onClicked: {
                backend.setPaused(!page.recorderStatus.paused);
                page.changed();
            }
        }
    }

    Label {
        Layout.fillWidth: true
        visible: !!page.recorderStatus.problem
        text: page.recorderStatus.problem || ""
        color: Kirigami.Theme.negativeTextColor
        wrapMode: Text.Wrap
    }

    Kirigami.Heading { level: 4; text: "Focused window" }

    Frame {
        Layout.fillWidth: true
        ColumnLayout {
            anchors.fill: parent
            Label {
                objectName: "focusedApp"
                Layout.fillWidth: true
                text: page.windows.focused ? page.windows.focused.app : "None"
                font.bold: true
                elide: Text.ElideRight
                textFormat: Text.PlainText
            }
            Label {
                objectName: "focusedTitle"
                Layout.fillWidth: true
                visible: text !== ""
                text: page.windows.focused ? page.windows.focused.title : ""
                elide: Text.ElideRight
                textFormat: Text.PlainText
            }
            Label {
                Layout.fillWidth: true
                visible: !!page.recorderStatus.current
                text: page.recorderStatus.current
                      ? "Since " + page.recorderStatus.current.sinceText + " · " + page.recorderStatus.current.duration
                        + (page.recorderStatus.current.input ? "" : " · Idle")
                      : ""
                opacity: 0.7
            }
        }
    }

    Kirigami.Heading { level: 4; text: "Other open windows" }

    Frame {
        Layout.fillWidth: true
        Layout.fillHeight: true

        ListView {
            id: others
            objectName: "otherWindows"
            anchors.fill: parent
            clip: true
            model: page.windows.others
            ScrollBar.vertical: ScrollBar {}
            delegate: RowLayout {
                required property var modelData
                width: others.width
                height: page.unit * 1.6
                spacing: Kirigami.Units.largeSpacing
                Label {
                    Layout.preferredWidth: Math.min(page.unit * 10, others.width * 0.3)
                    text: modelData.app
                    elide: Text.ElideRight
                    textFormat: Text.PlainText
                }
                Label {
                    Layout.fillWidth: true
                    text: modelData.title
                    elide: Text.ElideRight
                    opacity: 0.7
                    textFormat: Text.PlainText
                }
            }
        }
        Label {
            anchors.centerIn: parent
            visible: others.count === 0
            text: "No other windows"
            opacity: 0.6
        }
    }
}
