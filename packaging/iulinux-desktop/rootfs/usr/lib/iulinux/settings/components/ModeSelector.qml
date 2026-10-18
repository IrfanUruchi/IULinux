import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

RowLayout {
    id: root

    property var options: []
    property string currentValue: ""

    signal activated(string value)

    Layout.fillWidth: true

    spacing:
        Kirigami.Units.smallSpacing

    Repeater {
        model:
            root.options

        delegate: Controls.Button {
            id: optionButton

            required property var modelData

            Layout.fillWidth: true

            implicitHeight:
                Kirigami.Units.gridUnit * 3.5

            checkable: true

            checked:
                root.currentValue
                === modelData.value

            enabled:
                modelData.enabled === undefined
                ? true
                : modelData.enabled

            onClicked:
                root.activated(
                    modelData.value
                )

            contentItem: ColumnLayout {
                spacing: 1

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        optionButton.modelData.label

                    horizontalAlignment:
                        Text.AlignHCenter

                    font.weight:
                        Font.DemiBold

                    color:
                        optionButton.checked
                        ? Kirigami.Theme.highlightedTextColor
                        : Kirigami.Theme.textColor

                    opacity:
                        optionButton.enabled
                        ? 1.0
                        : 0.45
                }

                Controls.Label {
                    Layout.fillWidth: true

                    text:
                        optionButton.modelData.detail

                    horizontalAlignment:
                        Text.AlignHCenter

                    elide:
                        Text.ElideRight

                    color:
                        optionButton.checked
                        ? Kirigami.Theme.highlightedTextColor
                        : Kirigami.Theme.textColor

                    opacity:
                        optionButton.enabled
                        ? 0.68
                        : 0.35
                }
            }
        }
    }
}
