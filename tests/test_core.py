"""Unit tests for Android Connector core logic."""

import subprocess
from pathlib import Path
from unittest.mock import patch

from android_connector.adb_commands import (
    check_system_dependencies,
    get_connected_devices,
    parse_adb_devices,
    run_adb,
    scrcpy_version,
)
from android_connector.config import (
    DEFAULT_CONFIG,
    build_scrcpy_args,
    is_valid_port,
    load_config,
    save_config,
)


def test_is_valid_port():
    assert is_valid_port("5555") is True
    assert is_valid_port("1024") is True
    assert is_valid_port("65535") is True
    assert is_valid_port(" 5555 ") is True
    assert is_valid_port("1023") is False
    assert is_valid_port("65536") is False
    assert is_valid_port("0") is False
    assert is_valid_port("abc") is False
    assert is_valid_port("") is False


def test_load_and_save_config(tmp_path: Path):
    cfg_file = tmp_path / "config.json"

    # Missing file returns defaults
    loaded = load_config(cfg_file)
    assert loaded == DEFAULT_CONFIG

    # Partial file merges with defaults
    cfg_file.write_text('{"ip": "192.168.1.50", "audio": true}', encoding="utf-8")
    merged = load_config(cfg_file)
    assert merged["ip"] == "192.168.1.50"
    assert merged["audio"] is True
    assert merged["pinned_port"] == DEFAULT_CONFIG["pinned_port"]

    # Save & reload roundtrip
    merged["profile"] = "wifi_light"
    save_config(merged, cfg_file)
    reloaded = load_config(cfg_file)
    assert reloaded["profile"] == "wifi_light"


def test_load_corrupt_config_falls_back_to_defaults(tmp_path: Path, caplog):
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text("{not valid json", encoding="utf-8")
    with caplog.at_level("WARNING", logger="android_connector.config"):
        assert load_config(cfg_file) == DEFAULT_CONFIG
    assert "Failed to load config" in caplog.text


def test_save_config_logs_warning_on_error(tmp_path: Path, caplog):
    # Point config_file at a directory so write_text raises IsADirectoryError
    bad_target = tmp_path / "dir_not_file"
    bad_target.mkdir()
    with caplog.at_level("WARNING", logger="android_connector.config"):
        save_config(DEFAULT_CONFIG, bad_target)
    assert "Failed to save config" in caplog.text


def test_build_scrcpy_args_profiles_and_flags():
    args_fhd = build_scrcpy_args(
        serial="192.168.1.50:5555",
        profile="youtube_fhd",
        audio=False,
        keep_awake=True,
        always_on_top=True,
        show_touches=True,
    )
    assert args_fhd[:3] == ["-s", "192.168.1.50:5555", "--window-title=Android Screen"]
    assert "--max-size=1920" in args_fhd
    assert "--video-bit-rate=16M" in args_fhd
    assert "--max-fps=60" in args_fhd
    assert "--no-audio" in args_fhd
    assert "--screen-off-timeout=3600" in args_fhd
    assert "--always-on-top" in args_fhd
    assert "--show-touches" in args_fhd

    args_native = build_scrcpy_args(
        serial="ABC123",
        profile="native_max",
        audio=True,
        keep_awake=False,
        always_on_top=False,
        show_touches=False,
    )
    assert "--video-bit-rate=20M" in args_native
    assert "--no-audio" not in args_native
    assert "--screen-off-timeout=3600" not in args_native
    assert "--always-on-top" not in args_native
    assert "--show-touches" not in args_native

    args_light = build_scrcpy_args(serial="ABC123", profile="wifi_light")
    assert "--max-size=1280" in args_light
    assert "--max-fps=30" in args_light


def test_build_scrcpy_args_keep_awake_fallback_for_old_scrcpy():
    args = build_scrcpy_args(
        serial="ABC123", keep_awake=True, supports_screen_off_timeout=False
    )
    assert "--stay-awake" in args
    assert "--screen-off-timeout=3600" not in args

    args_modern = build_scrcpy_args(serial="ABC123", keep_awake=True)
    assert "--screen-off-timeout=3600" in args_modern
    assert "--stay-awake" not in args_modern


def test_scrcpy_version_parsing():
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="scrcpy 2.4\nhttps://github.com/Genymobile/scrcpy\n", stderr=""
        )
        assert scrcpy_version() == (2, 4)

    with patch("subprocess.run", side_effect=FileNotFoundError):
        assert scrcpy_version() is None

    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=1, stdout="", stderr="err")
        assert scrcpy_version() is None


def test_parse_adb_devices():
    sample = (
        "List of devices attached\n"
        "R58M1234567\tdevice\n"
        "192.168.1.50:5555\tdevice\n"
        "192.168.1.51:5555\toffline\n"
        "emulator-5554\tunauthorized\n"
        "\n"
    )
    assert parse_adb_devices(sample) == ["R58M1234567", "192.168.1.50:5555"]


def test_run_adb_success():
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="connected to 1.2.3.4:5555\n", stderr=""
        )
        code, out = run_adb(["connect", "1.2.3.4:5555"])
    assert code == 0
    assert "connected to" in out
    mock_run.assert_called_once()
    called_args = mock_run.call_args[0][0]
    assert called_args[0] == "adb"
    assert called_args[1:] == ["connect", "1.2.3.4:5555"]


def test_run_adb_merges_stdout_and_stderr():
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="out-part", stderr="err-part"
        )
        code, out = run_adb(["devices"])
    assert code == 1
    assert "out-part" in out
    assert "err-part" in out


def test_run_adb_timeout():
    with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="adb", timeout=8)):
        code, out = run_adb(["devices"], timeout=8)
    assert code == 1
    assert "timed out" in out.lower()


def test_run_adb_missing_binary():
    with patch("subprocess.run", side_effect=FileNotFoundError):
        code, out = run_adb(["devices"])
    assert code == 1
    assert "not found" in out.lower()


def test_get_connected_devices_returns_parsed_serials():
    adb_output = "List of devices attached\nR58M1234567\tdevice\n10.0.0.5:5555\toffline\n"
    with patch("android_connector.adb_commands.run_adb", return_value=(0, adb_output)):
        assert get_connected_devices() == ["R58M1234567"]


def test_get_connected_devices_on_adb_failure():
    with patch("android_connector.adb_commands.run_adb", return_value=(1, "daemon not running")):
        assert get_connected_devices() == []


def test_check_system_dependencies():
    with patch(
        "android_connector.adb_commands.shutil.which",
        side_effect=lambda t: None if t == "scrcpy" else "/usr/bin/adb",
    ):
        assert check_system_dependencies() == ["scrcpy"]

    with patch("android_connector.adb_commands.shutil.which", return_value="/usr/bin/tool"):
        assert check_system_dependencies() == []
