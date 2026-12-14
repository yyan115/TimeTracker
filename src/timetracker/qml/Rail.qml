pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T
import "kit"

// The pages, the periods of History and the recorder's state with its button.
Rectangle {
    id: rail

    required property var logic
    required property var history
    property string page: "now"
    signal chosen(string name)
    signal periodChosen(string key, string label)

    // The height the pages, a few periods and the recorder need at the text size in use.
    readonly property int minimumNeeded: Math.round(Theme.unit * 18.5)
    readonly property int pageHeight: Math.round(Theme.unit * 2.2)
    readonly property int shortestList: Theme.unit * 4
    readonly property int expandSize: Math.round(Theme.unit * 1.5)
    // The periods stand under the words of History, and days one level further in.
    readonly property real textIndent: 1.9
    readonly property real levelIndent: 0.9

    readonly property int fixedWidth: Math.round(Theme.unit * 11.5)

    implicitWidth: fixedWidth
    color: Theme.surface

    Rectangle {
        anchors.right: parent.right
        width: 1
        height: parent.height
        color: Theme.border
    }

    component Page: T.Button {
        id: entry
        required property string name
        required property string glyph
        readonly property bool selected: rail.page === name
        Layout.fillWidth: true
        implicitHeight: rail.pageHeight
        hoverEnabled: true
        Accessible.name: text
        onClicked: rail.chosen(name)
        background: Rectangle {
            radius: Theme.smallRadius
            color: entry.selected ? Theme.accentSoft : entry.hovered ? Theme.hover : "transparent"
            border.width: entry.visualFocus ? Theme.focusBorder : 0
            border.color: Theme.accent
        }
        contentItem: Row {
            leftPadding: Theme.mediumGap
            spacing: Theme.mediumGap
            KIcon {
                anchors.verticalCenter: parent.verticalCenter
                name: entry.glyph
                color: entry.selected ? Theme.accent : Theme.muted
            }
            KText {
                property bool elidable: true
                anchors.verticalCenter: parent.verticalCenter
                width: entry.width - x - Theme.unit
                text: entry.text
                color: entry.selected ? Theme.accent : Theme.text
                font.bold: entry.selected
                elide: Text.ElideRight
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.mediumGap
        spacing: Theme.hairGap

        Page { objectName: "tabNow"; name: "now"; glyph: "view-calendar-day"; text: "Today" }
        Page { objectName: "tabHistory"; name: "history"; glyph: "view-history"; text: "History" }

        ListView {
            id: periodList
            objectName: "periodList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: rail.shortestList
            clip: true
            spacing: 2
            boundsBehavior: Flickable.StopAtBounds
            model: rail.history.periods
            T.ScrollBar.vertical: KScrollBar { id: periodBar }
            delegate: PeriodItem {
                required property string key
                required label
                required level
                required expandable
                required expanded
                objectName: "period_" + key
                width: periodList.width - (periodList.contentHeight > periodList.height ? periodBar.width : 0)
                selected: rail.page === "history" && (rail.history.periodKey === key
                                                       || (key === "custom" && rail.history.periodKey.indexOf("range:") === 0))
                expandName: "expand_" + key
                onClicked: rail.periodChosen(key, label)
                onExpandRequested: rail.history.toggle(key)
            }
        }

        Page { objectName: "tabSettings"; name: "settings"; glyph: "configure"; text: "Settings" }

        // The recorder: its state in the middle, the button under it.
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: recorder.implicitHeight + Theme.pad
            radius: Theme.radius
            color: Theme.raised

            ColumnLayout {
                id: recorder
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.margins: Theme.mediumGap
                spacing: Theme.smallGap

                // A dot and the words, as one group in the middle of the card.
                Item {
                    Layout.fillWidth: true
                    implicitHeight: state_.implicitHeight
                    Row {
                        id: group
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: Theme.smallGap
                        StateDot {
                            id: dot
                            objectName: "stateDot"
                            anchors.verticalCenter: parent.verticalCenter
                            kind: rail.logic.stateKind
                        }
                        KText {
                            id: state_
                            objectName: "stateLabel"
                            property bool elidable: true
                            width: Math.min(implicitWidth, recorder.width - dot.width - group.spacing)
                            text: rail.logic.stateLabel
                            font.bold: true
                            elide: Text.ElideRight
                        }
                    }
                }
                KText {
                    Layout.fillWidth: true
                    visible: text !== ""
                    text: rail.logic.state_ === "off" && rail.logic.status.nextStart
                          ? "Next start: " + rail.logic.status.nextStart : ""
                    color: Theme.muted
                    font.pointSize: Theme.smallText
                    wrapMode: Text.Wrap
                    horizontalAlignment: Text.AlignHCenter
                }
                KButton {
                    objectName: "startButton"
                    Layout.fillWidth: true
                    visible: rail.logic.state_ === "stopped"
                    text: "Start recorder"
                    glyph: "media-record"
                    variant: "primary"
                    onClicked: rail.logic.startRecorder()
                }
                KButton {
                    objectName: "pauseButton"
                    Layout.fillWidth: true
                    visible: rail.logic.state_ !== "stopped"
                    text: rail.logic.status.paused ? "Resume" : "Pause"
                    glyph: rail.logic.status.paused ? "media-playback-start" : "media-playback-pause"
                    onClicked: rail.logic.togglePause()
                }
            }
        }
    }

    // One entry of the list of periods. A month can open into its days.
    component PeriodItem: T.ItemDelegate {
        id: item

        property string label: ""
        property int level: 0
        property bool selected: false
        property bool expandable: false
        property bool expanded: false
        property string expandName: ""
        signal expandRequested()

        implicitHeight: Theme.control
        text: label
        highlighted: selected
        onDoubleClicked: {
            if (expandable) {
                expandRequested();
            }
        }
        hoverEnabled: true
        leftPadding: Theme.smallGap
        rightPadding: Theme.hairGap

        background: Rectangle {
            radius: Theme.smallRadius
            color: item.selected ? Theme.accentSoft : item.hovered ? Theme.hover : "transparent"
            border.width: item.visualFocus ? Theme.focusBorder : 0
            border.color: Theme.accent
        }
        contentItem: RowLayout {
            spacing: 2
            KText {
                property bool elidable: true
                Layout.fillWidth: true
                // The words stand under the text of History.
                Layout.leftMargin: Math.round(Theme.unit * (rail.textIndent + item.level * rail.levelIndent))
                text: item.label
                color: item.selected ? Theme.accent : Theme.text
                font.bold: item.selected
                elide: Text.ElideRight
            }
            KButton {
                objectName: item.expandName
                visible: item.expandable
                implicitHeight: rail.expandSize
                implicitWidth: implicitHeight
                variant: "ghost"
                glyph: item.expanded ? "arrow-down" : "arrow-right"
                display: T.AbstractButton.IconOnly
                Accessible.name: item.expanded ? "Hide days" : "Show days"
                onClicked: item.expandRequested()
            }
        }
    }

    // The recorder's state as a color. It always stands beside the state in words.
    component StateDot: Rectangle {
        property string kind: "good"

        implicitWidth: Theme.dot
        implicitHeight: implicitWidth
        radius: width / 2
        color: Theme.stateColor(kind)
    }
}
