import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: root
    width: 1160
    height: 760
    minimumWidth: 960
    minimumHeight: 610
    visible: true
    title: "IULinux App Store"
    onClosing: function(event) {
        if (packageTransactionBackend && packageTransactionBackend.busy) {
            event.accepted = false
            transactionProgressDialog.open()
        }
    }

    property var apps: []
    property var selectedApp: ({})
    property string selectedId: ""
    property string activeCategory: ""
    property bool detailsOpen: false
    property bool installedOnly: false
    property bool installedStatusAvailable: true
    property var featuredApps: []
    property int pageOffset: 0
    property int totalApps: 0
    property var previewData: ({})
    property bool showPackageDetails: false
    property var transactionData: ({})
    property string previewPackage: ""
    property string previewAction: "install"

    function previewText() {
        const rows = root.previewData.packages || []
        return rows.map(function(item) {
            return item.package_id + "\n  " + (item.summary || "")
        }).join("\n\n")
    }


    function selectIndex(i) {
        if (i < 0 || i >= root.apps.length) {
            root.selectedId = ""
            root.selectedApp = ({})
            return
        }
        const item = root.apps[i]
        root.selectedApp = item
        root.selectedId = item.id || ""
    }

    function openDetails(i) {
        root.selectIndex(i)
        if (root.selectedId.length > 0)
            root.detailsOpen = true
    }

    function closeDetails() {
        root.detailsOpen = false
    }

    function showHome() {
        root.detailsOpen = false
        root.pageOffset = 0
        root.installedOnly = false
        root.activeCategory = ""
        searchField.text = ""
        searchDelay.stop()
        root.searchCatalog()
    }

    function showInstalled() {
        root.detailsOpen = false
        root.pageOffset = 0
        root.installedOnly = true
        root.activeCategory = ""
        searchField.text = ""
        searchDelay.stop()
        root.searchCatalog()
    }

    function openFeatured(componentId) {
        const i = root.apps.findIndex(item => item.id === componentId)
        if (i >= 0)
            root.openDetails(i)
    }

    function searchCatalog() {
        catalogBackend.search(searchField.text.trim(), root.activeCategory, root.installedOnly, root.pageOffset)
    }

    function setCategory(category) {
        root.detailsOpen = false
        root.pageOffset = 0
        root.installedOnly = false
        searchField.text = ""
        root.activeCategory = category
        searchDelay.stop()
        root.searchCatalog()
    }

    function findApp(query) {
        root.detailsOpen = false
        root.pageOffset = 0
        root.installedOnly = false
        searchField.text = query
        root.activeCategory = ""
        searchDelay.stop()
        root.searchCatalog()
    }

    Timer {
        id: searchDelay
        interval: 400
        repeat: false
        onTriggered: root.searchCatalog()
    }

    Connections {
        target: catalogBackend
        function onResultsChanged() {
            try {
                const response = JSON.parse(catalogBackend.resultsJson)
                root.apps = response.results || []
                root.totalApps = response.total_count || 0
                appGrid.positionViewAtBeginning()
                root.featuredApps = root.apps.filter(item => item.featured === true).slice(0, 3)
                root.installedStatusAvailable = response.installed_state_available !== false
                root.selectIndex(root.apps.length > 0 ? 0 : -1)
            } catch (error) {
                root.apps = []
                root.featuredApps = []
                root.totalApps = 0
                root.selectIndex(-1)
            }
        }
    }

    Connections {
        target: packagePreviewBackend
        function onPreviewChanged() {
            try {
                const data = JSON.parse(packagePreviewBackend.previewJson)
                if (data.requested_package === root.previewPackage && data.action === root.previewAction)
                    root.previewData = data
            } catch (error) {
                root.previewData = ({error: "Invalid preview response"})
            }
        }
    }

    Connections {
        target: packageTransactionBackend
        function onTransactionChanged() {
            try {
                const response = JSON.parse(packageTransactionBackend.transactionJson)
                root.transactionData = response
                if (response.kind === "done") {
                    if (response.success === true) root.detailsOpen = false
                    root.pageOffset = 0
                    root.searchCatalog()
                }
            } catch (error) {
                root.transactionData = ({kind: "done", success: false, text: "Invalid transaction response"})
            }
        }
    }

    Component.onCompleted: root.searchCatalog()

    Controls.Dialog {
        id: packagePreviewDialog
        title: root.previewAction === "remove" ? "Remove application" : "Install application"
        modal: true
        parent: Controls.Overlay.overlay
        standardButtons: Controls.Dialog.Close
        width: Math.min(root.width - 70, root.showPackageDetails ? 780 : 540)
        height: Math.min(root.height - 70, root.showPackageDetails ? 590 : 340)
        x: (parent.width - width) / 2
        y: (parent.height - height) / 2

        ColumnLayout {
            anchors.fill: parent
            spacing: 10
            Controls.Label {
                Layout.fillWidth: true
                text: (root.previewAction === "remove" ? "Remove " : "Install ") + root.previewPackage
                font.bold: true
            }
            Controls.BusyIndicator {
                Layout.alignment: Qt.AlignHCenter
                running: (packagePreviewBackend ? packagePreviewBackend.busy : false)
                visible: running
            }
            Controls.Label {
                Layout.fillWidth: true
                visible: (packagePreviewBackend ? packagePreviewBackend.busy : false)
                text: "Resolving package and calculating dependencies…"
                wrapMode: Text.WordWrap
            }
            Controls.Label {
                Layout.fillWidth: true
                visible: !(packagePreviewBackend ? packagePreviewBackend.busy : false) && !!root.previewData.error
                text: root.previewData.error || ""
                wrapMode: Text.WordWrap
            }
            Controls.Label {
                Layout.fillWidth: true
                visible: root.previewData.simulated === true && !(packagePreviewBackend ? packagePreviewBackend.busy : false)
                text: root.previewAction === "install"
                    ? ((root.previewData.additional_package_count || 0) + " additional packages are required.")
                    : ((root.previewData.package_count || 0) + " package(s) would be removed.")
                wrapMode: Text.WordWrap
            }
            Controls.Button {
                Layout.alignment: Qt.AlignLeft
                visible: root.previewData.simulated === true
                         && !(packagePreviewBackend ? packagePreviewBackend.busy : false)
                text: root.showPackageDetails ? "Hide package details" : "Show package details"
                onClicked: root.showPackageDetails = !root.showPackageDetails
            }
            Controls.ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: root.showPackageDetails && root.previewData.simulated === true
                         && !(packagePreviewBackend ? packagePreviewBackend.busy : false)
                Controls.TextArea {
                    text: root.previewText()
                    readOnly: true
                    wrapMode: Text.WrapAnywhere
                    selectByMouse: true
                }
            }
            Item { Layout.fillHeight: (packagePreviewBackend ? packagePreviewBackend.busy : false) || root.previewData.simulated !== true }
            Controls.Label {
                Layout.fillWidth: true
                text: "The plan is checked again before requesting PackageKit authorization. Download and disk sizes are not yet available."
            }
            Controls.Button {
                Layout.alignment: Qt.AlignRight
                visible: packageTransactionBackend ? packageTransactionBackend.transactionsAvailable : false
                enabled: root.previewData.simulated === true
                         && root.previewData.read_only === true
                         && root.previewData.transaction_exit_code === 1
                         && !(packagePreviewBackend ? packagePreviewBackend.busy : false)
                         && !(packageTransactionBackend ? packageTransactionBackend.busy : false)
                text: root.previewAction === "install" ? "Confirm installation" : "Confirm removal"
                icon.name: root.previewAction === "install" ? "list-add" : "edit-delete"
                onClicked: {
                    const payload = JSON.stringify(root.previewData)
                    const action = root.previewAction
                    const packageName = root.previewPackage
                    packagePreviewDialog.close()
                    root.transactionData = ({kind: "status", text: "Rechecking changes…"})
                    packageTransactionBackend.execute(action, packageName, payload)
                    transactionProgressDialog.open()
                }
            }
            Controls.Label {
                Layout.fillWidth: true
                visible: !(packageTransactionBackend ? packageTransactionBackend.transactionsAvailable : false)
                text: "Package changes require an installed IULinux desktop or isolated live test session."
                wrapMode: Text.WordWrap
                opacity: 0.7
            }
        }
    }

    Controls.Dialog {
        id: transactionProgressDialog
        modal: true
        parent: Controls.Overlay.overlay
        title: "Package operation"
        standardButtons: Controls.Dialog.NoButton
        closePolicy: Controls.Popup.NoAutoClose
        width: Math.min(root.width - 80, 570)
        x: (parent.width - width) / 2
        y: (parent.height - height) / 2
        ColumnLayout {
            anchors.fill: parent
            spacing: 12
            Controls.Label {
                Layout.fillWidth: true
                text: root.previewPackage
                font.bold: true
            }
            Controls.Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: root.transactionData.text || "Working…"
            }
            Controls.ProgressBar {
                Layout.fillWidth: true
                from: 0
                to: 100
                indeterminate: root.transactionData.kind !== "progress"
                value: root.transactionData.percentage || 0
                visible: root.transactionData.kind !== "done"
            }
            Controls.Label {
                Layout.fillWidth: true
                visible: root.transactionData.kind === "done"
                wrapMode: Text.WordWrap
                text: root.transactionData.success === true
                      ? "Package status verified. Store catalog refreshed."
                      : "Operation failed or did not complete. Verify package state before retrying."
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                Controls.Button {
                    text: "Request cancellation"
                    visible: packageTransactionBackend ? packageTransactionBackend.canCancel : false
                    enabled: visible
                    onClicked: packageTransactionBackend.requestCancel()
                }
                Controls.Button {
                    text: "Close"
                    enabled: !(packageTransactionBackend ? packageTransactionBackend.busy : false)
                    onClicked: transactionProgressDialog.close()
                }
            }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing * 2
        spacing: Kirigami.Units.largeSpacing * 2

        Rectangle {
            Layout.preferredWidth: 164
            Layout.fillHeight: true
            color: Kirigami.Theme.alternateBackgroundColor
            radius: 14

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                spacing: 6

                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.Icon {
                        source: "system-software-install"
                        Layout.preferredWidth: 32
                        Layout.preferredHeight: 32
                    }
                    Controls.Label {
                        text: "IULinux"
                        font.bold: true
                        font.pixelSize: 18
                    }
                }
                Controls.Label {
                    text: "APP STORE"
                    opacity: 0.6
                    font.pixelSize: 11
                    font.bold: true
                    Layout.topMargin: 12
                }
                Controls.Button {
                    Layout.fillWidth: true
                    text: "Explore all"
                    icon.name: "view-grid"
                    checkable: true
                    checked: !root.installedOnly && root.activeCategory === ""
                    onClicked: root.showHome()
                }
                Controls.Button {
                    Layout.fillWidth: true
                    text: "Installed"
                    icon.name: "applications-other"
                    checkable: true
                    checked: root.installedOnly
                    onClicked: root.showInstalled()
                }
                Kirigami.Separator { Layout.fillWidth: true; Layout.topMargin: 12 }
                Controls.Label {
                    text: "CATEGORIES"
                    opacity: 0.6
                    font.pixelSize: 11
                    font.bold: true
                    Layout.topMargin: 8
                }
                Repeater {
                    model: [
                        "Graphics", "AudioVideo", "Development", "Office",
                        "Game", "Education", "Network", "Utility"
                    ]
                    delegate: Controls.Button {
                        required property string modelData
                        Layout.fillWidth: true
                        text: modelData === "AudioVideo" ? "Multimedia" :
                              modelData === "Game" ? "Games" : modelData
                        flat: true
                        checkable: true
                        checked: !root.installedOnly && root.activeCategory === modelData
                        onClicked: root.setCategory(modelData)
                    }
                }
                Item { Layout.fillHeight: true }
                Kirigami.Separator { Layout.fillWidth: true }
                Controls.Label {
                    Layout.fillWidth: true
                    text: "Ubuntu application catalog"
                    wrapMode: Text.WordWrap
                    opacity: 0.65
                    font.pixelSize: 11
                }
            }
        }

        ColumnLayout {
            Layout.fillHeight: true
            Layout.fillWidth: true
            visible: !root.detailsOpen
            spacing: Kirigami.Units.largeSpacing

            RowLayout {
                Layout.fillWidth: true
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 1
                    Kirigami.Heading { text: root.installedOnly ? "Installed applications" : "Discover applications"; level: 1 }
                    Controls.Label {
                        text: root.installedOnly ? "Desktop apps installed on this system" : "Browse and manage apps from Ubuntu repositories"
                        opacity: 0.65
                    }
                }
                Controls.Label {
                    text: "UBUNTU SOFTWARE"
                    font.bold: true
                    font.pixelSize: 11
                    opacity: 0.75
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Controls.TextField {
                    id: searchField
                    Layout.fillWidth: true
                    placeholderText: "Search software, editors, games, tools…"
                    maximumLength: 120
                    onTextEdited: { root.pageOffset = 0; searchDelay.restart() }
                    onAccepted: { root.pageOffset = 0; root.searchCatalog() }
                }
                Controls.Button {
                    text: "Search"
                    icon.name: "search"
                    onClicked: { root.pageOffset = 0; root.searchCatalog() }
                }
            }

            Rectangle {
                visible: !root.installedOnly && root.activeCategory === ""
                         && searchField.text.trim().length === 0
                Layout.fillWidth: true
                Layout.preferredHeight: 124
                radius: 14
                color: Kirigami.Theme.highlightColor
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 6
                    Controls.Label {
                        text: "Find your next favorite app"
                        font.pixelSize: 20
                        font.bold: true
                        color: Kirigami.Theme.highlightedTextColor
                    }
                    Controls.Label {
                        Layout.fillWidth: true
                        text: "Discover creative, development and everyday applications."
                        color: Kirigami.Theme.highlightedTextColor
                        wrapMode: Text.WordWrap
                    }
                    RowLayout {
                        spacing: 8
                        Repeater {
                            model: root.featuredApps
                            delegate: Controls.Button {
                                id: featureButton
                                required property var modelData
                                text: featureButton.modelData.name || "Application"
                                onClicked: root.openFeatured(featureButton.modelData.id)
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Kirigami.Heading {
                    Layout.fillWidth: true
                    text: root.installedOnly ? "Installed apps" : (root.activeCategory === "" ? "Explore apps" : root.activeCategory)
                    level: 2
                }
                Controls.BusyIndicator {
                    running: catalogBackend ? catalogBackend.busy : false
                    visible: running
                    Layout.preferredWidth: 26
                    Layout.preferredHeight: 26
                }
                Controls.Label {
                    text: catalogBackend ? catalogBackend.statusText : ""
                    opacity: 0.65
                    font.pixelSize: 11
                    elide: Text.ElideRight
                    Layout.maximumWidth: 220
                }
            }

            GridView {
                id: appGrid
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                cellWidth: Math.max(220, Math.floor(width /
                    (width >= 900 ? 3 : (width >= 500 ? 2 : 1))))
                cellHeight: 141
                model: root.apps
                delegate: Controls.ItemDelegate {
                    id: appCard
                    required property int index
                    required property var modelData
                    width: appGrid.cellWidth - 10
                    height: appGrid.cellHeight - 10
                    onClicked: root.openDetails(index)
                    background: Rectangle {
                        radius: 12
                        color: Kirigami.Theme.alternateBackgroundColor
                        border.width: root.selectedId === appCard.modelData.id ? 2 : 1
                        border.color: root.selectedId === appCard.modelData.id
                            ? Kirigami.Theme.highlightColor
                            : Kirigami.Theme.disabledTextColor
                    }
                    contentItem: ColumnLayout {
                        spacing: 6
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10
                            Item {
                                Layout.preferredWidth: 46
                                Layout.preferredHeight: 46
                                Image {
                                    id: cardCachedIcon
                                    anchors.fill: parent
                                    fillMode: Image.PreserveAspectFit
                                    asynchronous: true
                                    source: (appCard.modelData.icon || "").indexOf("file:///") === 0
                                            ? appCard.modelData.icon : ""
                                    visible: status === Image.Ready
                                }
                                Kirigami.Icon {
                                    anchors.fill: parent
                                    visible: !cardCachedIcon.visible
                                    source: (appCard.modelData.icon || "").indexOf("file:///") === 0
                                            ? "applications-other"
                                            : (appCard.modelData.icon || "applications-other")
                                }
                            }
                            Controls.Label {
                                Layout.fillWidth: true
                                text: appCard.modelData.name || "Unnamed application"
                                font.bold: true
                                font.pixelSize: 15
                                elide: Text.ElideRight
                            }
                        }
                        Controls.Label {
                            Layout.fillWidth: true
                            text: appCard.modelData.summary || "No description available"
                            wrapMode: Text.WordWrap
                            elide: Text.ElideRight
                            maximumLineCount: 2
                            opacity: 0.7
                        }
                        Item { Layout.fillHeight: true }
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 6
                            Controls.Label {
                                text: appCard.modelData.installed === true
                                    ? "Installed"
                                    : (appCard.modelData.installed === false
                                        ? "Not installed" : "Status unavailable")
                                font.pixelSize: 11
                                font.bold: appCard.modelData.installed === true
                                opacity: 0.75
                            }
                            Item { Layout.fillWidth: true }
                            Controls.Label {
                                text: "Details  →"
                                font.pixelSize: 11
                                opacity: 0.75
                            }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                visible: root.totalApps > 60
                spacing: 12
                Controls.Button {
                    text: "← Previous"
                    enabled: root.pageOffset > 0 && !(catalogBackend ? catalogBackend.busy : false)
                    onClicked: {
                        root.pageOffset = Math.max(0, root.pageOffset - 60)
                        root.searchCatalog()
                    }
                }
                Item { Layout.fillWidth: true }
                Controls.Label {
                    text: "Page " + (Math.floor(root.pageOffset / 60) + 1)
                          + " of " + Math.ceil(root.totalApps / 60)
                    opacity: 0.8
                }
                Item { Layout.fillWidth: true }
                Controls.Button {
                    text: "Next →"
                    enabled: root.pageOffset + root.apps.length < root.totalApps
                             && !(catalogBackend ? catalogBackend.busy : false)
                    onClicked: {
                        root.pageOffset += 60
                        root.searchCatalog()
                    }
                }
            }
            Controls.Label {
                Layout.alignment: Qt.AlignHCenter
                visible: root.apps.length === 0 && !(catalogBackend ? catalogBackend.busy : false)
                text: root.installedOnly
                    ? (root.installedStatusAvailable ? "No installed desktop applications match this search." : "Installed status is unavailable.")
                    : "No matching desktop applications. Try a different search or category."
                opacity: 0.7
            }
        }

        Rectangle {
            visible: root.detailsOpen
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: Kirigami.Theme.alternateBackgroundColor
            radius: 14
            Controls.ScrollView {
                id: detailsScrollView
                objectName: "iulinux-appstore-details-scroll"
                anchors.fill: parent
                anchors.margins: 20
                clip: true
                contentWidth: availableWidth
                contentHeight: detailsContent.implicitHeight
                Controls.ScrollBar.horizontal.policy: Controls.ScrollBar.AlwaysOff
                Controls.ScrollBar.vertical.policy: Controls.ScrollBar.AsNeeded

                ColumnLayout {
                    id: detailsContent
                    width: Math.min(detailsScrollView.availableWidth, 720)
                    height: implicitHeight
                    x: Math.max(0, (detailsScrollView.availableWidth - width) / 2)
                    spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        Controls.Button {
                            text: "← Back to apps"
                            icon.name: "go-previous"
                            onClicked: root.closeDetails()
                        }
                        Item { Layout.fillWidth: true }
                        Controls.Label {
                            text: root.selectedApp.installed === true
                                ? "Installed"
                                : (root.selectedApp.installed === false
                                    ? "Not installed" : "Status unavailable")
                            font.bold: root.selectedApp.installed === true
                            opacity: 0.8
                        }
                        Controls.Button {
                            Layout.alignment: Qt.AlignLeft
                            visible: root.selectedApp.installed === false && !!root.selectedApp.package
                            enabled: !(packagePreviewBackend ? packagePreviewBackend.busy : false)
                            text: (packageTransactionBackend && packageTransactionBackend.transactionsAvailable) ? "Install" : "View installation plan"
                            icon.name: (packageTransactionBackend && packageTransactionBackend.transactionsAvailable) ? "list-add" : "document-preview"
                            onClicked: {
                                root.previewPackage = root.selectedApp.package
                                root.previewAction = "install"
                                root.showPackageDetails = true
                                root.previewData = ({})
                                packagePreviewBackend.previewInstall(root.previewPackage)
                                packagePreviewDialog.open()
                            }
                        }
                        Controls.Button {
                            Layout.alignment: Qt.AlignLeft
                            visible: root.selectedApp.installed === true && !!root.selectedApp.package
                            enabled: !(packagePreviewBackend ? packagePreviewBackend.busy : false)
                            text: (packageTransactionBackend && packageTransactionBackend.transactionsAvailable) ? "Remove" : "View removal plan"
                            icon.name: (packageTransactionBackend && packageTransactionBackend.transactionsAvailable) ? "edit-delete" : "document-preview"
                            onClicked: {
                                root.previewPackage = root.selectedApp.package
                                root.previewAction = "remove"
                                root.showPackageDetails = true
                                root.previewData = ({})
                                packagePreviewBackend.previewRemove(root.previewPackage)
                                packagePreviewDialog.open()
                            }
                        }
                    }
                    Item {
                        Layout.preferredWidth: 64
                        Layout.preferredHeight: 64
                        Image {
                            id: detailCachedIcon
                            anchors.fill: parent
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                            source: (root.selectedApp.icon || "").indexOf("file:///") === 0
                                    ? root.selectedApp.icon : ""
                            visible: status === Image.Ready
                        }
                        Kirigami.Icon {
                            anchors.fill: parent
                            visible: !detailCachedIcon.visible
                            source: (root.selectedApp.icon || "").indexOf("file:///") === 0
                                    ? "applications-other"
                                    : (root.selectedApp.icon || "applications-other")
                        }
                    }
                    Kirigami.Heading {
                        Layout.fillWidth: true
                        text: root.selectedApp.name || "Select an application"
                        level: 2
                        wrapMode: Text.WordWrap
                    }
                    Controls.Label {
                        Layout.fillWidth: true
                        text: root.selectedApp.summary || "Select a card to see its package details."
                        wrapMode: Text.WordWrap
                        opacity: 0.75
                    }
                    Controls.Label {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        text: root.selectedApp.description || ""
                        textFormat: Text.PlainText
                        wrapMode: Text.WordWrap
                        maximumLineCount: 8
                        elide: Text.ElideRight
                        opacity: 0.82
                    }
                    Kirigami.Separator { Layout.fillWidth: true }
                    Controls.Label { text: "PACKAGE"; opacity: 0.6; font.pixelSize: 11; font.bold: true }
                    Controls.Label {
                        Layout.fillWidth: true
                        text: root.selectedApp.package || "—"
                        wrapMode: Text.WrapAnywhere
                    }
                    Controls.Label { text: "APPLICATION ID"; opacity: 0.6; font.pixelSize: 11; font.bold: true }
                    Controls.Label {
                        Layout.fillWidth: true
                        text: root.selectedApp.id || "—"
                        wrapMode: Text.WrapAnywhere
                    }
                    Controls.Label { text: "CATEGORIES"; opacity: 0.6; font.pixelSize: 11; font.bold: true }
                    Controls.Label {
                        Layout.fillWidth: true
                        text: (root.selectedApp.categories || []).join(", ") || "Uncategorized"
                        wrapMode: Text.WordWrap
                    }
                    Controls.Label {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        text: (root.selectedApp.license || "") ? "LICENSE: " + root.selectedApp.license : ""
                        wrapMode: Text.WordWrap
                        opacity: 0.75
                    }
                    Controls.Button {
                        Layout.alignment: Qt.AlignLeft
                        visible: !!root.selectedApp.homepage
                        text: "Open application website ↗"
                        icon.name: "internet-web-browser"
                        onClicked: Qt.openUrlExternally(root.selectedApp.homepage)
                    }
                    Item { Layout.fillHeight: true }
                    Kirigami.Separator { Layout.fillWidth: true }
                    Controls.Label {
                        Layout.fillWidth: true
                        text: "Software is managed through Ubuntu’s trusted package services."
                        wrapMode: Text.WordWrap
                        opacity: 0.7
                        font.pixelSize: 11
                    }
                }
            }
        }
    }
}
