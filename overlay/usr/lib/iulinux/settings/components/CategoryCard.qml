import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Controls.AbstractButton {
    id: root

    property string categoryId: ""
    property string titleText: ""
    property string descriptionText: ""
    property string iconName:
        "applications-development"

    property int installedCount: 0
    property int profileCount: 0

    hoverEnabled: true

    Layout.fillWidth: true

    implicitHeight:
        Kirigami.Units.gridUnit * 8

    background: Rectangle {
        radius:
            Kirigami.Units.smallSpacing * 2

        color:
            root.down
            ? Qt.rgba(
                  Kirigami.Theme.textColor.r,
                  Kirigami.Theme.textColor.g,
                  Kirigami.Theme.textColor.b,
                  0.10
              )
            : root.hovered
            ? Qt.rgba(
                  Kirigami.Theme.textColor.r,
                  Kirigami.Theme.textColor.g,
                  Kirigami.Theme.textColor.b,
                  0.065
              )
            : Qt.rgba(
                  Kirigami.Theme.textColor.r,
                  Kirigami.Theme.textColor.g,
                  Kirigami.Theme.textColor.b,
                  0.035
              )

        border.width: 1

        border.color:
            root.hovered
            ? Qt.rgba(
                  Kirigami.Theme.textColor.r,
                  Kirigami.Theme.textColor.g,
                  Kirigami.Theme.textColor.b,
                  0.24
              )
            : Qt.rgba(
                  Kirigami.Theme.textColor.r,
                  Kirigami.Theme.textColor.g,
                  Kirigami.Theme.textColor.b,
                  0.13
              )
    }

    contentItem: RowLayout {
        spacing:
            Kirigami.Units.largeSpacing

        Kirigami.Icon {
            source:
                root.iconName

            implicitWidth:
                Kirigami.Units.iconSizes.large

            implicitHeight:
                Kirigami.Units.iconSizes.large
        }

        ColumnLayout {
            Layout.fillWidth: true

            spacing:
                Kirigami.Units.smallSpacing

            Controls.Label {
                Layout.fillWidth: true

                text:
                    root.titleText

                font.bold: true
                font.pointSize:
                    Kirigami.Theme.defaultFont.pointSize + 1

                wrapMode:
                    Text.WordWrap
            }

            Controls.Label {
                Layout.fillWidth: true

                text:
                    root.descriptionText

                wrapMode:
                    Text.WordWrap

                opacity: 0.62
            }

            Controls.Label {
                Layout.fillWidth: true

                text:
                    root.installedCount > 0
                    ? root.installedCount
                      + " installed · "
                      + root.profileCount
                      + (
                          root.profileCount === 1
                          ? " profile"
                          : " profiles"
                        )
                    : root.profileCount
                      + (
                          root.profileCount === 1
                          ? " profile"
                          : " profiles"
                        )

                color:
                    root.installedCount > 0
                    ? Kirigami.Theme.positiveTextColor
                    : Kirigami.Theme.textColor

                opacity:
                    root.installedCount > 0
                    ? 0.92
                    : 0.48
            }
        }

        Kirigami.Icon {
            source:
                "go-next"

            implicitWidth:
                Kirigami.Units.iconSizes.smallMedium

            implicitHeight:
                Kirigami.Units.iconSizes.smallMedium

            opacity: 0.55
        }
    }
}
