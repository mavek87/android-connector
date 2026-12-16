#!/usr/bin/env python3
"""Android Connector entry point."""

import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

from android_connector.adb_commands import check_system_dependencies
from android_connector.single_instance import SingleInstance
from android_connector.theme import get_app_icon, load_stylesheet
from android_connector.window import AndroidConnector

SINGLE_INSTANCE_KEY = "android-connector-single-instance"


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
