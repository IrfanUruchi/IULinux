import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Item {
    id: root

    property string titleText: ""
    property string subtitleText: ""

    property real pagePadding:
        Kirigami.Units.gridUnit * 1.5

    default property alias contentData:
        body.data

    Flickable {
        id: flick

        anchors.fill: parent

        contentWidth: width
        contentHeight:
            contentColumn.implicitHeight
            + root.pagePadding * 2

        clip: true
        boundsBehavior:
            Flickable.StopAtBounds

        ColumnLayout {
            id: contentColumn

            x: root.pagePadding
            y: root.pagePadding

            width:
                Math.max(
                    0,
                    flick.width
                    - root.pagePadding * 2
                )

            spacing:
                Kirigami.Units.largeSpacing

            Kirigami.Heading {
                Layout.fillWidth: true

                text:
                    root.titleText

                level: 1
            }

            Controls.Label {
                Layout.fillWidth: true

                visible:
                    root.subtitleText.length > 0

                text:
                    root.subtitleText

                wrapMode:
                    Text.WordWrap

                opacity: 0.68
            }

            ColumnLayout {
                id: body

                Layout.fillWidth: true

                spacing:
                    Kirigami.Units.largeSpacing
            }
        }
    }
}
