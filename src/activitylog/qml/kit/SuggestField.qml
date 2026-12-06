import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T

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
    readonly property int unit: Theme.unit

    objectName: key
    implicitWidth: unit * 18
    implicitHeight: input.implicitHeight

    function show() {
        choices = backend.suggest(input.text);
        list.currentIndex = -1;
        if (choices.length > 0) {
            // Below the field if there is room, otherwise above it, so that the
            // list never covers what is being typed. It is cut to the room there is.
            var top = field.mapToItem(null, 0, 0).y;
            var under = field.Window.height - top - field.height - 6;
            popup.above = popup.wanted > under && top - 6 > under;
            popup.room = popup.above ? top - 6 : under;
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

    KField {
        id: input
        objectName: field.key + "Input"
        anchors.fill: parent
        placeholderText: field.placeholder
        rightPadding: open.width + 4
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

    KButton {
        id: open
        objectName: field.key + "Open"
        // The button lies inside the field on purpose.
        property bool overlaid: true
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.rightMargin: 2
        height: parent.height - 4
        width: height
        variant: "ghost"
        glyph: "arrow-down"
        display: T.AbstractButton.IconOnly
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

    T.Popup {
        id: popup
        property bool above: false
        property real room: 10000
        readonly property int rowHeight: Math.round(field.unit * 1.8)
        objectName: field.key + "Popup"
        y: above ? -height : field.height
        width: Math.min(Math.max(field.width, field.unit * 22), field.Window.width - field.mapToItem(null, 0, 0).x - 8)
        // Computed from the number of choices, so it is known before opening.
        readonly property real wanted: Math.min(field.choices.length * rowHeight, field.unit * 12)
                                       + (hintLabel.visible ? hintLabel.implicitHeight : 0) + 2
        height: Math.min(wanted, room)
        padding: 1
        // Focus stays in the text field, so typing continues.
        focus: false
        closePolicy: T.Popup.CloseOnPressOutsideParent
        background: Rectangle {
            radius: Theme.smallRadius
            color: Theme.surface
            border.color: Theme.strongBorder
        }

        KText {
            id: hintLabel
            objectName: field.key + "Hint"
            property bool elidable: true
            anchors { left: parent.left; right: parent.right; top: parent.top }
            visible: field.hint !== ""
            padding: Math.round(field.unit * 0.45)
            text: field.hint
            elide: Text.ElideRight
            color: Theme.muted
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
            T.ScrollBar.vertical: KScrollBar { id: bar }
            onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
            delegate: T.ItemDelegate {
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
                hoverEnabled: true
                background: Rectangle {
                    radius: Theme.smallRadius - 2
                    color: choice.highlighted ? Theme.accentSoft : choice.hovered ? Theme.hover : "transparent"
                }
                contentItem: RowLayout {
                    spacing: Theme.gap
                    KText {
                        Layout.preferredWidth: field.unit * 2.6
                        Layout.leftMargin: Math.round(field.unit * 0.45)
                        text: choice.modelData.kind
                        color: Theme.muted
                    }
                    KText {
                        property bool elidable: true
                        Layout.fillWidth: true
                        text: choice.modelData.text
                        elide: Text.ElideRight
                    }
                }
            }
        }
    }
}
