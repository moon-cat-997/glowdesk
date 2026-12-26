#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
export XDG_DATA_HOME="$stage/data space" XDG_CONFIG_HOME="$stage/config" HOME="$stage"
mkdir -p "$XDG_CONFIG_HOME/glowdesk"
echo '{"Test":{"color":"#FF1234"}}' > "$XDG_CONFIG_HOME/glowdesk/profiles.json"
for i in 1 2; do bash install.sh --local; done
grep -q FF1234 "$XDG_CONFIG_HOME/glowdesk/profiles.json"
desktop-file-validate "$XDG_DATA_HOME/applications/io.glowdesk.Lighting.desktop"
cd "$XDG_DATA_HOME/glowdesk/app"
assets/wb32 -V
(cd assets && sha256sum -c SHA256SUMS && test -s glowdesk-v2.fw && test -s glowdesk-v3.fw)
test -x run.sh
test -s docs/guide.md
test -s docs/media/effect-studio.gif
/usr/bin/python3 - <<'PYTEST'
from pathlib import Path
from glowdesk.studio import load_library
designs, palettes = load_library(Path("examples/neon-tide.json"))
wave = designs["Neon tide"]
assert wave.colors == palettes["Neon tide"]
assert wave.pattern == "Wave" and wave.overlay == "Pulse"
assert wave.mask == sum(1 << i for i in (38, 55, 56, 57))
PYTEST
/usr/bin/python -c 'from glowdesk.update import checked_image; from glowdesk.lighting import library; from glowdesk.__main__ import CONFIG; assert checked_image() and len(library(CONFIG)) >= 22'
