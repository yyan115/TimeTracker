import QtQuick
import org.kde.kirigami as Kirigami

// The recorder's state as a color. It always stands beside the state in words.
Rectangle {
    property string kind: "good"

    implicitWidth: appearance.unit * 0.65
    implicitHeight: implicitWidth
    radius: width / 2
    color: kind === "good" ? Kirigami.Theme.positiveTextColor
         : kind === "bad" ? Kirigami.Theme.negativeTextColor
         : Kirigami.Theme.neutralTextColor
}
