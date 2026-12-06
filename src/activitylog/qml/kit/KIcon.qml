import QtQuick
import org.kde.kirigami as Kirigami

// A single color symbol from the icon theme.
Kirigami.Icon {
    property string name: ""

    source: name
    isMask: true
    color: Theme.text
    implicitWidth: Math.round(Theme.unit * 0.95)
    implicitHeight: implicitWidth
}
