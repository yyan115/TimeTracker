pragma Singleton
import QtQuick

// Quiet, warm colors with one accent. Text colors reach at least 4.5:1 on the
// backgrounds they are used on. The chart colors are checked for color vision
// deficiencies.
QtObject {
    readonly property bool dark: appearance.dark
    readonly property int unit: appearance.unit
    readonly property real size: appearance.fontSize

    readonly property color page: dark ? "#151413" : "#fbfaf7"
    readonly property color surface: dark ? "#1d1c1a" : "#ffffff"
    readonly property color raised: dark ? "#262422" : "#f1eee8"
    readonly property color border: dark ? "#2e2c29" : "#e6e2da"
    readonly property color strongBorder: dark ? "#4d4a45" : "#c4beb3"
    readonly property color text: dark ? "#eeece8" : "#1d1b18"
    readonly property color muted: dark ? "#aba69d" : "#5c574f"
    readonly property color accent: dark ? "#5ccfc0" : "#0b6e66"
    readonly property color accentText: dark ? "#04201d" : "#ffffff"
    readonly property color accentSoft: dark ? "#1b3431" : "#deefeb"
    readonly property color good: dark ? "#5fd38a" : "#17713c"
    readonly property color warn: dark ? "#f0b840" : "#8a5300"
    readonly property color bad: dark ? "#ff9a92" : "#b3261e"
    readonly property color warnSoft: dark ? "#37290f" : "#f8ebcf"
    readonly property color badSoft: dark ? "#3c201d" : "#f9e3e0"
    readonly property color hover: dark ? Qt.rgba(1, 1, 1, 0.05) : Qt.rgba(0, 0, 0, 0.04)
    // Apps without a color of their own.
    readonly property color other: dark ? "#6b675f" : "#b2ac9f"
    readonly property var series: dark
        ? ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]
        : ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]

    function seriesColor(slot) {
        return slot >= 0 && slot < series.length ? series[slot] : other;
    }

    function stateColor(kind) {
        return kind === "good" ? good : kind === "bad" ? bad : warn;
    }

    readonly property int radius: 6
    readonly property int smallRadius: 5
    readonly property int gap: Math.round(unit * 0.65)
    readonly property int pad: Math.round(unit * 0.8)
    readonly property int control: Math.round(unit * 1.75)
    // The width of the one column everything is in.
    readonly property int column: unit * 40
}
