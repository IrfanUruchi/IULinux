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

    property var processorPowerReport:
        ({})

    property string processorPowerChoice:
        "recommended"

    property real processorCustomPl1: -1

    property real processorCustomPl2: -1

    property bool processorPowerEditing:
        false

    property var processorPresets: {
        try { return JSON.parse(page.backend.processorPresetsJson) }
        catch (error) { return [null, null, null] }
    }
    property int processorPresetSlot: 0
    property var selectedProcessorPreset: page.processorPresets[page.processorPresetSlot] || null
    property string processorPresetMessage: ""
    property string processorStartupState: ""
    property string processorStartupMessage: ""

    // Draft values are never written until Save & Apply is authenticated.
    property var powerAutomationState: ({})
    property var powerProvider: {
        try { return JSON.parse(page.backend.powerProviderJson) }
        catch (error) { return ({}) }
    }
    property bool powerAutomationDirty: false
    property bool powerAutomationAdvanced: false
    property bool powerAutomationEnabled: false
    property string powerAutomationAc: "balanced"
    property string powerAutomationBattery: "power-saver"
    property bool powerAutomationLow: true
    property int powerAutomationThreshold: 20
    property int powerAutomationHysteresis: 5
    property string powerAutomationLowProfile: "power-saver"
    property string asusAcProfile: ""
    property string asusBatteryProfile: ""
    property bool asusProfileDirty: false

    function syncAsusDraft(force) {
        if (!force && (page.asusProfileDirty || page.backend.asusProfileBusy)) return
        if (page.powerProvider.provider !== "asus") return
        page.asusAcProfile = page.powerProvider.native_ac_profile || ""
        page.asusBatteryProfile = page.powerProvider.native_battery_profile || ""
        page.asusProfileDirty = false
    }

    function profileLabel(value) {
        if (value === "power-saver") return "Power Saver"
        if (value === "performance") return "Performance"
        if (value === "balanced") return "Balanced"
        return value || "Unavailable"
    }

    function profileIndex(value) {
        if (value === "power-saver") return 0
        if (value === "performance") return 2
        return 1
    }

    function profileFromIndex(index) {
        return ["power-saver", "balanced", "performance"][index]
    }

    function reloadPowerAutomation() {
        try {
            page.powerAutomationState = JSON.parse(page.backend.powerAutomationJson)
        } catch (error) {
            page.powerAutomationState = ({})
        }
        if (!page.powerAutomationDirty && !page.backend.powerAutomationBusy) {
            page.syncPowerAutomationDraft()
        }
    }

    function syncPowerAutomationDraft() {
        const cfg = page.powerAutomationState.config
        if (!cfg || !cfg.low_battery) return
        page.powerAutomationEnabled = cfg.enabled
        page.powerAutomationAc = cfg.ac_profile
        page.powerAutomationBattery = cfg.battery_profile
        page.powerAutomationLow = cfg.low_battery.enabled
        page.powerAutomationThreshold = cfg.low_battery.threshold_percent
        page.powerAutomationHysteresis = cfg.low_battery.hysteresis_percent
        page.powerAutomationLowProfile = cfg.low_battery.profile
        page.powerAutomationDirty = false
    }

    function selectedPowerProfilesSupported() {
        if (!page.powerAutomationEnabled) return true
        const profiles = [page.powerAutomationAc, page.powerAutomationBattery]
        if (page.powerAutomationLow) profiles.push(page.powerAutomationLowProfile)
        for (let i = 0; i < profiles.length; i++) {
            if (profiles[i] === "power-saver" && !page.backend.supportsSaver) return false
            if (profiles[i] === "balanced" && !page.backend.supportsBalanced) return false
            if (profiles[i] === "performance" && !page.backend.supportsPerformance) return false
        }
        return true
    }

    function savePowerAutomationDraft() {
        page.backend.savePowerAutomation(
            page.powerAutomationEnabled,
            page.powerAutomationAc,
            page.powerAutomationBattery,
            page.powerAutomationLow,
            page.powerAutomationThreshold,
            page.powerAutomationHysteresis,
            page.powerAutomationLowProfile
        )
    }

    function reloadProcessorPower() {
        try {
            page.processorPowerReport =
                JSON.parse(
                    page.backend.processorPowerJson
                )
        } catch (error) {
            page.processorPowerReport = ({})
        }
    }

    function processorDomain() {
        const report =
            page.processorPowerReport

        if (
            !report
            || !report.selected_domain
        ) {
            return null
        }

        return report.selected_domain
    }

    function processorConstraintWatts(role) {
        const domain =
            page.processorDomain()

        if (
            !domain
            || !domain.constraints
        ) {
            return -1
        }

        for (
            let index = 0;
            index < domain.constraints.length;
            ++index
        ) {
            const item =
                domain.constraints[index]

            if (
                item.role
                === role
            ) {
                const value =
                    Number(
                        item.power_limit_w
                    )

                return isNaN(value)
                    ? -1
                    : value
            }
        }

        return -1
    }

    function processorPowerRangeFraction(
        value,
        minimum,
        maximum
    ) {
        const span =
            maximum - minimum

        if (
            span <= 0
            || isNaN(value)
            || isNaN(minimum)
            || isNaN(maximum)
        ) {
            return 0
        }

        return Math.max(
            0,
            Math.min(
                1,
                (value - minimum)
                / span
            )
        )
    }

    function processorPowerCustomIntensity() {
        const pl1Fraction =
            page.processorPowerRangeFraction(
                page.processorCustomPl1,
                page.backend.processorPowerCustomPl1Min,
                page.backend.processorPowerCustomPl1Max
            )

        const pl2Fraction =
            page.processorPowerRangeFraction(
                page.processorCustomPl2,
                page.backend.processorPowerCustomPl2Min,
                page.backend.processorPowerCustomPl2Max
            )

        return Math.max(
            pl1Fraction,
            pl2Fraction
        )
    }

    function processorPowerCustomLowIntensity() {
        const pl1Fraction =
            page.processorPowerRangeFraction(
                page.processorCustomPl1,
                page.backend.processorPowerCustomPl1Min,
                page.backend.processorPowerCustomPl1Max
            )

        const pl2Fraction =
            page.processorPowerRangeFraction(
                page.processorCustomPl2,
                page.backend.processorPowerCustomPl2Min,
                page.backend.processorPowerCustomPl2Max
            )

        return Math.min(
            pl1Fraction,
            pl2Fraction
        )
    }

    function processorPowerGuidanceElevated() {
        return (
            page.processorPowerCustomLowIntensity()
            <= 0.20
            || page.processorPowerCustomIntensity()
               >= 0.80
        )
    }

    function processorPowerGuidanceText() {
        const intensity =
            page.processorPowerCustomIntensity()

        const lowIntensity =
            page.processorPowerCustomLowIntensity()

        if (
            lowIntensity <= 0.10
            && intensity >= 0.90
        ) {
            return "Extreme power range. One limit is near its minimum while another is near its maximum. Sustained performance may be heavily constrained while short bursts can still increase heat, fan noise and throttling."
        }

        if (
            lowIntensity <= 0.10
        ) {
            return "Very low power range. Processor performance and responsiveness can drop sharply. Demanding workloads may run much slower or stutter while the processor remains heavily power-limited."
        }

        if (
            intensity >= 0.90
        ) {
            return "Very high power range. Additional power may provide little extra performance while increasing heat, fan noise and thermal throttling. Sustained operation near the limit may also reduce system stability."
        }

        if (
            lowIntensity <= 0.20
        ) {
            return "Low power range. Performance may be noticeably reduced, especially during sustained workloads, in exchange for lower power use and heat."
        }

        if (
            intensity >= 0.80
        ) {
            return "High power range. Temperatures and fan noise can rise quickly, while additional power may provide smaller performance gains as thermal limits are approached."
        }

        return "Higher power limits can increase processor temperatures, fan noise and power consumption."
    }

    function processorPowerCurrentMode() {
        const pl1 =
            page.processorConstraintWatts(
                "sustained"
            )

        const pl2 =
            page.processorConstraintWatts(
                "short-term"
            )

        if (
            pl1 < 0
            || pl2 < 0
        ) {
            return "Unavailable"
        }

        if (
            Math.abs(
                pl1
                - page.backend.processorPowerRecommendedPl1
            ) < 0.01
            && Math.abs(
                pl2
                - page.backend.processorPowerRecommendedPl2
            ) < 0.01
        ) {
            return "Recommended"
        }

        return "Custom"
    }

    function minimumPairedPl2(pl1) {
        const base = page.backend.processorPowerCustomPl2Min
        const step = page.backend.processorPowerCustomPl2Step
        if (base <= 0 || step <= 0 || pl1 <= 0) return -1
        return base + Math.ceil(Math.max(0, pl1 - base) / step) * step
    }

    function syncProcessorPowerControls() {
        if (
            !page.backend.processorPowerSessionControlAvailable
            || page.processorPowerEditing
        ) {
            return
        }

        const pl1 =
            page.processorConstraintWatts(
                "sustained"
            )

        const pl2 =
            page.processorConstraintWatts(
                "short-term"
            )

        if (page.backend.processorPowerPairValid(pl1, pl2)) {
            page.processorCustomPl1 = pl1
            page.processorCustomPl2 = pl2
        } else if (page.backend.processorPowerRecommendedAvailable) {
            page.processorCustomPl1 = page.backend.processorPowerRecommendedPl1
            page.processorCustomPl2 = page.backend.processorPowerRecommendedPl2
        } else {
            // A valid draft, not an applied or recommended hardware value.
            page.processorCustomPl1 = page.backend.processorPowerCustomPl1Min
            page.processorCustomPl2 = page.minimumPairedPl2(page.processorCustomPl1)
        }

        page.processorPowerChoice =
            page.backend.processorPowerRecommendedAvailable
            && page.processorPowerCurrentMode() === "Recommended"
            ? "recommended"
            : "custom"
    }

    function formatProcessorWatts(value) {
        if (
            value === null
            || value === undefined
            || value === ""
        ) {
            return "Unavailable"
        }

        const number =
            Number(value)

        if (isNaN(number)) {
            return "Unavailable"
        }

        if (
            Math.abs(
                number
                - Math.round(number)
            ) < 0.01
        ) {
            return Math.round(number)
                + " W"
        }

        return number.toFixed(1)
            + " W"
    }

    function accessLabel(value) {
        if (value === "privileged") {
            return "Privileged"
        }

        if (value === "user") {
            return "User"
        }

        if (value === "read-only") {
            return "Read-only"
        }

        return "Unavailable"
    }

    function processorControlAccess() {
        const domain =
            page.processorDomain()

        if (
            !domain
            || !domain.constraints
        ) {
            return "Unavailable"
        }

        let result =
            "Unavailable"

        for (
            let index = 0;
            index < domain.constraints.length;
            ++index
        ) {
            const item =
                domain.constraints[index]

            const access =
                item.control
                ? item.control.access
                : "unavailable"

            if (access === "privileged") {
                return "Privileged"
            }

            if (access === "user") {
                result = "User"
            } else if (
                access === "read-only"
                && result === "Unavailable"
            ) {
                result = "Read-only"
            }
        }

        return result
    }

    function vendorBackendSummary() {
        const report =
            page.processorPowerReport

        const backends =
            report
            && report.vendor_backends
            ? report.vendor_backends
            : []

        const names = []

        for (
            let index = 0;
            index < backends.length;
            ++index
        ) {
            const backend =
                backends[index]

            if (
                backend.present === false
            ) {
                continue
            }

            names.push(
                backend.provider
                || "Vendor interface"
            )
        }

        return names.length > 0
            ? names.join(", ")
            : "None detected"
    }

    Component.onCompleted: {
        page.processorStartupState = page.backend.processorStartupServiceState()
        page.backend.refreshPowerAutomation()
        page.reloadPowerAutomation()
        page.backend.refreshProcessorPower()
        page.backend.refreshProcessorPowerPolicy()
        page.reloadProcessorPower()
        page.syncProcessorPowerControls()
    }

    Connections {
        target:
            page.backend

        function onProcessorPowerChanged() {
            page.reloadProcessorPower()
            page.syncProcessorPowerControls()
        }

        function onPowerAutomationChanged() {
            page.reloadPowerAutomation()
        }

        function onPowerProfilesChanged() {
            page.syncAsusDraft(false)
        }

        function onAsusProfileOperationFinished(success, message) {
            if (success) {
                page.asusProfileDirty = false
                page.syncAsusDraft(true)
            }
        }

        function onPowerAutomationOperationFinished(success, message) {
            if (success) {
                page.powerAutomationDirty = false
                page.reloadPowerAutomation()
            }
        }
    }

    titleText:
        "Power & Battery"

    subtitleText:
        "Manage energy use, power modes and battery."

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

    function formatWh(value) {
        return value >= 0
            ? value.toFixed(1)
              + " Wh"
            : "Unavailable"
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
                        ? page.backend.batteryPercent
                          + "%"
                        : "—"

                    level: 1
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
                        : "Battery status"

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

                    level: 2
                }
            }
        }

        IULinuxProgressBar {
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
                page.windowWidth >= 980
                ? 4
                : 2

            rowSpacing:
                Kirigami.Units.largeSpacing

            columnSpacing:
                Kirigami.Units.gridUnit * 2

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

            Components.StatusMetric {
                labelText:
                    "Charge limit"

                valueText:
                    page.backend.batteryChargeLimitPercent >= 0
                    ? page.backend.batteryChargeLimitPercent
                      + "%"
                    : "—"

                detailText:
                    "Maximum charge"
            }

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
        }

        Components.DisclosureSection {
            titleText:
                "Battery details"

            Components.SettingsRow {
                labelText:
                    "Current energy"

                valueText:
                    page.formatWh(
                        page.backend.batteryEnergyNowWh
                    )
            }

            Components.SettingsRow {
                labelText:
                    "Full-charge capacity"

                valueText:
                    page.formatWh(
                        page.backend.batteryEnergyFullWh
                    )
            }

            Components.SettingsRow {
                labelText:
                    "Original capacity"

                valueText:
                    page.formatWh(
                        page.backend.batteryEnergyDesignWh
                    )
            }
        }
    }

    Components.SettingsSection {
        visible:
            !page.backend.batteryPresent

        titleText:
            "Power"

        trailingText:
            page.backend.externalPowerOnline === 1
            ? "Connected"
            : "Battery unavailable"

        Controls.Label {
            Layout.fillWidth: true

            text:
                "No battery is detected. Power settings remain available for this workstation."

            wrapMode:
                Text.WordWrap

            opacity: 0.62
        }
    }

    Components.SettingsSection {
        visible: page.powerProvider.generic_writes === true

        titleText:
            "Power Mode"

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
        visible: page.powerProvider.generic_writes !== true
        titleText: "Power Provider"
        trailingText: page.powerProvider.owner || "Unavailable"
        subtitleText: page.powerProvider.reason || "Detecting power-profile ownership…"

        Controls.Label {
            Layout.fillWidth: true
            visible: page.powerProvider.provider === "asus"
            text: "Active: " + (page.powerProvider.current_profile || "Unavailable")
                  + " · AC preset: " + (page.powerProvider.native_ac_profile || "Unavailable")
                  + " · Battery preset: " + (page.powerProvider.native_battery_profile || "Unavailable")
            wrapMode: Text.WordWrap
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: page.powerProvider.provider === "asus"
            text: "ASUS (asusd) owns AC/battery profile selection. IULinux saves native presets using asusctl as the current user. Actual automatic source switching still requires hardware verification."
            wrapMode: Text.WordWrap
            opacity: 0.72
        }

        ColumnLayout {
            Layout.fillWidth: true
            visible: page.powerProvider.provider === "asus"
                     && page.powerProvider.native_cli_available === true
            spacing: Kirigami.Units.smallSpacing

            Controls.Label {
                Layout.fillWidth: true
                text: "AC power profile"
            }
            Controls.ComboBox {
                id: asusAcSelector
                Layout.fillWidth: true
                model: page.powerProvider.profiles || []
                currentIndex: page.powerProvider.profiles
                              ? page.powerProvider.profiles.indexOf(page.asusAcProfile) : -1
                enabled: !page.backend.asusProfileBusy
                onActivated: function(index) {
                    page.asusAcProfile = page.powerProvider.profiles[index]
                    page.asusProfileDirty = true
                }
            }
            Controls.Label {
                Layout.fillWidth: true
                text: "Battery power profile"
            }
            Controls.ComboBox {
                id: asusBatterySelector
                Layout.fillWidth: true
                model: page.powerProvider.profiles || []
                currentIndex: page.powerProvider.profiles
                              ? page.powerProvider.profiles.indexOf(page.asusBatteryProfile) : -1
                enabled: !page.backend.asusProfileBusy
                onActivated: function(index) {
                    page.asusBatteryProfile = page.powerProvider.profiles[index]
                    page.asusProfileDirty = true
                }
            }
            Controls.Label {
                Layout.fillWidth: true
                visible: !!page.powerAutomationState.config
                         && page.powerAutomationState.config.enabled
                text: "Disable the saved generic automation policy before changing ASUS presets."
                color: Kirigami.Theme.negativeTextColor
                wrapMode: Text.WordWrap
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing
                Item { Layout.fillWidth: true }
                Controls.Button {
                    text: "Discard changes"
                    enabled: page.asusProfileDirty && !page.backend.asusProfileBusy
                    onClicked: page.syncAsusDraft(true)
                }
                Controls.Button {
                    text: page.backend.asusProfileBusy ? "Saving…" : "Save ASUS presets"
                    highlighted: true
                    enabled: page.asusProfileDirty
                             && !page.backend.asusProfileBusy
                             && !!page.asusAcProfile
                             && !!page.asusBatteryProfile
                             && !(page.powerAutomationState.config
                                  && page.powerAutomationState.config.enabled)
                             && !page.powerAutomationState.service_active
                    onClicked: page.backend.saveAsusProfiles(
                        page.asusAcProfile, page.asusBatteryProfile)
                }
            }
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: page.powerProvider.provider === "asus"
                     && page.powerProvider.native_cli_available !== true
            text: "Native ASUS controls cannot be queried by this user session. Presets are read-only until asusctl is available."
            wrapMode: Text.WordWrap
            opacity: 0.72
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: !!page.powerAutomationState.config && page.powerAutomationState.config.enabled
            text: "A generic automation policy is saved but cannot operate with this provider. No generic profile writes will be performed."
            wrapMode: Text.WordWrap
            color: Kirigami.Theme.negativeTextColor
        }
        Controls.Button {
            text: "Disable saved generic automation"
            visible: !!page.powerAutomationState.config && (page.powerAutomationState.config.enabled || page.powerAutomationState.service_active)
            enabled: !page.backend.powerAutomationBusy
            onClicked: {
                page.syncPowerAutomationDraft()
                page.powerAutomationEnabled = false
                page.powerAutomationDirty = true
                page.savePowerAutomationDraft()
            }
        }
    }

    // Native KDE configuration: no replacement power manager.


    Components.SettingsSection {
        visible: !page.backend.batteryPresent

        titleText: "Automatic Power Management"
        trailingText: "Battery not detected"
        subtitleText: "Automatic AC/battery switching is designed for supported laptops."

        Controls.Label {
            Layout.fillWidth: true
            text: "No battery was detected. Manual power modes remain available. Automatic battery-based switching is not applicable to this computer."
            wrapMode: Text.WordWrap
            opacity: 0.72
        }
    }

    // Keep the everyday controls minimal. Configuration and privileges stay
    // in the existing backend; this section only edits an unsaved draft.
    Components.SettingsSection {
        visible: page.backend.batteryPresent && page.powerProvider.generic_writes === true
        titleText: "Automatic Power Management"
        trailingText: page.powerAutomationDirty
                      ? "Unsaved changes"
                      : page.powerAutomationState.config
                        && page.powerAutomationState.config.enabled
                        ? (page.powerAutomationState.operational
                           ? "On" : "Needs attention")
                        : "Off"
        subtitleText: "Choose how your laptop behaves when plugged in or on battery."

        Controls.Label {
            Layout.fillWidth: true
            visible: !page.powerAutomationState.available
            text: page.powerAutomationState.error
                  || "Automatic power management is unavailable on this system."
            wrapMode: Text.WordWrap
            opacity: 0.72
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: page.powerAutomationState.available
                     && page.powerAutomationState.error.length > 0
            text: page.powerAutomationState.error
            wrapMode: Text.WordWrap
            color: Kirigami.Theme.negativeTextColor
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing

            ColumnLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Controls.Label {
                    text: "Switch power modes automatically"
                    font.weight: Font.DemiBold
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
                Controls.Label {
                    text: "Adjusts when you connect or disconnect the charger."
                    wrapMode: Text.WordWrap
                    opacity: 0.65
                    Layout.fillWidth: true
                }
            }

            Controls.Switch {
                id: automaticPowerSwitch
                text: page.powerAutomationEnabled ? "On" : "Off"
                checked: page.powerAutomationEnabled
                enabled: page.powerAutomationState.available
                         && !page.backend.powerAutomationBusy
                onToggled: {
                    page.powerAutomationEnabled = checked
                    page.powerAutomationDirty = true
                }
            }
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: page.powerAutomationState.available
                     && page.powerAutomationState.config
                     && page.powerAutomationState.config.enabled
                     && !page.powerAutomationState.service_active
            text: "Automatic switching is enabled but its background service is stopped. Power modes will not switch automatically until it starts."
            wrapMode: Text.WordWrap
            color: Kirigami.Theme.negativeTextColor
        }

        GridLayout {
            Layout.fillWidth: true
            visible: page.powerAutomationEnabled
            enabled: page.powerAutomationState.available
                     && !page.backend.powerAutomationBusy
            columns: page.windowWidth >= 900 ? 2 : 1
            rowSpacing: Kirigami.Units.largeSpacing
            columnSpacing: Kirigami.Units.largeSpacing

            ColumnLayout {
                Layout.fillWidth: true
                Controls.Label { text: "Plugged in" }
                Controls.ComboBox {
                    Layout.fillWidth: true
                    model: ["Power Saver", "Balanced", "Performance"]
                    currentIndex: page.profileIndex(page.powerAutomationAc)
                    onActivated: function(index) {
                        page.powerAutomationAc = page.profileFromIndex(index)
                        page.powerAutomationDirty = true
                    }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true
                Controls.Label { text: "On battery" }
                Controls.ComboBox {
                    Layout.fillWidth: true
                    model: ["Power Saver", "Balanced", "Performance"]
                    currentIndex: page.profileIndex(page.powerAutomationBattery)
                    onActivated: function(index) {
                        page.powerAutomationBattery = page.profileFromIndex(index)
                        page.powerAutomationDirty = true
                    }
                }
            }
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: page.powerAutomationEnabled
                     && page.powerAutomationState.available
            text: "Your preferred mode will switch automatically when power changes."
            wrapMode: Text.WordWrap
            opacity: 0.67
        }

        Controls.Button {
            text: page.powerAutomationAdvanced
                  ? "Hide advanced options" : "Advanced options"
            flat: true
            enabled: page.powerAutomationState.available
            onClicked: page.powerAutomationAdvanced = !page.powerAutomationAdvanced
        }

        ColumnLayout {
            Layout.fillWidth: true
            visible: page.powerAutomationAdvanced
            spacing: Kirigami.Units.largeSpacing

            Controls.CheckBox {
                text: "Save extra power when battery is low"
                checked: page.powerAutomationLow
                enabled: page.powerAutomationState.available
                         && !page.backend.powerAutomationBusy
                onToggled: {
                    page.powerAutomationLow = checked
                    page.powerAutomationDirty = true
                }
            }

            GridLayout {
                Layout.fillWidth: true
                visible: page.powerAutomationLow
                enabled: page.powerAutomationState.available
                         && !page.backend.powerAutomationBusy
                columns: page.windowWidth >= 900 ? 3 : 1
                columnSpacing: Kirigami.Units.largeSpacing
                rowSpacing: Kirigami.Units.largeSpacing

                ColumnLayout {
                    Layout.fillWidth: true
                    Controls.Label { text: "Low battery at (%)" }
                    Controls.SpinBox {
                        Layout.fillWidth: true
                        from: 5
                        to: 40
                        editable: true
                        value: page.powerAutomationThreshold
                        onValueModified: {
                            page.powerAutomationThreshold = value
                            page.powerAutomationDirty = true
                        }
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Controls.Label { text: "Recovery margin (%)" }
                    Controls.SpinBox {
                        Layout.fillWidth: true
                        from: 2
                        to: 15
                        editable: true
                        value: page.powerAutomationHysteresis
                        onValueModified: {
                            page.powerAutomationHysteresis = value
                            page.powerAutomationDirty = true
                        }
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Controls.Label { text: "Low-battery mode" }
                    Controls.ComboBox {
                        Layout.fillWidth: true
                        model: ["Power Saver", "Balanced", "Performance"]
                        currentIndex: page.profileIndex(page.powerAutomationLowProfile)
                        onActivated: function(index) {
                            page.powerAutomationLowProfile = page.profileFromIndex(index)
                            page.powerAutomationDirty = true
                        }
                    }
                }
            }

            Controls.Label {
                Layout.fillWidth: true
                visible: page.powerAutomationLow
                text: "Low-battery mode stays active until the battery recovers or you reconnect power."
                wrapMode: Text.WordWrap
                opacity: 0.65
            }

            Controls.Label {
                Layout.fillWidth: true
                visible: page.powerAutomationState.available
                text: {
                    const status = page.powerAutomationState.status || ({})
                    const source = status.source === "ac" ? "Plugged in"
                                 : status.source === "battery" ? "On battery"
                                 : "Power source unknown"
                    const current = status.current_profile
                                    ? page.profileLabel(status.current_profile)
                                    : "Unavailable"
                    return "Current: " + source + " · " + current
                           + " · Background service: "
                           + (page.powerAutomationState.service_active
                              ? "Running" : "Stopped")
                }
                wrapMode: Text.WordWrap
                opacity: 0.66
            }

            Controls.Label {
                Layout.fillWidth: true
                text: "Manual power-mode changes remain until the next power-source transition. CPU power limits are controlled separately and are not saved across reboots."
                wrapMode: Text.WordWrap
                opacity: 0.62
            }
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: !page.selectedPowerProfilesSupported()
            text: "A selected power mode isn't supported on this computer. Choose an available mode before enabling automatic management."
            color: Kirigami.Theme.negativeTextColor
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            Item { Layout.fillWidth: true }
            Controls.Button {
                text: "Discard changes"
                enabled: page.powerAutomationDirty
                         && !page.backend.powerAutomationBusy
                onClicked: page.syncPowerAutomationDraft()
            }
            Controls.Button {
                text: page.backend.powerAutomationBusy
                      ? "Saving…" : "Save changes"
                highlighted: true
                enabled: page.powerAutomationState.available
                         && page.powerAutomationDirty
                         && page.selectedPowerProfilesSupported()
                         && !page.backend.powerAutomationBusy
                onClicked: page.savePowerAutomationDraft()
            }
        }
    }

    Components.SettingsSection {
        titleText: "Idle & Sleep"

        trailingText: "Managed by KDE"

        subtitleText:
            "Configure screen locking, display timeout and automatic sleep."

        Controls.Label {
            Layout.fillWidth: true

            text:
                "Screen locking, display blanking and automatic "
                + "suspend are separate settings. KDE manages "
                + "their behavior for the current user."

            wrapMode: Text.WordWrap
            opacity: 0.72
        }

        Controls.Label {
            Layout.fillWidth: true
            text: "Use IULinux or the active OEM provider for performance "
                  + "profiles. KDE Power Management may also expose profile "
                  + "switching; leave that action unset when another automation "
                  + "provider owns the profiles. Screen locking and sleep "
                  + "remain managed by KDE."
            wrapMode: Text.WordWrap
            opacity: 0.72
        }

        ColumnLayout {
            Layout.fillWidth: true

            spacing: Kirigami.Units.smallSpacing

            Controls.Button {
                Layout.fillWidth: true

                text: "Configure Screen Locking"

                onClicked:
                    page.backend.openKdeSettingsModule(
                        "kcm_screenlocker"
                    )
            }

            Controls.Button {
                Layout.fillWidth: true

                text: "Configure Display & Sleep"

                onClicked:
                    page.backend.openKdeSettingsModule(
                        "kcm_powerdevilprofilesconfig"
                    )
            }
        }
    }

    Components.DisclosureSection {
        titleText: "Advanced processor controls"
        Controls.Label {
            Layout.fillWidth: true
            text: "Hardware-detected experimental ranges. Available limits may be peer-derived; they are not a thermal guarantee. High power may increase temperatures and throttling. Explicit Apply is required; changes last only for this session."
            wrapMode: Text.WordWrap
            opacity: 0.7
        }
    Components.SettingsSection {
        visible:
            page.backend.processorPowerAvailable

        titleText:
            "Processor Power"

        trailingText:
            page.backend.processorPowerSessionControlAvailable
            ? page.processorPowerCurrentMode()
            : "Locked"

        subtitleText:
            "Choose a recommended limit or adjust the available range."

        Components.ModeSelector {
            visible:
                page.backend.processorPowerSessionControlAvailable

            currentValue:
                page.processorPowerChoice

            options: [
                {
                    "label": "Recommended",
                    "detail": "Balanced temperatures and performance",
                    "value": "recommended",
                    "enabled": page.backend.processorPowerRecommendedAvailable
                },
                {
                    "label": "Custom",
                    "detail": "Choose your own limits",
                    "value": "custom",
                    "enabled": true
                }
            ]

            onActivated:
                value => {
                    page.processorPowerChoice =
                        value

                    page.processorPowerEditing =
                        true

                    if (
                        value
                        === "recommended"
                    ) {
                        page.processorCustomPl1 =
                            page.backend.processorPowerRecommendedPl1

                        page.processorCustomPl2 =
                            page.backend.processorPowerRecommendedPl2
                    }
                }
        }

        ColumnLayout {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerSessionControlAvailable
                && page.processorPowerChoice
                   === "recommended"

            spacing:
                Kirigami.Units.smallSpacing

            Components.SettingsRow {
                labelText:
                    "Sustained power"

                valueText:
                    page.formatProcessorWatts(
                        page.backend.processorPowerRecommendedPl1
                    )
            }

            Components.SettingsRow {
                labelText:
                    "Short-term power"

                valueText:
                    page.formatProcessorWatts(
                        page.backend.processorPowerRecommendedPl2
                    )
            }

            Controls.Label {
                Layout.fillWidth: true

                text:
                    "Balanced performance, temperatures and fan noise."

                wrapMode:
                    Text.WordWrap

                opacity:
                    0.62
            }
        }

        ColumnLayout {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerSessionControlAvailable
                && page.processorPowerChoice
                   === "custom"

            spacing:
                Kirigami.Units.smallSpacing

            RowLayout {
                Layout.fillWidth: true

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        "Sustained power (PL1)"
                }

                Controls.Label {
                    text:
                        page.formatProcessorWatts(
                            page.processorCustomPl1
                        )

                    font.weight:
                        Font.DemiBold
                }
            }

            Controls.Slider {
                Layout.fillWidth: true

                from:
                    page.backend.processorPowerCustomPl1Min

                to:
                    page.backend.processorPowerCustomPl1Max

                stepSize:
                    page.backend.processorPowerCustomPl1Step

                snapMode:
                    Controls.Slider.SnapAlways

                value:
                    page.processorCustomPl1

                onMoved: {
                    page.processorPowerEditing =
                        true

                    page.processorCustomPl1 =
                        value

                    if (
                        page.processorCustomPl2
                        < value
                    ) {
                        page.processorCustomPl2 =
                            Math.min(
                                page.backend.processorPowerCustomPl2Max,
                                page.minimumPairedPl2(value)
                            )
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        "Short-term power (PL2)"
                }

                Controls.Label {
                    text:
                        page.formatProcessorWatts(
                            page.processorCustomPl2
                        )

                    font.weight:
                        Font.DemiBold
                }
            }

            Controls.Slider {
                Layout.fillWidth: true

                from:
                    page.minimumPairedPl2(page.processorCustomPl1)

                to:
                    page.backend.processorPowerCustomPl2Max

                stepSize:
                    page.backend.processorPowerCustomPl2Step

                snapMode:
                    Controls.Slider.SnapAlways

                value:
                    page.processorCustomPl2

                onMoved: {
                    page.processorPowerEditing =
                        true

                    page.processorCustomPl2 =
                        value
                }
            }

            Controls.Label {
                Layout.fillWidth: true

                text:
                    page.processorPowerGuidanceText()

                wrapMode:
                    Text.WordWrap

                font.weight:
                    page.processorPowerGuidanceElevated()
                    ? Font.DemiBold
                    : Font.Normal

                opacity:
                    page.processorPowerGuidanceElevated()
                    ? 0.82
                    : 0.62
            }
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                !page.backend.processorPowerSessionControlAvailable

            text:
                "Processor limits are detected, but changes are not available for this hardware policy."

            wrapMode:
                Text.WordWrap

            opacity:
                0.62
        }

        RowLayout {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerSessionControlAvailable

            Controls.Button {
                visible:
                    page.processorPowerChoice
                    === "custom"

                text:
                    "Restore Recommended"
                enabled: page.backend.processorPowerRecommendedAvailable

                onClicked: {
                    page.backend.restoreRecommendedProcessorPower()

                    page.processorPowerEditing =
                        false

                    page.reloadProcessorPower()
                    page.syncProcessorPowerControls()
                }
            }

            Item {
                Layout.fillWidth: true
            }

            Controls.Button {
                text:
                    "Apply"

                enabled:
                    page.processorPowerChoice === "recommended"
                    ? page.backend.processorPowerRecommendedAvailable
                    : page.backend.processorPowerSessionControlAvailable
                      && page.backend.processorPowerCustomPl1Min <= page.processorCustomPl1
                        && page.backend.processorPowerCustomPl1Max >= page.processorCustomPl1
                        && page.backend.processorPowerCustomPl2Min <= page.processorCustomPl2
                        && page.backend.processorPowerCustomPl2Max >= page.processorCustomPl2
                        && page.backend.processorPowerPairValid(page.processorCustomPl1,
                                                              page.processorCustomPl2)

                highlighted:
                    true

                onClicked: {
                    if (
                        page.processorPowerChoice
                        === "recommended"
                    ) {
                        page.backend.restoreRecommendedProcessorPower()
                    } else {
                        page.backend.setProcessorPowerLimits(
                            page.processorCustomPl1,
                            page.processorCustomPl2
                        )
                    }

                    page.processorPowerEditing =
                        false

                    page.reloadProcessorPower()
                    page.syncProcessorPowerControls()
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            visible: page.backend.processorPresetStorageAvailable
            spacing: Kirigami.Units.smallSpacing

            Controls.Label {
                text: "Saved processor presets"
                font.weight: Font.DemiBold
            }
            Controls.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: "Save up to three custom PL1/PL2 pairs for this hardware. Load restores the sliders; Apply authorizes a session-only hardware change."
                opacity: 0.7
            }
            Controls.ComboBox {
                Layout.fillWidth: true
                model: ["Preset 1", "Preset 2", "Preset 3"]
                currentIndex: page.processorPresetSlot
                onActivated: function(index) {
                    page.processorPresetSlot = index
                    page.processorPresetMessage = ""
                }
            }
            Controls.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: page.selectedProcessorPreset
                    ? "PL1 " + page.selectedProcessorPreset.pl1_w + " W  /  PL2 " + page.selectedProcessorPreset.pl2_w + " W"
                        + (page.selectedProcessorPreset.available ? "" : " — Saved; outside current power policy")
                    : "No saved values for this slot."
            }
            RowLayout {
                Layout.fillWidth: true
                Controls.Button {
                    text: "Load"
                    enabled: page.selectedProcessorPreset !== null && page.selectedProcessorPreset.available === true
                    onClicked: {
                        page.processorPowerEditing = true
                        const preset = JSON.parse(page.backend.loadProcessorPreset(page.processorPresetSlot))
                        if (!preset) {
                            page.processorPowerEditing = false
                            page.syncProcessorPowerControls()
                            page.processorPresetMessage = "Preset is no longer valid for this hardware."
                            return
                        }
                        page.processorPowerChoice = "custom"
                        page.processorCustomPl1 = preset.pl1_w
                        page.processorCustomPl2 = preset.pl2_w
                        page.processorPresetMessage = "Loaded into sliders. Not applied."
                    }
                }
                Controls.Button {
                    text: page.selectedProcessorPreset ? "Replace" : "Save"
                    enabled: page.processorPowerChoice === "custom"
                        && page.backend.processorPowerSessionControlAvailable
                        && page.backend.processorPowerCustomPl1Min <= page.processorCustomPl1
                        && page.backend.processorPowerCustomPl1Max >= page.processorCustomPl1
                        && page.backend.processorPowerCustomPl2Min <= page.processorCustomPl2
                        && page.backend.processorPowerCustomPl2Max >= page.processorCustomPl2
                        && page.backend.processorPowerPairValid(page.processorCustomPl1, page.processorCustomPl2)
                    onClicked: {
                        page.processorPowerEditing = true
                        if (page.backend.saveProcessorPreset(page.processorPresetSlot,
                                page.processorCustomPl1, page.processorCustomPl2)) {
                            page.processorPresetMessage = "Saved. Hardware limits unchanged."
                        } else {
                            page.processorPresetMessage = "Preset not saved."
                        }
                    }
                }
                Controls.Button {
                    text: "Clear"
                    onClicked: {
                        if (page.backend.deleteProcessorPreset(page.processorPresetSlot)) {
                            page.processorPresetMessage = "Preset cleared. Hardware limits unchanged."
                        } else {
                            page.processorPresetMessage = "Preset not cleared."
                        }
                    }
                }
            }
            Controls.Label {
                Layout.fillWidth: true
                visible: page.processorPresetMessage.length > 0
                wrapMode: Text.WordWrap
                text: page.processorPresetMessage
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            visible: page.backend.processorPowerAvailable || page.processorStartupState.indexOf("enabled") >= 0
            spacing: Kirigami.Units.smallSpacing

            Controls.Label {
                text: "Processor startup restoration"
                font.weight: Font.DemiBold
            }
            Controls.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: "Optional: restore the currently applied hardware limits at startup. Requires administrator authorization. Future Apply actions do not replace the startup record automatically."
            }
            Controls.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: page.processorStartupState
            }
            Controls.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: "Currently applied: PL1 " + page.formatProcessorWatts(page.processorConstraintWatts("sustained")) +
                      " / PL2 " + page.formatProcessorWatts(page.processorConstraintWatts("short-term"))
            }
            Flow {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing
                Controls.Button {
                    text: "Remember applied limits at startup"
                    enabled: page.backend.processorStartupAvailable &&
                        page.backend.processorPowerPairValid(page.processorConstraintWatts("sustained"),
                                                            page.processorConstraintWatts("short-term"))
                    onClicked: {
                        const p1 = page.processorConstraintWatts("sustained")
                        const p2 = page.processorConstraintWatts("short-term")
                        const ok = page.backend.rememberProcessorStartup(p1, p2)
                        page.processorStartupState = page.backend.processorStartupServiceState()
                        page.processorStartupMessage = ok ? "Saved startup limits: " + p1 + "/" + p2 + " W. Active limits unchanged." : "Startup request not completed; check the reported service state and error."
                    }
                }
                Controls.Button {
                    text: "Disable startup restoration"
                    onClicked: {
                        const ok = page.backend.disableProcessorStartup()
                        page.processorStartupState = page.backend.processorStartupServiceState()
                        page.processorStartupMessage = ok ? "Startup restoration disabled. Active limits unchanged." : "Disable request not completed; check the reported service state and error."
                    }
                }
            }
            Controls.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                visible: page.processorStartupMessage.length > 0
                text: page.processorStartupMessage
            }
        }
    }

    Components.DisclosureSection {
        titleText:
            "Technical Details"

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0

                Kirigami.Heading {
                    text: "GPU Power"
                    level: 3
                }

                Controls.Label {
                    Layout.fillWidth: true
                    text: "GPU power management follows the graphics driver and kernel. IULinux does not expose unvalidated GPU power-limit controls."
                    wrapMode: Text.WordWrap
                    opacity: 0.62
                }
            }

            Controls.Label {
                text: "Driver-managed"
                font.weight: Font.DemiBold
                opacity: 0.72
            }
        }


        RowLayout {
            Layout.fillWidth: true

            spacing:
                Kirigami.Units.largeSpacing

            ColumnLayout {
                Layout.fillWidth: true

                spacing: 0

                Kirigami.Heading {
                    text:
                        "Processor Power Limits"

                    level: 3
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        "Inspect the processor power-limit interface exposed by this computer."

                    wrapMode:
                        Text.WordWrap

                    opacity: 0.62
                }
            }

            Controls.Label {
                text:
                    page.backend.processorPowerAvailable
                    ? "Detected"
                    : "Unavailable"

                font.weight:
                    Font.DemiBold

                opacity: 0.72
            }
        }

        GridLayout {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerAvailable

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
                    "Backend"

                valueText:
                    page.processorDomain()
                    ? page.processorDomain().backend_name
                    : "Unavailable"

                detailText:
                    "Detected interface"
            }

            Components.StatusMetric {
                labelText:
                    "Domain"

                valueText:
                    page.processorDomain()
                    ? page.processorDomain().name
                    : "Unavailable"

                detailText:
                    "Processor power domain"
            }

            Components.StatusMetric {
                labelText:
                    "Interface access"

                valueText:
                    page.processorControlAccess()

                detailText:
                    "Kernel control file"
            }
        }

        GridLayout {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerAvailable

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
                    "Validation"

                valueText:
                    page.backend.processorPowerValidation

                detailText:
                    "IULinux hardware policy"
            }

            Components.StatusMetric {
                labelText:
                    "Firmware"

                valueText:
                    page.backend.processorPowerFirmware

                detailText:
                    "Current firmware version"
            }

            Components.StatusMetric {
                labelText:
                    "Controls"

                valueText:
                    page.backend.processorPowerControls

                detailText:
                    "Processor write authorization"
            }
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerAvailable

            text:
                "Active processor limits"

            font.weight:
                Font.DemiBold

            opacity: 0.72
        }

        Repeater {
            model:
                page.processorDomain()
                && page.processorDomain().constraints
                ? page.processorDomain().constraints.filter(
                    function(item) {
                        return item.role
                            !== "backend-defined"
                    }
                  )
                : []

            delegate:
                Components.SettingsRow {
                    required property var modelData

                    labelText:
                        modelData.label
                        || modelData.name
                        || "Power constraint"

                    valueText:
                        page.formatProcessorWatts(
                            modelData.power_limit_w
                        )
                }
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.processorDomain()
                && page.processorDomain().constraints
                && page.processorDomain().constraints.some(
                    function(item) {
                        return item.role
                            === "backend-defined"
                    }
                )

            text:
                "Other power information"

            font.weight:
                Font.DemiBold

            opacity: 0.72
        }

        Repeater {
            model:
                page.processorDomain()
                && page.processorDomain().constraints
                ? page.processorDomain().constraints.filter(
                    function(item) {
                        return item.role
                            === "backend-defined"
                    }
                  )
                : []

            delegate:
                Components.SettingsRow {
                    required property var modelData

                    labelText:
                        modelData.label
                        || modelData.name
                        || "Reported constraint"

                    valueText:
                        page.formatProcessorWatts(
                            modelData.power_limit_w
                        )
                }
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.processorDomain()
                && page.processorDomain().constraints
                && page.processorDomain().constraints.some(
                    function(item) {
                        return item.role
                            === "backend-defined"
                    }
                )

            text:
                "For information only. These values come from the hardware and are not validated processor power limits or available settings."

            wrapMode:
                Text.WordWrap

            opacity: 0.52
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerAvailable

            text:
                page.backend.processorPowerSessionControlAvailable
                ? "Session-only controls are available through the IULinux hardware policy. Changes are not persisted across startup."
                : "IULinux is reading the active hardware values. Processor changes are not available for this hardware policy."

            wrapMode:
                Text.WordWrap

            opacity: 0.66
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                !page.backend.processorPowerAvailable

            text:
                "No supported processor power-limit interface was identified. This can be normal when firmware or another kernel interface owns processor power management."

            wrapMode:
                Text.WordWrap

            opacity: 0.62
        }

        Components.SettingsRow {
            visible:
                page.backend.processorPowerAvailable

            labelText:
                "Semantics"

            valueText:
                page.processorDomain()
                && page.processorDomain().semantics
                   === "intel-rapl"
                ? "Intel RAPL"
                : "Backend-defined"
        }

        Components.SettingsRow {
            labelText:
                "Vendor interfaces"

            valueText:
                page.vendorBackendSummary()
        }

        Components.SettingsRow {
            visible:
                page.backend.processorPowerAvailable

            labelText:
                "Hardware policy"

            valueText:
                page.backend.processorPowerPolicyTitle
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerAvailable
                && page.backend.processorPowerPolicyNote.length > 0

            text:
                page.backend.processorPowerPolicyNote

            wrapMode:
                Text.WordWrap

            opacity: 0.62
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerAvailable

            text:
                "Reported minimum and maximum values are hardware capability data. IULinux uses its own machine-specific policy for any available processor controls."

            wrapMode:
                Text.WordWrap

            opacity: 0.52
        }
    }
    }
}
