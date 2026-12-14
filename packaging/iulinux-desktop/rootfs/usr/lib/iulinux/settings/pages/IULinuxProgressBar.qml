import QtQuick
import QtQuick.Templates as T

T.ProgressBar {
    id: bar
    implicitHeight: 10

    contentItem: Rectangle {
        implicitWidth: 200
        implicitHeight: 10
        radius: 5
        color: bar.palette.base

        Rectangle {
            width: parent.width * bar.visualPosition
            height: parent.height
            radius: parent.radius
            color: bar.palette.highlight
        }
    }
}
