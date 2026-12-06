pragma Singleton
import QtQuick

// Colors and measures. Text colors reach at least 4.5:1 on the backgrounds they
// are used on. The chart colors are checked for color vision deficiencies.
QtObject {
    readonly property bool dark: appearance.dark
    readonly property int unit: appearance.unit
    readonly property real size: appearance.fontSize

    readonly property color page: dark ? "#0f1115" : "#f2f3f6"
    readonly property color surface: dark ? "#171a20" : "#ffffff"
    readonly property color raised: dark ? "#20242d" : "#f3f4f7"
    readonly property color border: dark ? "#2b303b" : "#e1e3e9"
    readonly property color strongBorder: dark ? "#4a5262" : "#b7bcc7"
    readonly property color text: dark ? "#e9ebf0" : "#16181d"
    readonly property color muted: dark ? "#a8b0bf" : "#535a67"
    readonly property color accent: dark ? "#82aaff" : "#2759d6"
    readonly property color accentText: dark ? "#0b1222" : "#ffffff"
    readonly property color accentSoft: dark ? "#222f4d" : "#e6edfc"
    readonly property color good: dark ? "#4ade80" : "#157a3a"
    readonly property color warn: dark ? "#fbbf24" : "#945600"
    readonly property color bad: dark ? "#ff9090" : "#bd242b"
    readonly property color warnSoft: dark ? "#3a2f14" : "#fcefd6"
    readonly property color badSoft: dark ? "#3d1f23" : "#fbe5e6"
    readonly property color hover: dark ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(0, 0, 0, 0.045)
    // Apps without a color of their own.
    readonly property color other: dark ? "#5d6575" : "#a9aebb"
    readonly property var series: dark
        ? ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]
        : ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]

    function seriesColor(slot) {
        return slot >= 0 && slot < series.length ? series[slot] : other;
    }

    function stateColor(kind) {
        return kind === "good" ? good : kind === "bad" ? bad : warn;
    }

    readonly property int radius: 10
    readonly property int smallRadius: 7
    readonly property int gap: Math.round(unit * 0.7)
    readonly property int pad: Math.round(unit * 0.85)
    // Height of buttons, fields and rows with controls.
    readonly property int control: Math.round(unit * 1.9)
}
