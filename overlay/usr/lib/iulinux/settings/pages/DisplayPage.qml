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

    property var displayReport:
        ({})

    titleText:
        "Display"

    subtitleText:
        "See connected displays and adjust how your desktop appears."

    function reloadDisplays() {
        try {
            page.displayReport =
                JSON.parse(
                    page.backend.displayJson
                )
        } catch (error) {
            page.displayReport = ({})
        }
    }

    function outputs() {
        const report =
            page.displayReport

        if (
            !report
            || !report.outputs
        ) {
            return []
        }

        return report.outputs
    }

    function connectedOutputs() {
        return page.outputs().filter(
            function(item) {
                return item.connected
            }
        )
    }

    function displayTitle(item) {
        if (!item) {
            return "Display"
        }

        if (item.primary) {
            return item.connector
                + " · Primary"
        }

        return item.connector
            || "Display"
    }

    function resolutionText(item) {
        if (
            item
            && item.width
            && item.height
        ) {
            return item.width
                + " × "
                + item.height
        }

        if (
            item
            && item.mode_count > 0
        ) {
            return item.mode_count
                + " modes available"
        }

        return "Detected"
    }

    function refreshText(item) {
        if (
            !item
            || item.refresh_hz === null
            || item.refresh_hz === undefined
        ) {
            return "Unavailable"
        }

        const value =
            Number(
                item.refresh_hz
            )

        if (isNaN(value)) {
            return "Unavailable"
        }

        return (
            Math.abs(
                value
                - Math.round(value)
            ) < 0.01
            ? Math.round(value)
            : value.toFixed(2)
        ) + " Hz"
    }

    function scaleText(item) {
        if (
            !item
            || item.scale === null
            || item.scale === undefined
        ) {
            return "Unavailable"
        }

        const value =
            Number(
                item.scale
            )

        if (
            isNaN(value)
            || value <= 0
        ) {
            return "Unavailable"
        }

        return Math.round(
            value * 100
        ) + "%"
    }

    Component.onCompleted: {
        page.backend.refreshDisplay()
        page.reloadDisplays()
    }

    Connections {
        target:
            page.backend

        function onDisplayChanged() {
            page.reloadDisplays()
        }
    }

    Controls.Label {
        Layout.fillWidth: true

        visible:
            page.backend.actionError.length > 0

        text:
            page.backend.actionError

        wrapMode:
            Text.WordWrap

        color:
            Kirigami.Theme.negativeTextColor
    }

    Components.SettingsSection {
        titleText:
            "Connected Displays"

        trailingText:
            page.connectedOutputs().length
            === 1
            ? "1 display"
            : page.connectedOutputs().length
              + " displays"

        subtitleText:
            page.displayReport.session_data
            ? "Current desktop layout from KScreen."
            : "Display hardware detected from the system."

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.connectedOutputs().length
                === 0

            text:
                "No connected displays were detected."

            wrapMode:
                Text.WordWrap

            opacity: 0.62
        }
    }

    Repeater {
        model:
            page.connectedOutputs()

        delegate:
            Components.SettingsSection {
                required property var modelData

                titleText:
                    page.displayTitle(
                        modelData
                    )

                trailingText:
                    modelData.enabled
                    ? "Active"
                    : "Connected"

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
                            "Resolution"

                        valueText:
                            page.resolutionText(
                                modelData
                            )

                        detailText:
                            "Current mode"
                    }

                    Components.StatusMetric {
                        labelText:
                            "Refresh rate"

                        valueText:
                            page.refreshText(
                                modelData
                            )

                        detailText:
                            "Current timing"
                    }

                    Components.StatusMetric {
                        labelText:
                            "Scale"

                        valueText:
                            page.scaleText(
                                modelData
                            )

                        detailText:
                            "Desktop scaling"
                    }
                }

                Components.DisclosureSection {
                    titleText:
                        "Technical details"

                    Components.SettingsRow {
                        labelText:
                            "Connector"

                        valueText:
                            modelData.connector
                            || "Unavailable"
                    }

                    Components.SettingsRow {
                        labelText:
                            "Source"

                        valueText:
                            modelData.source
                            === "kscreen"
                            ? "KScreen"
                            : "DRM"
                    }

                    Components.SettingsRow {
                        labelText:
                            "Orientation"

                        valueText:
                            modelData.rotation
                            && modelData.rotation.length > 0
                            ? modelData.rotation
                            : "Unavailable"
                    }

                    Components.SettingsRow {
                        labelText:
                            "Available modes"

                        valueText:
                            modelData.mode_count
                            + ""
                    }
                }
            }
    }

    Components.SettingsSection {
        titleText:
            "Display Configuration"

        trailingText:
            page.displayReport.provider
            || "Unavailable"

        subtitleText:
            "Arrange displays, choose resolution and refresh rate, or change scaling."

        RowLayout {
            Layout.fillWidth: true

            Controls.Label {
                Layout.fillWidth: true

                text:
                    "IULinux uses the desktop's display service so changes follow the same transactional configuration path as Plasma."

                wrapMode:
                    Text.WordWrap

                opacity: 0.62
            }

            Controls.Button {
                text:
                    "Configure Displays"

                onClicked:
                    page.backend.openDisplayConfiguration()
            }
        }
    }
}
