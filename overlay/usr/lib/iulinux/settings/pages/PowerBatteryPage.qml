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

    property real processorCustomPl1:
        45

    property real processorCustomPl2:
        90

    property bool processorPowerEditing:
        false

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

        if (
            pl1 >= 0
            && pl1 >= page.backend.processorPowerCustomPl1Min
            && pl1 <= page.backend.processorPowerCustomPl1Max
        ) {
            page.processorCustomPl1 =
                pl1
        } else {
            page.processorCustomPl1 =
                page.backend.processorPowerRecommendedPl1
        }

        if (
            pl2 >= 0
            && pl2 >= page.backend.processorPowerCustomPl2Min
            && pl2 <= page.backend.processorPowerCustomPl2Max
        ) {
            page.processorCustomPl2 =
                pl2
        } else {
            page.processorCustomPl2 =
                page.backend.processorPowerRecommendedPl2
        }

        page.processorPowerChoice =
            page.processorPowerCurrentMode()
            === "Recommended"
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
                    "enabled": true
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
                                value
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
                    Math.max(
                        page.backend.processorPowerCustomPl2Min,
                        page.processorCustomPl1
                    )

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
                    page.processorPowerChoice
                    === "recommended"
                    || (
                        page.processorCustomPl1
                        <= page.processorCustomPl2
                    )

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

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.backend.processorPowerSessionControlAvailable

            text:
                "Changes apply to the current session. Startup persistence is disabled."

            wrapMode:
                Text.WordWrap

            opacity:
                0.52
        }
    }

    Components.DisclosureSection {
        titleText:
            "Technical Details"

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
