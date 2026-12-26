# Build and test Glowdesk

Start in a [source checkout](https://github.com/moon-cat-997/glowdesk). The app runs from source. Only building keyboard firmware requires the QMK tools, GNU Make, Arm embedded GCC, binutils and newlib. On a fresh checkout, from the project root, with the ARM toolchain on PATH:

```sh
mkdir -p .build-qmk
git clone https://github.com/qmk/qmk_firmware.git .build-qmk/qmk
git -C .build-qmk/qmk checkout 6edd6171afbf32db7149817868f47aadf6259ebe
git -C .build-qmk/qmk submodule update --init lib/chibios lib/chibios-contrib lib/lufa lib/printf
python -m venv .build-qmk/env
.build-qmk/env/bin/python -m pip install qmk
./build.sh
```

The output is `gmmk_gmmk2_p96_ansi_glowdesk.bin`. The build refreshes `assets/glowdesk-v3.fw` and the checksums of both packaged images. The build replaces only the glowdesk keymap in this dedicated QMK checkout. The local toolchain, backups and raw .bin outputs stay outside Git.

```sh
bash tests/install.sh
/usr/bin/python3 -m unittest -v
/usr/bin/python3 -m tests.ui_smoke
/usr/bin/python3 -m tests.studio_ui_smoke
/usr/bin/python3 -m tests.studio_flow
cc -std=c11 -Wall -Wextra -Werror tests/studio_firmware.c -lm -o /tmp/glowdesk-fw-test
/tmp/glowdesk-fw-test
ruff check glowdesk tests
ruff format --check glowdesk tests
```

The GTK smoke tests require a display and use temporary settings. The image test checks the bundled USB identifiers. The installer test uses an isolated home directory. None of these tests write to a peripheral.

## Credits

Glowdesk is GPL-2.0-or-later. The [WB32 helper](https://github.com/moon-cat-997/glowdesk/blob/main/vendor/wb32/README.md) is a separate Apache-2.0 program. The firmware is built from the pinned QMK revision above plus [our keymap and custom effects](https://github.com/moon-cat-997/glowdesk/tree/main/firmware). Keyboard layout adapted from Glorious LLC's QMK default keymap. Mouse report format based on Matt Silva's [OpenRGB SinowealthGMOWController](https://gitlab.com/CalcProgrammer1/OpenRGB/-/tree/be4e3c0f38e12f425b4c9a89775046df6ddb4f0f/Controllers/SinowealthController/SinowealthGMOWController). See [LICENSE](../LICENSE).
