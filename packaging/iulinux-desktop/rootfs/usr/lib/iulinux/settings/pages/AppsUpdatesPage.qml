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

        page.reloadApps()
        page.reloadFirmware()
    }

    Connections {
        target:
            page.backend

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
        titleText:
            "System Updates"

        trailingText:
            page.updateCount() === 0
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
                    page.updateCount() + ""

                detailText:
                    "Package updates"
            }

            Components.StatusMetric {
                labelText:
                    "IULinux"

                valueText:
                    page.iulinuxUpdateCount() + ""

                detailText:
                    "IULinux package updates"
            }

            Components.StatusMetric {
                labelText:
                    "Restart"

                valueText:
                    page.apps.reboot_required
                    ? "Required"
                    : "Not required"

                detailText:
                    "Current system state"
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Controls.Button {
                text:
                    "Open Software Center"

                enabled:
                    page.apps.discover_available
                    === true

                onClicked:
                    page.backend.openSoftwareCenter()
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Controls.Label {
            Layout.fillWidth: true

            text:
                "IULinux does not silently install system updates from this page."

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
                                ? "No firmware updates available"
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
                                        firmwareCard.modelData.reviewable
                                        === true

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
                                    "This update is shown for transparency, but IULinux will not offer a review action unless fwupd marks it supported, trusted and as an upgrade."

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
                ? "No firmware updates are available in the current trusted metadata."
                : "No firmware updates are listed, but metadata freshness could not be confirmed."

            wrapMode:
                Text.WordWrap

            opacity:
                0.72
        }

        Controls.Label {
            Layout.fillWidth: true

            text:
                "Firmware installation is handled by Discover and fwupd. Safety checks, authorization, firmware verification and reboot handling remain upstream-owned."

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
                labelText:
                    "Install path"

                valueText:
                    "Discover → fwupd"
            }
        }
    }
}
