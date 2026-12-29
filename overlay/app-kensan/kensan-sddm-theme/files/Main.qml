import QtQuick
import SddmComponents 2.0

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: config.colorBg || "#0B1417"

    property int sessionIndex: (sessionModel && sessionModel.lastIndex >= 0) ? sessionModel.lastIndex : 0
    property string errorMessage: ""
    property date currentTime: new Date()

    TextConstants { id: textConstants }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.currentTime = new Date()
    }

    Connections {
        target: sddm
        function onLoginFailed() {
            root.errorMessage = textConstants.loginFailed || "Authentication failed"
            passwordInput.text = ""
            passwordInput.forceActiveFocus()
        }
        function onLoginSucceeded() {
            root.errorMessage = ""
        }
    }

    function attemptLogin() {
        root.errorMessage = ""
        var uname = usernameInput.text.trim()
        if (uname.length === 0) {
            usernameInput.forceActiveFocus()
            return
        }
        sddm.login(uname, passwordInput.text, root.sessionIndex)
    }

    Image {
        anchors.fill: parent
        source: config.background ? ("file://" + config.background) : ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        visible: status === Image.Ready
    }

    // Top bar: Session selector & Keyboard layout indicator
    Item {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 28
        height: 40

        // Session pill (cycles available Wayland/X11 sessions on click)
        Rectangle {
            id: sessionPill
            anchors.left: parent.left
            height: 36
            width: sessionLabel.implicitWidth + 28
            radius: 10
            color: sessionMouse.containsMouse ? "#172A30" : "#111E22"
            border.color: "#172A30"
            border.width: 1

            Repeater {
                id: sessionHelper
                model: sessionModel
                Item {
                    property string sName: model.name || "Plasma (Wayland)"
                }
            }

            Text {
                id: sessionLabel
                anchors.centerIn: parent
                color: "#E6F4F5"
                font.family: "Noto Sans"
                font.pixelSize: 13
                text: {
                    if (sessionHelper.count > 0 && root.sessionIndex >= 0 && root.sessionIndex < sessionHelper.count) {
                        var item = sessionHelper.itemAt(root.sessionIndex)
                        return item ? item.sName : "Plasma (Wayland)"
                    }
                    return "Plasma (Wayland)"
                }
            }

            MouseArea {
                id: sessionMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    if (sessionHelper.count > 0) {
                        root.sessionIndex = (root.sessionIndex + 1) % sessionHelper.count
                    }
                }
            }
        }

        // Keyboard layout switcher pill (Alt+Shift or click)
        Rectangle {
            id: layoutPill
            anchors.right: parent.right
            height: 36
            width: layoutText.implicitWidth + 28
            radius: 10
            color: layoutMouse.containsMouse ? "#172A30" : "#111E22"
            border.color: "#00B8C4"
            border.width: 1
            visible: keyboard && keyboard.layouts && keyboard.layouts.length > 0

            Text {
                id: layoutText
                anchors.centerIn: parent
                color: "#1CD8E0"
                font.family: "JetBrains Mono"
                font.pixelSize: 13
                font.bold: true
                text: (keyboard && keyboard.layouts && keyboard.layouts.length > keyboard.currentLayout && keyboard.currentLayout >= 0)
                      ? keyboard.layouts[keyboard.currentLayout].shortName.toUpperCase()
                      : "US"
            }

            MouseArea {
                id: layoutMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    if (keyboard && keyboard.layouts && keyboard.layouts.length > 1) {
                        keyboard.currentLayout = (keyboard.currentLayout + 1) % keyboard.layouts.length
                    }
                }
            }
        }
    }

    // Clock & Date header above login card
    Column {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: loginCard.top
        anchors.bottomMargin: 32
        spacing: 4

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Qt.formatTime(root.currentTime, "HH:mm")
            color: "#E6F4F5"
            font.family: "Noto Sans"
            font.pixelSize: 58
            font.weight: Font.Light
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Qt.formatDate(root.currentTime, "dddd, d MMMM yyyy")
            color: "#8EA8AE"
            font.family: "Noto Sans"
            font.pixelSize: 15
        }
    }

    // Central Login Card
    Rectangle {
        id: loginCard
        width: 390
        height: 378
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 36
        radius: 18
        color: "#111E22"
        border.color: "#172A30"
        border.width: 1.5

        Column {
            anchors.fill: parent
            anchors.margins: 32
            spacing: 16

            Image {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 64
                height: 64
                sourceSize.width: 128
                sourceSize.height: 128
                source: config.logo ? ("file://" + config.logo) : ""
                fillMode: Image.PreserveAspectFit
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Kensan Linux"
                color: "#E6F4F5"
                font.family: "Noto Sans"
                font.pixelSize: 19
                font.bold: true
            }

            // Username field
            Rectangle {
                width: parent.width
                height: 42
                radius: 10
                color: "#0B1417"
                border.color: usernameInput.activeFocus ? "#00B8C4" : "#172A30"
                border.width: usernameInput.activeFocus ? 1.5 : 1

                TextInput {
                    id: usernameInput
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    verticalAlignment: TextInput.AlignVCenter
                    color: "#E6F4F5"
                    selectionColor: "#00B8C4"
                    selectedTextColor: "#0B1417"
                    font.family: "Noto Sans"
                    font.pixelSize: 14
                    clip: true
                    text: (userModel && userModel.lastUser && userModel.lastUser.length > 0) ? userModel.lastUser : "kensan"
                    KeyNavigation.tab: passwordInput
                    Keys.onReturnPressed: passwordInput.forceActiveFocus()
                    Keys.onEnterPressed: passwordInput.forceActiveFocus()
                }

                Text {
                    anchors.left: parent.left
                    anchors.leftMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    text: textConstants.userName || "Username"
                    color: "#8EA8AE"
                    font.family: "Noto Sans"
                    font.pixelSize: 14
                    visible: usernameInput.text.length === 0 && !usernameInput.activeFocus
                }
            }

            // Password field
            Rectangle {
                width: parent.width
                height: 42
                radius: 10
                color: "#0B1417"
                border.color: passwordInput.activeFocus ? "#00B8C4" : "#172A30"
                border.width: passwordInput.activeFocus ? 1.5 : 1

                TextInput {
                    id: passwordInput
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    verticalAlignment: TextInput.AlignVCenter
                    color: "#E6F4F5"
                    selectionColor: "#00B8C4"
                    selectedTextColor: "#0B1417"
                    font.family: "Noto Sans"
                    font.pixelSize: 14
                    echoMode: TextInput.Password
                    passwordCharacter: "\u2022"
                    clip: true
                    focus: true
                    KeyNavigation.tab: loginButton
                    Keys.onReturnPressed: root.attemptLogin()
                    Keys.onEnterPressed: root.attemptLogin()
                }

                Text {
                    anchors.left: parent.left
                    anchors.leftMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    text: textConstants.password || "Password"
                    color: "#8EA8AE"
                    font.family: "Noto Sans"
                    font.pixelSize: 14
                    visible: passwordInput.text.length === 0
                }
            }

            // Sign In button
            Rectangle {
                id: loginButton
                width: parent.width
                height: 42
                radius: 10
                color: loginMouse.pressed ? "#009AA4" : (loginMouse.containsMouse || activeFocus ? "#1CD8E0" : "#00B8C4")
                KeyNavigation.tab: usernameInput
                Keys.onReturnPressed: root.attemptLogin()
                Keys.onEnterPressed: root.attemptLogin()

                Text {
                    anchors.centerIn: parent
                    text: textConstants.login || "Sign In"
                    color: "#0B1417"
                    font.family: "Noto Sans"
                    font.pixelSize: 14
                    font.bold: true
                }

                MouseArea {
                    id: loginMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.attemptLogin()
                }
            }

            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: root.errorMessage
                color: "#FF6B7A"
                font.family: "Noto Sans"
                font.pixelSize: 13
                visible: root.errorMessage.length > 0
            }
        }
    }

    // Bottom bar: Hostname & Power actions
    Item {
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 28
        height: 38

        Text {
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            text: sddm.hostName ? ("kensan // " + sddm.hostName) : "Kensan Linux 0.0.3 (binsui)"
            color: "#8EA8AE"
            font.family: "JetBrains Mono"
            font.pixelSize: 12
        }

        Row {
            anchors.right: parent.right
            spacing: 12

            Rectangle {
                height: 34
                width: rebootLabel.implicitWidth + 24
                radius: 9
                color: rebootMouse.containsMouse ? "#172A30" : "#111E22"
                border.color: "#172A30"
                border.width: 1
                visible: sddm.canReboot

                Text {
                    id: rebootLabel
                    anchors.centerIn: parent
                    text: textConstants.reboot || "Reboot"
                    color: "#E6F4F5"
                    font.family: "Noto Sans"
                    font.pixelSize: 13
                }

                MouseArea {
                    id: rebootMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.reboot()
                }
            }

            Rectangle {
                height: 34
                width: powerLabel.implicitWidth + 24
                radius: 9
                color: powerMouse.containsMouse ? "#172A30" : "#111E22"
                border.color: "#172A30"
                border.width: 1
                visible: sddm.canPowerOff

                Text {
                    id: powerLabel
                    anchors.centerIn: parent
                    text: textConstants.shutdown || "Shut Down"
                    color: "#E6F4F5"
                    font.family: "Noto Sans"
                    font.pixelSize: 13
                }

                MouseArea {
                    id: powerMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: sddm.powerOff()
                }
            }
        }
    }

    Component.onCompleted: {
        if (usernameInput.text.length > 0) {
            passwordInput.forceActiveFocus()
        } else {
            usernameInput.forceActiveFocus()
        }
    }
}
