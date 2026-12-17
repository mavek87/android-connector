"""Configuration management, validation, and scrcpy argument builder."""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

CONFIG_DIR = Path.home() / ".config" / "android-connector"
CONFIG_FILE = CONFIG_DIR / "config.json"
DEFAULT_PINNED_PORT = "5555"

DEFAULT_CONFIG: dict = {
    "ip": "",
    "port": DEFAULT_PINNED_PORT,
    "pinned_port": DEFAULT_PINNED_PORT,
    "pin_port": True,
    "audio": False,
    "keep_awake": True,
    "show_touches": False,
    "always_on_top": False,
    "hide_to_tray": True,
    "profile": "youtube_fhd",
}

PROFILES: list[tuple[str, str]] = [
    ("youtube_fhd", "YouTube Full HD (1920px, 60 fps, 16 Mbps)"),
    ("native_max", "Native Max (60 fps, 20 Mbps)"),
    ("wifi_light", "Wi-Fi Light (1280px, 30 fps, 6 Mbps)"),
]

# scrcpy CLI flags per quality profile
PROFILE_ARGS: dict[str, list[str]] = {
    "youtube_fhd": ["--max-size=1920", "--video-bit-rate=16M", "--max-fps=60"],
    "native_max": ["--video-bit-rate=20M", "--max-fps=60"],
    "wifi_light": ["--max-size=1280", "--video-bit-rate=6M", "--max-fps=30"],
}


def is_valid_port(port: str, min_port: int = 1024) -> bool:
    """Return True if port is a valid TCP port in [min_port, 65535]."""
    val = port.strip()
    return val.isdigit() and min_port <= int(val) <= 65535


def load_config(config_file: Path = CONFIG_FILE) -> dict:
    """Load user configuration from disk, merging defaults for missing keys."""
    cfg = DEFAULT_CONFIG.copy()
    try:
        if config_file.exists():
            data = json.loads(config_file.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                cfg.update(data)
    except Exception as exc:
        logger.warning("Failed to load config from %s: %s", config_file, exc)
    return cfg


def save_config(cfg: dict, config_file: Path = CONFIG_FILE) -> None:
    """Persist user configuration to disk."""
    try:
        config_file.parent.mkdir(parents=True, exist_ok=True)
        config_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except Exception as exc:
        logger.warning("Failed to save config to %s: %s", config_file, exc)


def build_scrcpy_args(
    serial: str,
    profile: str = "youtube_fhd",
    audio: bool = False,
    keep_awake: bool = True,
    always_on_top: bool = False,
    show_touches: bool = False,
    supports_screen_off_timeout: bool = True,
) -> list[str]:
    """Build the CLI argument list for scrcpy."""
    args = [
        "-s",
        serial,
        "--window-title=Android Screen",
    ]

    args += PROFILE_ARGS.get(profile, [])

    if not audio:
        args.append("--no-audio")

    if keep_awake:
        if supports_screen_off_timeout:
            args.append("--screen-off-timeout=3600")
        else:
            # scrcpy < 3.0 has no --screen-off-timeout; --stay-awake is the fallback
            # (only effective while the device is plugged in / on AC power).
            args.append("--stay-awake")

    if always_on_top:
        args.append("--always-on-top")

    if show_touches:
        args.append("--show-touches")

    return args
