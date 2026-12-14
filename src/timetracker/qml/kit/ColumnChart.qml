pragma ComponentBehavior: Bound
import QtQuick

// Focused time per day, stacked by app. A column opens its day.
Item {
    id: chart

    property var data_: ({ days: [], highest: 0 })
    signal dayChosen(string key, string title)

    readonly property var days: data_.days
    readonly property int hourSeconds: 3600
    // At most this many gridlines, at round numbers of hours.
    readonly property int mostLines: 3
    readonly property var lineSteps: [1, 2, 3, 4, 6, 8, 12, 24]
    readonly property int step: {
        let hours = data_.highest / hourSeconds;
        let fitting = lineSteps.filter(function (size) { return hours / size <= chart.mostLines; });
        return fitting.length > 0 ? fitting[0] : lineSteps[lineSteps.length - 1];
    }
    readonly property int lines: Math.max(1, Math.ceil(data_.highest / hourSeconds / step))
    readonly property real top_: lines * step * hourSeconds
    readonly property int axisWidth: Math.round(Theme.unit * 2.2)
    readonly property int labelHeight: Math.round(Theme.unit * 2.3)
    // Room above the highest column.
    readonly property real headroom: Theme.unit * 0.5
    // A column takes this share of its slot, up to the widest.
    readonly property real columnShare: 0.65
    readonly property real widestColumn: Theme.unit * 1.3
    readonly property real weekdayWidth: Theme.unit * 2.1
    readonly property int columnRadius: Theme.inset
    // Room inside the card of a day, at its sides and at its ends.
    readonly property int cardSide: 10
    readonly property int cardEnd: 7
    readonly property int usualHeight: Math.round(Theme.unit * 10)
    // Apps listed in the card of a day.
    readonly property int listedApps: 6
    readonly property real plotHeight: Math.max(1, height - labelHeight - headroom)
    readonly property real slot: (width - axisWidth) / Math.max(1, days.length)
    // Hour labels on the axis are left out between each other when the chart is low.
    readonly property int axisEvery: Math.max(1, Math.ceil(Theme.unit * 1.15 / Math.max(1, plotHeight / lines)))
    // Labels are left out between each other when the columns are narrow.
    readonly property int every: Math.max(1, Math.ceil(weekdayWidth / Math.max(1, slot)))
    property int hovered: -1

    implicitHeight: usualHeight

    function level(seconds) {
        return headroom + plotHeight - seconds / top_ * plotHeight;
    }

    Repeater {
        model: chart.lines + 1
        delegate: Item {
            id: gridLine
            required property int index
            readonly property real y_: chart.level(index * chart.step * chart.hourSeconds)
            Rectangle {
                x: chart.axisWidth
                y: gridLine.y_
                width: chart.width - chart.axisWidth
                height: 1
                color: gridLine.index === 0 ? Theme.strongBorder : Theme.border
            }
            KText {
                visible: gridLine.index % chart.axisEvery === 0
                width: chart.axisWidth - Theme.smallGap
                y: gridLine.y_ - height / 2
                horizontalAlignment: Text.AlignRight
                text: gridLine.index * chart.step + "h"
                color: Theme.muted
                font.pointSize: Theme.tinyText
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
                radius: chart.columnRadius
                color: chart.hovered === column.index ? Theme.hover : "transparent"
            }
            Repeater {
                model: column.modelData.parts
                delegate: Rectangle {
                    id: part
                    required property var modelData
                    required property int index
                    // Seconds of the parts drawn below this one.
                    readonly property real below: {
                        let sum = 0;
                        for (let i = 0; i < index; i++) {
                            sum += column.modelData.parts[i].seconds;
                        }
                        return sum;
                    }
                    readonly property bool last: index === column.modelData.parts.length - 1
                    width: Math.max(2, Math.min(chart.widestColumn, chart.slot * chart.columnShare))
                    x: (column.width - width) / 2
                    y: chart.level(below + modelData.seconds)
                    height: Math.max(0, chart.level(below) - y - (index > 0 ? 1 : 0))
                    color: Theme.seriesColor(modelData.slot)
                    opacity: part.modelData.idle ? Theme.idleOpacity : 1
                    topLeftRadius: last ? Math.min(chart.columnRadius, width / 2) : 0
                    topRightRadius: topLeftRadius
                }
            }
            Column {
                y: chart.height - chart.labelHeight + Theme.hairGap
                width: parent.width
                visible: column.index % chart.every === 0
                KText {
                    visible: chart.slot >= chart.weekdayWidth
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: column.modelData.label
                    color: Theme.muted
                    font.pointSize: Theme.tinyText
                }
                KText {
                    x: (parent.width - width) / 2
                    text: column.modelData.number
                    color: Theme.muted
                    font.pointSize: Theme.tinyText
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
        width: rows.implicitWidth + chart.cardSide * 2
        height: rows.implicitHeight + chart.cardEnd * 2
        x: {
            let left = chart.axisWidth + chart.hovered * chart.slot;
            const right = left + chart.slot + Theme.inset;
            return right + width < chart.width ? right : Math.max(0, left - width - Theme.inset);
        }
        y: 0
        radius: Theme.smallRadius
        color: Theme.surface
        border.color: Theme.strongBorder
        Column {
            id: rows
            x: chart.cardSide
            y: chart.cardEnd
            spacing: 1
            KText {
                text: card.day ? card.day.title + " · " + card.day.totalText : ""
                font.bold: true
                font.pointSize: Theme.smallText
            }
            KText {
                objectName: "chartDayDetail"
                visible: card.day !== null && (card.day.idle > 0 || card.day.away > 0)
                text: card.day ? [card.day.idle > 0 ? "Idle " + card.day.idleText : "",
                                  card.day.away > 0 ? "Away " + card.day.awayText : ""].filter(Boolean).join(" · ") : ""
                color: Theme.muted
                font.pointSize: Theme.smallText
            }
            Repeater {
                model: card.day ? card.day.parts.slice(0, chart.listedApps) : []
                delegate: Row {
                    id: listed
                    required property var modelData
                    spacing: Theme.smallGap
                    Swatch {
                        anchors.verticalCenter: parent.verticalCenter
                        slot: listed.modelData.slot
                    }
                    KText {
                        text: listed.modelData.app + " · " + listed.modelData.text
                        font.pointSize: Theme.smallText
                    }
                }
            }
        }
    }
}
