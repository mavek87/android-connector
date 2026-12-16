#!/usr/bin/env python3
"""Android Connector — Desktop control panel with system tray icon for Android devices via scrcpy."""

import sys
import time

from PyQt6.QtCore import QPointF, QProcess, QRectF, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from android_connector.adb import check_system_dependencies, get_connected_devices, run_adb
from android_connector.config import (
    DEFAULT_PINNED_PORT,
    PROFILES,
    build_scrcpy_args,
    is_valid_port,
    load_config,
    save_config,
)

SINGLE_INSTANCE_KEY = "android-connector-single-instance"

HELP_HTML = """
<style>
  body { color: #e8eaed; font-family: Ubuntu, Cantarell, sans-serif; font-size: 13px; line-height: 1.45; }
  h3 { color: #6ea8fe; margin-top: 12px; margin-bottom: 4px; }
  p, li { color: #d4d8df; }
  code { background-color: #2a2c34; padding: 1px 5px; border-radius: 4px; color: #ffd580; }
  ol, ul { margin-top: 4px; padding-left: 20px; }
</style>

<h3>1. What is the "Pair..." button for?</h3>
<p>
  <b>Pair...</b> is the Wi-Fi equivalent of Bluetooth pairing (replacing the USB
  <i>"Allow USB debugging?"</i> prompt). You only need it <b>once per new Android device</b>
  when connecting wirelessly for the first time. After pairing with the 6-digit code,
  the device remembers this PC permanently.
</p>

<h3>2. First-time setup on a new Android device</h3>
<ol>
  <li>
    Open <b>Settings → About phone / tablet → Software information</b> and tap
    <b>Build number 7 times</b> to unlock <i>Developer options</i>.
  </li>
  <li>Go to <b>Settings → Developer options</b> and enable:
    <ul>
      <li><b>USB debugging</b> (for USB cable connection)</li>
      <li><b>Wireless debugging</b> (for Wi-Fi connection)</li>
    </ul>
  </li>
</ol>

<h3>3. Connecting via USB cable (easiest)</h3>
<ol>
  <li>
    Plug the Android device into your PC with a USB data cable and tap <b>Allow</b>
    on the device prompt.
  </li>
  <li>Click <b>Start Screen</b> — USB is automatically prioritized over Wi-Fi.</li>
</ol>

<h3>4. Connecting via Wi-Fi (cable-free)</h3>
<ol>
  <li>
    <i>First time only:</i> On the device, open
    <b>Wireless debugging → Pair device with pairing code</b>. Keep the popup open,
    click <b>Pair...</b> in Android Connector, enter IP, pairing port and 6-digit code,
    then click <b>OK</b>.
  </li>
  <li>
    Enter the device <b>IP</b> and main <b>Port</b> shown at the top of the
    <i>Wireless debugging</i> screen and click <b>Start Screen</b>.
  </li>
  <li>
    If <i>Auto-pin port</i> is enabled in <b>Settings</b>, Android Connector automatically
    switches the device to the fixed ADB port (default <code>5555</code>) so you won't
    need to check the port again until the device reboots.
  </li>
</ol>

<h3>5. Everyday tips</h3>
<ul>
  <li>
    <b>Tray icon:</b> Closing the window with <b>X</b> hides it to the top bar tray icon
    (green = active, white = idle). Use <b>Quit</b> in the tray menu to exit completely.
  </li>
  <li><b>Minimize (—):</b> Keeps the window minimized in the dock with its Android icon.</li>
  <li>
    <b>Wake screen:</b> If the device goes to sleep, click <b>Wake Screen</b>
    (or right-click / press <code>Alt+P</code> inside the mirrored window).
  </li>
</ul>
"""

DARK_STYLE = """
QWidget {
    background-color: #1e1f24;
    color: #e8eaed;
    font-family: "Ubuntu", "Cantarell", "Segoe UI", sans-serif;
    font-size: 13px;
}
QGroupBox {
    border: 1px solid #353842;
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
    color: #b8c0cc;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 6px;
}
QLineEdit {
    background-color: #2a2c34;
    border: 1px solid #3f4350;
    border-radius: 6px;
    padding: 6px 8px;
    color: #ffffff;
}
QComboBox {
    background-color: #2a2c34;
    border: 1px solid #3f4350;
    border-radius: 6px;
    padding: 5px 10px;
    min-height: 24px;
    color: #ffffff;
}
QLineEdit:focus, QComboBox:focus {
    border-color: #4f8cff;
}
QLineEdit:disabled, QComboBox:disabled {
    background-color: #23252c;
    color: #777d8c;
    border-color: #30333d;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QCheckBox {
    spacing: 8px;
    padding: 3px 0;
}
QTextBrowser {
    background-color: #25272e;
    border: 1px solid #353842;
    border-radius: 8px;
    padding: 8px;
}
QPushButton {
    background-color: #323540;
    border: 1px solid #454959;
    border-radius: 7px;
    padding: 8px 14px;
    font-weight: 600;
    color: #e8eaed;
}
QPushButton:hover {
    background-color: #3d4150;
}
QPushButton:disabled {
    background-color: #262830;
    color: #6c7280;
    border-color: #323540;
}
QPushButton#primaryBtn {
    background-color: #2f7cf6;
    border-color: #2f7cf6;
    color: #ffffff;
}
QPushButton#primaryBtn:hover {
    background-color: #4289f8;
}
QPushButton#restartBtn {
    background-color: #d97706;
    border-color: #d97706;
    color: #ffffff;
}
QPushButton#restartBtn:hover {
    background-color: #ea8817;
}
QPushButton#stopBtn {
    background-color: #c93b3b;
    border-color: #c93b3b;
    color: #ffffff;
}
QPushButton#stopBtn:hover {
    background-color: #db4b4b;
}
QPushButton#primaryBtn:disabled,
QPushButton#restartBtn:disabled,
QPushButton#stopBtn:disabled {
    background-color: #262830;
    color: #6c7280;
    border-color: #323540;
}
QFrame#noticeBanner {
    background-color: #3a2e14;
    border: 1px solid #9a6b16;
    border-radius: 6px;
    padding: 6px 10px;
}
QFrame#statusBar {
    background-color: #25272e;
    border: 1px solid #353842;
    border-radius: 6px;
    padding: 6px 10px;
}
"""


def make_android_tray_icon(active: bool = False) -> QIcon:
    """Draw the Android robot head icon for the system tray: white when idle, Android green when active."""
    size = 32
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)

    color = QColor("#3ddc84") if active else QColor("#f2f2f2")

    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    ant_pen = QPen(color, 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(ant_pen)
    p.drawLine(QPointF(11.0, 12.0), QPointF(7.8, 6.2))
    p.drawLine(QPointF(21.0, 12.0), QPointF(24.2, 6.2))

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    dome = QPainterPath()
    dome.moveTo(4.0, 24.5)
    dome.arcTo(QRectF(4.0, 10.5, 24.0, 28.0), 0.0, 180.0)
    dome.closeSubpath()
    p.drawPath(dome)

    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    p.drawEllipse(QPointF(11.2, 19.2), 1.8, 1.8)
    p.drawEllipse(QPointF(20.8, 19.2), 1.8, 1.8)

    p.end()
    return QIcon(pix)


def get_app_icon() -> QIcon:
    """Resolve the application icon from theme or fall back to the built-in Android icon."""
    for name in ("android-connector", "scrcpy"):
        theme_icon = QIcon.fromTheme(name)
        if not theme_icon.isNull():
            return theme_icon
    return make_android_tray_icon(active=True)


class ConnectWorker(QThread):
    """Handles automatic USB detection, Wi-Fi connection, and fixed ADB port pinning."""

    progress = pyqtSignal(str)
    succeeded = pyqtSignal(str, str, bool)  # serial, final_port, via_usb
    failed = pyqtSignal(str)

    def __init__(self, ip: str, port: str, pin_port: bool, pinned_port: str):
        super().__init__()
        self.ip = ip.strip()
        self.port = port.strip()
        self.pin_port = pin_port
        self.pinned_port = pinned_port.strip() or DEFAULT_PINNED_PORT

    def run(self):
        # 1. Prioritize USB cable if an Android device is connected via USB
        devices = get_connected_devices()
        usb_devices = [d for d in devices if ":" not in d]
        if usb_devices:
            self.progress.emit(f"USB device detected ({usb_devices[0]})...")
            self.succeeded.emit(usb_devices[0], self.port, True)
            return

        if not self.ip or not self.port:
            self.failed.emit("Enter the device IP and Port (or connect it via USB cable).")
            return

        target = f"{self.ip}:{self.port}"
        pinned = f"{self.ip}:{self.pinned_port}"

        # 2. Reuse existing connection if already connected
        if target in devices:
            serial = target
        elif pinned in devices and self.port == self.pinned_port:
            serial = pinned
        else:
            self.progress.emit(f"Connecting over Wi-Fi to {target}...")
            code, out = run_adb(["connect", target], timeout=8)
            if code != 0 or ("connected to" not in out.lower() and "already connected" not in out.lower()):
                hint = ""
                if self.port == self.pinned_port:
                    hint = (
                        "\nIf you rebooted the device, check the new port in "
                        "Settings → Developer options → Wireless debugging."
                    )
                self.failed.emit(f"Unable to connect to {target}.\n{out}{hint}")
                return
            serial = target

        final_port = self.port

        # 3. Auto-pin fixed TCP/IP port if enabled and not already on that port
        if self.pin_port and self.port != self.pinned_port:
            self.progress.emit(f"Pinning port {self.pinned_port} on device for future sessions...")
            code, _ = run_adb(["-s", serial, "tcpip", self.pinned_port], timeout=8)
            if code == 0:
                time.sleep(1.8)
                c2, out2 = run_adb(["connect", pinned], timeout=8)
                if c2 == 0 and ("connected to" in out2.lower() or "already connected" in out2.lower()):
                    run_adb(["disconnect", serial], timeout=4)
                    run_adb(["-s", pinned, "wait-for-device"], timeout=5)
                    time.sleep(0.5)
                    serial = pinned
                    final_port = self.pinned_port

        self.succeeded.emit(serial, final_port, False)


class SettingsDialog(QDialog):
    """Settings dialog for general app preferences and default fixed ADB port."""

    def __init__(self, current_pinned_port: str, pin_port: bool, hide_to_tray: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings — Android Connector")
        self.setFixedWidth(420)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        wifi_group = QGroupBox("Wi-Fi Connection (ADB TCP/IP)")
        wifi_layout = QVBoxLayout(wifi_group)

        self.pin_port_cb = QCheckBox("Auto-pin fixed port after Wi-Fi connection")
        self.pin_port_cb.setChecked(pin_port)
        wifi_layout.addWidget(self.pin_port_cb)

        info = QLabel(
            "Standard Android/ADB port: 5555. If you change it, the device will be "
            "automatically moved to the new port on your next Wi-Fi connection."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #b8c0cc;")
        wifi_layout.addWidget(info)

        form = QFormLayout()
        port_row = QHBoxLayout()
        self.pinned_port_edit = QLineEdit(current_pinned_port)
        self.pinned_port_edit.setPlaceholderText(DEFAULT_PINNED_PORT)
        self.pinned_port_edit.setMaximumWidth(110)
        port_row.addWidget(self.pinned_port_edit)

        reset_btn = QPushButton(f"Reset {DEFAULT_PINNED_PORT}")
        reset_btn.clicked.connect(lambda: self.pinned_port_edit.setText(DEFAULT_PINNED_PORT))
        port_row.addWidget(reset_btn)
        port_row.addStretch()

        form.addRow("Default fixed port:", port_row)
        wifi_layout.addLayout(form)
        layout.addWidget(wifi_group)

        app_group = QGroupBox("Window Behavior")
        app_layout = QVBoxLayout(app_group)
        self.hide_to_tray_cb = QCheckBox("Hide panel to system tray on start")
        self.hide_to_tray_cb.setChecked(hide_to_tray)
        app_layout.addWidget(self.hide_to_tray_cb)
        layout.addWidget(app_group)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def validate_and_accept(self):
        if not is_valid_port(self.pinned_port_edit.text()):
            QMessageBox.warning(
                self, "Invalid Port", "Please enter a valid port number between 1024 and 65535."
            )
            return
        self.accept()


class HelpDialog(QDialog):
    """Quick setup and usage guide dialog."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Help — Android Connector")
        self.resize(520, 500)

        layout = QVBoxLayout(self)
        browser = QTextBrowser()
        browser.setHtml(HELP_HTML)
        browser.setOpenExternalLinks(True)
        layout.addWidget(browser)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.accept)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class PairDialog(QDialog):
    """Dialog to pair a new Android device via Wireless Debugging (6-digit code)."""

    def __init__(self, default_ip: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Pair Android Device (Wireless Debugging)")
        self.setFixedWidth(380)

        layout = QVBoxLayout(self)
        info = QLabel(
            'On your Android device, go to Wireless debugging → "Pair device with pairing code" '
            "and enter the pairing port and 6-digit code (keep the popup open on the device)."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #b8c0cc;")
        layout.addWidget(info)

        form = QFormLayout()
        self.ip_edit = QLineEdit(default_ip)
        self.port_edit = QLineEdit()
        self.port_edit.setPlaceholderText("e.g. 43889")
        self.code_edit = QLineEdit()
        self.code_edit.setPlaceholderText("e.g. 540463")
        form.addRow("Device IP:", self.ip_edit)
        form.addRow("Pairing port:", self.port_edit)
        form.addRow("6-digit code:", self.code_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class AndroidConnector(QWidget):
    """Main control panel window with system tray integration."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Android Connector")
        self.setWindowIcon(get_app_icon())
        self.setMinimumWidth(460)

        self.config = load_config()
        self.process: QProcess | None = None
        self.worker: ConnectWorker | None = None
        self._connecting = False
        self.active_serial: str | None = None
        self.pending_restart = False
        self._restarting = False
        self._reconnect_on_restart = False
        self._proc_output: list[str] = []
        self._loading_ui = True
        self._force_quit = False

        self.init_ui()
        self.init_tray()
        self.apply_config_to_ui()
        self._loading_ui = False
        self.update_ui_state()

    def save_current_config(self):
        self.config = {
            "ip": self.ip_edit.text().strip(),
            "port": self.port_edit.text().strip(),
            "pinned_port": self.pinned_port,
            "pin_port": self.pin_port,
            "audio": self.audio_cb.isChecked(),
            "keep_awake": self.keep_awake_cb.isChecked(),
            "show_touches": self.show_touches_cb.isChecked(),
            "always_on_top": self.always_on_top_cb.isChecked(),
            "hide_to_tray": self.hide_to_tray,
            "profile": self.profile_combo.currentData(),
        }
        save_config(self.config)

    def init_ui(self):
        root = QVBoxLayout(self)
        root.setSpacing(10)
        root.setContentsMargins(16, 14, 16, 14)

        header_row = QHBoxLayout()
        header = QLabel("Android Connector")
        header_font = QFont()
        header_font.setPointSize(13)
        header_font.setBold(True)
        header.setFont(header_font)
        header_row.addWidget(header)
        header_row.addStretch()

        self.settings_btn = QPushButton("⚙ Settings")
        self.settings_btn.setToolTip("Configure default ADB port and window behavior")
        self.settings_btn.clicked.connect(self.open_settings_dialog)
        header_row.addWidget(self.settings_btn)

        self.help_btn = QPushButton("? Help")
        self.help_btn.setToolTip("Setup guide and tips")
        self.help_btn.clicked.connect(self.open_help_dialog)
        header_row.addWidget(self.help_btn)
        root.addLayout(header_row)

        # Status bar
        status_frame = QFrame()
        status_frame.setObjectName("statusBar")
        status_layout = QHBoxLayout(status_frame)
        status_layout.setContentsMargins(6, 4, 6, 4)
        self.status_label = QLabel("⚪ Ready — plug in USB or click Start Screen for Wi-Fi")
        self.status_label.setWordWrap(True)
        status_layout.addWidget(self.status_label)
        root.addWidget(status_frame)

        # Connection group
        conn_group = QGroupBox("Connection (Auto USB or Wi-Fi)")
        conn_layout = QVBoxLayout(conn_group)

        row_ip = QHBoxLayout()
        row_ip.addWidget(QLabel("IP:"))
        self.ip_edit = QLineEdit()
        self.ip_edit.setPlaceholderText("e.g. 192.168.1.50")
        self.ip_edit.textEdited.connect(self.on_connection_option_changed)
        row_ip.addWidget(self.ip_edit, 2)

        row_ip.addWidget(QLabel("Port:"))
        self.port_edit = QLineEdit()
        self.port_edit.setPlaceholderText(DEFAULT_PINNED_PORT)
        self.port_edit.setMaximumWidth(90)
        self.port_edit.textEdited.connect(self.on_connection_option_changed)
        row_ip.addWidget(self.port_edit, 1)

        self.pair_btn = QPushButton("Pair...")
        self.pair_btn.setToolTip("Pair a new Android device over Wi-Fi using a 6-digit code")
        self.pair_btn.clicked.connect(self.open_pair_dialog)
        row_ip.addWidget(self.pair_btn)
        conn_layout.addLayout(row_ip)
        root.addWidget(conn_group)

        # Screen & Recording options
        opts_group = QGroupBox("Screen & Recording Options")
        opts_layout = QVBoxLayout(opts_group)

        prof_row = QHBoxLayout()
        prof_row.addWidget(QLabel("Quality:"))
        self.profile_combo = QComboBox()
        for key, label in PROFILES:
            self.profile_combo.addItem(label, key)
        self.profile_combo.currentIndexChanged.connect(self.on_restart_option_changed)
        prof_row.addWidget(self.profile_combo, 1)
        opts_layout.addLayout(prof_row)

        self.audio_cb = QCheckBox("Device audio enabled (uncheck to avoid mic interference)")
        self.audio_cb.stateChanged.connect(self.on_restart_option_changed)
        opts_layout.addWidget(self.audio_cb)

        self.keep_awake_cb = QCheckBox("Keep screen awake (1-hour timeout, restored on exit)")
        self.keep_awake_cb.stateChanged.connect(self.on_restart_option_changed)
        opts_layout.addWidget(self.keep_awake_cb)

        self.always_on_top_cb = QCheckBox("Keep mirrored window always on top")
        self.always_on_top_cb.stateChanged.connect(self.on_restart_option_changed)
        opts_layout.addWidget(self.always_on_top_cb)

        self.show_touches_cb = QCheckBox("Show screen touches (applies live without restarting)")
        self.show_touches_cb.stateChanged.connect(self.on_show_touches_changed)
        opts_layout.addWidget(self.show_touches_cb)

        root.addWidget(opts_group)

        # Restart notice banner
        self.notice_banner = QFrame()
        self.notice_banner.setObjectName("noticeBanner")
        nb_layout = QHBoxLayout(self.notice_banner)
        nb_layout.setContentsMargins(6, 4, 6, 4)
        self.notice_label = QLabel(
            "⚠ Option changed: applying this setting requires a brief restart (~1s) of the Android window."
        )
        self.notice_label.setWordWrap(True)
        self.notice_label.setStyleSheet("color: #ffd580; background: transparent;")
        nb_layout.addWidget(self.notice_label)
        self.notice_banner.hide()
        root.addWidget(self.notice_banner)

        # Live quick actions
        live_row = QHBoxLayout()
        self.wake_btn = QPushButton("☀ Wake Screen")
        self.wake_btn.setToolTip("Immediately wake the Android screen if it went to sleep")
        self.wake_btn.clicked.connect(self.wake_screen)
        live_row.addWidget(self.wake_btn)
        root.addLayout(live_row)

        # Main action buttons
        btn_row = QHBoxLayout()
        self.start_btn = QPushButton("▶ Start Screen")
        self.start_btn.setObjectName("primaryBtn")
        self.start_btn.clicked.connect(self.on_start_or_restart)
        btn_row.addWidget(self.start_btn, 2)

        self.stop_btn = QPushButton("⏹ Stop")
        self.stop_btn.setObjectName("stopBtn")
        self.stop_btn.clicked.connect(self.stop_scrcpy)
        btn_row.addWidget(self.stop_btn, 1)
        root.addLayout(btn_row)

    def init_tray(self):
        self.tray = QSystemTrayIcon(make_android_tray_icon(active=False), self)
        self.tray.setToolTip("Android Connector — Ready")

        menu = QMenu()

        self.tray_show_act = QAction("Open Control Panel", self)
        self.tray_show_act.triggered.connect(self.show_panel)
        menu.addAction(self.tray_show_act)

        self.tray_settings_act = QAction("⚙ Settings...", self)
        self.tray_settings_act.triggered.connect(self.open_settings_dialog)
        menu.addAction(self.tray_settings_act)

        self.tray_help_act = QAction("? Help...", self)
        self.tray_help_act.triggered.connect(self.open_help_dialog)
        menu.addAction(self.tray_help_act)

        menu.addSeparator()

        self.tray_audio_act = QAction("Device audio (restarts ~1s)", self)
        self.tray_audio_act.setCheckable(True)
        self.tray_audio_act.triggered.connect(self.on_tray_audio_toggled)
        menu.addAction(self.tray_audio_act)

        self.tray_awake_act = QAction("Keep screen awake (restarts ~1s)", self)
        self.tray_awake_act.setCheckable(True)
        self.tray_awake_act.triggered.connect(self.on_tray_awake_toggled)
        menu.addAction(self.tray_awake_act)

        self.tray_touches_act = QAction("Show touches (live)", self)
        self.tray_touches_act.setCheckable(True)
        self.tray_touches_act.triggered.connect(self.on_tray_touches_toggled)
        menu.addAction(self.tray_touches_act)

        self.tray_wake_act = QAction("☀ Wake Screen", self)
        self.tray_wake_act.triggered.connect(self.wake_screen)
        menu.addAction(self.tray_wake_act)

        menu.addSeparator()

        self.tray_start_stop_act = QAction("▶ Start Screen", self)
        self.tray_start_stop_act.triggered.connect(self.on_tray_start_stop)
        menu.addAction(self.tray_start_stop_act)

        self.tray_quit_act = QAction("✕ Quit", self)
        self.tray_quit_act.triggered.connect(self.quit_app)
        menu.addAction(self.tray_quit_act)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.on_tray_activated)
        self.tray.show()

    def on_tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible():
                self.hide()
            else:
                self.show_panel()

    def show_panel(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def on_tray_audio_toggled(self, checked: bool):
        self.audio_cb.blockSignals(True)
        self.audio_cb.setChecked(checked)
        self.audio_cb.blockSignals(False)
        self.save_current_config()
        if self.is_running():
            self._restarting = True
            self.pending_restart = False
            self.stop_scrcpy()

    def on_tray_awake_toggled(self, checked: bool):
        self.keep_awake_cb.blockSignals(True)
        self.keep_awake_cb.setChecked(checked)
        self.keep_awake_cb.blockSignals(False)
        self.save_current_config()
        if self.is_running():
            self._restarting = True
            self.pending_restart = False
            self.stop_scrcpy()

    def on_tray_touches_toggled(self, checked: bool):
        self.show_touches_cb.setChecked(checked)

    def on_tray_start_stop(self):
        if self.is_running():
            self.stop_scrcpy()
        else:
            self.start_connection()

    def quit_app(self):
        self._force_quit = True
        self.save_current_config()
        if self.is_running():
            self.stop_scrcpy()
        self.tray.hide()
        QApplication.quit()

    def update_pinned_port_labels(self):
        self.port_edit.setPlaceholderText(self.pinned_port)

    def open_help_dialog(self):
        dlg = HelpDialog(self)
        dlg.exec()

    def open_settings_dialog(self):
        dlg = SettingsDialog(self.pinned_port, self.pin_port, self.hide_to_tray, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            new_port = dlg.pinned_port_edit.text().strip()
            new_pin = dlg.pin_port_cb.isChecked()
            new_hide = dlg.hide_to_tray_cb.isChecked()
            conn_changed = (new_port != self.pinned_port) or (new_pin != self.pin_port)

            self.pinned_port = new_port
            self.pin_port = new_pin
            self.hide_to_tray = new_hide
            self.update_pinned_port_labels()
            self.save_current_config()

            if conn_changed and self.is_running():
                self.pending_restart = True
                self._reconnect_on_restart = True
                self.update_ui_state()

    def apply_config_to_ui(self):
        self.pinned_port = (
            str(self.config.get("pinned_port", DEFAULT_PINNED_PORT)).strip() or DEFAULT_PINNED_PORT
        )
        self.pin_port = bool(self.config.get("pin_port", True))
        self.hide_to_tray = bool(self.config.get("hide_to_tray", True))
        self.update_pinned_port_labels()
        self.ip_edit.setText(self.config.get("ip", ""))
        self.port_edit.setText(self.config.get("port", self.pinned_port))
        self.audio_cb.setChecked(bool(self.config.get("audio", False)))
        self.keep_awake_cb.setChecked(bool(self.config.get("keep_awake", True)))
        self.show_touches_cb.setChecked(bool(self.config.get("show_touches", False)))
        self.always_on_top_cb.setChecked(bool(self.config.get("always_on_top", False)))

        saved_profile = self.config.get("profile", "youtube_fhd")
        idx = self.profile_combo.findData(saved_profile)
        if idx >= 0:
            self.profile_combo.setCurrentIndex(idx)

    def is_running(self) -> bool:
        return self.process is not None and self.process.state() != QProcess.ProcessState.NotRunning

    def is_connecting(self) -> bool:
        return self._connecting

    def sync_tray_state(self):
        running = self.is_running()
        self.tray.setIcon(make_android_tray_icon(active=running))
        self.tray.setToolTip(
            f"Android Connector — Connected ({self.active_serial})"
            if running
            else "Android Connector — Idle"
        )
        self.tray_audio_act.setChecked(self.audio_cb.isChecked())
        self.tray_awake_act.setChecked(self.keep_awake_cb.isChecked())
        self.tray_touches_act.setChecked(self.show_touches_cb.isChecked())
        self.tray_wake_act.setEnabled(running and bool(self.active_serial))
        self.tray_start_stop_act.setText("⏹ Stop Screen" if running else "▶ Start Screen")

    def update_ui_state(self):
        running = self.is_running()
        connecting = self.is_connecting()

        self.ip_edit.setEnabled(not connecting)
        self.port_edit.setEnabled(not connecting)
        self.pair_btn.setEnabled(not connecting)

        self.wake_btn.setEnabled(running and bool(self.active_serial))
        self.stop_btn.setEnabled(running)

        if connecting:
            self.start_btn.setEnabled(False)
            self.start_btn.setObjectName("primaryBtn")
            self.start_btn.setText("⏳ Connecting...")
            self.notice_banner.hide()
        elif running:
            if self.pending_restart:
                self.start_btn.setEnabled(True)
                self.start_btn.setObjectName("restartBtn")
                self.start_btn.setText("🔄 Apply & Restart")
                self.notice_banner.show()
            else:
                self.start_btn.setEnabled(False)
                self.start_btn.setObjectName("primaryBtn")
                self.start_btn.setText("▶ Start Screen")
                self.notice_banner.hide()
        else:
            self.start_btn.setEnabled(True)
            self.start_btn.setObjectName("primaryBtn")
            self.start_btn.setText("▶ Start Screen")
            self.notice_banner.hide()

        self.start_btn.style().unpolish(self.start_btn)
        self.start_btn.style().polish(self.start_btn)
        self.stop_btn.style().unpolish(self.stop_btn)
        self.stop_btn.style().polish(self.stop_btn)

        self.sync_tray_state()

    def on_connection_option_changed(self):
        if self._loading_ui:
            return
        self.save_current_config()
        if self.is_running():
            self.pending_restart = True
            self._reconnect_on_restart = True
            self.update_ui_state()

    def on_restart_option_changed(self):
        if self._loading_ui:
            return
        self.save_current_config()
        self.sync_tray_state()
        if self.is_running():
            self.pending_restart = True
            self.update_ui_state()

    def on_show_touches_changed(self):
        if self._loading_ui:
            return
        self.save_current_config()
        self.sync_tray_state()
        if self.is_running() and self.active_serial:
            val = "1" if self.show_touches_cb.isChecked() else "0"
            run_adb(
                ["-s", self.active_serial, "shell", "settings", "put", "system", "show_touches", val],
                timeout=4,
            )
            state_txt = "enabled" if val == "1" else "disabled"
            self.status_label.setText(f"🟢 Connected ({self.active_serial}) — touches {state_txt} live")

    def wake_screen(self):
        if self.active_serial:
            run_adb(["-s", self.active_serial, "shell", "input", "keyevent", "KEYCODE_WAKEUP"], timeout=4)

    def open_pair_dialog(self):
        dlg = PairDialog(self.ip_edit.text().strip(), self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            ip = dlg.ip_edit.text().strip()
            port = dlg.port_edit.text().strip()
            code = dlg.code_edit.text().strip()
            if not ip or not port or not code:
                QMessageBox.warning(
                    self, "Missing Fields", "Please fill in IP, pairing port, and 6-digit code."
                )
                return
            rc, out = run_adb(["pair", f"{ip}:{port}", code], timeout=10)
            if rc == 0 and "successfully paired" in out.lower():
                self.ip_edit.setText(ip)
                self.save_current_config()
                QMessageBox.information(
                    self,
                    "Paired!",
                    "Device paired successfully.\n"
                    "Now enter the main port shown in Wireless debugging and click Start Screen.",
                )
            else:
                QMessageBox.critical(self, "Pairing Failed", f"Could not pair device:\n{out}")

    def on_start_or_restart(self):
        self.save_current_config()
        if self.is_running():
            self._restarting = True
            self.pending_restart = False
            self.status_label.setText("🟡 Restarting window with new options...")
            self.stop_scrcpy()
        else:
            self.start_connection()

    def start_connection(self):
        self.save_current_config()
        self.pending_restart = False
        self._connecting = True
        self.status_label.setText("🟡 Looking for Android device (USB / Wi-Fi)...")
        self.worker = ConnectWorker(
            self.ip_edit.text(),
            self.port_edit.text(),
            self.pin_port,
            self.pinned_port,
        )
        self.worker.progress.connect(lambda msg: self.status_label.setText(f"🟡 {msg}"))
        self.worker.succeeded.connect(self.on_connected)
        self.worker.failed.connect(self.on_connect_failed)
        self.worker.start()
        self.update_ui_state()

    def on_connected(self, serial: str, final_port: str, via_usb: bool):
        self._connecting = False
        self.active_serial = serial
        if not via_usb and final_port != self.port_edit.text().strip():
            self.port_edit.setText(final_port)
            self.save_current_config()
        self.launch_scrcpy(serial, via_usb)

    def on_connect_failed(self, msg: str):
        self._connecting = False
        self.status_label.setText(f"🔴 {msg}")
        self.show_panel()
        self.update_ui_state()

    def launch_scrcpy(self, serial: str, via_usb: bool):
        args = build_scrcpy_args(
            serial=serial,
            profile=self.profile_combo.currentData(),
            audio=self.audio_cb.isChecked(),
            keep_awake=self.keep_awake_cb.isChecked(),
            always_on_top=self.always_on_top_cb.isChecked(),
            show_touches=self.show_touches_cb.isChecked(),
        )
        self._proc_output = []
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.on_scrcpy_output)
        self.process.finished.connect(self.on_scrcpy_finished)
        self.process.errorOccurred.connect(self.on_scrcpy_error)

        mode = "USB" if via_usb else "Wi-Fi"
        self.status_label.setText(f"🟢 Connected via {mode} ({serial})")
        self.process.start("scrcpy", args)
        self.update_ui_state()

        if self.hide_to_tray and self.tray.isVisible():
            self.hide()

    def on_scrcpy_output(self):
        if self.process is not None:
            chunk = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="ignore")
            if chunk:
                self._proc_output.append(chunk)

    def on_scrcpy_error(self, err):
        if not self._restarting:
            self.status_label.setText(f"🔴 Failed to start scrcpy ({err})")
            self.show_panel()
            self.update_ui_state()

    def on_scrcpy_finished(self, exit_code, exit_status):
        if self.process is not None:
            tail = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="ignore")
            if tail:
                self._proc_output.append(tail)
            self.process.deleteLater()
            self.process = None

        output = "".join(self._proc_output).strip()

        if self._restarting:
            self._restarting = False
            reconnect = self._reconnect_on_restart
            self._reconnect_on_restart = False
            if self.active_serial and not reconnect:
                via_usb = ":" not in self.active_serial
                self.launch_scrcpy(self.active_serial, via_usb)
            else:
                self.start_connection()
            return

        self.pending_restart = False
        if exit_code == 0 or "WARN: Device disconnected" in output:
            if "WARN: Device disconnected" in output:
                self.status_label.setText("⚪ Device disconnected (sleep or Wi-Fi/USB disconnected)")
            else:
                self.status_label.setText("⚪ Android screen closed")
        else:
            last_line = output.splitlines()[-1] if output else f"exit code {exit_code}"
            self.status_label.setText(f"🔴 Exited with error: {last_line}")
            self.show_panel()
        self.update_ui_state()

    def stop_scrcpy(self):
        if self.is_running():
            if self.active_serial and self.show_touches_cb.isChecked():
                run_adb(
                    ["-s", self.active_serial, "shell", "settings", "put", "system", "show_touches", "0"],
                    timeout=3,
                )
            self.process.terminate()
            if not self.process.waitForFinished(2500):
                self.process.kill()

    def closeEvent(self, event):
        self.save_current_config()
        if not self._force_quit and self.tray.isVisible():
            event.ignore()
            self.hide()
            return
        if self.is_running():
            self.stop_scrcpy()
        self.tray.hide()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setDesktopFileName("android-connector")
    app.setWindowIcon(get_app_icon())
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(DARK_STYLE)

    # Single-instance check: focus existing window instead of spawning a duplicate
    probe = QLocalSocket()
    probe.connectToServer(SINGLE_INSTANCE_KEY)
    if probe.waitForConnected(250):
        probe.write(b"SHOW")
        probe.waitForBytesWritten(250)
        probe.disconnectFromServer()
        sys.exit(0)

    QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
    server = QLocalServer(app)
    server.listen(SINGLE_INSTANCE_KEY)

    win = AndroidConnector()

    def handle_new_connection():
        sock = server.nextPendingConnection()
        if sock is not None:
            sock.waitForReadyRead(200)
            sock.close()
            sock.deleteLater()
            win.show_panel()

    server.newConnection.connect(handle_new_connection)

    missing = check_system_dependencies()
    if missing:
        QMessageBox.warning(
            win,
            "Missing Dependencies",
            f"The following required tools were not found in PATH: {', '.join(missing)}.\n\n"
            "Install them using your package manager (e.g. `sudo apt install scrcpy android-tools-adb`).",
        )

    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
