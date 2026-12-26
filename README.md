# Glowdesk

A Linux lighting editor for the Glorious GMMK 2 96% ANSI and the Model O Wireless connected by cable. The app uses GTK 4.10+ and Linux hidraw on x86-64. No daemon or OpenRGB installation is required.

## Run

On Manjaro, install Python 3.11+, python-gobject, python-cairo, gtk4, acl and polkit. Start with `./run.sh`. Run `./install-launcher.sh` to add Glowdesk to the current user’s application menu. Rerun that script if you move this directory.

1. Choose a profile or enter a six-digit hex color. Select Solid or Breathe, then adjust brightness and speed. The preview is approximate. Effect timing depends on each device.
2. **Save profile** stores the current scene in `$XDG_CONFIG_HOME/glowdesk/profiles.json` (normally `~/.config/glowdesk/profiles.json`). Enter a new name for a separate profile. Reusing a name replaces that profile.
3. **Grant access** asks the desktop to run setfacl for the selected lighting interface. This grants your user read/write access until unplugged. Keep the device connected during authorization. The app itself runs unprivileged.
4. **Save to device** writes the scene. **Save to both** issues two independent saves. Each can succeed or fail separately. Launching, connecting and previewing never apply lighting.

### Mouse

Connect the Model O Wireless directly by USB cable, including through a hub (258A:2011). The wireless receiver is unsupported. Saving sets lighting mode and both wired and battery brightness. Successful transfer does not prove retention. Close Glowdesk, reconnect the mouse and inspect the lighting to confirm. A battery sleep state may switch off LEDs.

### Keyboard

Open **Keyboard setup** in the header at any time, even with the keyboard unplugged. The guide reads USB status once per second. It covers the factory Spacebar + B reconnect sequence, temporary loss of typing, bootloader detection, access grants, recovery and normal operation. It never writes firmware. A generic WB32 bootloader cannot identify the exact board on its own.

The factory firmware does not implement Glowdesk commands. The matching QMK target is [gmmk/gmmk2/p96/ansi](https://github.com/qmk/qmk_firmware/tree/6edd6171afbf32db7149817868f47aadf6259ebe/keyboards/gmmk/gmmk2/p96/ansi) (320F:504B, WB32F3G71). Verify the physical ANSI layout with horizontal Enter, model and controller revision before flashing. Obtain the appropriate stock recovery image first. Flashing replaces factory behavior and can erase profiles. Glowdesk does not flash devices.

The custom keymap starts with hot pink on a fresh QMK configuration. It retains QMK's Fn layer including brightness on Fn + Up/Down, hue on Fn + Z/X and effects on Fn + Left/Right. **Fn + Esc enters the bootloader.** Stock CORE shortcuts and profiles do not transfer.

The dedicated raw HID collection uses page FF60 and usage 47. A 32-byte GLW1 request contains effect (1 solid or 2 breathing), hue, saturation, value, speed and a 23-byte nonce. Firmware validates the command, applies the scene, flushes QMK RGB settings to nonvolatile storage and echoes the payload with ACK1. The acknowledgment confirms command handling. Verify retention with a power cycle.

### Monitor power

Settings and continuous illumination are separate. The keyboard follows QMK's USB suspend policy. The Dell U2724DE can supply standby USB power through Other USB Charging, but a suspended device can still turn its LEDs off. Test by saving, unplugging the laptop upstream cable, waiting for standby and reconnecting. Check both the standby appearance and the restored color. Neither requires an auto-start app when hardware storage works.

## Build and test

The app runs from source. Only building keyboard firmware requires the QMK tools, GNU Make, Arm embedded GCC, binutils and newlib. On a fresh checkout, from the project root, with the ARM toolchain on PATH:

```sh
mkdir -p .build-qmk
git clone https://github.com/qmk/qmk_firmware.git .build-qmk/qmk
git -C .build-qmk/qmk checkout 6edd6171afbf32db7149817868f47aadf6259ebe
git -C .build-qmk/qmk submodule update --init lib/chibios lib/chibios-contrib lib/lufa lib/printf
python -m venv .build-qmk/env
.build-qmk/env/bin/python -m pip install qmk
./build.sh
```

The output is `gmmk_gmmk2_p96_ansi_glowdesk.bin`. The build replaces only the glowdesk keymap in this dedicated QMK checkout. Build tools and images are excluded from Git.

```sh
/usr/bin/python -m unittest -v
G_DEBUG=fatal-warnings /usr/bin/python -m tests.ui_smoke
ruff check glowdesk tests
ruff format --check glowdesk tests
```

The GTK smoke test requires a display. It uses a temporary profile file. The firmware image test runs when the binary exists. None of these tests write to a peripheral.

## Credits

GPL-2.0-or-later. Keyboard layout adapted from Glorious LLC's QMK default keymap. Mouse report format based on Matt Silva's [OpenRGB SinowealthGMOWController](https://gitlab.com/CalcProgrammer1/OpenRGB/-/tree/be4e3c0f38e12f425b4c9a89775046df6ddb4f0f/Controllers/SinowealthController/SinowealthGMOWController). See LICENSE.
