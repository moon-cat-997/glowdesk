#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base="$PWD/.build-qmk"
export PATH="$base/env/bin:$base/usr/bin:$PATH"
export XDG_CONFIG_HOME="$base/config" XDG_CACHE_HOME="$base/cache"
board=gmmk/gmmk2/p96/ansi
dest="$base/qmk/keyboards/$board/keymaps/glowdesk"
mkdir -p "$dest"
cp firmware/{config.h,keymap.c,rules.mk} "$dest/"
cd "$base/qmk"
make SKIP_GIT=yes -j4 "$board:glowdesk"
cp gmmk_gmmk2_p96_ansi_glowdesk.bin "$base/../"
