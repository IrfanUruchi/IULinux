import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../components" as Components

Components.SettingsPage {
    id: page

    signal openAppsUpdatesRequested()

    titleText: "Security"

    subtitleText:
        "System protection using Ubuntu's maintained security infrastructure."

    Rectangle {
        Layout.fillWidth: true

        implicitHeight:
            heroContent.implicitHeight
            + Kirigami.Units.largeSpacing * 4

        radius: 14

        color:
            Kirigami.Theme.alternateBackgroundColor

        RowLayout {
            id: heroContent

            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter

            anchors.leftMargin:
                Kirigami.Units.largeSpacing * 2

            anchors.rightMargin:
                Kirigami.Units.largeSpacing * 2

            spacing:
                Kirigami.Units.largeSpacing

            Kirigami.Icon {
                source: "security-high"

                Layout.preferredWidth:
                    Kirigami.Units.iconSizes.large

                Layout.preferredHeight:
                    Kirigami.Units.iconSizes.large
            }

            ColumnLayout {
                Layout.fillWidth: true

                Kirigami.Heading {
                    Layout.fillWidth: true

                    text:
                        "Security without unnecessary complexity"

                    level: 2
                    wrapMode: Text.WordWrap
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        "IULinux uses Ubuntu's supported security " +
                        "infrastructure. Protection settings remain " +
                        "under your control."

                    wrapMode: Text.WordWrap
                    opacity: 0.75
                }
            }
        }
    }

    Components.SettingsSection {
        titleText: "Software security"

        trailingText: "Ubuntu-managed"

        Components.SettingsRow {
            labelText: "Security updates"
            valueText: "Ubuntu repositories"
        }

        Components.SettingsRow {
            labelText: "Application installation"
            valueText: "Trusted package services"
        }

        Components.SettingsRow {
            labelText: "Administrator permissions"
            valueText: "System authentication"
        }

        Controls.Button {
            text: "Open Apps & Updates"

            onClicked:
                page.openAppsUpdatesRequested()
        }
    }

    Components.SettingsSection {
        titleText: "Platform protection"

        Components.SettingsRow {
            labelText: "Secure Boot"
            valueText: "Firmware-controlled"
        }

        Components.SettingsRow {
            labelText: "Kernel security"
            valueText: "Ubuntu-maintained"
        }

        Controls.Label {
            Layout.fillWidth: true

            text:
                "Available protections depend on your hardware, " +
                "firmware and installed software. IULinux does not " +
                "automatically change Secure Boot firmware settings."

            wrapMode: Text.WordWrap
            opacity: 0.7
        }
    }
}
