import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

RowLayout {
    id: root

    property string labelText: ""
    property string valueText: ""

    property real labelWidth:
        Kirigami.Units.gridUnit * 11

    Layout.fillWidth: true

    spacing:
        Kirigami.Units.largeSpacing

    Controls.Label {
        Layout.preferredWidth:
            root.labelWidth

        text:
            root.labelText

        opacity: 0.56
    }

    Controls.Label {
        Layout.fillWidth: true

        text:
            root.valueText

        horizontalAlignment:
            Text.AlignRight

        wrapMode:
            Text.WordWrap
    }
}
