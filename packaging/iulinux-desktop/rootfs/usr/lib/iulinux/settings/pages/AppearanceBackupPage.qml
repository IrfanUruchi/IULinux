import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import "../components" as Components

Components.SettingsPage {
    id: page
    required property var backend
    titleText: "Configuration Recovery"
    subtitleText: "Local KDE appearance backups. System policies and hardware settings are excluded."
    readonly property var backups: JSON.parse(backend.appearanceBackupsJson)
    readonly property var preview: JSON.parse(backend.appearanceBackupPreviewJson)

    Components.SettingsSection {
        titleText: "Create local snapshot"
        subtitleText: "Save existing kdeglobals and breezerc in a private directory. Backups may contain personal paths or preferences; do not share them."
        Controls.Button {
            text: "Create Backup"
            onClicked: page.backend.createAppearanceBackup()
        }
    }
    Components.SettingsSection {
        titleText: "Restore one configuration file"
        subtitleText: "Close KDE System Settings and other appearance editors before restoring. Running Plasma applications may still hold old values in memory. Sign out and back in after restoring; live reload is not guaranteed."
        Controls.Button {
            text: "Refresh Backup List"
            onClicked: page.backend.refreshAppearanceBackups()
        }
        Controls.ComboBox {
            id: backup
            Layout.fillWidth: true
            model: page.backups
            onCurrentIndexChanged: page.backend.clearAppearanceBackupPreview()
        }
        Controls.ComboBox {
            id: file
            Layout.fillWidth: true
            model: ["kdeglobals", "breezerc"]
            onCurrentIndexChanged: page.backend.clearAppearanceBackupPreview()
        }
        Controls.Button {
            text: "Preview Restore"
            enabled: backup.currentIndex >= 0 && backup.currentText.length > 0
            onClicked: page.backend.previewAppearanceBackup(backup.currentText, file.currentText)
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: !!page.preview.token
            text: visible ? page.preview.file + "\nCurrent: " + (page.preview.current_bytes === null ? "Absent" : page.preview.current_bytes + " bytes") + "\nBackup: " + page.preview.backup_bytes + " bytes\n" + (page.preview.changed ? "Contents differ. Existing contents will be backed up first." : "No changes needed.") : ""
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: !!page.preview.token && page.preview.current_bytes === null
            text: "The file is currently absent. Restoring will create it; this tool cannot undo creation by deleting it."
            wrapMode: Text.Wrap
        }
        Controls.TextArea {
            Layout.fillWidth: true
            visible: !!page.preview.token && page.preview.changed
            readOnly: true
            textFormat: TextEdit.PlainText
            text: page.preview.diff || ""
            wrapMode: TextEdit.Wrap
            selectByMouse: true
        }
        Controls.Button {
            text: "Restore Selected File"
            enabled: !!page.preview.token && page.preview.changed
            onClicked: confirm.open()
        }
    }
    Controls.Label {
        Layout.fillWidth: true
        text: page.backend.appearanceBackupMessage
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    Controls.Dialog {
        id: confirm
        parent: page
        anchors.centerIn: parent
        modal: true
        title: "Restore appearance configuration?"
        standardButtons: Controls.Dialog.Ok | Controls.Dialog.Cancel
        width: Math.min(page.width - 32, 480)
        Controls.Label {
            width: parent.width
            wrapMode: Text.Wrap
            text: "Replace the selected local configuration file with the previewed backup? A recovery snapshot will be created first. Sign out and back in after restoring."
        }
        onAccepted: page.backend.restoreAppearanceBackup()
    }
}
