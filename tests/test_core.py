"""Unit tests for Android Connector core logic."""

from pathlib import Path
from unittest.mock import patch

from android_connector.adb import check_system_dependencies, parse_adb_devices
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


def test_load_corrupt_config_falls_back_to_defaults(tmp_path: Path):
    cfg_file = tmp_path / "config.json"
    cfg_file.write_text("{not valid json", encoding="utf-8")
    assert load_config(cfg_file) == DEFAULT_CONFIG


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


def test_check_system_dependencies():
    with patch(
        "android_connector.adb.shutil.which",
        side_effect=lambda t: None if t == "scrcpy" else "/usr/bin/adb",
    ):
        assert check_system_dependencies() == ["scrcpy"]

    with patch("android_connector.adb.shutil.which", return_value="/usr/bin/tool"):
        assert check_system_dependencies() == []
