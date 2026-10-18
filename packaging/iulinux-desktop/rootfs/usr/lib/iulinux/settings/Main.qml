import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "pages" as Pages

Kirigami.ApplicationWindow {
    id: root

    width: 1040
    height: 680
    minimumWidth: 760
    minimumHeight: 520

    title: "IULinux Settings"

    property int currentPage: iulinuxInitialPage

    readonly property real pagePadding:
        Kirigami.Units.gridUnit * 1.5

    function formatMinutes(value) {
        if (value < 0) {
            return "Unavailable"
        }

        const hours = Math.floor(value / 60)
        const minutes = value % 60

        if (hours === 0) {
            return minutes + " min"
        }

        if (minutes === 0) {
            return hours + " h"
        }

        return hours + " h " + minutes + " min"
    }

    function formatWh(value) {
        return value >= 0
            ? value.toFixed(1) + " Wh"
            : "Unavailable"
    }

    readonly property var sections: [
        ["Overview", "computer"],
        ["Performance & Graphics", "speedometer"],
        ["Display", "video-display"],
        ["Power & Battery", "battery"],
        ["Network & Bluetooth", "network-wireless"],
        ["Audio", "audio-volume-high"],
        ["Appearance & Desktop", "preferences-desktop-theme"],
        ["Input", "input-keyboard"],
        ["Storage", "drive-harddisk"],
        ["Apps & Updates", "system-software-update"],
        ["Developer & Profiles", "applications-development"],
        ["Security", "security-high"],
        ["About", "help-about"]
    ]

    readonly property var navigationItems: [
        ["header", "SYSTEM", -1, ""],
        ["page", "Overview", 0, "computer"],
        ["page", "Performance & Graphics", 1, "speedometer"],
        ["page", "Display", 2, "video-display"],
        ["page", "Power & Battery", 3, "battery"],

        ["header", "CONNECTIONS & DEVICES", -1, ""],
        ["page", "Network & Bluetooth", 4, "network-wireless"],
        ["page", "Audio", 5, "audio-volume-high"],
        ["page", "Input", 7, "input-keyboard"],

        ["header", "WORKSPACE", -1, ""],
        ["page", "Appearance & Desktop", 6, "preferences-desktop-theme"],
        ["page", "Storage", 8, "drive-harddisk"],
        ["page", "Apps & Updates", 9, "system-software-update"],

        ["header", "IULINUX", -1, ""],
        ["page", "Developer & Profiles", 10, "applications-development"],
        ["page", "Security", 11, "security-high"],
        ["page", "About", 12, "help-about"]
    ]

    Connections {
        target: systemBackend

        function onGraphicsRestartPrompt(mode) {
            graphicsRestartDialog.targetMode = mode
            graphicsRestartDialog.open()
        }
    }

    Controls.Dialog {
        id: graphicsRestartDialog

        property string targetMode: ""

        parent: root.contentItem
        modal: true
        focus: true

        title: "Restart required"

        width: Math.min(
            520,
            root.width - Kirigami.Units.gridUnit * 4
        )

        x: Math.round((root.width - width) / 2)
        y: Math.round((root.height - height) / 2)

        closePolicy: Controls.Popup.CloseOnEscape

        contentItem: ColumnLayout {
            spacing: Kirigami.Units.largeSpacing

            Controls.Label {
                Layout.fillWidth: true

                text:
                    "The graphics mode change to "
                    + graphicsRestartDialog.targetMode
                    + " is queued and will be applied during restart."

                wrapMode: Text.WordWrap
            }

            Controls.Label {
                Layout.fillWidth: true

                text:
                    "Restart now, or continue working and restart later."

                wrapMode: Text.WordWrap
                opacity: 0.75
            }
        }

        footer: RowLayout {
            spacing: Kirigami.Units.smallSpacing

            Item {
                Layout.fillWidth: true
            }

            Controls.Button {
                text: "Restart Later"

                onClicked:
                    graphicsRestartDialog.close()
            }

            Controls.Button {
                text: "Restart Now"
                highlighted: true

                onClicked: {
                    graphicsRestartDialog.close()
                    systemBackend.rebootSystem()
                }
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.preferredWidth:
                root.width >= 900 ? 240 : 190

            Layout.fillHeight: true

            color: Kirigami.Theme.alternateBackgroundColor

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Kirigami.Units.largeSpacing
                spacing: Kirigami.Units.smallSpacing

                RowLayout {
                    Layout.fillWidth: true
                    Layout.bottomMargin:
                        Kirigami.Units.largeSpacing

                    Kirigami.Icon {
                        source: "preferences-system"
                        implicitWidth:
                            Kirigami.Units.iconSizes.medium
                        implicitHeight:
                            Kirigami.Units.iconSizes.medium
                    }

                    Kirigami.Heading {
                        text: "IULinux"
                        level: 2
                    }
                }

                ListView {
                    id: navigation

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true
                    spacing: 2

                    model: root.navigationItems

                    delegate: Item {
                        required property var modelData
                        required property int index

                        width: ListView.view.width

                        height:
                            modelData[0] === "header"
                            ? Kirigami.Units.gridUnit * 1.8
                            : Math.max(
                                pageDelegate.implicitHeight,
                                Kirigami.Units.gridUnit * 2.35
                            )

                        Controls.Label {
                            visible:
                                modelData[0] === "header"

                            anchors.left:
                                parent.left

                            anchors.right:
                                parent.right

                            anchors.bottom:
                                parent.bottom

                            leftPadding:
                                Kirigami.Units.smallSpacing

                            bottomPadding:
                                Kirigami.Units.smallSpacing

                            text:
                                modelData[1]

                            font.capitalization:
                                Font.AllUppercase

                            font.weight:
                                Font.DemiBold

                            opacity: 0.42
                        }

                        Controls.ItemDelegate {
                            id: pageDelegate

                            visible:
                                modelData[0] === "page"

                            anchors.fill: parent

                            text:
                                modelData[1]

                            icon.name:
                                modelData[3]

                            highlighted:
                                root.currentPage
                                === modelData[2]

                            onClicked:
                                root.currentPage
                                = modelData[2]
                        }
                    }
                }
            }
        }

        Rectangle {
            width: 1
            Layout.fillHeight: true
            color: Kirigami.Theme.disabledTextColor
            opacity: 0.25
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true

            currentIndex: root.currentPage

            Pages.OverviewPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width
            }

            Pages.PerformancePage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width

                onOpenPowerBatteryRequested:
                    root.currentPage = 3
            }

            Pages.DisplayPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width
            }

            Pages.PowerBatteryPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width
            }

            Pages.NetworkBluetoothPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width
            }

            Pages.AudioPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width
            }

            Pages.AppearanceDesktopPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width
            }

            Pages.InputPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width
            }

            Pages.StoragePage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width
            }

            Pages.AppsUpdatesPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend: systemBackend
                pagePadding: root.pagePadding
                windowWidth: root.width
            }

            Pages.ProfilesPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend:
                    systemBackend

                pagePadding:
                    root.pagePadding
            }

            Pages.SecurityPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                pagePadding: root.pagePadding

                onOpenAppsUpdatesRequested:
                    root.currentPage = 9
            }

            Pages.AboutPage {
                Layout.fillWidth: true
                Layout.fillHeight: true

                backend:
                    systemBackend

                pagePadding:
                    root.pagePadding
            }
        }
    }
}
