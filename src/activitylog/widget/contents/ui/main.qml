import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.plasmoid

// Loads the widget. Plasma keeps the compiled form of a file in memory under its
// name and shows that copy again after the file is replaced. The widget is
// therefore a file named after its content, and the file `screen` holds the name.
PlasmoidItem {
    id: entry

    property string screen: ""
    readonly property string folder: Qt.resolvedUrl(".").toString().replace("file://", "")

    preferredRepresentation: fullRepresentation

    P5Support.DataSource {
        engine: "executable"
        connectedSources: ["cat -- \"" + decodeURIComponent(entry.folder) + "screen\" 2>/dev/null"]
        onNewData: function (source, data) {
            if (data["exit code"] === 0 && data.stdout) {
                entry.screen = data.stdout.trim();
            }
            disconnectSource(source);
        }
    }

    fullRepresentation: Loader {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 14
        Layout.minimumHeight: Kirigami.Units.gridUnit * 13
        Layout.preferredWidth: Kirigami.Units.gridUnit * 20
        Layout.preferredHeight: Kirigami.Units.gridUnit * 17
        source: entry.screen === "" ? "" : Qt.resolvedUrl(entry.screen)
    }
}
