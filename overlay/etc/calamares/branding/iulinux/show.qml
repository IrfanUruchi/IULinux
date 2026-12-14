import QtQuick 2.0
import calamares.slideshow 1.0

Presentation {
    Slide {
        Rectangle {
            anchors.fill: parent
            color: "#1e2024"
        }
        Image {
            anchors.fill: parent
            anchors.margins: 24
            source: "welcome.png"
            fillMode: Image.PreserveAspectFit
            smooth: true
        }
    }
}
