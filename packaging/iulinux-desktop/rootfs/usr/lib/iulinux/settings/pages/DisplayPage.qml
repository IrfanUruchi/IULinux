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
        function onDisplayTrialChanged() {
            if (page.backend.displayTrialState === "confirm") {
                if (!confirmDialog.opened) confirmDialog.open()
            } else if (confirmDialog.opened) {
                confirmDialog.close()
            }
        }
    }

    Controls.Dialog {
        id: confirmDialog
        parent: Controls.Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(420, parent ? parent.width - 32 : 420)
        title: "Keep this refresh rate?"
        modal: true
        closePolicy: Controls.Popup.NoAutoClose
        contentItem: ColumnLayout {
            Controls.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: "The previous refresh rate will be restored unless you confirm."
            }
            Controls.Label { text: page.backend.displayTrialSeconds + " seconds remaining" }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                Controls.Button {
                    text: "Revert"
                    onClicked: page.backend.confirmDisplayRefresh(false)
                }
                Controls.Button {
                    text: "Keep"
                    enabled: page.backend.displayTrialSeconds > 0
                    onClicked: page.backend.confirmDisplayRefresh(true)
                }
            }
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
        titleText: "Refresh Rate Trial"
        visible: page.backend.displayTrialState.length > 0
        Controls.Label {
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: page.backend.displayTrialMessage
        }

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
                id: displaySection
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

                ColumnLayout {
                    id: refreshControls
                    Layout.fillWidth: true
                    visible: !!modelData.refresh_editable
                    enabled: page.backend.displayTrialState !== "applying"
                             && page.backend.displayTrialState !== "confirm"
                    Controls.Label {
                        text: "Refresh rate at current resolution"
                        wrapMode: Text.WordWrap
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Controls.ComboBox {
                            id: rateChoice
                            Layout.fillWidth: true
                            model: modelData.refresh_modes || []
                            textRole: "refresh_hz"
                            currentIndex: Math.max(0, (modelData.refresh_modes || []).findIndex(
                                m => modelData.current_mode && m.id === modelData.current_mode.id))
                            delegate: Controls.ItemDelegate {
                                required property var modelData
                                required property int index
                                width: rateChoice.width
                                text: Number(modelData.refresh_hz).toFixed(3) + " Hz"
                                highlighted: rateChoice.highlightedIndex === index
                            }
                            displayText: currentIndex >= 0 && currentIndex < model.length
                                         ? Number(model[currentIndex].refresh_hz).toFixed(3) + " Hz" : "Unavailable"
                        }
                        Controls.Button {
                            text: "Try"
                            enabled: rateChoice.currentIndex >= 0 && rateChoice.currentIndex < rateChoice.model.length && modelData.current_mode
                                     && rateChoice.model[rateChoice.currentIndex].id !== modelData.current_mode.id
                            onClicked: page.backend.tryDisplayRefresh(modelData.connector, modelData.identity,
                                modelData.current_mode.id, JSON.stringify(rateChoice.model[rateChoice.currentIndex]))
                        }
                    }
                    Controls.Label {
                        Layout.fillWidth: true
                        text: "Automatic AC / battery refresh rates"
                        font.bold: true
                        wrapMode: Text.WordWrap
                    }
                    Controls.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: "First try and keep each timing above, then save the active timing. Switching is opt-in and only happens between the two saved timings after a power-source change."
                    }
                    property var powerProfile: modelData.power_profile || ({})
                    Repeater {
                        model: ["ac", "battery"]
                        delegate: RowLayout {
                            required property string modelData
                            Layout.fillWidth: true
                            Controls.Label {
                                Layout.fillWidth: true
                                wrapMode: Text.WordWrap
                                text: (modelData === "ac" ? "AC: " : "Battery: ")
                                      + (refreshControls.powerProfile[modelData]
                                         ? Number(refreshControls.powerProfile[modelData].refresh_hz).toFixed(3) + " Hz"
                                         : "Not saved")
                            }
                            Controls.Button {
                                text: "Save active rate"
                                onClicked: page.backend.changeDisplayPowerProfile(displaySection.modelData.connector,
                                    displaySection.modelData.identity, modelData,
                                    JSON.stringify(displaySection.modelData.current_mode))
                            }
                        }
                    }
                    Controls.Button {
                        text: refreshControls.powerProfile.enabled ? "Disable automatic switching" : "Enable automatic switching"
                        enabled: !!refreshControls.powerProfile.enabled || (!!refreshControls.powerProfile.ac && !!refreshControls.powerProfile.battery)
                        onClicked: page.backend.changeDisplayPowerProfile(modelData.connector, modelData.identity,
                            refreshControls.powerProfile.enabled ? "disable" : "enable", JSON.stringify(modelData.current_mode))
                    }
                    Controls.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: page.displayReport.power_profile_error || "Changes take effect on a subsequent stable power-source transition, not immediately. Session watcher starts at login."
                    }
                    Controls.Label { text: "Saved refresh-rate presets" }
                    RowLayout {
                        Layout.fillWidth: true
                        Controls.ComboBox {
                            id: presetChoice
                            Layout.fillWidth: true
                            model: ["Preset 1", "Preset 2", "Preset 3"]
                        }
                        Controls.Button {
                            text: "Save selected"
                            enabled: rateChoice.currentIndex >= 0 && rateChoice.currentIndex < rateChoice.model.length
                            onClicked: page.backend.saveDisplayPreset(modelData.connector, modelData.identity,
                                JSON.stringify(rateChoice.model[rateChoice.currentIndex]), presetChoice.currentIndex)
                        }
                    }
                    property var savedPreset: (modelData.refresh_presets || [])[presetChoice.currentIndex]
                    Controls.Label {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        text: !refreshControls.savedPreset || !refreshControls.savedPreset.saved ? "Empty preset"
                              : !refreshControls.savedPreset.mode ? "Saved timing unavailable at this resolution"
                              : Number(refreshControls.savedPreset.mode.refresh_hz).toFixed(3) + " Hz saved"
                    }
                    RowLayout {
                        id: presetActions
                        property var preset: (modelData.refresh_presets || [])[presetChoice.currentIndex]
                        Controls.Button {
                            text: "Try preset"
                            enabled: !!presetActions.preset && !!presetActions.preset.mode && modelData.current_mode
                                     && presetActions.preset.mode.id !== modelData.current_mode.id
                            onClicked: page.backend.tryDisplayRefresh(modelData.connector, modelData.identity,
                                modelData.current_mode.id, JSON.stringify(presetActions.preset.mode))
                        }
                        Controls.Button {
                            text: "Clear"
                            enabled: !!presetActions.preset && !!presetActions.preset.saved
                            onClicked: page.backend.clearDisplayPreset(modelData.connector, modelData.identity,
                                presetChoice.currentIndex)
                        }
                    }
                }
                Controls.Label {
                    Layout.fillWidth: true
                    visible: !modelData.refresh_editable
                    text: "Direct refresh-rate controls unavailable for this output. Use KDE Display Configuration."
                    wrapMode: Text.WordWrap
                    opacity: 0.62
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

                enabled: page.backend.displayTrialState !== "applying" && page.backend.displayTrialState !== "confirm"
                onClicked:
                    page.backend.openDisplayConfiguration()
            }
        }
    }
}
