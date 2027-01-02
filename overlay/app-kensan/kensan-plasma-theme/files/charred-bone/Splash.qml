import QtQuick

Rectangle {
    id: root
    color: "#111314"

    property int stage: 0

    onStageChanged: {
        if (stage >= 1) {
            contentBox.opacity = 1.0
        }
    }

    Item {
        id: contentBox
        anchors.centerIn: parent
        width: 280
        height: 200
        opacity: 1.0

        Behavior on opacity {
            NumberAnimation { duration: 350; easing.type: Easing.OutCubic }
        }

        Image {
            id: logo
            anchors.top: parent.top
            anchors.horizontalCenter: parent.horizontalCenter
            width: 104
            height: 104
            sourceSize.width: 208
            sourceSize.height: 208
            source: "file:///usr/share/kensan/artwork/kensan-logo.svg"
            fillMode: Image.PreserveAspectFit
        }

        Text {
            id: titleLabel
            anchors.top: logo.bottom
            anchors.topMargin: 18
            anchors.horizontalCenter: parent.horizontalCenter
            text: "Kensan Linux"
            color: "#EAE4D8"
            font.family: "Noto Sans"
            font.pixelSize: 17
            font.weight: Font.Medium
        }

        Rectangle {
            id: track
            anchors.top: titleLabel.bottom
            anchors.topMargin: 22
            anchors.horizontalCenter: parent.horizontalCenter
            width: 220
            height: 5
            radius: 2.5
            color: "#212527"

            Rectangle {
                height: parent.height
                radius: 2.5
                color: "#3FA0A6"
                width: Math.max(24, Math.min(parent.width, (parent.width / 6.0) * Math.max(1, root.stage)))

                Behavior on width {
                    NumberAnimation { duration: 240; easing.type: Easing.OutQuad }
                }
            }
        }
    }
}
