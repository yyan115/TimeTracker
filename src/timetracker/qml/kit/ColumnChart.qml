import QtQuick

// Focused time per day, stacked by app. A column opens its day.
Item {
    id: chart

    property var data_: ({ days: [], highest: 0 })
    signal dayChosen(string key, string title)

    readonly property var days: data_.days
    // Gridlines at round hours.
    readonly property int step: {
        var hours = data_.highest / 3600;
        var steps = [1, 2, 3, 4, 6, 8, 12];
        for (var i = 0; i < steps.length; i++) {
            if (hours / steps[i] <= 3) {
                return steps[i];
            }
        }
        return 24;
    }
    readonly property int lines: Math.max(1, Math.ceil(data_.highest / 3600 / step))
    readonly property real top_: lines * step * 3600
    readonly property int axisWidth: Math.round(Theme.unit * 2.2)
    readonly property int labelHeight: Math.round(Theme.unit * 2.3)
    readonly property real plotHeight: Math.max(1, height - labelHeight - Theme.unit * 0.5)
    readonly property real slot: (width - axisWidth) / Math.max(1, days.length)
    // Hour labels on the axis are left out between each other when the chart is low.
    readonly property int axisEvery: Math.max(1, Math.ceil(Theme.unit * 1.15 / Math.max(1, plotHeight / lines)))
    // Labels are left out between each other when the columns are narrow.
    readonly property int every: Math.max(1, Math.ceil(Theme.unit * 2.1 / Math.max(1, slot)))
    property int hovered: -1

    implicitHeight: Math.round(Theme.unit * 10)

    function level(seconds) {
        return Theme.unit * 0.5 + plotHeight - seconds / top_ * plotHeight;
    }

    Repeater {
        model: chart.lines + 1
        delegate: Item {
            required property int index
            readonly property real y_: chart.level(index * chart.step * 3600)
            Rectangle {
                x: chart.axisWidth
                y: parent.y_
                width: chart.width - chart.axisWidth
                height: 1
                color: index === 0 ? Theme.strongBorder : Theme.border
            }
            KText {
                visible: index % chart.axisEvery === 0
                width: chart.axisWidth - 6
                y: parent.y_ - height / 2
                horizontalAlignment: Text.AlignRight
                text: index * chart.step + "h"
                color: Theme.muted
                font.pointSize: Theme.size * 0.85
            }
        }
    }

    Repeater {
        model: chart.days
        delegate: Item {
            id: column
            required property var modelData
            required property int index
            x: chart.axisWidth + index * chart.slot
            width: chart.slot
            height: chart.height
            objectName: "chartDay"

            Rectangle {
                anchors.fill: parent
                anchors.bottomMargin: 0
                radius: 4
                color: chart.hovered === column.index ? Theme.hover : "transparent"
            }
            Repeater {
                model: column.modelData.parts
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    // Seconds of the parts drawn below this one.
                    readonly property real below: {
                        var sum = 0;
                        for (var i = 0; i < index; i++) {
                            sum += column.modelData.parts[i].seconds;
                        }
                        return sum;
                    }
                    readonly property bool last: index === column.modelData.parts.length - 1
                    width: Math.max(2, Math.min(Theme.unit * 1.3, chart.slot * 0.65))
                    x: (column.width - width) / 2
                    y: chart.level(below + modelData.seconds)
                    height: Math.max(0, chart.level(below) - y - (index > 0 ? 1 : 0))
                    color: Theme.seriesColor(modelData.slot)
                    opacity: modelData.idle ? 0.38 : 1
                    topLeftRadius: last ? Math.min(4, width / 2) : 0
                    topRightRadius: topLeftRadius
                }
            }
            Column {
                y: chart.height - chart.labelHeight + 2
                width: parent.width
                visible: column.index % chart.every === 0
                KText {
                    visible: chart.slot >= Theme.unit * 2.1
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: column.modelData.label
                    color: Theme.muted
                    font.pointSize: Theme.size * 0.85
                }
                KText {
                    x: (parent.width - width) / 2
                    text: column.modelData.number
                    color: Theme.muted
                    font.pointSize: Theme.size * 0.85
                }
            }
            HoverHandler {
                onHoveredChanged: {
                    if (hovered) {
                        chart.hovered = column.index;
                    } else if (chart.hovered === column.index) {
                        chart.hovered = -1;
                    }
                }
            }
            TapHandler {
                enabled: column.modelData.total > 0
                onTapped: chart.dayChosen(column.modelData.key, column.modelData.title)
            }
        }
    }

    Rectangle {
        id: card
        property bool floating: true
        readonly property var day: chart.hovered >= 0 && chart.hovered < chart.days.length ? chart.days[chart.hovered] : null
        visible: day !== null
        z: 3
        width: rows.implicitWidth + 20
        height: rows.implicitHeight + 14
        x: {
            var left = chart.axisWidth + chart.hovered * chart.slot;
            return left + chart.slot + width + 4 < chart.width ? left + chart.slot + 4 : Math.max(0, left - width - 4);
        }
        y: 0
        radius: Theme.smallRadius
        color: Theme.surface
        border.color: Theme.strongBorder
        Column {
            id: rows
            x: 10
            y: 7
            spacing: 1
            KText {
                text: card.day ? card.day.title + " · " + card.day.totalText : ""
                font.bold: true
                font.pointSize: Theme.size * 0.9
            }
            KText {
                objectName: "chartDayDetail"
                visible: card.day !== null && (card.day.idle > 0 || card.day.away > 0)
                text: card.day ? "Idle " + card.day.idleText + (card.day.away > 0 ? " · Away " + card.day.awayText : "") : ""
                color: Theme.muted
                font.pointSize: Theme.size * 0.9
            }
            Repeater {
                model: card.day ? card.day.parts.slice(0, 6) : []
                delegate: Row {
                    required property var modelData
                    spacing: 6
                    Legend.Swatch {
                        anchors.verticalCenter: parent.verticalCenter
                        slot: modelData.slot
                    }
                    KText {
                        text: modelData.app + " · " + modelData.text
                        font.pointSize: Theme.size * 0.9
                    }
                }
            }
        }
    }
}
