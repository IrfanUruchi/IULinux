import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts

ColumnLayout {
    id: dock
    required property var backend
    Layout.fillWidth: true
    readonly property var migration: JSON.parse(backend.dockMigrationJson)
    property string previewToken: ""
    property string operation: ""

    Controls.Label {
        Layout.fillWidth: true
        text: "The guided repair updates the geometry, launcher logo and installed IULinux shortcuts of one supported panel. Existing explicitly pinned apps and other widgets stay in place."
        wrapMode: Text.WordWrap
    }
    Controls.Label {
        Layout.fillWidth: true
        text: dock.migration.message || "Check whether your current dock supports the compact layout."
        textFormat: Text.PlainText
        wrapMode: Text.WordWrap
    }
    RowLayout {
        Layout.fillWidth: true
        Controls.Button {
            text: "Check Dock"
            enabled: !dock.backend.dockMigrationBusy
            onClicked: dock.backend.refreshDockMigration()
        }
        Controls.BusyIndicator {
            running: dock.backend.dockMigrationBusy
            visible: running
        }
    }
    Controls.Button {
        Layout.fillWidth: true
        text: "Use Compact IULinux Dock"
        enabled: !!dock.migration.can_apply && !dock.backend.dockMigrationBusy
        onClicked: {
            dock.previewToken = dock.migration.token
            dock.operation = "apply"
            confirm.open()
        }
    }
    Controls.Button {
        Layout.fillWidth: true
        text: "Restore Previous Dock"
        enabled: !!dock.migration.can_restore && !dock.backend.dockMigrationBusy
        onClicked: {
            dock.previewToken = dock.migration.token
            dock.operation = "restore"
            confirm.open()
        }
    }
    Controls.Label {
        Layout.fillWidth: true
        visible: !!dock.migration.backup
        text: visible ? "Local recovery record: " + dock.migration.backup : ""
        textFormat: Text.PlainText
        wrapMode: Text.WrapAnywhere
        opacity: 0.65
    }

    Controls.Dialog {
        id: confirm
        parent: Controls.Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(parent ? parent.width - 32 : 480, 480)
        modal: true
        title: dock.operation === "restore" ? "Restore previous dock?" : "Use the compact IULinux Dock?"
        standardButtons: Controls.Dialog.Ok | Controls.Dialog.Cancel
        Controls.Label {
            width: parent.width
            text: dock.operation === "restore"
                ? "Restore the previous recorded dock settings? Later unrelated edits will not be overwritten."
                : "Your current dock settings and saved Plasma configuration will be backed up before switching. Cancel to keep your current layout.\n\n" + (dock.migration.preview || "")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
        }
        onAccepted: dock.backend.changeDockMigration(dock.operation, dock.previewToken)
    }
    Controls.Dialog {
        id: review
        parent: Controls.Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(parent ? parent.width - 32 : 480, 480)
        modal: true
        title: "Keep the compact dock?"
        ColumnLayout {
            width: parent.width
            Controls.Label {
                Layout.fillWidth: true
                text: "The new dock settings were applied. Review the geometry, logo and pinned apps. You can restore the previous settings now or later from Appearance & Desktop."
                wrapMode: Text.WordWrap
            }
            Controls.Button {
                Layout.fillWidth: true
                text: "Keep New Dock"
                onClicked: review.close()
            }
            Controls.Button {
                Layout.fillWidth: true
                text: "Restore Previous Dock"
                enabled: !!dock.migration.can_restore && !dock.backend.dockMigrationBusy
                onClicked: {
                    review.close()
                    dock.previewToken = dock.migration.token
                    dock.operation = "restore"
                    confirm.open()
                }
            }
        }
    }
    Connections {
        target: dock.backend
        function onDockMigrationFinished(action, success) {
            if (action === "apply" && success && dock.migration.can_restore)
                review.open()
        }
    }
    Component.onCompleted: backend.refreshDockMigration()
}
