#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
root="$(pwd -P)"
desktop="${XDG_DATA_HOME:-$HOME/.local/share}/applications/io.glowdesk.Lighting.desktop"
mkdir -p "$(dirname "$desktop")"
cat > "$desktop" <<END
[Desktop Entry]
Name=Glowdesk
Comment=Control keyboard and mouse lighting
Exec="$root/run.sh"
Icon=$root/glowdesk.svg
Terminal=false
Type=Application
Categories=Settings;HardwareSettings;
END
