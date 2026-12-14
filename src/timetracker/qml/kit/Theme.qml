pragma Singleton
import QtQuick

// Colors and measures. Text colors reach at least 4.5:1 on the backgrounds they
// are used on.
QtObject {
    // The window's appearance settings, given by the window. The values beside them
    // hold until it has done so.
    property var appearance: null
    readonly property bool dark: appearance !== null && appearance.dark
    // The line height, the measure for sizes, and the size of normal text.
    readonly property int unit: appearance !== null ? appearance.unit : 16
    readonly property real size: appearance !== null ? appearance.fontSize : 10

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

    // White or near black, whichever reads better on the color.
    function inkOn(fill) {
        function linear(part) {
            return part <= 0.04045 ? part / 12.92 : Math.pow((part + 0.055) / 1.055, 2.4);
        }
        let light = 0.2126 * linear(fill.r) + 0.7152 * linear(fill.g) + 0.0722 * linear(fill.b);
        return 1.05 / (light + 0.05) >= (light + 0.05) / 0.059 ? "#ffffff" : "#16181d";
    }

    function stateColor(kind) {
        return kind === "good" ? good : kind === "bad" ? bad : warn;
    }

    readonly property int radius: 10
    readonly property int smallRadius: 7
    // Spacing, from the closest to the widest.
    readonly property int hairGap: Math.round(unit * 0.2)
    readonly property int smallGap: Math.round(unit * 0.4)
    readonly property int mediumGap: Math.round(unit * 0.6)
    readonly property int gap: Math.round(unit * 0.7)
    readonly property int pad: Math.round(unit * 0.85)
    // Height of buttons, fields and rows with controls.
    readonly property int control: Math.round(unit * 1.9)
    // Height of a row in a list of apps or windows.
    readonly property int listRow: Math.round(unit * 2.1)
    // Width of a dot that shows a state or an app's color.
    readonly property int dot: Math.round(unit * 0.6)
    // The narrowest a page is drawn. In a smaller space it scrolls sideways.
    readonly property int pageMinimum: unit * 38
    // Text sizes beside the normal one.
    readonly property real tinyText: size * 0.85
    readonly property real smallText: size * 0.9
    readonly property real headingText: size * 1.2
    readonly property real titleText: size * 1.6
    // Idle time and unavailable controls are drawn faded.
    readonly property real idleOpacity: 0.38
    readonly property real disabledOpacity: 0.45
    // Fixed distances in pixels: inside popups, rows and floating cards, and between
    // a popup and the edge of the window.
    readonly property int inset: 4
    readonly property int popupMargin: 6
    // Width of the outline around the control that has keyboard focus.
    readonly property int focusBorder: 2
}
