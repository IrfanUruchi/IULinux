import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

ColumnLayout {
    id: root

    property string labelText: ""
    property string valueText: ""
    property string detailText: ""

    Layout.fillWidth: true

    spacing: 2

    Controls.Label {
        Layout.fillWidth: true

        text:
            root.labelText

        opacity: 0.56
    }

    Kirigami.Heading {
        Layout.fillWidth: true

        text:
            root.valueText

        level: 2

        elide:
            Text.ElideRight
    }

    Controls.Label {
        Layout.fillWidth: true

        visible:
            root.detailText.length > 0

        text:
            root.detailText

        elide:
            Text.ElideRight

        opacity: 0.48
    }
}
