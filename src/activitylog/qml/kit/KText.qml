import QtQuick
import QtQuick.Templates as T

T.Label {
    color: Theme.text
    font.pointSize: Theme.size
    textFormat: Text.PlainText
    // Right-to-left titles stay on the same edge as the others.
    horizontalAlignment: Text.AlignLeft
}
