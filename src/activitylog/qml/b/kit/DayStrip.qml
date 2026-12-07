import QtQuick

// One day from left to right, colored by the app in front. Time without input is
// drawn faded and time away as an outline. Dragging across the bar selects a time
// range that can be zoomed to or marked as present or away. Marks have their own
// lane under the bar.
Item {
    id: strip
    objectName: "dayStrip"

    property var picture: ({ segments: [], ticks: [], from: 0, to: 0, begins: 0, marks: [] })
    property int barHeight: Math.round(Theme.unit * 1.5)
    // Zoomed range in seconds after the start of the day. Not zoomed when it is empty.
    property real zoomFrom: 0
    property real zoomTo: 0
    readonly property bool zoomed: zoomTo > zoomFrom
    readonly property real viewFrom: zoomed ? zoomFrom : picture.from
    readonly property real viewTo: zoomed ? zoomTo : picture.to
    readonly property real span: Math.max(1, viewTo - viewFrom)
    readonly property var marks: picture.marks || []
    readonly property int lane: marks.length > 0 ? Math.round(Theme.unit * 0.6) : 0
    readonly property int laneGap: marks.length > 0 ? 3 : 0
    readonly property var ticks: zoomed ? zoomTicks() : picture.ticks
    // Every other label, or fewer, is shown when all of them would touch.
    readonly property int every: Math.max(1, Math.ceil(ticks.length * Theme.unit * 4.2 / Math.max(1, width)))
    // The selection being dragged or waiting for a choice, in seconds after the start of the day.
    property real selectFrom: 0
    property real selectTo: 0
    property bool selecting: false
    property var chosenMark: null
    property string hoverText: ""
    property real hoverAt: 0
    // What the bar shows and how to select a range.
    readonly property string note: {
        var parts = [];
        if (picture.segments.some(function (s) { return s.state === "idle"; })) {
            parts.push("Faded time has no input.");
        }
        if (picture.segments.some(function (s) { return s.state === "away"; })) {
            parts.push("Outlined time is away.");
        }
        parts.push("Drag across the bar to zoom in or to mark time as present or away.");
        return parts.join(" ");
    }

    signal markRequested(real start, real end, string kind)
    signal markRemoved(real start, real end, string kind)

    function place(at) {
        return (at - viewFrom) / span * width;
    }

    function timeAt(x) {
        return Math.max(viewFrom, Math.min(viewTo, viewFrom + x / Math.max(1, width) * span));
    }

    function clock(at) {
        return Qt.formatTime(new Date((picture.begins + at) * 1000), "HH:mm");
    }

    function zoomTicks() {
        var steps = [60, 120, 300, 600, 900, 1800, 3600, 7200];
        var room = Math.max(1, width / (Theme.unit * 4.2));
        var step = steps[steps.length - 1];
        for (var i = 0; i < steps.length; i++) {
            if (span / steps[i] <= room) {
                step = steps[i];
                break;
            }
        }
        var result = [];
        for (var at = Math.ceil(zoomFrom / step) * step; at <= zoomTo; at += step) {
            result.push({ at: at, label: clock(at) });
        }
        return result;
    }

    function resetZoom() {
        zoomFrom = 0;
        zoomTo = 0;
    }

    function find(x, y) {
        var at = viewFrom + x / Math.max(1, width) * span;
        var best = null;
        if (y > barHeight) {
            for (var m = 0; m < marks.length; m++) {
                if (at >= marks[m].at && at <= marks[m].at + marks[m].seconds) {
                    best = marks[m];
                }
            }
        } else {
            var distance = span / Math.max(1, width) * 6;
            for (var i = 0; i < picture.segments.length; i++) {
                var s = picture.segments[i];
                var away = at < s.at ? s.at - at : at > s.at + s.seconds ? at - s.at - s.seconds : 0;
                if (away <= distance) {
                    best = s;
                    distance = away;
                    if (away === 0) {
                        break;
                    }
                }
            }
        }
        hoverText = best ? best.text : "";
        hoverAt = x;
    }

    function markAt(x) {
        var at = viewFrom + x / Math.max(1, width) * span;
        for (var i = marks.length - 1; i >= 0; i--) {
            if (at >= marks[i].at && at <= marks[i].at + marks[i].seconds) {
                return marks[i];
            }
        }
        return null;
    }

    function choose(kind) {
        var start = picture.begins + Math.floor(selectFrom);
        var end = picture.begins + Math.ceil(selectTo);
        selecting = false;
        markRequested(start, end, kind);
    }

    implicitHeight: barHeight + laneGap + lane + Math.round(Theme.unit * 1.3) + (zoomed ? Theme.control : 0)

    onPictureChanged: {
        // A different day shows whole.
        if (zoomed && picture.begins !== zoomBegins) {
            resetZoom();
        }
    }
    property real zoomBegins: 0
    onZoomedChanged: zoomBegins = picture.begins

    Rectangle {
        id: track
        width: parent.width
        height: strip.barHeight
        radius: 4
        color: Theme.raised
        clip: true

        Repeater {
            model: strip.picture.segments
            delegate: Rectangle {
                required property var modelData
                readonly property bool away: modelData.state === "away"
                x: strip.place(modelData.at)
                // A thin gap separates neighbors; very short stretches stay visible.
                width: Math.max(1, strip.place(modelData.at + modelData.seconds) - x - 1)
                height: track.height
                color: away ? "transparent" : Theme.seriesColor(modelData.slot)
                border.width: away ? 1 : 0
                border.color: Theme.strongBorder
                opacity: modelData.input || away ? 1 : 0.38
            }
        }
        Rectangle {
            objectName: "dayStripSelection"
            visible: strip.selecting
            x: strip.place(Math.min(strip.selectFrom, strip.selectTo))
            width: Math.max(2, Math.abs(strip.place(strip.selectTo) - strip.place(strip.selectFrom)))
            height: parent.height
            color: Qt.alpha(Theme.accent, 0.25)
            border.width: 1
            border.color: Theme.accent
        }
    }

    // Marks sit under the bar, in the place of the time they cover.
    Item {
        y: strip.barHeight + strip.laneGap
        width: parent.width
        height: strip.lane
        clip: true
        Repeater {
            model: strip.marks
            delegate: Rectangle {
                required property var modelData
                objectName: "dayMark"
                x: strip.place(modelData.at)
                width: Math.max(2, strip.place(modelData.at + modelData.seconds) - x)
                height: parent.height
                radius: 2
                color: modelData.kind === "here" ? Theme.good : Theme.muted
            }
        }
    }

    MouseArea {
        id: area
        objectName: "dayStripArea"
        width: parent.width
        height: strip.barHeight + strip.laneGap + strip.lane
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        property real pressedAt: 0

        onPressed: function (mouse) {
            if (mouse.button === Qt.LeftButton && mouse.y <= strip.barHeight) {
                pressedAt = mouse.x;
                strip.selecting = false;
            }
        }
        onPositionChanged: function (mouse) {
            if (pressed && (mouse.buttons & Qt.LeftButton) && Math.abs(mouse.x - pressedAt) > 4) {
                strip.selecting = true;
                strip.selectFrom = strip.timeAt(pressedAt);
                strip.selectTo = strip.timeAt(mouse.x);
            }
        }
        onReleased: function (mouse) {
            if (strip.selecting && strip.selectTo !== strip.selectFrom) {
                var low = Math.min(strip.selectFrom, strip.selectTo);
                var high = Math.max(strip.selectFrom, strip.selectTo);
                strip.selectFrom = low;
                strip.selectTo = high;
                choices.popup(track, Math.max(0, Math.min(strip.place(low) + (strip.place(high) - strip.place(low)) / 2,
                                                         strip.width - choices.width)), strip.barHeight + strip.lane + 6);
            } else {
                strip.selecting = false;
            }
        }
        onClicked: function (mouse) {
            if (mouse.button === Qt.RightButton) {
                strip.chosenMark = strip.markAt(mouse.x);
                if (strip.chosenMark) {
                    removeMenu.popup(track, mouse.x, strip.barHeight + strip.lane + 6);
                }
            }
        }
        onDoubleClicked: strip.resetZoom()
    }

    HoverHandler {
        id: pointer
        onPointChanged: strip.find(point.position.x, point.position.y)
    }

    KMenu {
        id: choices
        objectName: "selectionMenu"
        onClosed: strip.selecting = false
        KMenuItem {
            objectName: "zoomMenuItem"
            text: "Zoom in"
            glyph: "zoom-in"
            onTriggered: {
                strip.zoomFrom = Math.floor(strip.selectFrom);
                strip.zoomTo = Math.max(strip.zoomFrom + 60, Math.ceil(strip.selectTo));
                strip.selecting = false;
            }
        }
        KMenuSeparator {}
        KMenuItem {
            objectName: "hereMenuItem"
            text: "I was here"
            glyph: "user-online"
            onTriggered: strip.choose("here")
        }
        KMenuItem {
            objectName: "awayMenuItem"
            text: "I was away"
            glyph: "user-away"
            onTriggered: strip.choose("away")
        }
    }

    KMenu {
        id: removeMenu
        objectName: "removeMarkMenu"
        KMenuItem {
            objectName: "removeMarkMenuItem"
            text: "Remove mark"
            glyph: "edit-delete"
            onTriggered: {
                if (strip.chosenMark) {
                    strip.markRemoved(strip.chosenMark.start, strip.chosenMark.end, strip.chosenMark.kind);
                }
            }
        }
    }

    Repeater {
        model: strip.ticks
        delegate: KText {
            required property var modelData
            required property int index
            x: Math.max(0, Math.min(strip.place(modelData.at) - width / 2, strip.width - width))
            y: strip.barHeight + strip.laneGap + strip.lane + 2
            // Every other label is left out when they would meet.
            visible: index % strip.every === 0
            text: modelData.label
            color: Theme.muted
            font.pointSize: Theme.size * 0.85
            font.features: { "tnum": 1 }
        }
    }

    Row {
        visible: strip.zoomed
        anchors.right: parent.right
        y: strip.barHeight + strip.laneGap + strip.lane + Math.round(Theme.unit * 1.3)
        spacing: Theme.gap
        KText {
            anchors.verticalCenter: parent.verticalCenter
            objectName: "zoomRange"
            text: strip.zoomed ? "Zoomed to " + strip.clock(strip.zoomFrom) + " to " + strip.clock(strip.zoomTo) : ""
            color: Theme.muted
            font.pointSize: Theme.size * 0.9
        }
        KButton {
            objectName: "zoomResetButton"
            variant: "ghost"
            text: "Whole day"
            onClicked: strip.resetZoom()
        }
    }

    Rectangle {
        property bool floating: true
        visible: pointer.hovered && strip.hoverText !== "" && !strip.selecting
        z: 2
        x: Math.max(0, Math.min(strip.hoverAt - width / 2, strip.width - width))
        y: -height - 4
        width: tip.implicitWidth + 16
        height: tip.implicitHeight + 8
        radius: Theme.smallRadius
        color: Theme.text
        Text {
            id: tip
            anchors.centerIn: parent
            text: strip.hoverText
            color: Theme.surface
            font.pointSize: Theme.size * 0.9
            textFormat: Text.PlainText
        }
    }
}
