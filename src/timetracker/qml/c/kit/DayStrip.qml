import QtQuick

// One day from left to right, colored by the app in front. Time without input is
// drawn faded.
Item {
    id: strip
    objectName: "dayStrip"

    property var picture: ({ segments: [], ticks: [], from: 0, to: 0 })
    property int barHeight: Math.round(Theme.unit * 1.5)
    readonly property real span: Math.max(1, picture.to - picture.from)
    // Every other label, or fewer, is shown when all of them would touch.
    readonly property int every: Math.max(1, Math.ceil(picture.ticks.length * Theme.unit * 4.2 / Math.max(1, width)))
    property string hoverText: ""
    property real hoverAt: 0

    function place(at) {
        return (at - picture.from) / span * width;
    }

    implicitHeight: barHeight + Math.round(Theme.unit * 1.3)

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
                x: strip.place(modelData.at)
                // A thin gap separates neighbors; very short stretches stay visible.
                width: Math.max(1, strip.place(modelData.at + modelData.seconds) - x - 1)
                height: track.height
                color: Theme.seriesColor(modelData.slot)
                opacity: modelData.input ? 1 : 0.38
            }
        }
        HoverHandler {
            id: pointer
            onPointChanged: strip.find(point.position.x)
        }
    }

    // The narrow stretches share one hover area, so each is easy to reach.
    function find(x) {
        var at = picture.from + x / width * span;
        var best = null, distance = span / width * 6;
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
        hoverText = best ? best.text : "";
        hoverAt = x;
    }

    Repeater {
        model: strip.picture.ticks
        delegate: KText {
            required property var modelData
            required property int index
            x: Math.max(0, Math.min(strip.place(modelData.at) - width / 2, strip.width - width))
            y: strip.barHeight + 2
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
