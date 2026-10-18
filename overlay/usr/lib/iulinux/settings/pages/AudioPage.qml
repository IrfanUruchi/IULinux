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

    property var audio:
        ({})

    titleText:
        "Audio"

    subtitleText:
        "See your current speakers, microphone and audio service."

    function reloadAudio() {
        try {
            page.audio =
                JSON.parse(
                    page.backend.audioJson
                )
        } catch (error) {
            page.audio = ({})
        }
    }

    function output() {
        return (
            page.audio
            && page.audio.default_output
        )
        ? page.audio.default_output
        : null
    }

    function audioInput() {
        return (
            page.audio
            && page.audio.default_input
        )
        ? page.audio.default_input
        : null
    }

    function percentText(value) {
        if (
            value === null
            || value === undefined
        ) {
            return "Unavailable"
        }

        const number =
            Number(
                value
            )

        if (isNaN(number)) {
            return "Unavailable"
        }

        return Math.round(
            number
        ) + "%"
    }

    function deviceState(item) {
        if (!item) {
            return "Unavailable"
        }

        if (item.muted) {
            return "Muted"
        }

        if (
            item.state
            && item.state.length > 0
        ) {
            const state =
                item.state.toLowerCase()

            if (state === "running") {
                return "Active"
            }

            if (state === "idle") {
                return "Ready"
            }

            if (state === "suspended") {
                return "Available"
            }
        }

        return "Ready"
    }

    Component.onCompleted: {
        page.backend.refreshAudio()
        page.reloadAudio()
    }

    Connections {
        target:
            page.backend

        function onAudioChanged() {
            page.reloadAudio()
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
            "Output"

        trailingText:
            page.deviceState(
                page.output()
            )

        subtitleText:
            page.output()
            ? page.output().description
            : "No audio output is currently available."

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
                    "Device"

                valueText:
                    page.output()
                    ? page.output().description
                    : "Unavailable"

                detailText:
                    "Current output"
            }

            Components.StatusMetric {
                labelText:
                    "Volume"

                valueText:
                    page.output()
                    ? page.percentText(
                        page.output().volume_percent
                      )
                    : "Unavailable"

                detailText:
                    page.output()
                    && page.output().muted
                    ? "Muted"
                    : "Output level"
            }

            Components.StatusMetric {
                labelText:
                    "Port"

                valueText:
                    page.output()
                    && page.output().port
                    ? page.output().port
                    : "Automatic"

                detailText:
                    "Active route"
            }
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "Internal name"

                valueText:
                    page.output()
                    && page.output().name
                    ? page.output().name
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Driver"

                valueText:
                    page.output()
                    && page.output().driver
                    ? page.output().driver
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "State"

                valueText:
                    page.output()
                    && page.output().state
                    ? page.output().state
                    : "Unavailable"
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "Input"

        trailingText:
            page.deviceState(
                page.audioInput()
            )

        subtitleText:
            page.audioInput()
            ? page.audioInput().description
            : "No microphone or audio input is currently available."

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
                    "Device"

                valueText:
                    page.audioInput()
                    ? page.audioInput().description
                    : "Unavailable"

                detailText:
                    "Current input"
            }

            Components.StatusMetric {
                labelText:
                    "Input level"

                valueText:
                    page.audioInput()
                    ? page.percentText(
                        page.audioInput().volume_percent
                      )
                    : "Unavailable"

                detailText:
                    page.audioInput()
                    && page.audioInput().muted
                    ? "Muted"
                    : "Microphone level"
            }

            Components.StatusMetric {
                labelText:
                    "Port"

                valueText:
                    page.audioInput()
                    && page.audioInput().port
                    ? page.audioInput().port
                    : "Automatic"

                detailText:
                    "Active route"
            }
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "Internal name"

                valueText:
                    page.audioInput()
                    && page.audioInput().name
                    ? page.audioInput().name
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Driver"

                valueText:
                    page.audioInput()
                    && page.audioInput().driver
                    ? page.audioInput().driver
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "State"

                valueText:
                    page.audioInput()
                    && page.audioInput().state
                    ? page.audioInput().state
                    : "Unavailable"
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "Audio System"

        trailingText:
            page.audio.provider
            || "Unavailable"

        subtitleText:
            "Choose output and input devices, adjust volume, and manage application audio."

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
                    "Outputs"

                valueText:
                    page.audio.output_count !== undefined
                    ? page.audio.output_count + ""
                    : "0"

                detailText:
                    "Detected devices"
            }

            Components.StatusMetric {
                labelText:
                    "Inputs"

                valueText:
                    page.audio.input_count !== undefined
                    ? page.audio.input_count + ""
                    : "0"

                detailText:
                    "Detected devices"
            }

            Components.StatusMetric {
                labelText:
                    "Service"

                valueText:
                    page.audio.provider
                    || "Unavailable"

                detailText:
                    "Audio provider"
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Controls.Label {
                Layout.fillWidth: true

                text:
                    page.audio.available
                    ? "Advanced device, volume and per-application controls are managed by the desktop audio service."
                    : "The audio service is not available in this session."

                wrapMode:
                    Text.WordWrap

                opacity: 0.62
            }

            Controls.Button {
                text:
                    "Audio Settings"

                onClicked:
                    page.backend.openAudioConfiguration()
            }
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "Server"

                valueText:
                    page.audio.server_name
                    || "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Default output"

                valueText:
                    page.audio.default_sink_name
                    || "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Default input"

                valueText:
                    page.audio.default_source_name
                    || "Unavailable"
            }
        }
    }
}
