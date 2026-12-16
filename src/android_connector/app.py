#!/usr/bin/env python3
"""Android Connector — Desktop control panel with system tray icon for Android devices via scrcpy."""

import sys
from functools import partial

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QMessageBox,
    QWidget,
)

from android_connector.adb import check_system_dependencies, get_connected_devices, run_adb, scrcpy_version
from android_connector.config import DEFAULT_PINNED_PORT, build_scrcpy_args, load_config, save_config
from android_connector.dialogs import HelpDialog, PairDialog, SettingsDialog
from android_connector.instance import SingleInstance
from android_connector.scrcpy import ScrcpySession
from android_connector.styles import get_app_icon, load_stylesheet
from android_connector.tray import TrayController
from android_connector.ui import build_main_ui
from android_connector.worker import AdbCommandWorker, ConnectWorker

SINGLE_INSTANCE_KEY = "android-connector-single-instance"


class AndroidConnector(QWidget):
    """Main control panel window: composes panels, tray, and scrcpy session."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Android Connector")
        self.setWindowIcon(get_app_icon())
        self.setMinimumWidth(460)

        self.config = load_config()
        self.session = ScrcpySession(self)
        self.tray = TrayController(self)
        self.worker: ConnectWorker | None = None
        self._task_workers: set[AdbCommandWorker] = set()
        self._connecting = False
        self._pairing = False
        self.active_serial: str | None = None
        self.pending_restart = False
        self._restarting = False
        self._loading_ui = True
        self._force_quit = False
        scrcpy_ver = scrcpy_version()
        self._scrcpy_supports_timeout = scrcpy_ver is None or scrcpy_ver >= (3, 0)

        build_main_ui(self)
        self.init_tray()
        self.apply_config_to_ui()
        self._loading_ui = False
        self.update_ui_state()

        # Debounced config persistence for rapid text edits
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(600)
        self._save_timer.timeout.connect(self.save_current_config)

        self.refresh_devices()

    # ------------------------------------------------------------------ infra

    def spawn_task(self, task, description: str = "", on_result=None) -> AdbCommandWorker:
        """Run a blocking callable on a worker thread and keep a reference alive."""
        worker = AdbCommandWorker(task, description, self)
        if on_result is not None:
            worker.result_ready.connect(on_result)
        worker.finished.connect(partial(self._task_workers.discard, worker))
        self._task_workers.add(worker)
        worker.start()
        return worker

    def spawn_adb(self, args: list[str], timeout: int = 4, on_result=None) -> AdbCommandWorker:
        """Run a single adb command off the GUI thread."""
        return self.spawn_task(lambda: run_adb(args, timeout=timeout), on_result=on_result)

    def set_device_setting(self, key: str, value: str):
        """Apply an adb system setting on the active device."""
        if self.active_serial:
            self.spawn_adb(
                ["-s", self.active_serial, "shell", "settings", "put", "system", key, value],
                timeout=4,
            )

    def save_current_config(self):
        self.config = {
            "ip": self.conn.ip_edit.text().strip(),
            "port": self.conn.port_edit.text().strip(),
            "pinned_port": self.pinned_port,
            "pin_port": self.pin_port,
            "audio": self.opts.audio_cb.isChecked(),
            "keep_awake": self.opts.keep_awake_cb.isChecked(),
            "show_touches": self.opts.show_touches_cb.isChecked(),
            "always_on_top": self.opts.always_on_top_cb.isChecked(),
            "hide_to_tray": self.hide_to_tray,
            "profile": self.opts.profile_combo.currentData(),
        }
        save_config(self.config)

    def init_tray(self):
        self.session.error_occurred.connect(self._on_scrcpy_error)
        self.session.finished.connect(self.on_scrcpy_finished)
        self.tray.activate_requested.connect(self.toggle_panel)
        self.tray.settings_requested.connect(self.open_settings_dialog)
        self.tray.help_requested.connect(self.open_help_dialog)
        self.tray.audio_toggled.connect(self.on_tray_audio_toggled)
        self.tray.awake_toggled.connect(self.on_tray_awake_toggled)
        self.tray.touches_toggled.connect(lambda checked: self.opts.show_touches_cb.setChecked(checked))
        self.tray.wake_requested.connect(self.wake_screen)
        self.tray.start_stop_requested.connect(self.on_tray_start_stop)
        self.tray.quit_requested.connect(self.quit_app)
        self.tray.show()

    # ------------------------------------------------------------- panel ops

    def toggle_panel(self):
        if self.isVisible():
            self.hide()
        else:
            self.show_panel()

    def show_panel(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def open_help_dialog(self):
        HelpDialog(self).exec()

    def open_settings_dialog(self):
        dlg = SettingsDialog(self.pinned_port, self.pin_port, self.hide_to_tray, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new_port = dlg.pinned_port_edit.text().strip()
        new_pin = dlg.pin_port_cb.isChecked()
        new_hide = dlg.hide_to_tray_cb.isChecked()
        conn_changed = (new_port != self.pinned_port) or (new_pin != self.pin_port)

        self.pinned_port = new_port
        self.pin_port = new_pin
        self.hide_to_tray = new_hide
        self.conn.set_pinned_port_placeholder(self.pinned_port)
        self.save_current_config()

        if conn_changed and self.is_running():
            self.pending_restart = True
            self.update_ui_state()

    def quit_app(self):
        self._force_quit = True
        self.save_current_config()
        if self.is_running():
            self.stop_scrcpy()
        self.tray.hide()
        QApplication.quit()

    # --------------------------------------------------------------- config

    def apply_config_to_ui(self):
        self.pinned_port = (
            str(self.config.get("pinned_port", DEFAULT_PINNED_PORT)).strip() or DEFAULT_PINNED_PORT
        )
        self.pin_port = bool(self.config.get("pin_port", True))
        self.hide_to_tray = bool(self.config.get("hide_to_tray", True))
        self.conn.set_pinned_port_placeholder(self.pinned_port)
        self.conn.ip_edit.setText(self.config.get("ip", ""))
        self.conn.port_edit.setText(self.config.get("port", self.pinned_port))
        self.opts.audio_cb.setChecked(bool(self.config.get("audio", False)))
        self.opts.keep_awake_cb.setChecked(bool(self.config.get("keep_awake", True)))
        self.opts.show_touches_cb.setChecked(bool(self.config.get("show_touches", False)))
        self.opts.always_on_top_cb.setChecked(bool(self.config.get("always_on_top", False)))

        saved_profile = self.config.get("profile", "youtube_fhd")
        idx = self.opts.profile_combo.findData(saved_profile)
        if idx >= 0:
            self.opts.profile_combo.setCurrentIndex(idx)

    # ------------------------------------------------------------------ state

    def is_running(self) -> bool:
        return self.session.is_running()

    def sync_tray_state(self):
        self.tray.set_running(self.is_running(), self.active_serial)
        self.tray.set_toggles(
            self.opts.audio_cb.isChecked(),
            self.opts.keep_awake_cb.isChecked(),
            self.opts.show_touches_cb.isChecked(),
        )

    def update_ui_state(self):
        running = self.is_running()
        connecting = self._connecting
        restart_needed = running and self.pending_restart and not connecting

        self.conn.set_inputs_enabled(not connecting)
        self.conn.set_pair_enabled(not connecting and not self._pairing)
        self.wake_btn.setEnabled(running and bool(self.active_serial))
        self.stop_btn.setEnabled(running)

        if connecting:
            enabled, style, label = False, "primaryBtn", "⏳ Connecting..."
        elif restart_needed:
            enabled, style, label = True, "restartBtn", "🔄 Apply & Restart"
        else:
            enabled, style, label = True, "primaryBtn", "▶ Start Screen"

        self.start_btn.setEnabled(enabled)
        self.start_btn.setObjectName(style)
        self.start_btn.setText(label)
        self.notice_banner.setVisible(restart_needed)

        for btn in (self.start_btn, self.stop_btn):
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self.sync_tray_state()

    # --------------------------------------------------------------- devices

    def refresh_devices(self):
        self.spawn_task(
            get_connected_devices, "Device list refresh", on_result=self._populate_devices
        )

    def _populate_devices(self, serials: list[str]):
        self.conn.populate_devices(serials, self.conn.device_combo.currentData())

    def on_device_changed(self):
        if self._loading_ui:
            return
        if self.is_running():
            self.pending_restart = True
            self.update_ui_state()

    # -------------------------------------------------------------- options

    def on_connection_option_changed(self):
        if self._loading_ui:
            return
        self._save_timer.start()
        if self.is_running():
            self.pending_restart = True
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
        if self.is_running():
            val = "1" if self.opts.show_touches_cb.isChecked() else "0"
            self.set_device_setting("show_touches", val)
            self.status_label.setText(
                f"🟢 Connected ({self.active_serial}) — "
                f"touches {'enabled' if val == '1' else 'disabled'} live"
            )

    def wake_screen(self):
        if self.active_serial:
            self.spawn_adb(
                ["-s", self.active_serial, "shell", "input", "keyevent", "KEYCODE_WAKEUP"]
            )

    # ---------------------------------------------------------------- pairing

    def open_pair_dialog(self):
        dlg = PairDialog(self.conn.ip_edit.text().strip(), self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        ip = dlg.ip_edit.text().strip()
        port = dlg.port_edit.text().strip()
        code = dlg.code_edit.text().strip()

        self._pairing = True
        self.update_ui_state()
        self.status_label.setText("🟡 Pairing device...")
        worker = self.spawn_adb(["pair", f"{ip}:{port}", code], timeout=10)
        worker.result_ready.connect(partial(self._on_pair_done, ip))
        worker.error.connect(self._on_pair_error)

    def _on_pair_done(self, ip: str, result):
        self._pairing = False
        code, out = result
        if code == 0 and "successfully paired" in out.lower():
            self.conn.ip_edit.setText(ip)
            self.save_current_config()
            QMessageBox.information(
                self,
                "Paired!",
                "Device paired successfully.\n"
                "Now enter the main port shown in Wireless debugging and click Start Screen.",
            )
        else:
            self.status_label.setText(f"🔴 Pairing failed: {out}")
            QMessageBox.critical(self, "Pairing Failed", f"Could not pair device:\n{out}")
        self.update_ui_state()

    def _on_pair_error(self, msg: str):
        self._pairing = False
        self.status_label.setText(f"🔴 {msg}")
        self.update_ui_state()

    # ----------------------------------------------------------- connection

    def _on_tray_toggle(self, checkbox, checked: bool):
        """Mirror a tray toggle onto its checkbox and restart scrcpy if running."""
        checkbox.blockSignals(True)
        checkbox.setChecked(checked)
        checkbox.blockSignals(False)
        self.save_current_config()
        if self.is_running():
            self._restarting = True
            self.pending_restart = False
            self.stop_scrcpy()

    def on_tray_audio_toggled(self, checked: bool):
        self._on_tray_toggle(self.opts.audio_cb, checked)

    def on_tray_awake_toggled(self, checked: bool):
        self._on_tray_toggle(self.opts.keep_awake_cb, checked)

    def on_tray_start_stop(self):
        if self.is_running():
            self.stop_scrcpy()
        else:
            self.start_connection()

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
        preferred = self.conn.device_combo.currentData()
        self.worker = ConnectWorker(
            self.conn.ip_edit.text(),
            self.conn.port_edit.text(),
            self.pin_port,
            self.pinned_port,
            preferred_serial="" if preferred in (None, "auto") else preferred,
        )
        self.worker.progress.connect(lambda msg: self.status_label.setText(f"🟡 {msg}"))
        self.worker.succeeded.connect(self.on_connected)
        self.worker.failed.connect(self.on_connect_failed)
        self.worker.start()
        self.update_ui_state()

    def on_connected(self, serial: str, final_port: str, via_usb: bool):
        self._connecting = False
        self.active_serial = serial
        if not via_usb and final_port != self.conn.port_edit.text().strip():
            self.conn.port_edit.setText(final_port)
            self.save_current_config()
        self.launch_scrcpy(serial, via_usb)

    def on_connect_failed(self, msg: str):
        self._connecting = False
        self.status_label.setText(f"🔴 {msg}")
        self.show_panel()
        self.update_ui_state()

    # --------------------------------------------------------------- scrcpy

    def launch_scrcpy(self, serial: str, via_usb: bool):
        args = build_scrcpy_args(
            serial=serial,
            profile=self.opts.profile_combo.currentData(),
            audio=self.opts.audio_cb.isChecked(),
            keep_awake=self.opts.keep_awake_cb.isChecked(),
            always_on_top=self.opts.always_on_top_cb.isChecked(),
            show_touches=self.opts.show_touches_cb.isChecked(),
            supports_screen_off_timeout=self._scrcpy_supports_timeout,
        )
        mode = "USB" if via_usb else "Wi-Fi"
        self.status_label.setText(f"🟢 Connected via {mode} ({serial})")
        self.session.start(args)
        self.update_ui_state()

        if self.hide_to_tray and self.tray.tray.isVisible():
            self.hide()

    def _on_scrcpy_error(self, msg: str):
        if not self._restarting:
            self.status_label.setText(f"🔴 {msg}")
            self.show_panel()
            self.update_ui_state()

    def stop_scrcpy(self):
        if self.is_running():
            if self.opts.show_touches_cb.isChecked():
                # Reset the overlay on the device so it doesn't stay orphaned
                self.spawn_adb(
                    ["-s", self.active_serial, "shell", "settings",
                     "put", "system", "show_touches", "0"],
                    timeout=3,
                )
            self.session.stop()

    def on_scrcpy_finished(self, exit_code: int, output: str):
        if self._restarting:
            self._restarting = False
            # Always re-run full detection: robust even if the device dropped
            # during the restart, and it picks up any changed connection options.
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

    def closeEvent(self, event):
        self.save_current_config()
        if not self._force_quit and self.tray.tray.isVisible():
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
    app.setStyleSheet(load_stylesheet())

    # Single-instance: focus the existing window instead of spawning a duplicate
    instance = SingleInstance(SINGLE_INSTANCE_KEY, app)
    if instance.try_focus_existing():
        sys.exit(0)

    win = AndroidConnector()
    instance.client_connected.connect(win.show_panel)
    instance.start()

    missing = check_system_dependencies()
    if missing:
        QMessageBox.warning(
            win,
            "Missing Dependencies",
            f"The following required tools were not found in PATH: {', '.join(missing)}.\n\n"
            "Install them using your package manager (e.g. `sudo apt install scrcpy android-tools-adb`).",
        )

    if not win.hide_to_tray:
        win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
