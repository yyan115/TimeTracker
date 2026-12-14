pragma ComponentBehavior: Bound
import QtQuick

// One day from left to right, colored by the app in front. Time without input is
// drawn faded and time away as an outline. Marks have their own lane under the bar.
//
// Ctrl + scroll zooms at the pointer, dragging moves along a zoomed bar and a double
// click shows the whole day. A right click asks for the menu of the block or mark
// under the pointer, and dragging with the right button selects a time range for it.
// The height never changes, so nothing below the bar moves.
Item {
    id: strip
    objectName: "dayStrip"

    property var picture: ({ segments: [], ticks: [], from: 0, to: 0, begins: 0, marks: [], twelve: false })
    property int barHeight: Math.round(Theme.unit * 1.5)
    // The width an hour label needs, which is more with AM and PM.
    readonly property real labelRoom: Theme.unit * (picture.twelve ? 5.4 : 4.2)
    readonly property int labelsHeight: Math.round(Theme.unit * 1.3)
    // Each notch of the wheel changes the range by this factor, down to the shortest range.
    readonly property real zoomFactor: 1.5
    readonly property int shortestRange: 30
    // One notch of a mouse wheel, in eighths of a degree.
    readonly property int wheelStep: 120
    // Seconds between the hour labels of a zoomed bar, from the closest. Below a
    // minute the labels name seconds and need more room.
    readonly property var tickSteps: [5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200]
    readonly property real secondsRoom: Theme.unit * 1.8
    readonly property bool fineTicks: zoomed && ticks.length > 1 && ticks[1].at - ticks[0].at < 60
    // A click this close to a stretch, in pixels, chooses it.
    readonly property int reach: 6
    // Zoomed range in seconds after the start of the day. Not zoomed when it is empty.
    property real zoomFrom: 0
    property real zoomTo: 0
    property real zoomBegins: 0
    readonly property bool zoomed: zoomTo > zoomFrom
    readonly property real viewFrom: zoomed ? zoomFrom : picture.from
    readonly property real viewTo: zoomed ? zoomTo : picture.to
    readonly property real span: Math.max(1, viewTo - viewFrom)
    readonly property var marks: picture.marks || []
    readonly property int lane: Theme.dot
    readonly property int laneGap: 3
    readonly property var ticks: zoomed ? zoomTicks() : picture.ticks
    // Every other label, or fewer, is shown when all of them would touch.
    readonly property int every: Math.max(1, Math.ceil(ticks.length * (labelRoom + (fineTicks ? secondsRoom : 0))
                                                       / Math.max(1, width)))
    // The range selected with the right button, in seconds after the start of the day.
    property real selectFrom: 0
    property real selectTo: 0
    readonly property bool selecting: selectTo > selectFrom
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

    function clock(at, seconds) {
        let form = picture.twelve ? (seconds ? "h:mm:ss AP" : "h:mm AP") : (seconds ? "HH:mm:ss" : "HH:mm");
        return Qt.formatTime(new Date((picture.begins + at) * 1000), form);
    }

    function zoomTicks() {
        const steps = strip.tickSteps;
        let step = steps[steps.length - 1];
        for (let i = 0; i < steps.length; i++) {
            if (span / steps[i] <= Math.max(1, width / (labelRoom + (steps[i] < 60 ? secondsRoom : 0)))) {
                step = steps[i];
                break;
            }
        }
        let result = [];
        for (let at = Math.ceil(zoomFrom / step) * step; at <= zoomTo; at += step) {
            result.push({ at: at, label: clock(at, step < 60) });
        }
        return result;
    }

    // Shows `length` seconds from `from`, kept inside the day as it is drawn whole.
    function view(from, length) {
        let whole = picture.to - picture.from;
        if (length >= whole) {
            resetZoom();
            return;
        }
        let start = Math.max(picture.from, Math.min(from, picture.to - length));
        zoomBegins = picture.begins;
        zoomFrom = start;
        zoomTo = start + length;
    }

    // Steps of the wheel, positive to zoom in. The time under the pointer stays in place.
    function zoom(steps, x) {
        let at = timeAt(x);
        let length = Math.max(shortestRange, span / Math.pow(zoomFactor, steps));
        view(at - x / Math.max(1, width) * length, length);
    }

    function resetZoom() {
        zoomFrom = 0;
        zoomTo = 0;
    }

    function markAt(x) {
        let at = timeAt(x);
        for (let i = marks.length - 1; i >= 0; i--) {
            if (at >= marks[i].at && at <= marks[i].at + marks[i].seconds) {
                return marks[i];
            }
        }
        return null;
    }

    function segmentAt(x) {
        let at = timeAt(x);
        let best = null, distance = span / Math.max(1, width) * reach;
        for (let i = 0; i < picture.segments.length; i++) {
            let s = picture.segments[i];
            let away = at < s.at ? s.at - at : at > s.at + s.seconds ? at - s.at - s.seconds : 0;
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

    // The time at a point of a drag. It snaps to the edge of a stretch nearby.
    function edgeAt(x) {
        let at = timeAt(Math.max(0, Math.min(x, width)));
        let best = Math.round(at), distance = span / Math.max(1, width) * reach;
        for (let i = 0; i < picture.segments.length; i++) {
            let s = picture.segments[i];
            for (const edge of [s.at, s.at + s.seconds]) {
                if (Math.abs(edge - at) <= distance) {
                    best = edge;
                    distance = Math.abs(edge - at);
                }
            }
        }
        return Math.max(picture.from, Math.min(best, picture.to));
    }

    function select(fromX, toX) {
        let one = edgeAt(fromX), other = edgeAt(toX);
        selectFrom = Math.min(one, other);
        selectTo = Math.max(one, other);
        hoverText = clock(selectFrom, true) + " to " + clock(selectTo, true);
        hoverAt = toX;
    }

    function clearSelection() {
        selectFrom = 0;
        selectTo = 0;
    }

    function openMenu(x, y) {
        // In the lane the mark is meant, on the bar the block of one app or state.
        let found = y > barHeight ? markAt(x) : segmentAt(x);
        if (found) {
            menuRequested(picture.begins + found.at, picture.begins + found.at + found.seconds);
        }
    }

    function find(x, y) {
        if (area.dragged && area.pressed) {
            return;  // The label names the range being selected.
        }
        let found = y > barHeight ? markAt(x) : segmentAt(x);
        hoverText = found ? found.text : "";
        hoverAt = x;
    }

    implicitHeight: barHeight + laneGap + lane + labelsHeight

    // A different day shows whole.
    onPictureChanged: {
        if (zoomed && picture.begins !== zoomBegins) {
            resetZoom();
        }
    }
    onZoomedChanged: clearSelection()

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
                // A thin gap separates neighbors. Very short stretches stay visible.
                width: Math.max(1, strip.place(modelData.at + modelData.seconds) - x - 1)
                height: strip.barHeight
                color: away ? "transparent" : Theme.seriesColor(modelData.slot)
                border.width: away ? 1 : 0
                border.color: Theme.strongBorder
                opacity: modelData.input || away ? 1 : Theme.idleOpacity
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

    Rectangle {
        objectName: "daySelection"
        visible: strip.selecting
        x: Math.max(0, strip.place(strip.selectFrom))
        width: Math.max(1, Math.min(strip.width, strip.place(strip.selectTo)) - x)
        height: strip.barHeight + strip.laneGap + strip.lane
        color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.3)
        border.color: Theme.accent
    }

    MouseArea {
        id: area
        objectName: "dayStripArea"
        width: parent.width
        height: strip.barHeight + strip.laneGap + strip.lane
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: strip.zoomed ? (pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor) : Qt.ArrowCursor
        preventStealing: true
        property real pressedAt: 0
        property real pressedFrom: 0
        property bool dragged: false
        // A right button that moved this far selects a range.
        readonly property int dragDistance: 4

        onPressed: function (mouse) {
            pressedAt = mouse.x;
            pressedFrom = strip.viewFrom;
            dragged = false;
            strip.clearSelection();
        }
        onPositionChanged: function (mouse) {
            if (mouse.buttons & Qt.RightButton) {
                dragged = dragged || Math.abs(mouse.x - pressedAt) >= dragDistance;
                if (dragged) {
                    strip.select(pressedAt, mouse.x);
                }
            } else if (strip.zoomed && (mouse.buttons & Qt.LeftButton)) {
                strip.view(pressedFrom - (mouse.x - pressedAt) / Math.max(1, width) * strip.span, strip.span);
            }
        }
        onReleased: function (mouse) {
            if (mouse.button === Qt.RightButton && dragged && strip.selecting) {
                strip.menuRequested(strip.picture.begins + strip.selectFrom, strip.picture.begins + strip.selectTo);
            }
        }
        onClicked: function (mouse) {
            if (mouse.button === Qt.RightButton && !dragged) {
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
        // A touchpad scrolls here as a mouse wheel does.
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        acceptedModifiers: Qt.ControlModifier
        onWheel: function (event) {
            strip.zoom(event.angleDelta.y / strip.wheelStep, event.x);
        }
    }

    HoverHandler {
        id: pointer
        onPointChanged: strip.find(point.position.x, point.position.y)
    }

    Repeater {
        model: strip.ticks
        delegate: KText {
            required property var modelData
            required property int index
            x: Math.max(0, Math.min(strip.place(modelData.at) - width / 2, strip.width - width))
            y: strip.barHeight + strip.laneGap * 2 + strip.lane
            // Every other label is left out when they would meet.
            visible: index % strip.every === 0
            text: modelData.label
            color: Theme.muted
            font.pointSize: Theme.tinyText
            font.features: { "tnum": 1 }
        }
    }

    Rectangle {
        property bool floating: true
        visible: (pointer.hovered || area.pressed) && strip.hoverText !== ""
        z: 2
        x: Math.max(0, Math.min(strip.hoverAt - width / 2, strip.width - width))
        y: -height - Theme.inset
        width: tip.implicitWidth + Theme.inset * 4
        height: tip.implicitHeight + Theme.inset * 2
        radius: Theme.smallRadius
        color: Theme.text
        Text {
            id: tip
            anchors.centerIn: parent
            text: strip.hoverText
            color: Theme.surface
            font.pointSize: Theme.smallText
            textFormat: Text.PlainText
        }
    }
}
