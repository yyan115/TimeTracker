pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import QtQuick.Templates as T

// A text field with a list of known apps and recent titles. Typing narrows the
// list. A word that is not in the list can still be entered.
Item {
    id: field

    // Gives the choices for what is typed, with its function `suggest`.
    required property var logic
    property string key: ""
    property alias text: input.text
    property string placeholder: ""
    property alias maximumLength: input.maximumLength
    signal accepted()
    property var choices: []
    // What the typed word matches, shown above the choices.
    property string hint: ""
    readonly property int unit: Theme.unit
    readonly property int usualWidth: unit * 18
    readonly property int widestList: unit * 22
    readonly property int tallestList: unit * 12
    readonly property int kindWidth: Math.round(unit * 2.6)
    readonly property int choiceHeight: Math.round(unit * 1.8)
    // The list keeps this far from the field and the edges of the window.
    readonly property int edge: 6
    // The window's size, which the attached property gives to the field itself.
    readonly property real windowWidth: Window.width
    readonly property real windowHeight: Window.height

    objectName: key
    implicitWidth: usualWidth
    implicitHeight: input.implicitHeight

    function show() {
        choices = logic.suggest(input.text);
        list.currentIndex = -1;
        if (choices.length > 0) {
            // Below the field if there is room, otherwise above it, so that the
            // list never covers what is being typed. It is cut to the room there is.
            let top = field.mapToItem(null, 0, 0).y;
            let under = field.windowHeight - top - field.height - field.edge;
            popup.above = popup.wanted > under && top - field.edge > under;
            popup.room = popup.above ? top - field.edge : under;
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
        rightPadding: open.width + Theme.inset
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
        property real room: Number.MAX_VALUE
        readonly property int rowHeight: field.choiceHeight
        objectName: field.key + "Popup"
        y: above ? -height : field.height
        width: Math.min(Math.max(field.width, field.widestList),
                        field.windowWidth - field.mapToItem(null, 0, 0).x - field.edge)
        // Computed from the number of choices, so it is known before opening.
        readonly property real wanted: Math.min(field.choices.length * rowHeight, field.tallestList)
                                       + (hintLabel.visible ? hintLabel.implicitHeight : 0) + padding * 2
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
            padding: Theme.smallGap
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
                        Layout.preferredWidth: field.kindWidth
                        Layout.leftMargin: Theme.smallGap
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
