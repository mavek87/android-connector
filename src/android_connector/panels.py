"""Main-window UI sections: connection inputs and screen/recording options."""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from android_connector.config import DEFAULT_PINNED_PORT, PROFILES


class ConnectionPanel(QGroupBox):
    """Device selector, Wi-Fi IP/port fields, pairing button, and device-list refresh."""

    connection_changed = pyqtSignal()
    device_changed = pyqtSignal()
    refresh_requested = pyqtSignal()
    pair_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("Connection (Auto USB or Wi-Fi)", parent)
        layout = QVBoxLayout(self)

        row_dev = QHBoxLayout()
        row_dev.addWidget(QLabel("Device:"))
        self.device_combo = QComboBox()
        self.device_combo.addItem("Auto (USB first)", "auto")
        self.device_combo.setToolTip(
            "Auto prioritizes USB devices; select a specific serial to pin the connection."
        )
        self.device_combo.currentIndexChanged.connect(self.device_changed.emit)
        row_dev.addWidget(self.device_combo, 1)
        self.refresh_btn = QPushButton("↻")
        self.refresh_btn.setObjectName("iconBtn")
        self.refresh_btn.setFixedWidth(36)
        self.refresh_btn.setToolTip("Refresh connected device list")
        self.refresh_btn.clicked.connect(self.refresh_requested.emit)
        row_dev.addWidget(self.refresh_btn)
        layout.addLayout(row_dev)

        row_ip = QHBoxLayout()
        row_ip.addWidget(QLabel("IP:"))
        self.ip_edit = QLineEdit()
        self.ip_edit.setPlaceholderText("e.g. 192.168.1.50")
        self.ip_edit.textEdited.connect(self.connection_changed.emit)
        row_ip.addWidget(self.ip_edit, 2)

        row_ip.addWidget(QLabel("Port:"))
        self.port_edit = QLineEdit()
        self.port_edit.setPlaceholderText(DEFAULT_PINNED_PORT)
        self.port_edit.setMaximumWidth(90)
        self.port_edit.textEdited.connect(self.connection_changed.emit)
        row_ip.addWidget(self.port_edit, 1)

        self.pair_btn = QPushButton("Pair...")
        self.pair_btn.setToolTip("Pair a new Android device over Wi-Fi using a 6-digit code")
        self.pair_btn.clicked.connect(self.pair_requested.emit)
        row_ip.addWidget(self.pair_btn)
        layout.addLayout(row_ip)

    # ------------------------------------------------------------------ state

    def set_inputs_enabled(self, enabled: bool):
        self.ip_edit.setEnabled(enabled)
        self.port_edit.setEnabled(enabled)
        self.device_combo.setEnabled(enabled)
        self.refresh_btn.setEnabled(enabled)

    def set_pair_enabled(self, enabled: bool):
        self.pair_btn.setEnabled(enabled)

    def set_pinned_port_placeholder(self, port: str):
        self.port_edit.setPlaceholderText(port)

    def populate_devices(self, serials: list[str], current_data):
        """Refill the device combo preserving the current selection when possible."""
        self.device_combo.blockSignals(True)
        self.device_combo.clear()
        self.device_combo.addItem("Auto (USB first)", "auto")
        for serial in serials:
            self.device_combo.addItem(serial, serial)
        idx = self.device_combo.findData(current_data)
        self.device_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.device_combo.blockSignals(False)


class OptionsPanel(QGroupBox):
    """Quality profile and screen/recording toggles."""

    restart_option_changed = pyqtSignal()
    touches_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("Screen & Recording Options", parent)
        layout = QVBoxLayout(self)

        prof_row = QHBoxLayout()
        prof_row.addWidget(QLabel("Quality:"))
        self.profile_combo = QComboBox()
        for key, label in PROFILES:
            self.profile_combo.addItem(label, key)
        self.profile_combo.currentIndexChanged.connect(self.restart_option_changed.emit)
        prof_row.addWidget(self.profile_combo, 1)
        layout.addLayout(prof_row)

        self.audio_cb = QCheckBox("Device audio enabled (uncheck to avoid mic interference)")
        self.audio_cb.stateChanged.connect(self.restart_option_changed.emit)
        layout.addWidget(self.audio_cb)

        self.keep_awake_cb = QCheckBox("Keep screen awake (1-hour timeout, restored on exit)")
        self.keep_awake_cb.stateChanged.connect(self.restart_option_changed.emit)
        layout.addWidget(self.keep_awake_cb)

        self.always_on_top_cb = QCheckBox("Keep mirrored window always on top")
        self.always_on_top_cb.stateChanged.connect(self.restart_option_changed.emit)
        layout.addWidget(self.always_on_top_cb)

        self.show_touches_cb = QCheckBox("Show screen touches (applies live without restarting)")
        self.show_touches_cb.stateChanged.connect(self.touches_changed.emit)
        layout.addWidget(self.show_touches_cb)
