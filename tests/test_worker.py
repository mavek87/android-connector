"""Tests for ConnectWorker: USB priority, Wi-Fi connect, and auto-port pinning.

ConnectWorker.run() is invoked synchronously; signals are captured via lists.
"""

import time
from unittest.mock import patch

import pytest

from android_connector.config import DEFAULT_PINNED_PORT


@pytest.fixture
def worker_calls():
    """Capture ConnectWorker signals and patch adb layer + sleeps."""
    from android_connector import workers as worker

    captured = {"progress": [], "succeeded": [], "failed": []}
    with (
        patch.object(worker, "get_connected_devices", return_value=[]),
        patch.object(worker, "run_adb", return_value=(0, "connected to device")),
        patch.object(time, "sleep"),
    ):
        yield captured


def make_worker(captured, ip="192.168.1.50", port="5555", pin_port=True, pinned="5555", serial=""):
    from android_connector.workers import ConnectWorker

    w = ConnectWorker(ip, port, pin_port, pinned, preferred_serial=serial)
    w.progress.connect(captured["progress"].append)
    w.succeeded.connect(lambda s, p, u: captured["succeeded"].append((s, p, u)))
    w.failed.connect(captured["failed"].append)
    return w


def test_usb_device_is_prioritized(worker_calls):
    with patch("android_connector.workers.get_connected_devices", return_value=["ABC123", "10.0.0.9:5555"]):
        w = make_worker(worker_calls, ip="", port="")
        w.run()
    assert worker_calls["succeeded"] == [("ABC123", "", True)]
    assert worker_calls["failed"] == []


def test_no_usb_and_no_credentials_fails(worker_calls):
    w = make_worker(worker_calls, ip="", port="")
    w.run()
    assert worker_calls["succeeded"] == []
    assert len(worker_calls["failed"]) == 1
    assert "IP" in worker_calls["failed"][0]


def test_invalid_wifi_port_fails_without_calling_adb(worker_calls):
    with patch("android_connector.workers.run_adb") as mock_adb:
        w = make_worker(worker_calls, ip="192.168.1.50", port="abc")
        w.run()
    mock_adb.assert_not_called()
    assert worker_calls["succeeded"] == []
    assert len(worker_calls["failed"]) == 1
    assert "port" in worker_calls["failed"][0].lower()


def test_existing_connection_is_reused_without_connect(worker_calls):
    with patch("android_connector.workers.get_connected_devices", return_value=["192.168.1.50:5555"]):
        with patch("android_connector.workers.run_adb") as mock_adb:
            mock_adb.return_value = (0, "connected to 192.168.1.50:5555")
            w = make_worker(worker_calls, ip="192.168.1.50", port="5555")
            w.run()
    assert worker_calls["succeeded"] == [("192.168.1.50:5555", "5555", False)]
    # No `adb connect` nor `adb tcpip` should have been issued
    issued = [call[0][0] for call in mock_adb.call_args_list]
    assert not any("connect" in cmd for cmd in issued)


def test_wifi_connect_success(worker_calls):
    adb_calls = []

    def fake_adb(args, timeout=8):
        adb_calls.append(args)
        return 0, "connected to 192.168.1.50:41234"

    with patch("android_connector.workers.run_adb", side_effect=fake_adb):
        w = make_worker(worker_calls, ip="192.168.1.50", port="41234", pin_port=False)
        w.run()
    assert worker_calls["succeeded"] == [("192.168.1.50:41234", "41234", False)]
    assert ["connect", "192.168.1.50:41234"] in adb_calls


def test_wifi_connect_failure_reports_error(worker_calls):
    with patch("android_connector.workers.run_adb", return_value=(1, "failed to connect")):
        w = make_worker(worker_calls, ip="192.168.1.50", port="41234")
        w.run()
    assert worker_calls["succeeded"] == []
    assert len(worker_calls["failed"]) == 1
    assert "192.168.1.50:41234" in worker_calls["failed"][0]


def test_auto_pin_moves_device_to_fixed_port(worker_calls):
    adb_calls = []

    def fake_adb(args, timeout=8):
        adb_calls.append(args)
        if args[:1] == ["connect"]:
            return 0, "connected to " + args[1]
        return 0, "OK"

    with patch("android_connector.workers.run_adb", side_effect=fake_adb):
        w = make_worker(worker_calls, ip="192.168.1.50", port="41234", pin_port=True, pinned="5555")
        w.run()

    # Pinning sequence: tcpip 5555 -> connect ip:5555 -> disconnect old -> wait-for-device
    assert ["-s", "192.168.1.50:41234", "tcpip", "5555"] in adb_calls
    assert ["connect", "192.168.1.50:5555"] in adb_calls
    assert ["disconnect", "192.168.1.50:41234"] in adb_calls
    assert ["-s", "192.168.1.50:5555", "wait-for-device"] in adb_calls
    assert worker_calls["succeeded"] == [("192.168.1.50:5555", "5555", False)]


def test_pin_failure_falls_back_to_random_port(worker_calls):
    def fake_adb(args, timeout=8):
        if args[:1] == ["connect"]:
            return 0, "connected to " + args[1]
        if "tcpip" in args:
            return 1, "cannot switch to TCP/IP mode"
        return 0, "OK"

    with patch("android_connector.workers.run_adb", side_effect=fake_adb):
        w = make_worker(worker_calls, ip="192.168.1.50", port="41234", pin_port=True, pinned="5555")
        w.run()
    assert worker_calls["succeeded"] == [("192.168.1.50:41234", "41234", False)]


def test_pinning_disabled_keeps_random_port(worker_calls):
    def fake_adb(args, timeout=8):
        if args[:1] == ["connect"]:
            return 0, "connected to " + args[1]
        return 0, "OK"

    with patch("android_connector.workers.run_adb", side_effect=fake_adb):
        w = make_worker(worker_calls, ip="192.168.1.50", port="41234", pin_port=False)
        w.run()
    assert worker_calls["succeeded"] == [("192.168.1.50:41234", "41234", False)]


def test_preferred_usb_serial_is_used_directly(worker_calls):
    with patch("android_connector.workers.get_connected_devices", return_value=["ABC123", "10.0.0.9:5555"]):
        w = make_worker(worker_calls, serial="10.0.0.9:5555", ip="10.0.0.9", port="5555")
        w.run()
    assert worker_calls["succeeded"] == [("10.0.0.9:5555", "5555", False)]


def test_preferred_wifi_serial_connects_when_absent(worker_calls):
    adb_calls = []

    def fake_adb(args, timeout=8):
        adb_calls.append(args)
        return 0, "connected to 10.0.0.9:5555"

    with patch("android_connector.workers.get_connected_devices", return_value=[]):
        with patch("android_connector.workers.run_adb", side_effect=fake_adb):
            w = make_worker(worker_calls, serial="10.0.0.9:5555", ip="10.0.0.9", port="5555", pin_port=False)
            w.run()
    assert ["connect", "10.0.0.9:5555"] in adb_calls
    assert worker_calls["succeeded"] == [("10.0.0.9:5555", "5555", False)]


def test_preferred_gone_usb_serial_fails(worker_calls):
    with patch("android_connector.workers.get_connected_devices", return_value=[]):
        w = make_worker(worker_calls, serial="ABC123", ip="", port="")
        w.run()
    assert worker_calls["succeeded"] == []
    assert len(worker_calls["failed"]) == 1
    assert "ABC123" in worker_calls["failed"][0]


def test_default_pinned_port_is_5555():
    assert DEFAULT_PINNED_PORT == "5555"


def test_adb_command_worker_emits_result(qapp):
    from android_connector.workers import AdbCommandWorker

    results = []
    w = AdbCommandWorker(lambda: (0, "ok"), "test task")
    w.result_ready.connect(results.append)
    w.run()
    assert results == [(0, "ok")]


def test_adb_command_worker_emits_error_on_exception(qapp):
    from android_connector.workers import AdbCommandWorker

    def boom():
        raise RuntimeError("kaboom")

    errors = []
    w = AdbCommandWorker(boom, "test task")
    w.error.connect(errors.append)
    w.run()
    assert errors == ["test task: kaboom"]
