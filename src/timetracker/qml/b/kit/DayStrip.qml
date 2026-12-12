import QtQuick

// One day from left to right, colored by the app in front. Time without input is
// drawn faded and time away as an outline. Marks have their own lane under the bar.
//
// Ctrl + scroll zooms at the pointer, dragging moves along a zoomed bar and a double
// click shows the whole day. A right click asks for the menu of the block or mark
// under the pointer. The height never changes, so nothing below the bar moves.
Item {
    id: strip
    objectName: "dayStrip"

    property var picture: ({ segments: [], ticks: [], from: 0, to: 0, begins: 0, marks: [], twelve: false })
    property int barHeight: Math.round(Theme.unit * 1.5)
    // Zoomed range in seconds after the start of the day. Not zoomed when it is empty.
    property real zoomFrom: 0
    property real zoomTo: 0
    property real zoomBegins: 0
    readonly property bool zoomed: zoomTo > zoomFrom
    readonly property real viewFrom: zoomed ? zoomFrom : picture.from
    readonly property real viewTo: zoomed ? zoomTo : picture.to
    readonly property real span: Math.max(1, viewTo - viewFrom)
    readonly property var marks: picture.marks || []
    readonly property int lane: Math.round(Theme.unit * 0.6)
    readonly property int laneGap: 3
    readonly property var ticks: zoomed ? zoomTicks() : picture.ticks
    // Every other label, or fewer, is shown when all of them would touch.
    readonly property int every: Math.max(1, Math.ceil(ticks.length * Theme.unit * (picture.twelve ? 5.4 : 4.2)
                                                       / Math.max(1, width)))
    property string hoverText: ""
    property real hoverAt: 0

    // The block under the pointer, as moments since 1970.
    signal menuRequested(real start, real end)

    function place(at) {
        return (at - viewFrom) / span * width;
    }

    function timeAt(x) {
        return viewFrom + x / Math.max(1, width) * span;
    }

    function clock(at) {
        return Qt.formatTime(new Date((picture.begins + at) * 1000), picture.twelve ? "h:mm AP" : "HH:mm");
    }

    function zoomTicks() {
        var steps = [60, 120, 300, 600, 900, 1800, 3600, 7200];
        var room = Math.max(1, width / (Theme.unit * (picture.twelve ? 5.4 : 4.2)));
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

    // Shows `length` seconds from `from`, kept inside the day as it is drawn whole.
    function view(from, length) {
        var whole = picture.to - picture.from;
        if (length >= whole) {
            resetZoom();
            return;
        }
        var start = Math.max(picture.from, Math.min(from, picture.to - length));
        zoomBegins = picture.begins;
        zoomFrom = start;
        zoomTo = start + length;
    }

    // Steps of the wheel, positive to zoom in. The time under the pointer stays in place.
    function zoom(steps, x) {
        var at = timeAt(x);
        var length = Math.max(300, span / Math.pow(1.4, steps));
        view(at - x / Math.max(1, width) * length, length);
    }

    function resetZoom() {
        zoomFrom = 0;
        zoomTo = 0;
    }

    function markAt(x) {
        var at = timeAt(x);
        for (var i = marks.length - 1; i >= 0; i--) {
            if (at >= marks[i].at && at <= marks[i].at + marks[i].seconds) {
                return marks[i];
            }
        }
        return null;
    }

    function segmentAt(x) {
        var at = timeAt(x);
        var best = null, distance = span / Math.max(1, width) * 6;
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
        return best;
    }

    function openMenu(x, y) {
        // In the lane the mark is meant, on the bar the block of one app or state.
        var found = y > barHeight ? markAt(x) : segmentAt(x);
        if (found) {
            menuRequested(picture.begins + found.at, picture.begins + found.at + found.seconds);
        }
    }

    function find(x, y) {
        var found = y > barHeight ? markAt(x) : segmentAt(x);
        hoverText = found ? found.text : "";
        hoverAt = x;
    }

    implicitHeight: barHeight + laneGap + lane + Math.round(Theme.unit * 1.3)

    // A different day shows whole.
    onPictureChanged: {
        if (zoomed && picture.begins !== zoomBegins) {
            resetZoom();
        }
    }

    Rectangle {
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
                height: strip.barHeight
                color: away ? "transparent" : Theme.seriesColor(modelData.slot)
                border.width: away ? 1 : 0
                border.color: Theme.strongBorder
                opacity: modelData.input || away ? 1 : 0.38
            }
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
        objectName: "dayStripArea"
        width: parent.width
        height: strip.barHeight + strip.laneGap + strip.lane
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: strip.zoomed ? (pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor) : Qt.ArrowCursor
        preventStealing: strip.zoomed
        property real pressedAt: 0
        property real pressedFrom: 0

        onPressed: function (mouse) {
            pressedAt = mouse.x;
            pressedFrom = strip.viewFrom;
        }
        onPositionChanged: function (mouse) {
            if (strip.zoomed && (mouse.buttons & Qt.LeftButton)) {
                strip.view(pressedFrom - (mouse.x - pressedAt) / Math.max(1, width) * strip.span, strip.span);
            }
        }
        onClicked: function (mouse) {
            if (mouse.button === Qt.RightButton) {
                strip.openMenu(mouse.x, mouse.y);
            }
        }
        onDoubleClicked: function (mouse) {
            if (mouse.button === Qt.LeftButton) {
                strip.resetZoom();
            }
        }
    }

    WheelHandler {
        acceptedModifiers: Qt.ControlModifier
        onWheel: function (event) {
            strip.zoom(event.angleDelta.y / 120, event.x);
        }
    }

    // Ctrl + scroll changes the text size everywhere else in the window.
    HoverHandler {
        id: pointer
        onPointChanged: strip.find(point.position.x, point.position.y)
        onHoveredChanged: appearance.holdWheel(hovered)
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

    Rectangle {
        property bool floating: true
        visible: pointer.hovered && strip.hoverText !== ""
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
