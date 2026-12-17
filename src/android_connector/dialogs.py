"""Modal dialogs: settings, quick help, and wireless-debugging pairing."""

from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from android_connector.config import DEFAULT_PINNED_PORT, is_valid_port
from android_connector.theme import load_resource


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
        info.setObjectName("hintLabel")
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
        self.hide_to_tray_cb = QCheckBox("Hide panel to system tray on start and when mirroring")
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
        browser.setHtml(load_resource("help.html"))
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
        info.setObjectName("hintLabel")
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
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def validate_and_accept(self):
        ip = self.ip_edit.text().strip()
        port = self.port_edit.text().strip()
        code = self.code_edit.text().strip()
        if not ip or not port or not code:
            QMessageBox.warning(
                self, "Missing Fields", "Please fill in IP, pairing port, and 6-digit code."
            )
            return
        if not is_valid_port(port, min_port=1):
            QMessageBox.warning(
                self, "Invalid Port", "Please enter a valid pairing port between 1 and 65535."
            )
            return
        self.accept()
