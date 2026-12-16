# Android Connector

A lightweight **PyQt6** desktop control panel and system tray controller for mirroring and controlling Android devices on Linux using [`scrcpy`](https://github.com/Genymobile/scrcpy) and `adb` over **USB** or **Wi-Fi**.

## Features

- **Automatic USB / Wi-Fi Detection:** Prioritizes USB-attached devices automatically; falls back to Wireless ADB (`ip:port`) when unplugged.
- **Auto-Pin Fixed ADB Port:** Automatically runs `adb tcpip <port>` (default `5555`, configurable in **Settings**) after connecting over Wireless Debugging, so you don't have to re-read Android's random port until your device reboots.
- **Built-in Wireless Pairing:** Pair new Android 11+ devices using the 6-digit Wireless Debugging pairing code directly from the **Pair...** dialog.
- **Quality Profiles:**
  - `YouTube Full HD` — 1920px max size, 60 fps, 16 Mbps
  - `Native Max` — native resolution, 60 fps, 20 Mbps
  - `Wi-Fi Light` — 1280px max size, 30 fps, 6 Mbps
- **Live & Session Controls:**
  - *Live (no restart):* Toggle **Show screen touches** (`show_touches`) and **Wake Screen** (`KEYCODE_WAKEUP`).
  - *Session options (~1s restart banner):* Quality profile, **Device audio**, **Keep screen awake** (`--screen-off-timeout=3600`), and **Always on top**.
- **System Tray Integration:** Custom-drawn Android icon (white when idle, green `#3ddc84` when active) with quick toggles, **Open Control Panel**, **Wake Screen**, and **Quit**.
- **Single-Instance Lock:** Launching the app again focuses the existing window instead of opening a duplicate instance.

## Prerequisites

Make sure `adb`, `scrcpy` (**>= 3.0** recommended), and [`uv`](https://docs.astral.sh/uv/) are installed on your Linux system:

> **scrcpy 3.0+** is required for the "Keep screen awake" feature to use `--screen-off-timeout`.
> On older scrcpy (2.x, e.g. the apt package on Ubuntu 22.04/24.04) Android Connector automatically
> falls back to `--stay-awake`, which only keeps the device awake while it is plugged in / on AC power.

**Ubuntu / Debian:**
```bash
sudo apt update
sudo apt install scrcpy android-tools-adb
```

> The apt `scrcpy` on Ubuntu 22.04/24.04 is 2.x — functional, but see the note above about `--stay-awake`.

**Fedora:**
```bash
sudo dnf install scrcpy android-tools
```

**Arch Linux:**
```bash
sudo pacman -S scrcpy android-tools
```

> **Note:** On older Ubuntu/Debian releases where the apt `scrcpy` package is outdated, consider installing the latest `scrcpy` release from [Genymobile/scrcpy](https://github.com/Genymobile/scrcpy/blob/master/doc/linux.md).

## Installation

Clone the repository and run the installer script (uses `uv tool install` and sets up the `.desktop` entry and application icon):

```bash
git clone https://github.com/mavek87/android-connector.git
cd android-connector
./install.sh
```

Or run directly without installing the desktop entry:

```bash
uv run android-connector
```

### Uninstall

```bash
./uninstall.sh
```

User configuration is stored in `~/.config/android-connector/config.json` and is preserved on uninstall.

## First-Time Android Setup

1. On your Android device, open **Settings → About phone → Software information** and tap **Build number** 7 times to enable **Developer options**.
2. Open **Settings → Developer options** and enable:
   - **USB debugging** (for USB cable connections)
   - **Wireless debugging** (for Wi-Fi connections)

### Connecting via USB
Plug in your device via USB, accept the *"Allow USB debugging?"* prompt on the phone, and click **Start Screen**.

### Connecting via Wi-Fi
1. *(First time per PC)* On the phone, open **Wireless debugging → Pair device with pairing code**.
2. Keep the popup open, click **Pair...** in Android Connector, enter the device IP, pairing port, and 6-digit code, then click **OK**.
3. Enter the device **IP** and main **Port** shown on the **Wireless debugging** screen and click **Start Screen**.
4. With **Auto-pin fixed port** enabled in **⚙ Settings**, Android Connector switches the device to port `5555` for subsequent sessions until the next reboot.

## Development

```bash
# Sync dependencies (including pytest and ruff)
uv sync --dev

# Run unit tests
uv run pytest

# Run linter
uv run ruff check src tests
```

## License

[MIT](LICENSE)
