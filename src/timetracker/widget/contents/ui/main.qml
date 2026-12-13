pragma ComponentBehavior: Bound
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

    property string screenFile: ""
    readonly property string folder: decodeURIComponent(Qt.resolvedUrl(".").toString().replace("file://", ""))
    // Quoted for the shell, whatever characters the path holds.
    readonly property string namePath: "'" + (folder + "screen").replace(/'/g, "'\\''") + "'"

    preferredRepresentation: fullRepresentation

    P5Support.DataSource {
        engine: "executable"
        connectedSources: ["cat -- " + entry.namePath + " 2>/dev/null"]
        onNewData: function (source, data) {
            if (data["exit code"] === 0 && data.stdout) {
                entry.screenFile = data.stdout.trim();
            }
            disconnectSource(source);
        }
    }

    fullRepresentation: Loader {
        Layout.minimumWidth: Kirigami.Units.gridUnit * 14
        Layout.minimumHeight: Kirigami.Units.gridUnit * 13
        Layout.preferredWidth: Kirigami.Units.gridUnit * 20
        Layout.preferredHeight: Kirigami.Units.gridUnit * 17
        source: entry.screenFile === "" ? "" : Qt.resolvedUrl(entry.screenFile)
    }
}
