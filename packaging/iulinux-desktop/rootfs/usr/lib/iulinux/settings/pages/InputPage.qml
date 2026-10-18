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

    property var inputState:
        ({})

    titleText:
        "Input"

    subtitleText:
        "Keyboard, mouse, touchpad and other ways you interact with IULinux."

    function reloadInput() {
        try {
            page.inputState =
                JSON.parse(
                    page.backend.inputJson
                )
        } catch (error) {
            page.inputState = ({})
        }
    }

    function countText(
        count,
        singular,
        plural
    ) {
        const value =
            Number(
                count || 0
            )

        return value
            + " "
            + (
                value === 1
                ? singular
                : plural
              )
    }

    function keyboardLayout() {
        const keyboard =
            page.inputState.keyboard

        if (
            !keyboard
            || !keyboard.layout
        ) {
            return "System default"
        }

        let text =
            String(
                keyboard.layout
            )

        if (
            keyboard.variant
            && String(
                keyboard.variant
            ).length > 0
        ) {
            text += " · "
                + keyboard.variant
        }

        return text
    }

    Component.onCompleted: {
        page.backend.refreshInput()
        page.reloadInput()
    }

    Connections {
        target:
            page.backend

        function onInputChanged() {
            page.reloadInput()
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
            "Keyboard"

        trailingText:
            page.keyboardLayout()

        subtitleText:
            "Choose the keyboard layout and manage shortcuts."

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
                    "Layout"

                valueText:
                    page.keyboardLayout()

                detailText:
                    "System keyboard layout"
            }

            Components.StatusMetric {
                labelText:
                    "Model"

                valueText:
                    page.inputState.keyboard
                    && page.inputState.keyboard.model
                    ? page.inputState.keyboard.model
                    : "System default"

                detailText:
                    "Keyboard model"
            }

            Components.StatusMetric {
                labelText:
                    "Keyboards"

                valueText:
                    page.countText(
                        page.inputState.keyboard_count,
                        "device",
                        "devices"
                    )

                detailText:
                    "Detected input devices"
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Controls.Button {
                text:
                    "Keyboard Settings"

                onClicked:
                    page.backend.openKeyboardConfiguration()
            }

            Controls.Button {
                text:
                    "Shortcuts"

                onClicked:
                    page.backend.openShortcutsConfiguration()
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "XKB layout"

                valueText:
                    page.inputState.keyboard
                    && page.inputState.keyboard.layout
                    ? page.inputState.keyboard.layout
                    : "Unavailable"
            }

            Components.SettingsRow {
                labelText:
                    "Variant"

                valueText:
                    page.inputState.keyboard
                    && page.inputState.keyboard.variant
                    ? page.inputState.keyboard.variant
                    : "Default"
            }

            Components.SettingsRow {
                labelText:
                    "Options"

                valueText:
                    page.inputState.keyboard
                    && page.inputState.keyboard.options
                    ? page.inputState.keyboard.options
                    : "Default"
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "Pointer & Touch"

        trailingText:
            page.countText(
                (
                    Number(
                        page.inputState.mouse_count || 0
                    )
                    + Number(
                        page.inputState.touchpad_count || 0
                    )
                    + Number(
                        page.inputState.touchscreen_count || 0
                    )
                    + Number(
                        page.inputState.tablet_count || 0
                    )
                ),
                "device",
                "devices"
            )

        subtitleText:
            "Adjust mouse, touchpad, touchscreen and tablet behavior."

        GridLayout {
            Layout.fillWidth: true

            columns:
                page.windowWidth >= 900
                ? 4
                : 2

            rowSpacing:
                Kirigami.Units.largeSpacing

            columnSpacing:
                Kirigami.Units.gridUnit * 2

            Components.StatusMetric {
                labelText:
                    "Mouse"

                valueText:
                    Number(
                        page.inputState.mouse_count || 0
                    ) + ""

                detailText:
                    "Detected devices"
            }

            Components.StatusMetric {
                labelText:
                    "Touchpad"

                valueText:
                    Number(
                        page.inputState.touchpad_count || 0
                    ) + ""

                detailText:
                    "Detected devices"
            }

            Components.StatusMetric {
                labelText:
                    "Touchscreen"

                valueText:
                    Number(
                        page.inputState.touchscreen_count || 0
                    ) + ""

                detailText:
                    "Detected devices"
            }

            Components.StatusMetric {
                labelText:
                    "Tablet"

                valueText:
                    Number(
                        page.inputState.tablet_count || 0
                    ) + ""

                detailText:
                    "Detected devices"
            }
        }

        GridLayout {
            Layout.fillWidth: true

            columns:
                page.windowWidth >= 900
                ? 4
                : 2

            rowSpacing:
                Kirigami.Units.smallSpacing

            columnSpacing:
                Kirigami.Units.smallSpacing

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Mouse"

                onClicked:
                    page.backend.openMouseConfiguration()
            }

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Touchpad"

                enabled:
                    Number(
                        page.inputState.touchpad_count || 0
                    ) > 0

                onClicked:
                    page.backend.openTouchpadConfiguration()
            }

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Touchscreen"

                enabled:
                    Number(
                        page.inputState.touchscreen_count || 0
                    ) > 0

                onClicked:
                    page.backend.openTouchscreenConfiguration()
            }

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Drawing Tablet"

                enabled:
                    Number(
                        page.inputState.tablet_count || 0
                    ) > 0

                onClicked:
                    page.backend.openTabletConfiguration()
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "Detected Input"

        trailingText:
            page.countText(
                page.inputState.device_count,
                "device",
                "devices"
            )

        subtitleText:
            "Hardware currently exposed through the Linux input subsystem."

        Repeater {
            model:
                page.inputState.devices
                || []

            delegate:
                Components.SettingsRow {
                    required property var modelData

                    labelText:
                        modelData.name
                        || "Input device"

                    valueText:
                        modelData.type
                        || "other"
                }
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "Provider"

                valueText:
                    page.inputState.provider
                    || "Linux input"
            }

            Components.SettingsRow {
                labelText:
                    "Other input devices"

                valueText:
                    Number(
                        page.inputState.other_count || 0
                    ) + ""
            }
        }
    }
}
