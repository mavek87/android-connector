#!/usr/bin/env bash
set -euo pipefail

APP_DIR="${HOME}/.local/share/applications"
ICON_PATH="${HOME}/.local/share/icons/hicolor/scalable/apps/android-connector.svg"
DESKTOP_PATH="${APP_DIR}/android-connector.desktop"

if command -v uv >/dev/null 2>&1; then
    uv tool uninstall android-connector || true
fi

rm -f "${DESKTOP_PATH}" "${ICON_PATH}"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APP_DIR}" || true
fi

echo "Android Connector uninstalled."
echo "Note: user configuration at ~/.config/android-connector/ was preserved."
