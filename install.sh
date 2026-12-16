#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${HOME}/.local/share/applications"
ICON_DIR="${HOME}/.local/share/icons/hicolor/scalable/apps"
BIN_PATH="${HOME}/.local/bin/android-connector"

if ! command -v uv >/dev/null 2>&1; then
    echo "Error: 'uv' is required to install Android Connector."
    echo "Install it from https://docs.astral.sh/uv/getting-started/installation/"
    exit 1
fi

echo "Installing android-connector via uv..."
uv tool install --force "${SCRIPT_DIR}"

mkdir -p "${APP_DIR}" "${ICON_DIR}" "${HOME}/.local/share/icons/hicolor/48x48/apps"
cp "${SCRIPT_DIR}/assets/android-connector.svg" "${ICON_DIR}/android-connector.svg"
cp "${SCRIPT_DIR}/assets/android-connector.svg" "${HOME}/.local/share/icons/hicolor/48x48/apps/android-connector.svg"

# Rebuild the icon cache so the new icon is picked up by GTK/Qt themes
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "${HOME}/.local/share/icons/hicolor" 2>/dev/null || true
fi

sed "s|@EXEC_PATH@|${BIN_PATH}|g" \
    "${SCRIPT_DIR}/assets/android-connector.desktop.in" \
    > "${APP_DIR}/android-connector.desktop"

if command -v desktop-file-validate >/dev/null 2>&1; then
    desktop-file-validate "${APP_DIR}/android-connector.desktop"
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APP_DIR}" || true
fi

echo "Installed successfully!"
echo "You can now launch 'Android Connector' from your application menu or run: android-connector"
