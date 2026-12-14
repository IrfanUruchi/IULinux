import QtQuick
import QtQuick.Window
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
    readonly property int monitoredPage: visible && visibility !== Window.Minimized
        ? currentPage : -1

    // Native KDE tools may change values while this window is inactive.
    onActiveChanged: {
        if (active && monitoredPage >= 0) systemBackend.refreshNativeSettings()
    }

    Connections {
        target: root
        function onMonitoredPageChanged() {
            systemBackend.setActivePage(root.monitoredPage)
        }
        Component.onCompleted: {
            systemBackend.setActivePage(root.monitoredPage)
        }
    }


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
        ["Graphics", "speedometer"],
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
        ["About", "help-about"],
        ["System Health", "utilities-system-monitor"],
        ["Configuration Recovery", "document-revert"]
    ]

    readonly property var navigationItems: [
        ["header", "SYSTEM", -1, ""],
        ["page", "Overview", 0, "computer"],
        ["page", "Graphics", 1, "speedometer"],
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
        ["page", "System Health", 13, "utilities-system-monitor"],
        ["page", "Configuration Recovery", 14, "document-revert"],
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
                root.width >= 900 ? 280 : 248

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

                Controls.Button {
                    Layout.fillWidth: true
                    text: "KDE System Settings"
                    icon.name: "preferences-system"
                    onClicked: systemBackend.openKdeSystemSettings()
                }

                Controls.Label {
                    Layout.fillWidth: true
                    text: "Advanced desktop configuration"
                    wrapMode: Text.WordWrap
                    opacity: 0.65
                }

                Controls.Label {
                    Layout.fillWidth: true
                    visible: systemBackend.kdeNavigationError.length > 0
                    text: systemBackend.kdeNavigationError
                    color: Kirigami.Theme.negativeTextColor
                    wrapMode: Text.Wrap
                }

                Controls.Button {
                    Layout.fillWidth: true
                    visible: systemBackend.kdeNavigationError.length > 0
                    text: "Dismiss message"
                    onClicked: systemBackend.clearKdeNavigationError()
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

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 0
                sourceComponent: Component {
                Pages.OverviewPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 1
                sourceComponent: Component {
                Pages.PerformancePage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width

                    onOpenPowerBatteryRequested:
                        root.currentPage = 3
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 2
                sourceComponent: Component {
                Pages.DisplayPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 3
                sourceComponent: Component {
                Pages.PowerBatteryPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 4
                sourceComponent: Component {
                Pages.NetworkBluetoothPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 5
                sourceComponent: Component {
                Pages.AudioPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 6
                sourceComponent: Component {
                Pages.AppearanceDesktopPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 7
                sourceComponent: Component {
                Pages.InputPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 8
                sourceComponent: Component {
                Pages.StoragePage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 9
                sourceComponent: Component {
                Pages.AppsUpdatesPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend: systemBackend
                    pagePadding: root.pagePadding
                    windowWidth: root.width
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 10
                sourceComponent: Component {
                Pages.ProfilesPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    backend:
                        systemBackend

                    pagePadding:
                        root.pagePadding
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 11
                sourceComponent: Component {
                Pages.SecurityPage {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    pagePadding: root.pagePadding

                    onOpenAppsUpdatesRequested:
                        root.currentPage = 9
                }
                }
            }

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 12
                sourceComponent: Component {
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

            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 13
                sourceComponent: Component {
                    Pages.SystemHealthPage {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        backend: systemBackend
                        pagePadding: root.pagePadding
                    }
                }
            }
            Loader {
                Layout.fillWidth: true
                Layout.fillHeight: true
                active: root.currentPage === 14
                sourceComponent: Component {
                    Pages.AppearanceBackupPage {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        backend: systemBackend
                        pagePadding: root.pagePadding
                    }
                }
            }
        }
    }
}
