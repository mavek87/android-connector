"""ADB and system dependency helpers."""

import shutil
import subprocess


def check_system_dependencies() -> list[str]:
    """Return a list of required external CLI tools missing from PATH."""
    missing = []
    for tool in ("adb", "scrcpy"):
        if shutil.which(tool) is None:
            missing.append(tool)
    return missing


def run_adb(args: list[str], timeout: int = 8) -> tuple[int, str]:
    """Execute an adb command and return (returncode, combined_output)."""
    try:
        res = subprocess.run(
            ["adb", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return res.returncode, (res.stdout + "\n" + res.stderr).strip()
    except subprocess.TimeoutExpired:
        return 1, "ADB command timed out"
    except FileNotFoundError:
        return 1, "adb not found on this system"


def parse_adb_devices(output: str) -> list[str]:
    """Parse `adb devices` output and return active device serials."""
    devices: list[str] = []
    for line in output.splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) >= 2 and parts[1] == "device":
            devices.append(parts[0])
    return devices


def get_connected_devices() -> list[str]:
    """Return currently connected and authorized ADB device serials."""
    code, out = run_adb(["devices"], timeout=5)
    if code != 0:
        return []
    return parse_adb_devices(out)
