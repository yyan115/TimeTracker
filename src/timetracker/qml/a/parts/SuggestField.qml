import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// A text field with a list of known apps and recent titles. Typing narrows the
// list. A word that is not in the list can still be entered.
Item {
    id: field

    property string key: ""
    property alias text: input.text
    property string placeholder: ""
    signal accepted()
    property var choices: []
    // What the typed word matches, shown above the choices.
    property string hint: ""
    readonly property int unit: appearance.unit

    objectName: key
    implicitWidth: unit * 18
    implicitHeight: input.implicitHeight

    function show() {
        choices = backend.suggest(input.text);
        list.currentIndex = -1;
        if (choices.length > 0) {
            // Below the field if there is room, otherwise above it, so that the
            // list never covers what is being typed.
            var top = field.mapToItem(null, 0, 0).y;
            popup.above = top + field.height + popup.height > field.Window.height && top > popup.height;
            popup.open();
        } else {
            popup.close();
        }
    }

    function pick(value) {
        input.text = value;
        popup.close();
        input.forceActiveFocus();
    }

    TextField {
        id: input
        objectName: field.key + "Input"
        anchors.fill: parent
        placeholderText: field.placeholder
        placeholderTextColor: Qt.alpha(Kirigami.Theme.textColor, 0.75)
        rightPadding: open.width + Kirigami.Units.smallSpacing
        onTextEdited: field.show()
        onAccepted: {
            popup.close();
            field.accepted();
        }
        Keys.onDownPressed: {
            if (!popup.opened) {
                field.show();
            }
            list.currentIndex = Math.min(list.currentIndex + 1, list.count - 1);
        }
        Keys.onUpPressed: list.currentIndex = Math.max(list.currentIndex - 1, -1)
        Keys.onReturnPressed: function (event) {
            // With an entry highlighted, Enter chooses it. Otherwise it adds.
            if (popup.opened && list.currentIndex >= 0) {
                field.pick(field.choices[list.currentIndex].text);
            } else {
                event.accepted = false;
            }
        }
        Keys.onEscapePressed: function (event) {
            event.accepted = popup.opened;
            popup.close();
        }
        onActiveFocusChanged: {
            if (!activeFocus) {
                popup.close();
            }
        }
    }

    ToolButton {
        id: open
        objectName: field.key + "Open"
        // The button lies inside the field on purpose.
        property bool overlaid: true
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.rightMargin: 2
        height: parent.height - 4
        width: height
        icon.name: "arrow-down"
        focusPolicy: Qt.NoFocus
        Accessible.name: "Show choices"
        onClicked: {
            if (popup.opened) {
                popup.close();
            } else {
                input.forceActiveFocus();
                field.show();
            }
        }
    }

    Popup {
        id: popup
        property bool above: false
        readonly property int rowHeight: Math.round(field.unit * 1.8)
        objectName: field.key + "Popup"
        y: above ? -height : field.height
        width: Math.min(Math.max(field.width, field.unit * 22), field.Window.width - field.mapToItem(null, 0, 0).x - 8)
        // Computed from the number of choices, so it is known before opening.
        height: Math.min(field.choices.length * rowHeight, field.unit * 12)
                + (hintLabel.visible ? hintLabel.implicitHeight : 0) + 2
        padding: 1
        // Focus stays in the text field, so typing continues.
        focus: false
        closePolicy: Popup.CloseOnPressOutsideParent

        Label {
            id: hintLabel
            objectName: field.key + "Hint"
            property bool elidable: true
            horizontalAlignment: Text.AlignLeft
            anchors { left: parent.left; right: parent.right; top: parent.top }
            visible: field.hint !== ""
            padding: Kirigami.Units.smallSpacing * 2
            text: field.hint
            elide: Text.ElideRight
            opacity: 0.75
            textFormat: Text.PlainText
        }
        ListView {
            id: list
            objectName: field.key + "List"
            anchors {
                left: parent.left
                right: parent.right
                bottom: parent.bottom
                top: hintLabel.visible ? hintLabel.bottom : parent.top
            }
            clip: true
            model: field.choices
            ScrollBar.vertical: ScrollBar { id: bar }
            onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
            delegate: ItemDelegate {
                id: choice
                required property var modelData
                required property int index
                objectName: "choice"
                width: list.width - (list.contentHeight > list.height ? bar.width : 0)
                height: popup.rowHeight
                text: modelData.text
                highlighted: list.currentIndex === index
                focusPolicy: Qt.NoFocus
                onClicked: field.pick(modelData.text)
                background: Rectangle {
                    color: choice.highlighted ? Qt.alpha(Kirigami.Theme.highlightColor, 0.25)
                         : choice.hovered ? Qt.alpha(Kirigami.Theme.textColor, 0.07) : "transparent"
                }
                contentItem: RowLayout {
                    spacing: Kirigami.Units.largeSpacing
                    Label {
                        Layout.preferredWidth: field.unit * 2.6
                        text: choice.modelData.kind
                        opacity: 0.75
                    }
                    Label {
                        property bool elidable: true
                        horizontalAlignment: Text.AlignLeft
                        Layout.fillWidth: true
                        text: choice.modelData.text
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                    }
                }
            }
        }
    }
}
