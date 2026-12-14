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

    readonly property var gpuHealth: {
        try {
            return JSON.parse(page.backend.graphicsHealthJson)
        } catch (error) {
            return {"probe_status": "invalid-output", "devices": []}
        }
    }

    readonly property var gpuLauncher: {
        try {
            return JSON.parse(page.backend.gpuLaunchJson)
        } catch (error) {
            return {"status": "invalid", "devices": [], "apps": [],
                    "message": "GPU launcher data is invalid."}
        }
    }

    readonly property bool graphicsModeSwitchingAvailable:
        page.backend.supportsIntegratedGraphics
        || page.backend.supportsHybridGraphics
        || page.backend.supportsDiscreteGraphics

    titleText:
        "Graphics"

    subtitleText:
        "See your graphics processors and choose which one opens an application."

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
        titleText: "Graphics processors"
        subtitleText: "Graphics hardware detected on this computer."
        trailingText: page.gpuHealth.probe_status === "ok"
                      ? String(page.gpuHealth.gpu_count) + " detected"
                      : "Checking"

        Repeater {
            model: page.gpuHealth.devices || []
            delegate: ColumnLayout {
                id: deviceSummary
                required property var modelData
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Kirigami.Heading {
                    Layout.fillWidth: true
                    level: 4
                    text: deviceSummary.modelData.nvidia_smi_device
                          ? deviceSummary.modelData.nvidia_smi_device.name
                          : (deviceSummary.modelData.vendor || "Graphics processor")
                    wrapMode: Text.WordWrap
                }
                Controls.Label {
                    Layout.fillWidth: true
                    text: "Driver: " + (deviceSummary.modelData.kernel_driver || "Unavailable")
                          + " · " + (deviceSummary.modelData.pci_address || "PCI address unknown")
                    wrapMode: Text.WordWrap
                    opacity: 0.65
                }
            }
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: page.gpuHealth.probe_status !== "ok"
            text: "Graphics details are unavailable. Open Advanced graphics details to check diagnostics."
            wrapMode: Text.WordWrap
            opacity: 0.7
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: page.gpuHealth.probe_status === "ok"
                     && (!page.gpuHealth.devices || page.gpuHealth.devices.length === 0)
            text: "No graphics processors were reported."
            wrapMode: Text.WordWrap
        }
    }


    Components.SettingsSection {
        titleText:
            "Graphics mode"

        trailingText:
            page.graphicsModeSwitchingAvailable
            ? page.backend.graphicsMode
            : "Device overview"

        subtitleText:
            page.graphicsModeSwitchingAvailable
            ? "Choose a supported graphics mode for this computer."
            : "Inspect graphics devices and application GPU capabilities."

        Components.ModeSelector {
            visible: page.graphicsModeSwitchingAvailable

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
            visible: page.graphicsModeSwitchingAvailable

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
                "System-wide graphics mode switching is not supported "
                + "on this hardware. Individual GPUs and their "
                + "capabilities are shown below."

            wrapMode:
                Text.WordWrap

            opacity: 0.62
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: page.backend.graphicsOffloadAvailable

            text:
                "Per-application GPU selection is available. "
                + "Applications can use a dedicated GPU without "
                + "changing the system-wide graphics mode."

            wrapMode: Text.WordWrap
            opacity: 0.68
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
        titleText: "Open an application"
        subtitleText: "Choose an installed app and the graphics processor to use when opening it."
        trailingText: page.gpuLauncher.status === "ok"
                      && page.gpuLauncher.devices.length > 1
                      ? "Available" : "Unavailable"

        RowLayout {
            Layout.fillWidth: true

            Controls.Label {
                Layout.fillWidth: true
                text: page.gpuLauncher.message || "GPU discovery pending."
                wrapMode: Text.WordWrap
                opacity: 0.68
            }

            Controls.Button {
                text: "Refresh graphics devices"
                onClicked: page.backend.refreshGpuLauncher()
            }
        }

        Controls.Label {
            text: "Graphics processor"
        }

        Controls.ComboBox {
            id: launchGpuChoice
            Layout.fillWidth: true
            model: page.gpuLauncher.devices || []
            textRole: "name"
            valueRole: "index"
            enabled: page.gpuLauncher.status === "ok"
                     && page.gpuLauncher.devices.length > 1
        }

        Controls.Label {
            text: "Choose an application"
        }

        Controls.TextField {
            id: gpuAppSearch
            Layout.fillWidth: true
            placeholderText: "Search installed applications..."
            enabled: (page.gpuLauncher.apps || []).length > 0
        }

        Controls.Label {
            Layout.fillWidth: true
            text: (page.gpuLauncher.apps || []).length
                  + " registered applications available"
            opacity: 0.62
        }

        Controls.ComboBox {
            id: launchAppChoice
            Layout.fillWidth: true
            model: {
                const apps = page.gpuLauncher.apps || []
                const query = gpuAppSearch.text.trim().toLowerCase()
                if (!query.length)
                    return apps
                return apps.filter(function(app) {
                    return String(app.label || "")
                           .toLowerCase().indexOf(query) >= 0
                })
            }
            textRole: "label"
            valueRole: "id"
            enabled: page.gpuLauncher.status === "ok"
                     && page.gpuLauncher.devices.length > 1
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            Controls.Button {
                text: "Open with selected GPU"
                highlighted: true
                enabled: launchGpuChoice.enabled
                         && launchAppChoice.enabled
                         && launchGpuChoice.currentIndex >= 0
                         && launchAppChoice.currentIndex >= 0
                onClicked: page.backend.launchApplicationOnGpu(
                    Number(launchGpuChoice.currentValue),
                    String(launchAppChoice.currentValue)
                )
            }
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: page.backend.gpuLaunchMessage.length > 0
            text: page.backend.gpuLaunchMessage
            wrapMode: Text.WordWrap
            opacity: 0.8
        }

        Controls.Label {
            Layout.fillWidth: true
            text: "Graphics GPU selection does not select CUDA or ROCm compute devices. Some already-running applications may reuse an existing process."
            wrapMode: Text.WordWrap
            opacity: 0.62
        }
    }

    // Read-only GPU telemetry is deliberately independent of ASUS MUX modes.
    Components.DisclosureSection {
        titleText: "Advanced graphics details"
    Components.SettingsSection {
        titleText: "Device diagnostics"
        trailingText: page.gpuHealth.probe_status === "ok"
                      ? "Read-only" : "Unavailable"
        subtitleText: "Per-device drivers, render nodes and runtime capability checks."

        RowLayout {
            Layout.fillWidth: true
            Controls.Label {
                Layout.fillWidth: true
                text: page.gpuHealth.probe_status === "ok"
                      ? (page.gpuHealth.probe_mode === "active" ? "Active diagnostic snapshot" : "Passive inventory")
                      : "Diagnostic: " + (page.gpuHealth.probe_status || "unknown")
                opacity: 0.68
            }
            Controls.Button {
                text: "Refresh inventory"
                onClicked: page.backend.refreshGpuHealth()
            }
        }

        Controls.Label {
            Layout.fillWidth: true
            visible: page.gpuHealth.probe_status !== "ok"
            text: page.gpuHealth.message || "GPU Health has not completed yet."
            wrapMode: Text.WordWrap
            opacity: 0.7
        }

        Controls.Label {
            Layout.fillWidth: true
            text: "Active checks may wake a sleeping GPU and increase power use. Automatic refresh uses passive inventory only."
            wrapMode: Text.WordWrap
        }
        Controls.Button {
            text: "Run active diagnostics"
            onClicked: page.backend.runActiveGpuDiagnostics()
        }

        Components.SettingsRow {
            labelText: "Physical GPUs"
            valueText: page.gpuHealth.probe_status === "ok"
                       ? String(page.gpuHealth.gpu_count) : "Not checked"
        }
        Components.SettingsRow {
            labelText: "Topology"
            valueText: page.gpuHealth.topology || "Not checked"
        }
        Components.SettingsRow {
            labelText: "Vulkan probe"
            valueText: page.gpuHealth.vulkan
                       ? page.gpuHealth.vulkan.probe_status : "Not checked"
        }
        Components.SettingsRow {
            labelText: "Vulkan hardware devices"
            valueText: page.gpuHealth.vulkan
                       && page.gpuHealth.vulkan.hardware_device_count !== null
                       && page.gpuHealth.vulkan.hardware_device_count !== undefined
                       ? String(page.gpuHealth.vulkan.hardware_device_count) : "Not checked"
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: page.gpuHealth.vulkan && page.gpuHealth.vulkan.per_pci_mapping_verified === false
            text: "Vulkan devices are not yet mapped to individual PCI GPUs."
            wrapMode: Text.WordWrap
            opacity: 0.62
        }

        Repeater {
            model: page.gpuHealth.devices || []
            delegate: ColumnLayout {
                id: gpuHealthDevice
                required property var modelData
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Kirigami.Heading {
                    Layout.fillWidth: true
                    level: 4
                    text: (gpuHealthDevice.modelData.vendor || "GPU") + "  ·  " + (gpuHealthDevice.modelData.pci_address || "PCI unknown")
                }
                Components.SettingsRow {
                    labelText: "GPU model"
                    visible: !!gpuHealthDevice.modelData.nvidia_smi_device
                    valueText: gpuHealthDevice.modelData.nvidia_smi_device
                               ? gpuHealthDevice.modelData.nvidia_smi_device.name
                               : "Not verified"
                }

                Components.SettingsRow {
                    labelText: "Dedicated GPU memory"
                    visible: !!gpuHealthDevice.modelData.nvidia_smi_device
                    valueText: gpuHealthDevice.modelData.nvidia_smi_device
                               ? gpuHealthDevice.modelData.nvidia_smi_device.memory_total_mib + " MiB"
                               : "Not verified"
                }

                Components.SettingsRow {
                    labelText: "Kernel driver"
                    valueText: gpuHealthDevice.modelData.kernel_driver || "Not bound"
                }
                Components.SettingsRow {
                    labelText: "Runtime power status"
                    valueText: gpuHealthDevice.modelData.runtime_pm_status || "Unknown"
                }
                Components.SettingsRow {
                    labelText: "Render nodes"
                    valueText: (gpuHealthDevice.modelData.render_nodes || []).length
                               ? gpuHealthDevice.modelData.render_nodes.join(", ") : "Unavailable"
                }
                Components.SettingsRow {
                    labelText: "Render access"
                    valueText: gpuHealthDevice.modelData.render_node_accessible ? "Accessible" : "Not confirmed"
                }
                Components.SettingsRow {
                    labelText: "NVIDIA management"
                    visible: gpuHealthDevice.modelData.vendor === "NVIDIA"
                    valueText: gpuHealthDevice.modelData.nvidia_management_verified ? "Verified" : "Not verified"
                }
                Components.SettingsRow {
                    labelText: "CUDA compute"
                    visible: gpuHealthDevice.modelData.vendor === "NVIDIA"
                    valueText: gpuHealthDevice.modelData.cuda_compute_verified ? "Verified" : "Not verified"
                }
                Components.SettingsRow {
                    labelText: "ROCm compute"
                    visible: gpuHealthDevice.modelData.vendor === "AMD"
                    valueText: gpuHealthDevice.modelData.rocm_compute_verified ? "Verified" : "Not verified"
                }
            }
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: page.gpuHealth.probe_status === "ok"
                     && (!page.gpuHealth.devices || page.gpuHealth.devices.length === 0)
            text: "No physical GPUs were reported."
            wrapMode: Text.WordWrap
        }
        Controls.Label {
            Layout.fillWidth: true
            text: "Driver detection and NVIDIA management do not prove CUDA, ROCm or AI inference works."
            wrapMode: Text.WordWrap
            opacity: 0.62
        }
    }
    }


}
