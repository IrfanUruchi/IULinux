import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../components" as Components

Components.SettingsPage {
    id: page
    required property var backend
    titleText: "System Health"
    subtitleText: "Read-only diagnostics for this session. No automatic repairs or hardware changes."

    readonly property var report: {
        try { return JSON.parse(backend.systemHealthJson) }
        catch (error) { return ({}) }
    }
    readonly property var checks: report.checks || []

    RowLayout {
        Layout.fillWidth: true
        Controls.Button {
            text: "Refresh Diagnostics"
            enabled: !page.backend.systemHealthBusy
            onClicked: page.backend.refreshSystemHealth()
        }
        Controls.Button {
            text: "Export JSON Report"
            enabled: !page.backend.systemHealthBusy && page.checks.length > 0
            onClicked: page.backend.exportSystemHealth()
        }
        Item { Layout.fillWidth: true }
        Controls.BusyIndicator {
            running: page.backend.systemHealthBusy
            visible: running
        }
    }
    Controls.Label {
        Layout.fillWidth: true
        text: page.backend.systemHealthMessage
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    Controls.Label {
        Layout.fillWidth: true
        visible: page.checks.length > 0
        text: "Collected: " + (page.report.collected_at || "")
        textFormat: Text.PlainText
        opacity: 0.7
    }
    Components.SettingsSection {
        titleText: "Diagnostic snapshot"
        subtitleText: "Unknown means the check could not establish a result. Cached updates may be stale."
        visible: page.checks.length > 0
        Repeater {
            model: page.checks
            delegate: RowLayout {
                required property var modelData
                Layout.fillWidth: true
                Kirigami.Icon {
                    source: modelData.state === "attention" ? "dialog-warning" : modelData.state === "ok" ? "dialog-ok" : "dialog-information"
                    Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium
                    Layout.preferredHeight: Kirigami.Units.iconSizes.smallMedium
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Controls.Label {
                        Layout.fillWidth: true
                        text: modelData.label + " — " + modelData.state
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        font.bold: true
                    }
                    Controls.Label {
                        Layout.fillWidth: true
                        text: modelData.detail
                        textFormat: Text.PlainText
                        wrapMode: Text.Wrap
                        opacity: 0.8
                    }
                }
            }
        }
    }
    Components.SettingsSection {
        titleText: "Thermal diagnostics"
        subtitleText: "Known CPU and platform sensors are included in normal snapshots. GPU and NVMe temperature reads may wake idle hardware. Reported limits are not universal safety limits; temperatures and alarms do not establish whether throttling is occurring."
        Controls.Button {
            text: "Include GPU and NVMe Temperatures"
            enabled: !page.backend.systemHealthBusy
            onClicked: page.backend.refreshActiveThermalHealth()
        }
    }
    Components.SettingsSection {
        titleText: "Local AI hardware readiness"
        subtitleText: "CPU flags, RAM, GPU drivers and accelerator device nodes are inventory only. CUDA, ROCm, Vulkan compute, OpenVINO and model execution have not been tested. GPU memory queries may wake idle devices."
        Controls.Button {
            text: "Include GPU Memory Inventory"
            enabled: !page.backend.systemHealthBusy
            onClicked: page.backend.refreshActiveAIHealth()
        }
    }
    Components.SettingsSection {
        titleText: "Report privacy and scope"
        subtitleText: "Export includes only the displayed summaries and collection time. No journal text, usernames, hostnames, device serials, IP addresses or package names are collected into the report. Review it before sharing. Storage capacity is not a disk-health test; firmware update eligibility belongs in About and Apps & Updates."
    }
}
