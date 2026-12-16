"""Widget-tree construction for the main window.

Builder pattern: build_main_ui(win) populates the window with all its child
widgets and wires their signals to the controller callbacks. Keeps app.py
focused on session orchestration instead of layout code.
"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from android_connector.panels import ConnectionPanel, OptionsPanel


def build_main_ui(win) -> None:
    """Construct the full widget tree inside the main window `win`."""
    win.setWindowTitle("Android Connector")
    win.setMinimumWidth(460)

    root = QVBoxLayout(win)
    root.setSpacing(10)
    root.setContentsMargins(16, 14, 16, 14)

    # ------------------------------------------------------------ header row
    header_row = QHBoxLayout()
    header = QLabel("Android Connector")
    header_font = QFont()
    header_font.setPointSize(13)
    header_font.setBold(True)
    header.setFont(header_font)
    header_row.addWidget(header)
    header_row.addStretch()

    win.settings_btn = QPushButton("⚙ Settings")
    win.settings_btn.setToolTip("Configure default ADB port and window behavior")
    win.settings_btn.clicked.connect(win.open_settings_dialog)
    header_row.addWidget(win.settings_btn)

    win.help_btn = QPushButton("? Help")
    win.help_btn.setToolTip("Setup guide and tips")
    win.help_btn.clicked.connect(win.open_help_dialog)
    header_row.addWidget(win.help_btn)
    root.addLayout(header_row)

    # ----------------------------------------------------------- status bar
    status_frame = QFrame()
    status_frame.setObjectName("statusBar")
    status_layout = QHBoxLayout(status_frame)
    status_layout.setContentsMargins(6, 4, 6, 4)
    win.status_label = QLabel("⚪ Ready — plug in USB or click Start Screen for Wi-Fi")
    win.status_label.setWordWrap(True)
    status_layout.addWidget(win.status_label)
    root.addWidget(status_frame)

    # ----------------------------------------------------- connection panel
    win.conn = ConnectionPanel()
    win.conn.connection_changed.connect(win.on_connection_option_changed)
    win.conn.device_changed.connect(win.on_device_changed)
    win.conn.refresh_requested.connect(win.refresh_devices)
    win.conn.pair_requested.connect(win.open_pair_dialog)
    root.addWidget(win.conn)

    # ------------------------------------------------------- options panel
    win.opts = OptionsPanel()
    win.opts.restart_option_changed.connect(win.on_restart_option_changed)
    win.opts.touches_changed.connect(win.on_show_touches_changed)
    root.addWidget(win.opts)

    # ------------------------------------------------- restart notice banner
    win.notice_banner = QFrame()
    win.notice_banner.setObjectName("noticeBanner")
    nb_layout = QHBoxLayout(win.notice_banner)
    nb_layout.setContentsMargins(6, 4, 6, 4)
    win.notice_label = QLabel(
        "⚠ Option changed: applying this setting requires a brief restart (~1s) of the Android window."
    )
    win.notice_label.setWordWrap(True)
    win.notice_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    win.notice_label.setStyleSheet("color: #ffd580; background: transparent;")
    nb_layout.addWidget(win.notice_label)
    win.notice_banner.hide()
    root.addWidget(win.notice_banner)

    # ------------------------------------------------------ live quick actions
    live_row = QHBoxLayout()
    win.wake_btn = QPushButton("☀ Wake Screen")
    win.wake_btn.setToolTip("Immediately wake the Android screen if it went to sleep")
    win.wake_btn.clicked.connect(win.wake_screen)
    live_row.addWidget(win.wake_btn)
    root.addLayout(live_row)

    # ----------------------------------------------------- main action buttons
    btn_row = QHBoxLayout()
    win.start_btn = QPushButton("▶ Start Screen")
    win.start_btn.setObjectName("primaryBtn")
    win.start_btn.clicked.connect(win.on_start_or_restart)
    btn_row.addWidget(win.start_btn, 2)

    win.stop_btn = QPushButton("⏹ Stop")
    win.stop_btn.setObjectName("stopBtn")
    win.stop_btn.clicked.connect(win.stop_scrcpy)
    btn_row.addWidget(win.stop_btn, 1)
    root.addLayout(btn_row)
