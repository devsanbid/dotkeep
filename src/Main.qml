import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: 940
    height: 708
    minimumWidth: 660
    minimumHeight: 540
    visible: true
    title: "Dotkeep"
    color: theme.background
    Material.theme: theme.light ? Material.Light : Material.Dark
    Material.accent: theme.accent
    Material.background: theme.background
    Material.foreground: theme.foreground
    readonly property bool rtl: Qt.application.layoutDirection === Qt.RightToLeft
    readonly property var dataView: backend.desktop
    readonly property int base: Math.max(14, theme.textSize)
    readonly property color secondary: Qt.tint(theme.background, Qt.alpha(theme.foreground, 0.72))
    readonly property color panel: Qt.tint(theme.background, Qt.alpha(theme.foreground, 0.065))
    readonly property color line: Qt.tint(theme.background, Qt.alpha(theme.foreground, 0.16))
    readonly property bool ready: !backend.busy && !dialog.visible && !help.visible
    property string problem: ""
    property string task: ""
    property string phase: ""
    property string details: ""
    property string snapshot: ""
    property bool failed: false
    property bool missing: false
    readonly property var transfer: backend.progress
    readonly property bool sending: phase === "running" && transfer.stage === "upload"
    readonly property bool confirming: phase === "running" && transfer.stage === "confirm"
    readonly property real fraction: transfer.total ? Math.min(0.99, (transfer.sent || 0) / transfer.total) : 0

    function sizeLabel(bytes: real): string {
        const units = ["B", "KiB", "MiB", "GiB", "TiB"]
        let unit = 0
        while (bytes >= 1024 && unit < units.length - 1) {
            bytes /= 1024
            ++unit
        }
        return bytes.toLocaleString(Qt.locale(), "f", unit === 0 ? 0 : 2) + " " + units[unit]
    }
    function stageTitle(stage: string): string {
        switch (stage) {
        case "connect": return qsTr("Checking GitHub repository…")
        case "collect": return qsTr("Collecting dotfiles and app inventory…")
        case "encrypt": return qsTr("Encrypting snapshot…")
        case "verify": return qsTr("Verifying snapshot…")
        case "prepare": return qsTr("Preparing Git upload…")
        case "upload": return qsTr("Uploading to GitHub")
        case "confirm": return qsTr("Waiting for GitHub to confirm the push…")
        default: return qsTr("Working… Large backups can take several minutes.")
        }
    }

    function show(name: string) {
        task = name
        phase = "setup"
        failed = false
        details = ""
        snapshot = ""
        repo.text = dataView.repo || ""
        github.checked = true
        extra.checked = false
        key.clear()
        reveal.checked = false
        dialog.open()
    }
    function start() {
        if (phase === "apps") {
            if (backend.install()) dialog.close()
            else { failed = true; details = qsTr("Could not open xdg-terminal-exec.") }
            return
        }
        let command = phase === "preview" ? "apply" : task
        phase = "running"
        backend.run(command, github.checked ? repo.text.trim() : "", extra.checked, key.text.trim(), snapshot)
        key.clear()
    }
    Connections {
        target: backend
        function onFinished(action: string, result: var, error: string) {
            if (action === "status") {
                win.problem = error
                return
            }
            win.failed = error.length > 0
            win.phase = win.failed ? "setup" : "done"
            win.details = error || result.message || ""
            if (action === "backup" && github.checked && win.failed) extra.checked = false
            if (action === "backup" && !win.failed && result.sent)
                win.details = qsTr("%1 uploaded").arg(win.sizeLabel(result.sent)) + "\n" + win.details
            if (!win.failed && action === "preview") {
                win.snapshot = result.id
                win.phase = "preview"
                win.details += "\n\n" + result.paths.join("\n")
                if (result.skipped.length) win.details += "\n\n" + qsTr("Skipped") + "\n" + result.skipped.join("\n")
            } else if (!win.failed && action === "apps") {
                win.phase = "apps"
                let p = result.plan
                win.missing = (p.native.length + p.foreign.length + p.flatpak.length > 0 || !!p.shell)
                win.details += "\n\n" + (win.missing ? qsTr("Missing packages") : qsTr("All selected apps are installed."))
                if (p.native.length) win.details += "\nPacman · " + p.native.join("  ")
                if (p.foreign.length) win.details += "\n" + qsTr("Foreign / AUR") + " · " + p.foreign.join("  ")
                if (p.flatpak.length) win.details += "\nFlatpak · " + p.flatpak.join("  ")
                if (p.shell) win.details += "\n" + qsTr("Login shell") + " · " + p.shell
                win.details += "\n\n" + qsTr("Saved inventory") + "\n" + (extra.checked ? result.apps.explicit : result.apps.workflow).join("  ")
                if (extra.checked) win.details += "\n" + result.apps.flatpak.join("\n")
            } else if (!win.failed && action === "backup" && result.skipped.length) {
                win.details += "\n" + qsTr("Skipped") + "\n" + result.skipped.join("\n")
            }
            backend.refresh()
        }
    }

    Shortcut { sequence: "Space"; enabled: win.ready; onActivated: win.show("backup") }
    Shortcut { sequence: "A"; enabled: win.ready; onActivated: win.show("preview") }
    Shortcut { sequence: "I"; enabled: win.ready; onActivated: win.show("apps") }
    Shortcut { sequence: "K"; enabled: win.ready; onActivated: win.show("key") }
    Shortcut { sequence: "R"; enabled: win.ready; onActivated: backend.refresh() }
    Shortcut { sequence: "?"; enabled: !dialog.visible; onActivated: help.visible ? help.close() : help.open() }
    Shortcut { sequence: "Q"; enabled: win.ready; onActivated: win.close() }
    onClosing: close => { close.accepted = !backend.busy }

    component Copy: Label {
        color: theme.foreground
        font.pixelSize: win.base
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }
    component Note: Copy {
        color: win.secondary
        font.pixelSize: win.base - 1
    }
    component Rule: Rectangle {
        Layout.fillWidth: true
        implicitHeight: 1
        color: win.line
    }
    component Command: Button {
        id: control
        property bool primary: false
        implicitHeight: 48
        implicitWidth: Math.max(48, contentItem.implicitWidth + 52)
        horizontalPadding: 12
        topInset: 0
        bottomInset: 0
        Material.roundedScale: theme.radius
        hoverEnabled: true
        font.pixelSize: win.base
        font.weight: Font.DemiBold
        opacity: enabled ? 1 : 0.45
        background: Rectangle {
            radius: theme.radius
            color: control.primary ? (control.hovered ? Qt.lighter(theme.accent, 1.13) : theme.accent)
                                   : control.hovered ? Qt.alpha(theme.accent, 0.15) : win.panel
            border.color: control.visualFocus || control.hovered ? theme.accent : control.primary ? "transparent" : win.line
            border.width: control.visualFocus ? 2 : 1
        }
        contentItem: Copy {
            text: control.text
            font: control.font
            color: control.primary ? theme.accentForeground : theme.foreground
            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignHCenter
        }
    }
    component Field: TextField {
        Layout.fillWidth: true
        font.pixelSize: win.base
        Material.roundedScale: theme.radius
        selectByMouse: true
    }
    component Caption: Copy {
        font.pixelSize: win.base - 3
        font.letterSpacing: 1.8
        font.weight: Font.Bold
        color: theme.accent
    }
    component Detail: RowLayout {
        property string label
        property string description
        property string value
        Layout.fillWidth: true
        Layout.preferredHeight: 52
        spacing: 18
        Copy { Layout.preferredWidth: win.width < 780 ? 134 : 165; text: parent.label; font.weight: Font.DemiBold }
        Note { Layout.fillWidth: true; text: parent.description }
        Copy { text: parent.value; color: theme.accent; font.family: "monospace"; font.pixelSize: win.base - 2 }
    }

    ScrollView {
        id: scroll
        anchors.fill: parent
        contentWidth: availableWidth
        clip: true
        LayoutMirroring.enabled: win.rtl
        LayoutMirroring.childrenInherit: true
        ColumnLayout {
            width: scroll.availableWidth - 64
            x: 32
            spacing: 0
            RowLayout {
                Layout.preferredHeight: 90
                spacing: 14
                Image { source: "qrc:/dotkeep.svg"; sourceSize: Qt.size(44,44) }
                Copy { text: "Dotkeep"; font.pixelSize: win.base + 10; font.weight: Font.Bold }
                Note { Layout.fillWidth: true; text: win.dataView.version ? "Omarchy " + win.dataView.version : "Omarchy" }
                Command { text: qsTr("Recovery key"); onClicked: win.show("key"); enabled: !backend.busy }
                Command { text: "?"; Accessible.name: qsTr("Shortcuts"); onClicked: help.open() }
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 196
                color: win.panel
                clip: true
                radius: theme.radius
                Image {
                    id: wallpaper
                    anchors.fill: parent
                    source: win.dataView.image || ""
                    sourceSize.width: 1440
                    asynchronous: true
                    fillMode: Image.PreserveAspectCrop
                    visible: status === Image.Ready
                }
                Canvas {
                    id: sketch
                    anchors.fill: parent
                    visible: !wallpaper.visible
                    property color ink: theme.accent
                    onInkChanged: requestPaint()
                    onPaint: {
                        let ctx = getContext("2d")
                        ctx.reset()
                        ctx.strokeStyle = ink
                        ctx.globalAlpha = 0.5
                        for (let i = 0; i < 32; ++i) {
                            ctx.beginPath()
                            ctx.moveTo(0, height)
                            ctx.bezierCurveTo(width * 0.6, i * 12, width * 0.7, -i * 8, width + 12, 40 + i * 7)
                            ctx.stroke()
                        }
                    }
                }
                Rectangle {
                    anchors.fill: parent
                    rotation: win.rtl ? 180 : 0
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: win.panel }
                        GradientStop { position: 0.4; color: Qt.alpha(win.panel, 0.95) }
                        GradientStop { position: 0.92; color: Qt.alpha(win.panel, 0.05) }
                    }
                }
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 26
                    spacing: 6
                    Caption { text: qsTr("CURRENT DESKTOP") }
                    Copy {
                        Layout.fillWidth: true
                        text: (win.dataView.theme || "Omarchy").replace(/-/g, " ")
                        font.capitalization: Font.Capitalize
                        font.pixelSize: win.base + 19
                        font.weight: Font.Bold
                    }
                    Note {
                        Layout.fillWidth: true
                        text: qsTr("%1 themes   /   %2 plugins   /   %3 stickers").arg(win.dataView.themes || 0).arg(win.dataView.plugins || 0).arg(win.dataView.stickers || 0)
                    }
                    RowLayout {
                        Layout.topMargin: 10
                        spacing: 6
                        Repeater {
                            model: ["red", "orange", "yellow", "green", "cyan", "blue", "magenta"]
                            delegate: Rectangle {
                                required property string modelData
                                implicitWidth: 26
                                implicitHeight: 10
                                radius: Math.min(theme.radius, 3)
                                color: theme.colors[modelData]
                            }
                        }
                    }
                }
            }
            Detail {
                Layout.topMargin: 16
                label: qsTr("Appearance")
                description: qsTr("Wallpaper, cursors, icons, fonts and bar")
                value: String(win.dataView.prefs?.["cursor-theme"] || "").split("'").join("").replace("-cursors","")
            }
            Rule {}
            Detail {
                label: qsTr("Terminal")
                description: qsTr("Shell modules, prompt and FastFetch")
                value: [win.dataView.terminal, win.dataView.shell, win.dataView.components?.includes(".config/tmux") ? "tmux" : ""].filter(Boolean).join(" · ")
            }
            Rule {}
            Detail {
                label: qsTr("Workflow")
                description: qsTr("Hyprland, shortcuts, Neovim and editor settings")
                value: qsTr("%1 packages").arg((win.dataView.packages || 0) + (win.dataView.flatpaks || 0))
            }
            Rule {}
            RowLayout {
                Layout.topMargin: 24
                Layout.bottomMargin: 22
                spacing: 14
                Command { objectName: "backupButton"; Layout.fillWidth: true; Layout.preferredWidth: 1; text: qsTr("Back up"); primary: true; enabled: !backend.busy; onClicked: win.show("backup") }
                Command { Layout.fillWidth: true; Layout.preferredWidth: 1; text: qsTr("Apply config"); enabled: !backend.busy; onClicked: win.show("preview") }
                Command { Layout.fillWidth: true; Layout.preferredWidth: 1; text: qsTr("Install apps"); enabled: !backend.busy; onClicked: win.show("apps") }
            }
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: stateBox.implicitHeight + 32
                color: win.panel
                radius: theme.radius
                ColumnLayout {
                    id: stateBox
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 9
                    Repeater {
                        model: [{name:"GitHub", value:win.dataView.remote, empty:qsTr("No push from this device")},
                                {name:qsTr("Local"), value:win.dataView.local, empty:qsTr("No local backup")}]
                        delegate: RowLayout {
                            required property var modelData
                            spacing: 12
                            Rectangle { implicitWidth: 8; implicitHeight: 8; radius: 4; color: modelData.value ? theme.colors.green : win.secondary }
                            Copy { Layout.preferredWidth: 90; text: modelData.name; font.pixelSize: win.base - 1 }
                            Note {
                                Layout.fillWidth: true
                                text: modelData.value ? new Date(modelData.value.split(" · ")[0]).toLocaleString(Qt.locale(), Locale.ShortFormat) + "   ·   " + modelData.value.split(" · ").slice(1,3).join(" · ") : modelData.empty
                            }
                        }
                    }
                }
            }
            Note {
                Layout.topMargin: 12
                Layout.bottomMargin: 18
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: win.problem ? theme.colors.red : win.secondary
                text: win.problem || qsTr("Save your recovery key off this laptop. It stays separate from your encrypted backups.")
            }
        }
    }

    component Sheet: Popup {
        anchors.centerIn: Overlay.overlay
        width: Math.min(620, win.width - 56)
        modal: true
        Overlay.modal: Rectangle { color: "#88000000" }
        focus: true
        padding: 24
        background: Rectangle { color: theme.background; border.color: win.line; radius: theme.radius }
    }
    Sheet {
        id: dialog
        objectName: "actionDialog"
        closePolicy: backend.busy ? Popup.NoAutoClose : Popup.CloseOnEscape
        onClosed: { key.clear(); reveal.checked = false; win.task = "" }
        ColumnLayout {
            width: dialog.availableWidth
            spacing: 12
            LayoutMirroring.enabled: win.rtl
            LayoutMirroring.childrenInherit: true
            Copy {
                Layout.fillWidth: true
                font.pixelSize: win.base + 8
                font.weight: Font.Bold
                text: win.task === "backup" ? qsTr("Back up") : win.task === "preview" ? qsTr("Apply config") : win.task === "apps" ? qsTr("Install apps") : qsTr("Recovery key")
            }
            Note {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: win.task === "key" ? (win.dataView.key ? qsTr("Save this key in your password manager. You need it to restore on another device.") : qsTr("Your first backup creates a key. To restore, enter your saved key in Apply config."))
                      : win.phase === "running" ? win.stageTitle(win.transfer.stage || "")
                      : win.phase === "done" ? qsTr("Complete")
                      : win.phase === "preview" ? qsTr("Review the files below. Applying replaces matching files, saves originals and runs your theme hooks.")
                      : win.phase === "apps" ? qsTr("Review packages before installing in a terminal. Foreign packages may require manual installation.")
                      : win.task === "backup" ? qsTr("Save your desktop and app inventory. Sign in with gh auth login for a private GitHub backup.")
                      : win.task === "apps" ? qsTr("Check which workflow tools are missing, including Kitty, Zsh, tmux, Neovim and fonts.")
                      : qsTr("Preview the latest backup before applying. Only restore a backup you trust.")
            }
            ColumnLayout {
                Layout.fillWidth: true
                visible: win.task !== "key" && win.phase === "setup"
                spacing: 4
                RowLayout {
                    RadioButton { id: github; text: "GitHub"; checked: true; font.pixelSize: win.base }
                    RadioButton { text: qsTr("Local"); font.pixelSize: win.base }
                }
                Field { id: repo; visible: github.checked; placeholderText: qsTr("Private repository (URL or owner/name)") }
                Field {
                    id: key
                    visible: github.checked && !win.dataView.key && !(win.task === "backup" && extra.checked)
                    placeholderText: qsTr("Recovery key")
                    echoMode: TextInput.Password
                }
                CheckBox {
                    id: extra
                    visible: win.task !== "backup" || github.checked
                    font.pixelSize: win.base - 1
                    text: win.task === "backup" ? qsTr("Create a new private repository") : win.task === "apps" ? qsTr("Include all explicit packages and Flatpaks") : qsTr("Include monitor and GPU overrides")
                }
            }
            CheckBox {
                id: reveal
                visible: win.task === "key" && !!win.dataView.key
                text: qsTr("Reveal recovery key")
                font.pixelSize: win.base
            }
            Field {
                visible: reveal.checked && win.task === "key"
                readOnly: true
                text: visible ? backend.recoveryKey() : ""
                font.family: "monospace"
                font.pixelSize: 15
                onVisibleChanged: if (visible) selectAll()
            }
            RowLayout {
                visible: win.sending || win.confirming
                Layout.fillWidth: true
                Copy {
                    objectName: "uploadedSize"
                    Layout.fillWidth: true
                    font.weight: Font.DemiBold
                    text: win.confirming || !win.transfer.total
                          ? qsTr("%1 sent").arg(win.sizeLabel(win.transfer.sent || 0))
                          : qsTr("%1 of about %2").arg(win.sizeLabel(win.transfer.sent || 0)).arg(win.sizeLabel(win.transfer.total))
                }
                Copy {
                    objectName: "uploadPercent"
                    visible: win.sending && !!win.transfer.total
                    font.weight: Font.Bold
                    color: theme.accent
                    text: Math.floor(100 * win.fraction).toLocaleString(Qt.locale(), "f", 0) + "%"
                }
            }
            ProgressBar {
                objectName: "uploadProgress"
                visible: win.phase === "running"
                Layout.fillWidth: true
                indeterminate: visible && (!win.sending || !win.transfer.total)
                value: win.fraction
            }
            Note {
                objectName: "uploadSpeed"
                visible: win.sending && !!win.transfer.speed
                text: qsTr("%1/s").arg(win.sizeLabel(win.transfer.speed || 0))
            }
            ScrollView {
                id: output
                visible: !!win.details && win.phase !== "running"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(logText.implicitHeight, win.phase === "setup" ? 72 : win.height - 310)
                contentWidth: availableWidth
                clip: true
                TextArea {
                    id: logText
                    readOnly: true
                    selectByMouse: true
                    text: win.details
                    color: win.failed ? theme.colors.red : theme.foreground
                    font.pixelSize: win.base - 2
                    font.family: "monospace"
                    wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.PlainText
                    background: Rectangle { color: win.panel }
                }
            }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 12
                Command {
                    objectName: "cancelUpload"
                    text: qsTr("Cancel upload")
                    visible: win.sending
                    onClicked: backend.cancelUpload()
                }
                Command { text: qsTr("Close"); visible: !win.sending; enabled: !backend.busy; onClicked: dialog.close() }
                Command {
                    primary: true
                    visible: win.task !== "key" && win.phase !== "done" && win.phase !== "running" && (win.phase !== "apps" || win.missing)
                    enabled: !backend.busy && (!github.checked || !!repo.text.trim()) && (!key.visible || !!key.text.trim())
                    text: win.phase === "preview" ? qsTr("Apply now") : win.phase === "apps" ? qsTr("Open terminal") : win.task === "backup" ? (github.checked ? qsTr("Back up and push") : qsTr("Save locally")) : win.task === "apps" ? qsTr("Review apps") : qsTr("Preview")
                    onClicked: win.start()
                }
            }
        }
    }
    Sheet {
        id: help
        objectName: "help"
        width: Math.min(440, win.width - 56)
        ColumnLayout {
            width: help.availableWidth
            spacing: 16
            LayoutMirroring.enabled: win.rtl
            LayoutMirroring.childrenInherit: true
            Copy { text: qsTr("Shortcuts"); font.weight: Font.Bold; font.pixelSize: win.base + 6 }
            Repeater {
                model: [["Space",qsTr("Back up")],["A",qsTr("Apply config")],["I",qsTr("Install apps")],["K",qsTr("Recovery key")],["R",qsTr("Refresh")],["?",qsTr("Shortcuts")],["Esc",qsTr("Close")],["Q",qsTr("Quit")]]
                delegate: RowLayout {
                    required property var modelData
                    Copy { Layout.preferredWidth: 90; text: modelData[0]; color: theme.accent; font.family: "monospace" }
                    Copy { text: modelData[1] }
                }
            }
        }
    }
}
