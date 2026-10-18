import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../components" as Components

Components.SettingsPage {
    id: page

    required property var backend

    signal openPowerBatteryRequested()

    property real windowWidth:
        width

    titleText:
        "Performance & Graphics"

    subtitleText:
        "Choose how your workstation balances speed, battery life and graphics performance."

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

    Controls.Label {
        Layout.fillWidth: true

        visible:
            page.backend.actionError.length > 0

        text:
            page.backend.actionError

        color:
            Kirigami.Theme.negativeTextColor

        wrapMode:
            Text.WordWrap
    }

    Components.SettingsSection {
        titleText:
            "Current status"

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
                    "CPU"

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
        titleText:
            "Performance"

        trailingText:
            page.backend.powerMode

        subtitleText:
            "Choose how the system balances responsiveness, performance and energy use."

        Components.ModeSelector {
            currentValue:
                page.backend.powerMode

            options: [
                {
                    "label": "Saver",
                    "detail": "Lower energy use",
                    "value": "Saver",
                    "enabled": page.backend.supportsSaver
                },
                {
                    "label": "Balanced",
                    "detail": "Everyday work",
                    "value": "Balanced",
                    "enabled": page.backend.supportsBalanced
                },
                {
                    "label": "Performance",
                    "detail": "Maximum speed",
                    "value": "Performance",
                    "enabled": page.backend.supportsPerformance
                }
            ]

            onActivated:
                value => page.backend.setPowerMode(
                    value
                )
        }
    }

    Components.SettingsSection {
        titleText:
            "Graphics"

        trailingText:
            page.backend.graphicsMode

        subtitleText:
            "Choose how your workstation uses its graphics hardware."

        Components.ModeSelector {
            currentValue:
                page.backend.graphicsMode

            options: [
                {
                    "label": "Integrated",
                    "detail": "Best battery life",
                    "value": "Integrated",
                    "enabled": page.backend.supportsIntegratedGraphics
                },
                {
                    "label": "Hybrid",
                    "detail": "Everyday work",
                    "value": "Hybrid",
                    "enabled": page.backend.supportsHybridGraphics
                },
                {
                    "label": "Discrete",
                    "detail": "Maximum graphics",
                    "value": "Discrete",
                    "enabled": page.backend.supportsDiscreteGraphics
                }
            ]

            onActivated:
                value => page.backend.setGraphicsMode(
                    value
                )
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
                    "Current"

                valueText:
                    page.backend.graphicsMode

                detailText:
                    "Active now"
            }

            Components.StatusMetric {
                labelText:
                    "Configured"

                valueText:
                    page.backend.graphicsConfiguredMode

                detailText:
                    "Next startup"
            }

            Components.StatusMetric {
                labelText:
                    "Restart"

                valueText:
                    page.backend.graphicsRebootRequired
                    ? "Required"
                    : "Not required"

                detailText:
                    page.backend.graphicsRebootRequired
                    ? "Change pending"
                    : "No pending change"
            }
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.backend.graphicsTransitionPending

            text:
                page.backend.graphicsTransitionStatus

            wrapMode:
                Text.WordWrap

            opacity: 0.68
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                !page.backend.supportsIntegratedGraphics
                && !page.backend.supportsHybridGraphics
                && !page.backend.supportsDiscreteGraphics

            text:
                "Graphics switching is not available on this hardware."

            wrapMode:
                Text.WordWrap

            opacity: 0.62
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "Detected hardware"

                valueText:
                    page.backend.graphicsDevices
            }

            Components.SettingsRow {
                labelText:
                    "Hardware control"

                valueText:
                    page.backend.graphicsProvider.length > 0
                    ? page.backend.graphicsProvider
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Dedicated GPU for apps"

                valueText:
                    page.backend.graphicsOffloadAvailable
                    ? "Available"
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Graphics switching"

                valueText:
                    page.backend.graphicsSwitchProvider.length > 0
                    ? page.backend.graphicsSwitchProvider
                    : "Unavailable"
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "GPU Power"

        trailingText:
            "Managed automatically"

        subtitleText:
            "Advanced power controls appear only when supported by verified hardware."
    }

    Components.SettingsSection {
        titleText:
            "Processor Power Limits"

        trailingText:
            page.backend.processorPowerAvailable
            ? page.backend.processorPowerValidation
            : "Unavailable"

        subtitleText:
            "Advanced processor power details are managed from Power & Battery so there is one shared source of truth."

        RowLayout {
            Layout.fillWidth: true

            Controls.Label {
                Layout.fillWidth: true

                text:
                    page.backend.processorPowerAvailable
                    ? "Processor power controls were detected. IULinux validation: "
                      + page.backend.processorPowerValidation
                      + "."
                    : "No supported processor power-limit interface is currently available."

                wrapMode:
                    Text.WordWrap

                opacity: 0.62
            }

            Controls.Button {
                text:
                    "Open Power & Battery"

                onClicked:
                    page.openPowerBatteryRequested()
            }
        }
    }
}
