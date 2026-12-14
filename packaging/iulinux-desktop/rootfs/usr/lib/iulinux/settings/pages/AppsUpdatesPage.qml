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

    property var apps:
        ({})

    property var firmware:
        ({})

    property var updatePolicy: ({})

    readonly property var kernelReport: {
        try { return JSON.parse(page.backend.kernelStatusJson) }
        catch (error) { return ({}) }
    }


    function reloadUpdatePolicy() {
        try { page.updatePolicy = JSON.parse(page.backend.updatePolicyJson) }
        catch (error) { page.updatePolicy = ({}) }
    }

    titleText:
        "Apps & Updates"

    subtitleText:
        "Find software, manage installed apps and keep IULinux current."

    function reloadFirmware() {
        try {
            page.firmware =
                JSON.parse(
                    page.backend.firmwareJson
                )
        } catch (error) {
            page.firmware = ({})
        }
    }

    function firmwareMetadataText() {
        const state =
            page.firmware.metadata_state
            || "unknown"

        if (state === "fresh") {
            return "Metadata current"
        }

        if (state === "stale") {
            return "Metadata may be outdated"
        }

        if (state === "available") {
            return "Metadata available"
        }

        if (state === "unavailable") {
            return "Service unavailable"
        }

        return "Metadata state unknown"
    }

    function firmwareBytesText(bytes) {
        const value =
            Number(
                bytes
                || 0
            )

        if (value <= 0) {
            return "Unknown size"
        }

        if (value >= 1073741824) {
            return (
                (
                    value
                    / 1073741824
                ).toFixed(1)
                + " GiB"
            )
        }

        if (value >= 1048576) {
            return (
                (
                    value
                    / 1048576
                ).toFixed(1)
                + " MiB"
            )
        }

        if (value >= 1024) {
            return (
                (
                    value
                    / 1024
                ).toFixed(1)
                + " KiB"
            )
        }

        return (
            value
            + " bytes"
        )
    }

    function reloadApps() {
        try {
            page.apps =
                JSON.parse(
                    page.backend.appsJson
                )
        } catch (error) {
            page.apps = ({})
        }
    }

    function updateCount() {
        if (
            !page.apps.updates
            || page.apps.updates.count
            === undefined
        ) {
            return 0
        }

        return Number(
            page.apps.updates.count
        )
    }

    function iulinuxUpdateCount() {
        if (
            !page.apps.updates
            || page.apps.updates.iulinux_count
            === undefined
        ) {
            return 0
        }

        return Number(
            page.apps.updates.iulinux_count
        )
    }

    Component.onCompleted: {
        page.backend.refreshApps()
        page.backend.refreshFirmware()
        page.backend.refreshKernelStatus()

        page.reloadApps()
        page.reloadFirmware()
        page.reloadUpdatePolicy()
    }

    Connections {
        target:
            page.backend

        function onUpdatePolicyChanged() { page.reloadUpdatePolicy() }

        function onAppsChanged() {
            page.reloadApps()
        }


        function onFirmwareChanged() {
            page.reloadFirmware()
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
        titleText: "What's New in IULinux"
        subtitleText: "Feature announcements are separate from security and package updates."

        Controls.Label {
            Layout.fillWidth: true
            text: page.backend.featureAnnouncement
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        Components.DockMigrationControls { backend: page.backend }

        Controls.CheckBox {
            Layout.fillWidth: true
            text: "Notify me about new IULinux features"
            checked: page.backend.featureNotificationsEnabled
            onClicked: {
                page.backend.setFeatureNotificationsEnabled(checked)
                checked = Qt.binding(function() {
                    return page.backend.featureNotificationsEnabled
                })
            }
        }

        Controls.Label {
            Layout.fillWidth: true
            text: "Optional desktop announcements when you open Settings, if notifications are available. No additional background checks."
            wrapMode: Text.WordWrap
            opacity: 0.72
        }
    }

    Components.SettingsSection {
        titleText:
            "Get Apps"

        trailingText:
            page.apps.catalog_components
            ? (
                Number(
                    page.apps.catalog_components
                ).toLocaleString()
                + " available"
              )
            : "Software catalog"

        subtitleText:
            "Search trusted software from your configured repositories."

        RowLayout {
            Layout.fillWidth: true

            spacing:
                Kirigami.Units.smallSpacing

            Controls.TextField {
                id: searchField

                Layout.fillWidth: true

                placeholderText:
                    "Search apps, editors, games, tools..."

                enabled:
                    page.apps.discover_available
                    === true

                onAccepted: {
                    page.backend.searchSoftware(
                        text
                    )
                }
            }

            Controls.Button {
                text:
                    "Search"

                enabled:
                    searchField.text.trim().length > 0
                    && page.apps.discover_available
                    === true

                onClicked:
                    page.backend.searchSoftware(
                        searchField.text
                    )
            }

            Controls.Button {
                text:
                    "Browse All"

                enabled:
                    page.apps.discover_available
                    === true

                onClicked:
                    page.backend.openSoftwareCenter()
            }
        }

        Controls.Label {
            Layout.fillWidth: true

            text:
                "Browse by category"

            font.bold:
                true

            opacity:
                0.82
        }

        Flow {
            Layout.fillWidth: true

            spacing:
                Kirigami.Units.smallSpacing

            Controls.Button {
                text:
                    "Development"

                onClicked:
                    page.backend.openSoftwareCategory(
                        "Development"
                    )
            }

            Controls.Button {
                text:
                    "Graphics"

                onClicked:
                    page.backend.openSoftwareCategory(
                        "Graphics"
                    )
            }

            Controls.Button {
                text:
                    "Audio & Video"

                onClicked:
                    page.backend.openSoftwareCategory(
                        "AudioVideo"
                    )
            }

            Controls.Button {
                text:
                    "Office"

                onClicked:
                    page.backend.openSoftwareCategory(
                        "Office"
                    )
            }

            Controls.Button {
                text:
                    "Games"

                onClicked:
                    page.backend.openSoftwareCategory(
                        "Game"
                    )
            }
        }

        Components.DisclosureSection {
            titleText:
                "How software is managed"

            Components.SettingsRow {
                labelText:
                    "Catalog"

                valueText:
                    page.apps.catalog_provider
                    || "AppStream"
            }

            Components.SettingsRow {
                labelText:
                    "Transactions"

                valueText:
                    page.apps.transaction_provider
                    || "PackageKit"
            }

            Components.SettingsRow {
                labelText:
                    "Packages"

                valueText:
                    page.apps.package_provider
                    || "APT"
            }

            Components.SettingsRow {
                labelText:
                    "Authorization"

                valueText:
                    page.apps.authorization_provider
                    || "Polkit"
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "Featured"

        trailingText:
            page.apps.featured_count
            ? page.apps.featured_count
                + " picks"
            : ""

        subtitleText:
            "A few useful applications to get started. Search remains available for the full catalog."

        Rectangle {
            Layout.fillWidth: true

            visible:
                !page.apps.featured
                || page.apps.featured.length === 0

            implicitHeight:
                featuredEmptyContent.implicitHeight
                + Kirigami.Units.largeSpacing * 2

            radius: 10
            color: Kirigami.Theme.alternateBackgroundColor

            RowLayout {
                id: featuredEmptyContent

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter

                anchors.leftMargin:
                    Kirigami.Units.largeSpacing

                anchors.rightMargin:
                    Kirigami.Units.largeSpacing

                spacing: Kirigami.Units.largeSpacing

                Kirigami.Icon {
                    source: "applications-other"

                    Layout.preferredWidth:
                        Kirigami.Units.iconSizes.large

                    Layout.preferredHeight:
                        Kirigami.Units.iconSizes.large
                }

                ColumnLayout {
                    Layout.fillWidth: true

                    Controls.Label {
                        Layout.fillWidth: true

                        text:
                            page.apps.catalog_available === true
                            ? "No featured applications right now"
                            : "Application catalog unavailable"

                        font.bold: true
                        wrapMode: Text.WordWrap
                    }

                    Controls.Label {
                        Layout.fillWidth: true

                        text:
                            "You can still browse software using " +
                            "the system software center."

                        wrapMode: Text.WordWrap
                        opacity: 0.7
                    }

                    Controls.Button {
                        text: "Open Software Center"

                        enabled:
                            page.apps.discover_available === true

                        onClicked:
                            page.backend.openSoftwareCenter()
                    }
                }
            }
        }

        GridLayout {
            Layout.fillWidth: true

            columns:
                page.windowWidth >= 980
                ? 2
                : 1

            columnSpacing:
                Kirigami.Units.largeSpacing

            rowSpacing:
                Kirigami.Units.largeSpacing

            Repeater {
                model:
                    page.apps.featured
                    || []

                delegate:
                    Kirigami.AbstractCard {
                        id: appCard

                        required property var modelData

                        Layout.fillWidth: true

                        contentItem:
                            RowLayout {
                                spacing:
                                    Kirigami.Units.largeSpacing

                                Kirigami.Icon {
                                    Layout.preferredWidth:
                                        Kirigami.Units.iconSizes.large

                                    Layout.preferredHeight:
                                        Kirigami.Units.iconSizes.large

                                    source:
                                        appCard.modelData.category_icon
                                        || "applications-other"
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true

                                    spacing:
                                        Kirigami.Units.smallSpacing

                                    Controls.Label {
                                        Layout.fillWidth: true

                                        text:
                                            appCard.modelData.name
                                            || appCard.modelData.package
                                            || "Application"

                                        font.bold:
                                            true

                                        elide:
                                            Text.ElideRight
                                    }

                                    Controls.Label {
                                        Layout.fillWidth: true

                                        text:
                                            appCard.modelData.summary
                                            || "Application"

                                        wrapMode:
                                            Text.WordWrap

                                        maximumLineCount:
                                            2

                                        elide:
                                            Text.ElideRight

                                        opacity:
                                            0.68
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true

                                        Controls.Label {
                                            text:
                                                appCard.modelData.installed
                                                ? "Installed"
                                                : appCard.modelData.category_label

                                            color:
                                                appCard.modelData.installed
                                                ? Kirigami.Theme.positiveTextColor
                                                : Kirigami.Theme.textColor

                                            opacity:
                                                appCard.modelData.installed
                                                ? 1.0
                                                : 0.62
                                        }

                                        Item {
                                            Layout.fillWidth: true
                                        }

                                        Controls.Button {
                                            text:
                                                appCard.modelData.installed
                                                ? "Manage"
                                                : "Get"

                                            enabled:
                                                page.apps.discover_available
                                                === true

                                            onClicked:
                                                page.backend.openSoftwareApplication(
                                                    appCard.modelData.component_id
                                                )
                                        }
                                    }
                                }
                            }
                    }
            }
        }
    }

    Components.SettingsSection {
        titleText: "System & Kernel"
        subtitleText: "Read-only status. Boot observations do not establish bootability."
        Components.SettingsRow {
            labelText: "Running kernel"
            valueText: page.kernelReport.running_kernel || "Unknown"
        }
        Components.SettingsRow {
            labelText: "Installed kernel images"
            valueText: Array.isArray(page.kernelReport.installed_kernels)
                ? (page.kernelReport.installed_kernels.length ? page.kernelReport.installed_kernels.join(", ") : "None identified") : "Unknown"
        }
        Components.SettingsRow {
            labelText: "Restart marker"
            valueText: page.kernelReport.reboot_required === true ? "Present"
                : page.kernelReport.reboot_required === false ? "Not present" : "Unknown"
        }
        Components.SettingsRow {
            labelText: "Update Guardian"
            valueText: page.kernelReport.guardian || "Unknown"
        }
        Components.DisclosureSection {
            titleText: "Driver and boot details"
            Components.SettingsRow {
                labelText: "Loaded NVIDIA module"
                valueText: page.kernelReport.nvidia_loaded || "Not loaded or unknown"
            }
            Components.SettingsRow {
                labelText: "On-disk NVIDIA module"
                valueText: page.kernelReport.nvidia_disk || "Not established"
            }
            Controls.Label {
                Layout.fillWidth: true
                text: page.kernelReport.nvidia_status || "Driver status unknown"
                textFormat: Text.PlainText
                wrapMode: Text.WordWrap
            }
            Controls.Button {
                text: "Check Boot Integrity"
                onClicked: page.backend.openBootInspection("integrity")
            }
            Controls.Button {
                text: "View Boot Recovery Status"
                onClicked: page.backend.openBootInspection("recovery")
            }
            Controls.Label {
                Layout.fillWidth: true
                text: "Administrator-authorized terminal inspection only. No repair, removal, or reboot."
                wrapMode: Text.WordWrap
            }
        }
        Controls.Button {
            text: "Refresh Kernel Status"
            enabled: !page.backend.kernelStatusBusy
            onClicked: page.backend.refreshKernelStatus()
        }
        Controls.BusyIndicator {
            running: page.backend.kernelStatusBusy
            visible: running
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: !!page.kernelReport.error
            text: page.kernelReport.error || ""
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
        }
    }

    Components.SettingsSection {
        titleText:
            "System Updates"

        trailingText:
            !page.apps.updates || page.apps.updates.available !== true
            ? "Update status unavailable"
            : page.updateCount() === 0
            ? "No updates listed"
            : (
                page.updateCount()
                + (
                    page.updateCount()
                    === 1
                    ? " update"
                    : " updates"
                  )
              )

        subtitleText:
            "Available package updates based on the most recently refreshed repository metadata."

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
                    "Available"

                valueText:
                    page.apps.updates && page.apps.updates.available === true
                    ? String(page.updateCount()) : "Unknown"

                detailText:
                    "Package updates"
            }

            Components.StatusMetric {
                labelText:
                    "IULinux"

                valueText:
                    page.apps.updates && page.apps.updates.available === true
                    ? String(page.iulinuxUpdateCount()) : "Unknown"

                detailText:
                    "IULinux package updates"
            }

            Components.StatusMetric {
                labelText:
                    "Restart"

                valueText:
                    page.apps.reboot_required === true ? "Required"
                    : page.apps.reboot_required === false ? "Not required" : "Unknown"

                detailText:
                    "Current system state"
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Controls.Button {
                text: "Check for Updates"
                onClicked: page.backend.openGuardedSystemUpdate("check")
            }
            Controls.Button {
                text: "Install System Updates"
                onClicked: page.backend.openGuardedSystemUpdate("upgrade")
            }
            Controls.Button {
                text: "Refresh Status"
                onClicked: page.backend.refreshApps()
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: !!page.apps.updates && page.apps.updates.available === false
            text: page.apps.updates ? (page.apps.updates.error || "Update status unavailable") : ""
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            color: Kirigami.Theme.negativeTextColor
        }

        Components.SettingsRow {
            labelText: "Automatic security updates"
            valueText: page.updatePolicy.mode === "security"
                ? (page.updatePolicy.effective_matches && page.updatePolicy.scheduler_ready
                   ? "Scheduled" : "Configured, not verified")
                : page.updatePolicy.mode === "manual" && page.updatePolicy.effective_matches
                  ? "Manual installation" : page.updatePolicy.mode === "unmanaged"
                    ? "Native / unmanaged policy" : "Unavailable or externally changed"
        }

        Controls.Label {
            Layout.fillWidth: true
            text: "Native APT interval: " + (page.updatePolicy.native_periodic_install ?? "Unknown")
                + " · Scheduled APT job: " + (page.updatePolicy.transaction_active === true ? "Running"
                  : page.updatePolicy.transaction_active === false ? "Idle" : "Unknown")
            wrapMode: Text.WordWrap
        }

        Controls.Label {
            Layout.fillWidth: true
            text: "Security mode allows Ubuntu security and ESM security origins only. Installation uses native APT scheduling, AC-power and metered-connection safeguards, with no automatic reboot or package cleanup. Manual mode retains daily metadata checks. Existing administrator policies are not changed until you explicitly approve a mode."
            wrapMode: Text.WordWrap
        }

        Flow {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            Controls.Button {
                text: "Enable security updates"
                enabled: page.updatePolicy.available === true && !page.backend.updatePolicyBusy
                onClicked: page.backend.saveUpdatePolicy("security")
            }
            Controls.Button {
                text: "Manual installation"
                enabled: page.updatePolicy.available === true && !page.backend.updatePolicyBusy
                onClicked: page.backend.saveUpdatePolicy("manual")
            }
            Controls.Button {
                text: "Refresh"
                enabled: !page.backend.updatePolicyBusy
                onClicked: page.backend.refreshUpdatePolicy()
            }
            Controls.BusyIndicator { running: page.backend.updatePolicyBusy; visible: running }
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: text.length > 0
            text: page.backend.updatePolicyMessage + (page.updatePolicy.error ? "\n" + page.updatePolicy.error : "")
            wrapMode: Text.WordWrap
        }

        Controls.Label {
            Layout.fillWidth: true

            text:
                "System updates open the guarded IULinux updater for review and confirmation. Refresh status after closing it. Firmware is managed separately."

            wrapMode:
                Text.WordWrap

            opacity:
                0.62
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "Catalog components"

                valueText:
                    Number(
                        page.apps.catalog_components
                        || 0
                    ).toLocaleString()
            }

            Components.SettingsRow {
                labelText:
                    "Software Center"

                valueText:
                    page.apps.discover_available
                    ? "Available"
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Firmware service"

                valueText:
                    page.apps.firmware_tool_available
                    ? "fwupd installed"
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Update source"

                valueText:
                    "Current APT metadata"
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "Firmware"

        trailingText:
            !page.firmware.available
            ? "Unavailable"
            : (
                Number(
                    page.firmware.update_count
                    || 0
                ) > 0
                ? (
                    Number(
                        page.firmware.update_count
                    )
                    + (
                        Number(
                            page.firmware.update_count
                        ) === 1
                        ? " update"
                        : " updates"
                    )
                  )
                : page.firmwareMetadataText()
              )

        subtitleText:
            "Firmware uses fwupd and supported vendor update mechanisms. IULinux never writes firmware directly."

        RowLayout {
            Layout.fillWidth: true

            spacing:
                Kirigami.Units.largeSpacing

            Kirigami.Icon {
                Layout.preferredWidth:
                    Kirigami.Units.iconSizes.large

                Layout.preferredHeight:
                    Kirigami.Units.iconSizes.large

                source:
                    Number(
                        page.firmware.update_count
                        || 0
                    ) > 0
                    ? "system-software-update"
                    : "security-high"
            }

            ColumnLayout {
                Layout.fillWidth: true

                spacing:
                    Kirigami.Units.smallSpacing

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        !page.firmware.available
                        ? "Firmware status unavailable"
                        : (
                            Number(
                                page.firmware.update_count
                                || 0
                            ) > 0
                            ? (
                                Number(
                                    page.firmware.update_count
                                )
                                + (
                                    Number(
                                        page.firmware.update_count
                                    ) === 1
                                    ? " firmware update available"
                                    : " firmware updates available"
                                  )
                              )
                            : (
                                page.firmware.metadata_fresh
                                === true
                                ? (page.firmware.supported_device_count === 0 ? "No supported firmware update targets" : "No firmware updates available")
                                : "No updates in current metadata"
                              )
                          )

                    font.bold:
                        true
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        !page.firmware.available
                        ? "fwupd could not provide firmware status."
                        : (
                            page.firmware.lvfs_enabled
                            ? (
                                "LVFS enabled · "
                                + page.firmwareMetadataText()
                              )
                            : (
                                "LVFS unavailable · "
                                + page.firmwareMetadataText()
                              )
                          )

                    wrapMode:
                        Text.WordWrap

                    opacity:
                        0.68
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Controls.Button {
                text: "Check Status"
                enabled: !page.backend.firmwareBusy
                onClicked: page.backend.refreshFirmware()
            }
            Controls.Button {
                text: "Refresh Firmware Metadata"
                enabled: !page.backend.firmwareBusy
                onClicked: page.backend.refreshFirmwareMetadata()
            }
            Controls.BusyIndicator {
                running: page.backend.firmwareBusy
                visible: running
            }
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: text.length > 0
            text: page.firmware.refresh_result || ""
            wrapMode: Text.WordWrap
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: text.length > 0
            text: page.firmware.query_error || ""
            wrapMode: Text.WordWrap
            color: Kirigami.Theme.negativeTextColor
        }

        Repeater {
            model:
                page.firmware.updates
                || []

            delegate:
                Kirigami.AbstractCard {
                    id: firmwareCard

                    required property var modelData

                    Layout.fillWidth: true

                    contentItem:
                        ColumnLayout {
                            spacing:
                                Kirigami.Units.largeSpacing

                            RowLayout {
                                Layout.fillWidth: true

                                Kirigami.Icon {
                                    Layout.preferredWidth:
                                        Kirigami.Units.iconSizes.medium

                                    Layout.preferredHeight:
                                        Kirigami.Units.iconSizes.medium

                                    source:
                                        firmwareCard.modelData.name
                                        === "System Firmware"
                                        ? "computer"
                                        : "security-high"
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true

                                    Controls.Label {
                                        Layout.fillWidth: true

                                        text:
                                            firmwareCard.modelData.name
                                            || "Firmware"

                                        font.bold:
                                            true
                                    }

                                    Controls.Label {
                                        Layout.fillWidth: true

                                        text:
                                            (
                                                firmwareCard.modelData.installed_version
                                                || "Unknown"
                                            )
                                            + "  →  "
                                            + (
                                                firmwareCard.modelData.available_version
                                                || "Unknown"
                                            )

                                        opacity:
                                            0.74
                                    }
                                }

                                Controls.Button {
                                    text:
                                        "Review Update"

                                    enabled:
                                        !page.backend.firmwareBusy
                                        && firmwareCard.modelData.reviewable === true

                                    onClicked:
                                        page.backend.reviewFirmwareUpdate(
                                            firmwareCard.modelData.component_id
                                        )
                                }
                            }

                            Flow {
                                Layout.fillWidth: true

                                spacing:
                                    Kirigami.Units.smallSpacing

                                Controls.Label {
                                    visible:
                                        firmwareCard.modelData.require_ac
                                        === true

                                    text:
                                        "AC power required"

                                    font.bold:
                                        true
                                }

                                Controls.Label {
                                    visible:
                                        firmwareCard.modelData.needs_reboot
                                        === true

                                    text:
                                        "Restart required"

                                    font.bold:
                                        true
                                }

                                Controls.Label {
                                    visible:
                                        firmwareCard.modelData.trusted_metadata
                                        === true

                                    text:
                                        "Trusted metadata"

                                    color:
                                        Kirigami.Theme.positiveTextColor
                                }
                            }

                            Controls.Label {
                                Layout.fillWidth: true

                                visible:
                                    firmwareCard.modelData.reviewable
                                    !== true

                                text:
                                    (firmwareCard.modelData.review_blockers || []).join(" · ")
                                    || "This update is not eligible for review."

                                wrapMode:
                                    Text.WordWrap

                                color:
                                    Kirigami.Theme.neutralTextColor
                            }

                            Components.DisclosureSection {
                                titleText:
                                    "Technical details"

                                Components.SettingsRow {
                                    labelText:
                                        "Device"

                                    valueText:
                                        firmwareCard.modelData.device_id
                                        || "Unavailable"
                                }

                                Components.SettingsRow {
                                    labelText:
                                        "Vendor"

                                    valueText:
                                        firmwareCard.modelData.vendor
                                        || "Unknown"
                                }

                                Components.SettingsRow {
                                    labelText:
                                        "Protocol"

                                    valueText:
                                        firmwareCard.modelData.protocol
                                        || "Unknown"
                                }

                                Components.SettingsRow {
                                    labelText:
                                        "Remote"

                                    valueText:
                                        firmwareCard.modelData.remote_id
                                        || "Unknown"
                                }

                                Components.SettingsRow {
                                    labelText:
                                        "Metadata"

                                    valueText:
                                        firmwareCard.modelData.trusted_metadata
                                        ? "Trusted"
                                        : "Not marked trusted"
                                }

                                Components.SettingsRow {
                                    labelText:
                                        "Payload flag"

                                    valueText:
                                        firmwareCard.modelData.signed_payload
                                        ? "Signed payload"
                                        : "Not reported as signed payload"
                                }

                                Components.SettingsRow {
                                    labelText:
                                        "Device support"

                                    valueText:
                                        firmwareCard.modelData.supported
                                        ? "Supported by fwupd"
                                        : "Not marked supported"
                                }

                                Components.SettingsRow {
                                    labelText:
                                        "Download size"

                                    valueText:
                                        page.firmwareBytesText(
                                            firmwareCard.modelData.size
                                        )
                                }

                                Components.SettingsRow {
                                    labelText:
                                        "Release ID"

                                    valueText:
                                        firmwareCard.modelData.release_id
                                        || "Unavailable"
                                }
                            }
                        }
                }
        }

        Controls.Label {
            Layout.fillWidth: true

            visible:
                page.firmware.available
                === true
                && Number(
                    page.firmware.update_count
                    || 0
                ) === 0

            text:
                page.firmware.metadata_fresh
                === true
                ? (page.firmware.supported_device_count === 0 ? "No detected devices are currently supported by LVFS." : "No firmware updates are available in the current trusted metadata.")
                : "No firmware updates are listed, but metadata freshness could not be confirmed."

            wrapMode:
                Text.WordWrap

            opacity:
                0.72
        }

        Controls.Label {
            Layout.fillWidth: true

            text:
                "Firmware installation is handled by Discover and fwupd. Safety checks, authorization, firmware verification and reboot handling remain upstream-owned. Secure Boot database changes require separate native compatibility review; a listed signature does not prove bootability."

            wrapMode:
                Text.WordWrap

            opacity:
                0.64
        }

        Components.DisclosureSection {
            titleText:
                "Firmware service"

            Components.SettingsRow {
                labelText:
                    "Backend"

                valueText:
                    page.firmware.available
                    ? (
                        "fwupd "
                        + (
                            page.firmware.service_version
                            || ""
                          )
                      )
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Detected devices"

                valueText:
                    Number(
                        page.firmware.device_count
                        || 0
                    ) + ""
            }

            Components.SettingsRow {
                labelText:
                    "Supported devices"

                valueText:
                    Number(
                        page.firmware.supported_device_count
                        || 0
                    ) + ""
            }

            Components.SettingsRow {
                labelText:
                    "LVFS"

                valueText:
                    page.firmware.lvfs_enabled
                    ? "Enabled"
                    : "Disabled or unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "LVFS testing"

                valueText:
                    page.firmware.lvfs_testing_enabled
                    ? "Enabled"
                    : "Disabled"
            }

            Components.SettingsRow {
                labelText:
                    "Metadata"

                valueText:
                    page.firmwareMetadataText()
            }

            Components.SettingsRow {
                labelText: "Secure Boot (EFI variable)"
                valueText: page.firmware.secure_boot_state || "unknown"
            }

            Components.SettingsRow {
                labelText: "Pending firmware activations"
                valueText: typeof page.firmware.pending_activation_count === "number"
                    ? String(page.firmware.pending_activation_count) : "Unknown"
            }

            Components.SettingsRow {
                labelText:
                    "Install path"

                valueText:
                    "Discover → fwupd"
            }
        }
    }
}
