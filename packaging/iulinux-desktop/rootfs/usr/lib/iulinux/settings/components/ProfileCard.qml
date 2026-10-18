import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

SettingsSection {
    id: root

    property string profileId: ""
    property string profileName: ""
    property string descriptionText: ""
    property string iconName:
        "applications-development"

    property bool installed: false
    property bool busy: false
    property bool operationActive: false
    property string operationAction: ""

    property string tierText: "optional"
    property int packageCount: 0
    property int addedPackageCount: 0
    property string packagesText: ""
    property string architecturesText:
        "Native architecture"
    property bool dynamicPackages: false
    property string technicalDescription: ""
    property bool definitionChanged: false

    property bool detailsExpanded: false

    signal installRequested()
    signal removeRequested()

    titleText:
        root.profileName

    trailingText: ""

    RowLayout {
        Layout.fillWidth: true

        spacing:
            Kirigami.Units.largeSpacing

        Kirigami.Icon {
            source:
                root.iconName

            implicitWidth:
                Kirigami.Units.iconSizes.medium

            implicitHeight:
                Kirigami.Units.iconSizes.medium
        }

        ColumnLayout {
            Layout.fillWidth: true

            spacing:
                Kirigami.Units.smallSpacing

            Controls.Label {
                Layout.fillWidth: true

                text:
                    root.descriptionText

                wrapMode:
                    Text.WordWrap

                opacity: 0.68
            }

            Controls.Label {
                visible:
                    root.installed

                text:
                    "✓ Installed"

                font.bold: true

                color:
                    Kirigami.Theme.positiveTextColor
            }

            Controls.Label {
                Layout.fillWidth: true

                visible:
                    root.installed
                    && root.definitionChanged

                text:
                    "Installed from an earlier profile definition. Removal follows the recorded install history."

                wrapMode:
                    Text.WordWrap

                color:
                    Kirigami.Theme.neutralTextColor

                opacity: 0.9
            }
        }

        Controls.Button {
            text:
                root.operationActive
                ? (
                    root.operationAction === "install"
                    ? "Installing…"
                    : "Removing…"
                )
                : (
                    root.installed
                    ? "Remove…"
                    : "Install"
                )

            enabled:
                !root.busy

            highlighted:
                !root.installed
                && !root.busy

            flat:
                root.installed
                && !root.operationActive

            onClicked: {
                if (root.installed) {
                    root.removeRequested()
                } else {
                    root.installRequested()
                }
            }
        }
    }

    Controls.Label {
        Layout.fillWidth: true

        visible:
            root.operationActive

        text:
            root.operationAction === "install"
            ? "Installing this profile. You can continue using Settings."
            : "Removing this profile. You can continue using Settings."

        wrapMode:
            Text.WordWrap

        opacity: 0.58
    }

    Rectangle {
        Layout.fillWidth: true

        implicitHeight: 1

        color:
            Qt.rgba(
                Kirigami.Theme.textColor.r,
                Kirigami.Theme.textColor.g,
                Kirigami.Theme.textColor.b,
                0.10
            )
    }

    Controls.ToolButton {
        text:
            root.detailsExpanded
            ? "Technical details  ⌄"
            : "Technical details  ›"

        flat: true

        onClicked:
            root.detailsExpanded =
                !root.detailsExpanded
    }

    ColumnLayout {
        Layout.fillWidth: true

        visible:
            root.detailsExpanded

        spacing:
            Kirigami.Units.smallSpacing

        SettingsRow {
            labelText:
                "Profile ID"

            valueText:
                root.profileId
        }

        SettingsRow {
            labelText:
                "Type"

            valueText:
                root.tierText === "optional"
                ? "Optional"
                : root.tierText
        }

        SettingsRow {
            labelText:
                "Packages"

            valueText:
                root.dynamicPackages
                ? root.packageCount
                  + " listed + hardware-aware additions"
                : root.packageCount
                  + " listed"
        }

        SettingsRow {
            visible:
                root.installed

            labelText:
                "Added by profile"

            valueText:
                root.addedPackageCount
                + " packages"
        }

        SettingsRow {
            labelText:
                "Architecture"

            valueText:
                root.architecturesText
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                root.packagesText.length > 0

            text:
                root.packagesText

            wrapMode:
                Text.WordWrap

            opacity: 0.52
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                root.technicalDescription.length > 0

            text:
                root.technicalDescription

            wrapMode:
                Text.WordWrap

            opacity: 0.46
        }
    }
}
