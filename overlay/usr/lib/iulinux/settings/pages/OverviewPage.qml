import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../components" as Components

Components.SettingsPage {
    id: page

    required property var backend

    property real windowWidth:
        width

    titleText:
        "Overview"

    subtitleText:
        "Your computer at a glance."

    function cpuDescription(value) {
        if (value < 0) {
            return "Unavailable"
        }

        if (value < 10) {
            return "Light load"
        }

        if (value < 45) {
            return "Active"
        }

        if (value < 80) {
            return "Busy"
        }

        return "Heavy load"
    }

    function powerDescription(mode) {
        if (mode === "Saver") {
            return "Lower energy use"
        }

        if (mode === "Performance") {
            return "Maximum speed"
        }

        if (mode === "Balanced") {
            return "Everyday work"
        }

        return "System profile"
    }

    function formatMinutes(value) {
        if (value < 0) {
            return "Unavailable"
        }

        const hours =
            Math.floor(value / 60)

        const minutes =
            value % 60

        if (hours === 0) {
            return minutes + " min"
        }

        if (minutes === 0) {
            return hours + " h"
        }

        return hours
            + " h "
            + minutes
            + " min"
    }

    function formatGiB(value) {
        if (value < 0) {
            return "Unavailable"
        }

        return value.toFixed(1)
            + " GiB"
    }

    Components.SettingsSection {
        titleText:
            "This device"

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

                spacing: 2

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        page.backend.hostname

                    font.weight:
                        Font.DemiBold

                    font.pointSize:
                        Kirigami.Theme.defaultFont.pointSize + 1
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        page.backend.iulinuxVersion

                    opacity: 0.68
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        page.backend.graphicsMode
                        + " graphics · "
                        + page.backend.powerMode
                        + " power"

                    opacity: 0.48
                }
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "System status"

        GridLayout {
            Layout.fillWidth: true

            columns:
                page.windowWidth >= 980
                ? 4
                : 2

            rowSpacing:
                Kirigami.Units.largeSpacing

            columnSpacing:
                Kirigami.Units.gridUnit * 2

            Components.StatusMetric {
                labelText:
                    "Processor"

                valueText:
                    page.backend.cpuPercent >= 0
                    ? page.backend.cpuPercent + "%"
                    : "—"

                detailText:
                    page.cpuDescription(
                        page.backend.cpuPercent
                    )
            }

            Components.StatusMetric {
                labelText:
                    "Memory"

                valueText:
                    page.backend.ramUsedGiB >= 0
                    ? page.backend.ramUsedGiB.toFixed(1)
                      + " GiB"
                    : "—"

                detailText:
                    page.backend.ramPercent >= 0
                    ? page.backend.ramPercent
                      + "% in use"
                    : "Unavailable"
            }

            Components.StatusMetric {
                labelText:
                    "Graphics"

                valueText:
                    page.backend.gpuText

                detailText:
                    page.backend.graphicsMode
                    + " mode"
            }

            Components.StatusMetric {
                labelText:
                    "Power"

                valueText:
                    page.backend.powerMode

                detailText:
                    page.powerDescription(
                        page.backend.powerMode
                    )
            }
        }
    }

    Components.SettingsSection {
        visible:
            page.backend.storagePercent >= 0

        titleText:
            "Storage"

        trailingText:
            page.backend.storagePercent >= 0
            ? page.backend.storagePercent
              + "% used"
            : ""

        RowLayout {
            Layout.fillWidth: true

            ColumnLayout {
                Layout.fillWidth: true

                spacing: 0

                Kirigami.Heading {
                    text:
                        page.formatGiB(
                            page.backend.storageUsedGiB
                        )

                    level: 2
                }

                Controls.Label {
                    text:
                        "Used"

                    opacity: 0.48
                }
            }

            ColumnLayout {
                spacing: 0

                Controls.Label {
                    Layout.alignment:
                        Qt.AlignRight

                    text:
                        "Available"

                    opacity: 0.48
                }

                Kirigami.Heading {
                    Layout.alignment:
                        Qt.AlignRight

                    text:
                        page.formatGiB(
                            page.backend.storageFreeGiB
                        )

                    level: 3
                }
            }
        }

        Controls.ProgressBar {
            Layout.fillWidth: true

            from: 0
            to: 100

            value:
                page.backend.storagePercent >= 0
                ? page.backend.storagePercent
                : 0
        }

        RowLayout {
            Layout.fillWidth: true

            Controls.Label {
                text:
                    page.formatGiB(
                        page.backend.storageTotalGiB
                    )
                    + " system storage"

                opacity: 0.52
            }

            Item {
                Layout.fillWidth: true
            }

            Controls.Label {
                visible:
                    page.backend.storageDriveCount > 0

                text:
                    page.backend.storageDriveCount
                    + (
                        page.backend.storageDriveCount === 1
                        ? " drive detected"
                        : " drives detected"
                    )

                opacity: 0.52
            }
        }
    }

    Components.SettingsSection {
        visible:
            page.backend.batteryPresent

        titleText:
            "Battery"

        trailingText:
            page.backend.batteryStatus

        RowLayout {
            Layout.fillWidth: true

            ColumnLayout {
                Layout.fillWidth: true

                spacing: 0

                Kirigami.Heading {
                    text:
                        page.backend.batteryPercent >= 0
                        ? page.backend.batteryPercent + "%"
                        : "—"

                    level: 2
                }

                Controls.Label {
                    text:
                        "Current charge"

                    opacity: 0.48
                }
            }

            ColumnLayout {
                spacing: 0

                Controls.Label {
                    Layout.alignment:
                        Qt.AlignRight

                    text:
                        page.backend.batteryTimeRemainingMinutes >= 0
                        ? "Estimated remaining"
                        : "Status"

                    opacity: 0.48
                }

                Kirigami.Heading {
                    Layout.alignment:
                        Qt.AlignRight

                    text:
                        page.backend.batteryTimeRemainingMinutes >= 0
                        ? page.formatMinutes(
                            page.backend.batteryTimeRemainingMinutes
                          )
                        : page.backend.batteryStatus

                    level: 3
                }
            }
        }

        Controls.ProgressBar {
            Layout.fillWidth: true

            from: 0
            to: 100

            value:
                page.backend.batteryPercent >= 0
                ? page.backend.batteryPercent
                : 0
        }

        GridLayout {
            Layout.fillWidth: true

            columns:
                page.windowWidth >= 900
                ? 3
                : 1

            rowSpacing:
                Kirigami.Units.largeSpacing

            columnSpacing:
                Kirigami.Units.gridUnit * 2

            Components.StatusMetric {
                labelText:
                    "Power source"

                valueText:
                    page.backend.externalPowerOnline === 1
                    ? "AC power"
                    : page.backend.externalPowerOnline === 0
                      ? "Battery"
                      : "Unknown"

                detailText:
                    "Current source"
            }

            Components.StatusMetric {
                labelText:
                    "Health"

                valueText:
                    page.backend.batteryHealthPercent >= 0
                    ? page.backend.batteryHealthPercent.toFixed(1)
                      + "%"
                    : "—"

                detailText:
                    "Battery condition"
            }

            Components.StatusMetric {
                labelText:
                    "Battery power"

                valueText:
                    page.backend.batteryPowerW >= 0
                    ? page.backend.batteryPowerW.toFixed(1)
                      + " W"
                    : "—"

                detailText:
                    page.backend.batteryStatus === "Charging"
                    ? "Charging rate"
                    : "Discharge rate"
            }
        }
    }
}
