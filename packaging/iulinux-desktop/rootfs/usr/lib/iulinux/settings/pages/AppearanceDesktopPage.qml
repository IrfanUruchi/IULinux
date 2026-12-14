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

    property var appearance:
        ({})

    titleText:
        "Appearance & Desktop"

    subtitleText:
        "Make IULinux feel like yours while keeping the full Plasma desktop underneath."

    function reloadAppearance() {
        try {
            page.appearance =
                JSON.parse(
                    page.backend.appearanceJson
                )
        } catch (error) {
            page.appearance = ({})
        }
    }

    function valueOrDefault(value) {
        if (
            value === undefined
            || value === null
            || String(value).length === 0
        ) {
            return "System default"
        }

        return String(value)
    }

    function themeName() {
        if (
            page.appearance
            && page.appearance.iulinux_theme
        ) {
            return "IULinux"
        }

        return page.valueOrDefault(
            page.appearance.look_and_feel
        )
    }

    function fontName() {
        const raw =
            page.appearance
            && page.appearance.font
            ? String(
                page.appearance.font
              )
            : ""

        if (!raw.length) {
            return "System default"
        }

        const parts =
            raw.split(",")

        if (parts.length >= 2) {
            return parts[0]
                + " "
                + parts[1]
        }

        return raw
    }

    Component.onCompleted: {
        page.backend.refreshAppearance()
        page.reloadAppearance()
    }

    Connections {
        target:
            page.backend

        function onAppearanceChanged() {
            page.reloadAppearance()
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
        titleText: "IULinux Dock"
        subtitleText: "Optional layout repair and recovery. No automatic panel reset."
        Components.DockMigrationControls { backend: page.backend }
    }

    Components.SettingsSection {
        titleText:
            "Appearance"

        trailingText:
            page.themeName()

        subtitleText:
            page.appearance.iulinux_theme
            ? "The IULinux visual theme is active."
            : "Customize colors, icons, fonts and the global desktop theme."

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
                    "Theme"

                valueText:
                    page.themeName()

                detailText:
                    "Global appearance"
            }

            Components.StatusMetric {
                labelText:
                    "Colors"

                valueText:
                    page.valueOrDefault(
                        page.appearance.color_scheme
                    )

                detailText:
                    "Color scheme"
            }

            Components.StatusMetric {
                labelText:
                    "Icons"

                valueText:
                    page.valueOrDefault(
                        page.appearance.icon_theme
                    )

                detailText:
                    "Icon theme"
            }

            Components.StatusMetric {
                labelText:
                    "Interface font"

                valueText:
                    page.fontName()

                detailText:
                    "Desktop text"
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
                    "Global Theme"

                onClicked:
                    page.backend.openGlobalThemeConfiguration()
            }

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Colors"

                onClicked:
                    page.backend.openColorsConfiguration()
            }

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Icons"

                onClicked:
                    page.backend.openIconsConfiguration()
            }

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Fonts"

                onClicked:
                    page.backend.openFontsConfiguration()
            }
        }

        Components.DisclosureSection {
            titleText:
                "Technical details"

            Components.SettingsRow {
                labelText:
                    "Look-and-feel package"

                valueText:
                    page.valueOrDefault(
                        page.appearance.look_and_feel
                    )
            }

            Components.SettingsRow {
                labelText:
                    "Application style"

                valueText:
                    page.valueOrDefault(
                        page.appearance.widget_style
                    )
            }

            Components.SettingsRow {
                labelText:
                    "Cursor theme"

                valueText:
                    page.valueOrDefault(
                        page.appearance.cursor_theme
                    )
            }

            Components.SettingsRow {
                labelText:
                    "Plasma style"

                valueText:
                    page.valueOrDefault(
                        page.appearance.plasma_theme
                    )
            }

            Components.SettingsRow {
                labelText:
                    "Provider"

                valueText:
                    page.valueOrDefault(
                        page.appearance.provider
                    )
            }
        }
    }

    Components.SettingsSection {
        titleText:
            "Desktop"

        trailingText:
            "Plasma"

        subtitleText:
            "Customize the wallpaper, desktop effects and window appearance."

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
                    "Wallpaper"

                valueText:
                    page.appearance.iulinux_wallpaper_available
                    ? "IULinux available"
                    : "Custom"

                detailText:
                    "Desktop background"
            }

            Components.StatusMetric {
                labelText:
                    "Desktop effects"

                valueText:
                    "Available"

                detailText:
                    "KWin compositor"
            }

            Components.StatusMetric {
                labelText:
                    "Window style"

                valueText:
                    page.valueOrDefault(
                        page.appearance.widget_style
                    )

                detailText:
                    "Application appearance"
            }
        }

        GridLayout {
            Layout.fillWidth: true

            columns:
                page.windowWidth >= 900
                ? 3
                : 1

            rowSpacing:
                Kirigami.Units.smallSpacing

            columnSpacing:
                Kirigami.Units.smallSpacing

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Wallpaper"

                onClicked:
                    page.backend.openWallpaperConfiguration()
            }

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Desktop Effects"

                onClicked:
                    page.backend.openDesktopEffectsConfiguration()
            }

            Controls.Button {
                Layout.fillWidth: true

                text:
                    "Window Style"

                onClicked:
                    page.backend.openWindowDecorationConfiguration()
            }
        }

        Controls.Label {
            Layout.fillWidth: true

            text:
                "IULinux keeps everyday appearance controls simple while Plasma's complete customization tools remain available."

            wrapMode:
                Text.WordWrap

            opacity: 0.62
        }
    }
}
