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

    property var storageDetails:
        ({})

    titleText:
        "Storage"

    subtitleText:
        "See available space, physical drives and mounted volumes."

    function reloadStorageDetails() {
        try {
            page.storageDetails =
                JSON.parse(
                    page.backend.storageDetailsJson
                )
        } catch (error) {
            page.storageDetails = ({})
        }
    }

    function gibText(value) {
        const number =
            Number(
                value
            )

        if (
            isNaN(number)
            || number < 0
        ) {
            return "Unavailable"
        }

        if (number >= 1024) {
            return (
                number / 1024
            ).toFixed(
                2
            ) + " TiB"
        }

        return number.toFixed(
            1
        ) + " GiB"
    }

    function bytesText(value) {
        const bytes =
            Number(
                value
            )

        if (
            isNaN(bytes)
            || bytes <= 0
        ) {
            return "Unknown"
        }

        const gib =
            bytes
            / 1073741824

        if (gib >= 1024) {
            return (
                gib / 1024
            ).toFixed(
                2
            ) + " TiB"
        }

        if (gib >= 10) {
            return Math.round(
                gib
            ) + " GiB"
        }

        return gib.toFixed(
            1
        ) + " GiB"
    }

    function connectionText(value) {
        if (
            value === undefined
            || value === null
            || String(value).length === 0
        ) {
            return "Internal"
        }

        const text =
            String(
                value
            ).toUpperCase()

        if (text === "NVME") {
            return "NVMe"
        }

        if (text === "USB") {
            return "USB"
        }

        if (text === "SATA") {
            return "SATA"
        }

        return text
    }

    function mountText(values) {
        if (
            !values
            || values.length === 0
        ) {
            return "Not mounted"
        }

        return values.join(
            ", "
        )
    }

    function filesystemText(volume) {
        if (
            !volume
            || !volume.filesystem
        ) {
            return "No filesystem"
        }

        let text =
            String(
                volume.filesystem
            )

        if (
            volume.filesystem_version
            && String(
                volume.filesystem_version
            ).length > 0
        ) {
            text += " "
                + volume.filesystem_version
        }

        return text
    }

    Component.onCompleted: {
        page.backend.refreshStorage()
        page.backend.refreshStorageDetails()
        page.reloadStorageDetails()
    }

    Connections {
        target:
            page.backend

        function onStorageDetailsChanged() {
            page.reloadStorageDetails()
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
            "System Storage"

        trailingText:
            page.backend.storagePercent >= 0
            ? page.backend.storagePercent + "% used"
            : "Unavailable"

        subtitleText:
            "Space available to IULinux and your files."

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
                    "Total"

                valueText:
                    page.gibText(
                        page.backend.storageTotalGiB
                    )

                detailText:
                    "System filesystem"
            }

            Components.StatusMetric {
                labelText:
                    "Used"

                valueText:
                    page.gibText(
                        page.backend.storageUsedGiB
                    )

                detailText:
                    "Files and applications"
            }

            Components.StatusMetric {
                labelText:
                    "Available"

                valueText:
                    page.gibText(
                        page.backend.storageFreeGiB
                    )

                detailText:
                    "Free space"
            }
        }

        Controls.ProgressBar {
            Layout.fillWidth: true

            from:
                0

            to:
                100

            value:
                page.backend.storagePercent >= 0
                ? Math.max(
                    0,
                    Math.min(
                        100,
                        page.backend.storagePercent
                    )
                  )
                : 0

            visible:
                page.backend.storagePercent >= 0
        }

        Controls.Label {
            Layout.fillWidth: true

            text:
                page.backend.storagePercent >= 90
                ? "Storage is getting full. Freeing some space can help keep the system comfortable to use."
                : "IULinux reports filesystem usage without changing or cleaning files automatically."

            wrapMode:
                Text.WordWrap

            opacity:
                0.62
        }
    }

    Components.SettingsSection {
        titleText:
            "Drives"

        trailingText:
            (
                page.storageDetails.drive_count
                !== undefined
            )
            ? (
                page.storageDetails.drive_count
                + (
                    page.storageDetails.drive_count
                    === 1
                    ? " drive"
                    : " drives"
                  )
              )
            : (
                page.backend.storageDriveCount
                + (
                    page.backend.storageDriveCount
                    === 1
                    ? " drive"
                    : " drives"
                  )
              )

        subtitleText:
            "Physical storage devices detected by the system."

        Controls.Label {
            Layout.fillWidth: true

            visible:
                !page.storageDetails.drives
                || page.storageDetails.drives.length === 0

            text:
                "No physical drive details are available in this environment."

            wrapMode:
                Text.WordWrap

            opacity:
                0.62
        }
    }

    Repeater {
        model:
            page.storageDetails.drives
            || []

        delegate:
            Components.SettingsSection {
                required property var modelData

                titleText:
                    modelData.display_name
                    || modelData.name
                    || "Storage device"

                trailingText:
                    modelData.kind
                    || "Drive"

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
                            "Capacity"

                        valueText:
                            page.bytesText(
                                modelData.size_bytes
                            )

                        detailText:
                            "Physical capacity"
                    }

                    Components.StatusMetric {
                        labelText:
                            "Connection"

                        valueText:
                            page.connectionText(
                                modelData.transport
                            )

                        detailText:
                            modelData.removable
                            === true
                            ? "Removable"
                            : "Storage bus"
                    }

                    Components.StatusMetric {
                        labelText:
                            "Volumes"

                        valueText:
                            Number(
                                modelData.volume_count
                                || 0
                            ) + ""

                        detailText:
                            "Partitions and logical volumes"
                    }
                }

                Components.DisclosureSection {
                    titleText:
                        "Technical details"

                    Components.SettingsRow {
                        labelText:
                            "Device"

                        valueText:
                            modelData.path
                            || "Unavailable"
                    }

                    Components.SettingsRow {
                        labelText:
                            "Vendor"

                        valueText:
                            modelData.vendor
                            || "Unavailable"
                    }

                    Components.SettingsRow {
                        labelText:
                            "Model"

                        valueText:
                            modelData.model
                            || "Unavailable"
                    }

                    Components.SettingsRow {
                        labelText:
                            "Read only"

                        valueText:
                            modelData.read_only
                            === true
                            ? "Yes"
                            : modelData.read_only
                              === false
                              ? "No"
                              : "Unavailable"
                    }

                    Components.SettingsRow {
                        labelText:
                            "Removable"

                        valueText:
                            modelData.removable
                            === true
                            ? "Yes"
                            : modelData.removable
                              === false
                              ? "No"
                              : "Unavailable"
                    }

                    Repeater {
                        model:
                            modelData.volumes
                            || []

                        delegate:
                            Components.SettingsRow {
                                required property var modelData

                                labelText:
                                    (
                                        modelData.label
                                        && modelData.label.length > 0
                                    )
                                    ? modelData.label
                                    : (
                                        modelData.path
                                        || "Volume"
                                      )

                                valueText:
                                    page.filesystemText(
                                        modelData
                                    )
                                    + " · "
                                    + page.mountText(
                                        modelData.mountpoints
                                      )
                            }
                    }
                }
            }
    }

    Components.SettingsSection {
        titleText:
            "Storage Devices"

        trailingText:
            page.storageDetails.provider
            || "Unavailable"

        subtitleText:
            "View block devices and control how removable media is mounted."

        RowLayout {
            Layout.fillWidth: true

            Controls.Button {
                text:
                    "Storage Devices"

                onClicked:
                    page.backend.openBlockDevicesConfiguration()
            }

            Controls.Button {
                text:
                    "Removable Devices"

                onClicked:
                    page.backend.openRemovableDevicesConfiguration()
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Controls.Label {
            Layout.fillWidth: true

            text:
                "Partition editing and drive-health estimates are not shown unless the required system tools provide reliable information."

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
                    "Inventory provider"

                valueText:
                    page.storageDetails.provider
                    || "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Mounted volumes"

                valueText:
                    Number(
                        page.storageDetails.mounted_volume_count
                        || 0
                    ) + ""
            }

            Components.SettingsRow {
                labelText:
                    "Removable drives"

                valueText:
                    Number(
                        page.storageDetails.removable_count
                        || 0
                    ) + ""
            }
        }
    }
}
