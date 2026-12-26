#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base="$PWD/.build-qmk"
export PATH="$base/env/bin:$base/usr/bin:$PATH"
export XDG_CONFIG_HOME="$base/config" XDG_CACHE_HOME="$base/cache"
board=gmmk/gmmk2/p96/ansi
dest="$base/qmk/keyboards/$board/keymaps/glowdesk"
mkdir -p "$dest"
cp firmware/{config.h,keymap.c,rules.mk,rgb_matrix_user.inc,studio.h,studio_hid.h} "$dest/"
cd "$base/qmk"
make SKIP_GIT=yes -j4 "$board:glowdesk"
cp gmmk_gmmk2_p96_ansi_glowdesk.bin "$base/../"
mkdir -p "$base/../assets"
install -m644 gmmk_gmmk2_p96_ansi_glowdesk.bin "$base/../assets/glowdesk-v3.fw"
(cd "$base/../assets" && sha256sum glowdesk-v2.fw glowdesk-v3.fw > SHA256SUMS)
