"""QThread workers that keep blocking ADB operations off the GUI thread."""

import time
from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QThread, pyqtSignal

from android_connector.adb_commands import get_connected_devices, run_adb
from android_connector.config import DEFAULT_PINNED_PORT, is_valid_port

CONNECT_TIMEOUT = 8


def adb_connect(target: str) -> tuple[bool, str]:
    """Run `adb connect` and treat both success wordings as OK."""
    code, out = run_adb(["connect", target], timeout=CONNECT_TIMEOUT)
    low = out.lower()
    ok = code == 0 and ("connected to" in low or "already connected" in low)
    return ok, out


class ConnectWorker(QThread):
    """Handles USB detection, Wi-Fi connection, preferred-device pinning, and auto-port pinning."""

    progress = pyqtSignal(str)
    succeeded = pyqtSignal(str, str, bool)  # serial, final_port, via_usb
    failed = pyqtSignal(str)

    def __init__(
        self,
        ip: str,
        port: str,
        pin_port: bool,
        pinned_port: str,
        preferred_serial: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.ip = ip.strip()
        self.port = port.strip()
        self.pin_port = pin_port
        self.pinned_port = pinned_port.strip() or DEFAULT_PINNED_PORT
        self.preferred_serial = preferred_serial.strip()

    def run(self):
        devices = get_connected_devices()

        if self.preferred_serial:
            self._run_with_preferred_serial(devices)
            return

        # Prioritize USB cable if an Android device is connected via USB
        usb_devices = [d for d in devices if ":" not in d]
        if usb_devices:
            self.progress.emit(f"USB device detected ({usb_devices[0]})...")
            self.succeeded.emit(usb_devices[0], self.port, True)
            return

        if not self.ip or not self.port:
            self.failed.emit("Enter the device IP and Port (or connect it via USB cable).")
            return
        if not is_valid_port(self.port, min_port=1):
            self.failed.emit("Enter a valid Wi-Fi port between 1 and 65535.")
            return

        self._connect_wifi(devices)

    def _run_with_preferred_serial(self, devices: list[str]):
        if self.preferred_serial in devices:
            self.succeeded.emit(
                self.preferred_serial, self.port, ":" not in self.preferred_serial
            )
            return
        if ":" in self.preferred_serial:
            self.progress.emit(f"Connecting over Wi-Fi to {self.preferred_serial}...")
            ok, out = adb_connect(self.preferred_serial)
            if ok:
                self.succeeded.emit(self.preferred_serial, self.port, False)
            else:
                self.failed.emit(f"Unable to connect to {self.preferred_serial}.\n{out}")
        else:
            self.failed.emit(
                f"Device {self.preferred_serial} is no longer connected. "
                "Refresh the device list or switch back to Auto."
            )

    def _connect_wifi(self, devices: list[str]):
        target = f"{self.ip}:{self.port}"

        # Reuse existing connection if already connected
        if target in devices:
            serial = target
        else:
            self.progress.emit(f"Connecting over Wi-Fi to {target}...")
            ok, out = adb_connect(target)
            if not ok:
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

        # Auto-pin fixed TCP/IP port if enabled and not already on that port
        if self.pin_port and self.port != self.pinned_port:
            pinned_serial = self._pin_port(serial)
            if pinned_serial:
                serial = pinned_serial
                final_port = self.pinned_port

        self.succeeded.emit(serial, final_port, False)

    def _pin_port(self, serial: str) -> str | None:
        """Switch the device to the fixed TCP/IP port; return the new serial or None."""
        self.progress.emit(f"Pinning port {self.pinned_port} on device for future sessions...")
        code, _ = run_adb(["-s", serial, "tcpip", self.pinned_port], timeout=CONNECT_TIMEOUT)
        if code != 0:
            return None
        time.sleep(1.8)
        pinned = f"{self.ip}:{self.pinned_port}"
        if adb_connect(pinned)[0]:
            run_adb(["disconnect", serial], timeout=4)
            run_adb(["-s", pinned, "wait-for-device"], timeout=5)
            time.sleep(0.5)
            return pinned
        return None


class AdbCommandWorker(QThread):
    """Runs a single blocking callable (typically one adb invocation) off the GUI thread."""

    result_ready = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, task: Callable[[], Any], description: str = "", parent=None):
        super().__init__(parent)
        self._task = task
        self._description = description

    def run(self):
        try:
            self.result_ready.emit(self._task())
        except Exception as exc:  # surface unexpected errors instead of crashing the app
            self.error.emit(f"{self._description}: {exc}" if self._description else str(exc))
