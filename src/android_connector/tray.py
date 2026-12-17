"""System tray icon and context menu, decoupled from the main window via signals."""

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from android_connector.theme import make_android_tray_icon


class TrayController(QObject):
    """Owns the tray icon and menu; reports user intent through signals."""

    activate_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    help_requested = pyqtSignal()
    audio_toggled = pyqtSignal(bool)
    awake_toggled = pyqtSignal(bool)
    touches_toggled = pyqtSignal(bool)
    wake_requested = pyqtSignal()
    start_stop_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._icon_idle = make_android_tray_icon(active=False)
        self._icon_active = make_android_tray_icon(active=True)
        self.tray = QSystemTrayIcon(self._icon_idle, parent)
        self.tray.setToolTip("Android Connector — Ready")
        self._build_menu()
        self.tray.activated.connect(self._on_activated)

    def _build_menu(self):
        menu = QMenu()

        self.open_act = QAction("Open Control Panel", self)
        self.open_act.triggered.connect(self.activate_requested.emit)
        menu.addAction(self.open_act)

        self.settings_act = QAction("⚙ Settings...", self)
        self.settings_act.triggered.connect(self.settings_requested.emit)
        menu.addAction(self.settings_act)

        self.help_act = QAction("? Help...", self)
        self.help_act.triggered.connect(self.help_requested.emit)
        menu.addAction(self.help_act)

        menu.addSeparator()

        self.audio_act = QAction("Device audio (restarts ~1s)", self)
        self.audio_act.setCheckable(True)
        self.audio_act.triggered.connect(self.audio_toggled.emit)
        menu.addAction(self.audio_act)

        self.awake_act = QAction("Keep screen awake (restarts ~1s)", self)
        self.awake_act.setCheckable(True)
        self.awake_act.triggered.connect(self.awake_toggled.emit)
        menu.addAction(self.awake_act)

        self.touches_act = QAction("Show touches (live)", self)
        self.touches_act.setCheckable(True)
        self.touches_act.triggered.connect(self.touches_toggled.emit)
        menu.addAction(self.touches_act)

        self.wake_act = QAction("☀ Wake Screen", self)
        self.wake_act.triggered.connect(self.wake_requested.emit)
        menu.addAction(self.wake_act)

        menu.addSeparator()

        self.start_stop_act = QAction("▶ Start Screen", self)
        self.start_stop_act.triggered.connect(self.start_stop_requested.emit)
        menu.addAction(self.start_stop_act)

        self.quit_act = QAction("✕ Quit", self)
        self.quit_act.triggered.connect(self.quit_requested.emit)
        menu.addAction(self.quit_act)

        self.tray.setContextMenu(menu)

    def _on_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.activate_requested.emit()

    # ----------------------------------------------------------------- state

    def set_running(self, running: bool, serial: str | None, connecting: bool = False):
        self.tray.setIcon(self._icon_active if running else self._icon_idle)
        self.tray.setToolTip(
            f"Android Connector — Connected ({serial})" if running else "Android Connector — Idle"
        )
        self.wake_act.setEnabled(running and bool(serial))
        self.start_stop_act.setEnabled(not connecting)
        if connecting:
            self.start_stop_act.setText("⏳ Connecting...")
        else:
            self.start_stop_act.setText("⏹ Stop Screen" if running else "▶ Start Screen")

    def set_toggles(self, audio: bool, awake: bool, touches: bool):
        self.audio_act.setChecked(audio)
        self.awake_act.setChecked(awake)
        self.touches_act.setChecked(touches)

    def show(self):
        self.tray.show()

    def hide(self):
        self.tray.hide()
