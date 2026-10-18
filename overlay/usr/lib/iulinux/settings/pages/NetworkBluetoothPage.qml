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

    property var connectivity:
        ({})

    titleText:
        "Network & Bluetooth"

    subtitleText:
        "See how this computer is connected and manage nearby devices."

    function reloadConnectivity() {
        try {
            page.connectivity =
                JSON.parse(
                    page.backend.connectivityJson
                )
        } catch (error) {
            page.connectivity = ({})
        }
    }

    function primaryNetwork() {
        return (
            page.connectivity
            && page.connectivity.primary_network
        )
        ? page.connectivity.primary_network
        : null
    }

    function bluetoothState() {
        return (
            page.connectivity
            && page.connectivity.bluetooth
        )
        ? page.connectivity.bluetooth
        : ({})
    }

    function friendlyNetworkType(value) {
        if (value === "wifi") {
            return "Wi-Fi"
        }

        if (value === "ethernet") {
            return "Ethernet"
        }

        if (value === "gsm") {
            return "Mobile"
        }

        if (value === "wireguard") {
            return "VPN"
        }

        if (value === "tun") {
            return "VPN"
        }

        if (!value) {
            return "Unavailable"
        }

        return value
    }

    function firstAddress(values) {
        if (
            !values
            || values.length === 0
        ) {
            return "Unavailable"
        }

        return values[0]
    }

    function wifiText() {
        if (
            !page.connectivity
            || !page.connectivity.wifi_available
        ) {
            return "Unavailable"
        }

        if (
            page.connectivity.wifi_enabled
            === true
        ) {
            return "On"
        }

        if (
            page.connectivity.wifi_enabled
            === false
        ) {
            return "Off"
        }

        return "Detected"
    }

    function bluetoothStatus() {
        const state =
            page.bluetoothState()

        if (!state.available) {
            return "Unavailable"
        }

        if (
            state.hard_blocked
            === true
        ) {
            return "Hardware disabled"
        }

        if (
            state.soft_blocked
            === true
        ) {
            return "Off"
        }

        if (
            state.powered
            === true
        ) {
            return "On"
        }

        if (
            state.powered
            === false
        ) {
            return "Off"
        }

        return "Detected"
    }

    Component.onCompleted: {
        page.backend.refreshConnectivity()
        page.reloadConnectivity()
    }

    Connections {
        target:
            page.backend

        function onConnectivityChanged() {
            page.reloadConnectivity()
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
            "Network"

        trailingText:
            page.primaryNetwork()
            ? "Connected"
            : "Not connected"

        subtitleText:
            page.primaryNetwork()
            ? "Connected through "
              + page.friendlyNetworkType(
                    page.primaryNetwork().type
                )
            : "No active network connection was detected."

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
                    "Connection"

                valueText:
                    page.primaryNetwork()
                    && page.primaryNetwork().connection
                    ? page.primaryNetwork().connection
                    : "Disconnected"

                detailText:
                    "Current network"
            }

            Components.StatusMetric {
                labelText:
                    "Type"

                valueText:
                    page.primaryNetwork()
                    ? page.friendlyNetworkType(
                        page.primaryNetwork().type
                      )
                    : "Unavailable"

                detailText:
                    "Connection type"
            }

            Components.StatusMetric {
                labelText:
                    "IP address"

                valueText:
                    page.primaryNetwork()
                    ? page.firstAddress(
                        page.primaryNetwork().ipv4
                      )
                    : "Unavailable"

                detailText:
                    "Primary IPv4"
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Components.SettingsRow {
                Layout.fillWidth: true

                labelText:
                    "Wi-Fi"

                valueText:
                    page.wifiText()
            }

            Controls.Button {
                text:
                    "Network Settings"

                onClicked:
                    page.backend.openNetworkConfiguration()
            }
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "Provider"

                valueText:
                    page.connectivity.network_provider
                    || "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Interface"

                valueText:
                    page.primaryNetwork()
                    ? page.primaryNetwork().interface
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "IPv4"

                valueText:
                    page.primaryNetwork()
                    ? page.firstAddress(
                        page.primaryNetwork().ipv4
                      )
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "IPv6"

                valueText:
                    page.primaryNetwork()
                    ? page.firstAddress(
                        page.primaryNetwork().ipv6
                      )
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Hardware address"

                valueText:
                    page.primaryNetwork()
                    && page.primaryNetwork().mac
                    ? page.primaryNetwork().mac
                    : "Unavailable"
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "Bluetooth"

        trailingText:
            page.bluetoothStatus()

        subtitleText:
            page.bluetoothState().connected_count > 0
            ? (
                page.bluetoothState().connected_count
                + (
                    page.bluetoothState().connected_count
                    === 1
                    ? " connected device"
                    : " connected devices"
                  )
              )
            : "Connect headphones, mice, keyboards and other nearby devices."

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
                    "Bluetooth"

                valueText:
                    page.bluetoothStatus()

                detailText:
                    "Current state"
            }

            Components.StatusMetric {
                labelText:
                    "Connected devices"

                valueText:
                    page.bluetoothState().connected_count !== undefined
                    ? page.bluetoothState().connected_count + ""
                    : "0"

                detailText:
                    "Active connections"
            }

            Components.StatusMetric {
                labelText:
                    "Controller"

                valueText:
                    page.bluetoothState().name
                    || (
                        page.bluetoothState().available
                        ? "Detected"
                        : "Unavailable"
                    )

                detailText:
                    "Bluetooth adapter"
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Controls.Label {
                Layout.fillWidth: true

                text:
                    page.bluetoothState().hard_blocked
                    === true
                    ? "Bluetooth is disabled by a hardware control."
                    : page.bluetoothState().soft_blocked
                      === true
                      ? "Bluetooth is currently turned off."
                      : "Pair and manage Bluetooth devices using the desktop service."

                wrapMode:
                    Text.WordWrap

                opacity: 0.62
            }

            Controls.Button {
                text:
                    "Bluetooth Settings"

                enabled:
                    page.bluetoothState().available
                    || page.connectivity.bluetooth_provider
                       === "BlueZ"

                onClicked:
                    page.backend.openBluetoothConfiguration()
            }
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "Provider"

                valueText:
                    page.connectivity.bluetooth_provider
                    || "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Controller address"

                valueText:
                    page.bluetoothState().controller
                    || "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Software block"

                valueText:
                    page.bluetoothState().soft_blocked
                    === true
                    ? "Blocked"
                    : page.bluetoothState().soft_blocked
                      === false
                      ? "Clear"
                      : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Hardware block"

                valueText:
                    page.bluetoothState().hard_blocked
                    === true
                    ? "Blocked"
                    : page.bluetoothState().hard_blocked
                      === false
                      ? "Clear"
                      : "Unavailable"
            }
        }
    }
}
