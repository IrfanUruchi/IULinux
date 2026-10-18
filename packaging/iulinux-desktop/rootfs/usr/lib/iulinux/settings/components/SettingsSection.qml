import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Rectangle {
    id: root

    property string titleText: ""
    property string subtitleText: ""
    property string trailingText: ""

    default property alias contentData:
        body.data

    Layout.fillWidth: true

    implicitHeight:
        contentColumn.implicitHeight
        + Kirigami.Units.largeSpacing * 2

    radius:
        Kirigami.Units.smallSpacing

    color:
        Qt.rgba(
            Kirigami.Theme.textColor.r,
            Kirigami.Theme.textColor.g,
            Kirigami.Theme.textColor.b,
            0.025
        )

    border.width: 1

    border.color:
        Qt.rgba(
            Kirigami.Theme.textColor.r,
            Kirigami.Theme.textColor.g,
            Kirigami.Theme.textColor.b,
            0.13
        )

    ColumnLayout {
        id: contentColumn

        anchors.fill: parent

        anchors.margins:
            Kirigami.Units.largeSpacing

        spacing:
            Kirigami.Units.largeSpacing

        RowLayout {
            Layout.fillWidth: true

            visible:
                root.titleText.length > 0
                || root.trailingText.length > 0

            Kirigami.Heading {
                visible:
                    root.titleText.length > 0

                text:
                    root.titleText

                level: 3
            }

            Item {
                Layout.fillWidth: true
            }

            Controls.Label {
                visible:
                    root.trailingText.length > 0

                text:
                    root.trailingText

                opacity: 0.62
            }
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                root.subtitleText.length > 0

            text:
                root.subtitleText

            wrapMode:
                Text.WordWrap

            opacity: 0.62
        }

        ColumnLayout {
            id: body

            Layout.fillWidth: true

            spacing:
                Kirigami.Units.largeSpacing
        }
    }
}
