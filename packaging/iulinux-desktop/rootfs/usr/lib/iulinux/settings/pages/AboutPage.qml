import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../components" as Components

Components.SettingsPage {
    id: page

    required property var backend

    property var hardware: ({})

    Component.onCompleted: {
        try {
            page.hardware = JSON.parse(
                page.backend.hardwareSummaryJson
            )
        } catch (error) {
            page.hardware = ({})
        }
    }

    titleText:
        "About"

    subtitleText:
        "IULinux and this computer."

    Rectangle {
        Layout.fillWidth: true

        implicitHeight:
            aboutHero.implicitHeight
            + Kirigami.Units.largeSpacing * 4

        radius: 14
        color: Kirigami.Theme.alternateBackgroundColor

        RowLayout {
            id: aboutHero

            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter

            anchors.leftMargin:
                Kirigami.Units.largeSpacing * 2

            anchors.rightMargin:
                Kirigami.Units.largeSpacing * 2

            spacing: Kirigami.Units.largeSpacing

            Kirigami.Icon {
                source: "computer"

                Layout.preferredWidth:
                    Kirigami.Units.iconSizes.huge

                Layout.preferredHeight:
                    Kirigami.Units.iconSizes.huge
            }

            ColumnLayout {
                Layout.fillWidth: true

                Kirigami.Heading {
                    Layout.fillWidth: true
                    text: "Your IULinux workspace"
                    level: 2
                    wrapMode: Text.WordWrap
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        "A focused desktop with curated " +
                        "workstation profiles, built on " +
                        page.backend.baseSystem + "."

                    wrapMode: Text.WordWrap
                    opacity: 0.75
                }
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "IULinux"

        trailingText:
            page.backend.iulinuxRelease

        RowLayout {
            Layout.fillWidth: true

            spacing:
                Kirigami.Units.largeSpacing

            Kirigami.Icon {
                source:
                    "computer"

                implicitWidth:
                    Kirigami.Units.iconSizes.large

                implicitHeight:
                    Kirigami.Units.iconSizes.large
            }

            ColumnLayout {
                Layout.fillWidth: true

                spacing:
                    Kirigami.Units.smallSpacing

                Kirigami.Heading {
                    Layout.fillWidth: true

                    text:
                        page.backend.iulinuxVersion

                    level: 2
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        "A workstation-focused Linux distribution."

                    wrapMode:
                        Text.WordWrap

                    opacity: 0.68
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        "Built on "
                        + page.backend.baseSystem

                    opacity: 0.48
                }
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "This computer"

        Components.SettingsRow {
            labelText:
                "Device name"

            valueText:
                page.backend.hostname
        }

        Components.SettingsRow {
            labelText:
                "IULinux release"

            valueText:
                page.backend.iulinuxRelease
        }

        Components.SettingsRow {
            labelText:
                "System type"

            valueText:
                page.backend.architectureFriendly
        }

        Components.SettingsRow {
            labelText:
                "Base system"

            valueText:
                page.backend.baseSystem
        }
    }

    Components.SettingsSection {
        titleText: "Hardware"
        trailingText: "System-reported"

        Components.SettingsRow {
            labelText: "Processor"
            valueText:
                page.hardware.processor || "Unavailable"
        }

        Components.SettingsRow {
            labelText: "CPU topology"
            valueText:
                page.hardware.cores > 0
                ? page.hardware.cores + " cores / "
                  + page.hardware.threads + " logical CPUs"
                : page.hardware.threads > 0
                  ? page.hardware.threads + " logical CPUs"
                  : "Unavailable"
        }

        Components.SettingsRow {
            labelText: "Usable memory"
            valueText:
                page.hardware.memory || "Unavailable"
        }

        Components.SettingsRow {
            labelText: "Graphics devices"
            valueText:
                page.hardware.gpus
                && page.hardware.gpus.length > 0
                ? page.hardware.gpus.length + " detected"
                : "Unavailable"
        }

        Repeater {
            model: page.hardware.gpus || []

            delegate: Components.SettingsRow {
                required property int index
                required property string modelData

                labelText: "GPU " + (index + 1)
                valueText: modelData
            }
        }
    }

    Components.DisclosureSection {
        titleText:
            "Technical details"

        Components.SettingsRow {
            labelText:
                "Kernel"

            valueText:
                page.backend.kernel
        }

        Components.SettingsRow {
            labelText:
                "Architecture"

            valueText:
                page.backend.architecture
        }

        Components.SettingsRow {
            labelText:
                "Desktop package"

            valueText:
                page.backend.desktopPackageVersion
        }

        Components.SettingsRow {
            labelText:
                "System package"

            valueText:
                page.backend.systemPackageVersion
        }
    }
}
