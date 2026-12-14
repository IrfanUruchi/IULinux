import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import "../components" as Components

Components.SettingsPage {
    id: page

    required property var backend

    property var profiles: []
    property string selectedCategory: ""

    property var categoryDefinitions: [
        {
            "id": "engineering",
            "title": "Engineering",
            "description": "Embedded systems, FPGA and digital hardware.",
            "icon": "applications-development"
        },
        {
            "id": "software-compute",
            "title": "Software & Compute",
            "description": "AI, cloud infrastructure and mobile development.",
            "icon": "applications-science"
        },
        {
            "id": "architecture",
            "title": "Architecture & CAD",
            "description": "Technical drafting, parametric design, interiors and 3D.",
            "icon": "draw-rectangle"
        },
        {
            "id": "graphic-design",
            "title": "Graphic Design",
            "description": "Vector graphics, image editing, painting and publishing.",
            "icon": "applications-graphics"
        },
        {
            "id": "media-creation",
            "title": "Media & Creation",
            "description": "Video, media tools, photography and audio.",
            "icon": "applications-multimedia"
        },
        {
            "id": "cybersecurity",
            "title": "Cybersecurity",
            "description": "Authorized Android security research and network testing.",
            "icon": "security-high"
        },
        {
            "id": "gaming",
            "title": "Gaming",
            "description": "Games, overlays and performance tooling.",
            "icon": "applications-games"
        }
    ]

    titleText:
        "Developer & Profiles"

    subtitleText:
        "Shape IULinux around the work you do."

    function reloadProfiles() {
        try {
            page.profiles = JSON.parse(
                page.backend.profilesJson
            )
        } catch (error) {
            page.profiles = []
        }
    }

    function activeProfiles() {
        return page.profiles.filter(
            function(profile) {
                return !profile.hidden
                    || profile.installed
            }
        )
    }

    function categoryProfiles(categoryId) {
        return page.activeProfiles().filter(
            function(profile) {
                return profile.category
                    === categoryId
            }
        )
    }

    function categoryInstalledCount(categoryId) {
        return page.categoryProfiles(
            categoryId
        ).filter(
            function(profile) {
                return profile.installed
            }
        ).length
    }

    function categoryCards() {
        var result =
            page.categoryDefinitions.filter(
                function(category) {
                    return page.categoryProfiles(
                        category.id
                    ).length > 0
                }
            )

        if (
            page.categoryProfiles(
                "legacy"
            ).length > 0
        ) {
            result = result.slice()

            result.push(
                {
                    "id": "legacy",
                    "title": "Legacy Profiles",
                    "description": "Profiles retained from an earlier IULinux catalog.",
                    "icon": "view-history"
                }
            )
        }

        return result
    }

    function installedTotal() {
        return page.activeProfiles().filter(
            function(profile) {
                return profile.installed
            }
        ).length
    }

    function currentCategory() {
        var categories =
            page.categoryCards()

        for (
            var index = 0;
            index < categories.length;
            ++index
        ) {
            if (
                categories[index].id
                === page.selectedCategory
            ) {
                return categories[index]
            }
        }

        return {
            "id": "",
            "title": "",
            "description": "",
            "icon": "applications-development"
        }
    }

    function profileIcon(profileId) {
        const icons = {
            "ai": "applications-science",
            "cloud-devops": "network-server",
            "mobile-development": "phone",

            "embedded": "applications-development",
            "fpga-digital-design": "applications-development",

            "cad-2d": "draw-rectangle",
            "parametric-design": "applications-engineering",
            "interior-space-planning": "preferences-desktop-color",
            "3d-design-rendering": "applications-graphics",

            "vector-graphics": "draw-bezier-curves",
            "image-editing": "applications-graphics",
            "digital-painting": "draw-freehand",
            "publishing": "document-edit",

            "video-editing": "applications-multimedia",
            "media-tools": "applications-multimedia",
            "video-transcoding": "video-x-generic",
            "photography": "camera-photo",
            "audio-editing": "audio-x-generic",

            "gaming": "applications-games",
            "gaming-emulation": "applications-games",
            "hermes-agent": "applications-science",
            "android-security-research": "security-high",
            "penetration-testing": "network-server",
            "creative": "applications-graphics"
        }

        return icons[profileId]
            || "applications-development"
    }

    Component.onCompleted: {
        page.backend.refreshProfiles()
        page.reloadProfiles()
    }

    Connections {
        target:
            page.backend

        function onProfilesChanged() {
            page.reloadProfiles()
        }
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
        titleText:
            "Workstation Profiles"

        trailingText:
            page.installedTotal()
            + " installed"

        subtitleText:
            page.activeProfiles().length
            + " focused profiles across "
            + page.categoryCards().length
            + " work areas."

        Controls.Label {
            Layout.fillWidth: true

            text:
                "Choose a work area, then install only the tools you actually need."

            wrapMode:
                Text.WordWrap

            opacity: 0.62
        }
    }

    Components.SettingsSection {
        visible:
            page.backend.profileBusy
            || page.backend.profileMessage.length > 0

        titleText:
            page.backend.profileBusy
            ? "Updating profiles"
            : "Profile update"

        trailingText:
            page.backend.profileBusy
            ? "Working…"
            : "Complete"

        Controls.Label {
            Layout.fillWidth: true

            text:
                page.backend.profileBusy
                ? (
                    page.backend.profileOperationAction
                    === "install"
                    ? "Installing "
                      + (
                          page.profiles.find(
                              p => p.id
                                   === page.backend.profileOperationId
                          )?.name
                          || page.backend.profileOperationId
                        )
                      + "…"
                    : "Removing "
                      + (
                          page.profiles.find(
                              p => p.id
                                   === page.backend.profileOperationId
                          )?.name
                          || page.backend.profileOperationId
                        )
                      + "…"
                )
                : page.backend.profileMessage

            wrapMode:
                Text.WordWrap

            opacity:
                page.backend.profileBusy
                ? 0.68
                : 1.0
        }
    }

    ColumnLayout {
        Layout.fillWidth: true

        visible:
            page.selectedCategory.length === 0

        spacing:
            Kirigami.Units.largeSpacing

        Kirigami.Heading {
            text:
                "Choose a work area"

            level: 2
        }

        GridLayout {
            Layout.fillWidth: true

            columns:
                page.width
                >= Kirigami.Units.gridUnit * 58
                ? 2
                : 1

            columnSpacing:
                Kirigami.Units.largeSpacing

            rowSpacing:
                Kirigami.Units.largeSpacing

            Repeater {
                model:
                    page.categoryCards()

                delegate: Components.CategoryCard {
                    required property var modelData

                    categoryId:
                        modelData.id

                    titleText:
                        modelData.title

                    descriptionText:
                        modelData.description

                    iconName:
                        modelData.icon

                    profileCount:
                        page.categoryProfiles(
                            modelData.id
                        ).length

                    installedCount:
                        page.categoryInstalledCount(
                            modelData.id
                        )

                    onClicked:
                        page.selectedCategory =
                            categoryId
                }
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true

        visible:
            page.selectedCategory.length > 0

        spacing:
            Kirigami.Units.largeSpacing

        Controls.ToolButton {
            text:
                "‹ All work areas"

            flat: true

            onClicked:
                page.selectedCategory = ""
        }

        RowLayout {
            Layout.fillWidth: true

            spacing:
                Kirigami.Units.largeSpacing

            Kirigami.Icon {
                source:
                    page.currentCategory().icon

                implicitWidth:
                    Kirigami.Units.iconSizes.medium

                implicitHeight:
                    Kirigami.Units.iconSizes.medium
            }

            ColumnLayout {
                Layout.fillWidth: true

                Kirigami.Heading {
                    Layout.fillWidth: true

                    text:
                        page.currentCategory().title

                    level: 2
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        page.currentCategory().description

                    wrapMode:
                        Text.WordWrap

                    opacity: 0.62
                }
            }

            Controls.Label {
                text:
                    page.categoryInstalledCount(
                        page.selectedCategory
                    )
                    + " installed"

                color:
                    page.categoryInstalledCount(
                        page.selectedCategory
                    ) > 0
                    ? Kirigami.Theme.positiveTextColor
                    : Kirigami.Theme.textColor

                opacity:
                    page.categoryInstalledCount(
                        page.selectedCategory
                    ) > 0
                    ? 0.92
                    : 0.5
            }
        }

        Repeater {
            model:
                page.categoryProfiles(
                    page.selectedCategory
                )

            delegate: Components.ProfileCard {
                required property var modelData

                profileId:
                    modelData.id

                profileName:
                    modelData.parent === "gaming"
                    ? "↳ " + modelData.name
                    : modelData.name

                descriptionText:
                    modelData.description

                iconName:
                    page.profileIcon(
                        modelData.id
                    )

                installed:
                    modelData.installed

                busy:
                    page.backend.profileBusy

                operationActive:
                    page.backend.profileBusy
                    && page.backend.profileOperationId
                       === modelData.id

                operationAction:
                    page.backend.profileOperationAction

                tierText:
                    modelData.tier

                packageCount:
                    modelData.packageCount

                addedPackageCount:
                    modelData.addedPackageCount

                packagesText:
                    modelData.packagesText

                architecturesText:
                    modelData.architecturesText

                dynamicPackages:
                    modelData.dynamicPackages

                technicalDescription:
                    modelData.technicalDescription

                definitionChanged:
                    modelData.definitionChanged

                onInstallRequested:
                    page.backend.installProfile(
                        profileId
                    )

                onRemoveRequested: {
                    removeDialog.targetId =
                        profileId

                    removeDialog.targetName =
                        profileName

                    removeDialog.open()
                }
            }
        }
    }

    Controls.Dialog {
        id: removeDialog

        property string targetId: ""
        property string targetName: ""

        modal: true

        width:
            Kirigami.Units.gridUnit * 30

        title:
            "Remove "
            + targetName
            + "?"

        standardButtons:
            Controls.Dialog.Cancel
            | Controls.Dialog.Ok

        onAccepted:
            page.backend.removeProfile(
                targetId
            )

        contentItem: Controls.Label {
            text:
                "IULinux will remove eligible applications explicitly installed by this profile and unchanged profile files. Shared applications, dependencies and residual package configuration are retained. Review the package list before continuing."

            wrapMode:
                Text.WordWrap
        }
    }
}
