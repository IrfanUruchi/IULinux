import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ColumnLayout {
    id: root

    property string titleText:
        "Technical details"

    property bool expanded: false

    default property alias contentData:
        details.data

    Layout.fillWidth: true

    spacing:
        Kirigami.Units.smallSpacing

    Controls.ItemDelegate {
        Layout.fillWidth: true

        onClicked:
            root.expanded =
                !root.expanded

        contentItem: RowLayout {
            spacing:
                Kirigami.Units.smallSpacing

            Controls.Label {
                Layout.fillWidth: true

                text:
                    root.titleText

                font.weight:
                    Font.DemiBold
            }

            Controls.Label {
                text:
                    root.expanded
                    ? "⌄"
                    : "›"

                opacity: 0.56
            }
        }
    }

    ColumnLayout {
        id: details

        Layout.fillWidth: true

        visible:
            root.expanded

        spacing:
            Kirigami.Units.smallSpacing
    }
}
