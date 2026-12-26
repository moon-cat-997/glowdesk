# Glowdesk

Control a Glorious GMMK 2 96% ANSI keyboard and a wired Model O Wireless from Linux. Preview 21 lighting profiles, customize colors and speed, then save effects to hardware. The app can close after saving. There is no background animation process.

## Install from GitHub

Choose **Code → Download ZIP**, extract the archive and open a terminal in the extracted folder. A Git clone works too. Close any older Glowdesk window, then run this as your normal desktop user.

```sh
bash install.sh
```

Open **Glowdesk** from your applications menu. You can remove the extracted folder. Run the same command from a newer checkout to update. Existing profiles and backups live outside the installed app.

- Tested on Manjaro x86-64. The installer can request missing dependencies via pacman, apt or dnf. Requires Python 3.11+, GTK 4.10+, PyGObject with Cairo, a C compiler, libusb development headers, polkit and acl. No QMK toolchain or Windows software is required to install.
- The optional USB rule uses sudo to grant the active desktop user access to the two lighting interfaces on reconnect. Review [70-glowdesk.rules](70-glowdesk.rules) first. Unplug and reconnect the devices once after enabling it. Otherwise **Grant access** in the app requests temporary access to the selected interface.
- For a fully local installation when dependencies are present, run `bash install.sh --local`. This skips package management and system rules. The launcher runs `~/.local/share/glowdesk/app/run.sh` by default. Installation never writes to either peripheral.

## First session

1. Connect the Model O Wireless by **USB cable** (258A:2011). Its wireless receiver is unsupported. The mouse works independently of keyboard setup.
2. Connect the **GMMK 2 96% ANSI** (320F:504B) normally. Open **Keyboard setup** before touching the cable. If you see **Glowdesk v3 ready**, skip the firmware steps. A v2 keyboard still runs all 11 standard patterns.
3. Pick a profile from the searchable menu. Try **Northern lights**, **Perseid** or **Ink drops**. The preview simulates keystrokes for Ripple and never captures your typing.
4. Choose **Apply to keyboard**, **Apply to mouse** or **Apply to both**. Applying to both performs two independent writes. Review each result. Click **?** for help.

### Create your own profile

Search by any part of a profile name, in any capitalization. **Selected** marks the preview. **Keyboard** and **Mouse** mark the profiles active on each device according to Glowdesk. Both badges can appear on one row. An **earlier** label means the device received an older version of that profile.

Edit any built-in profile to try a different color, effect, speed or brightness. **Duplicate** creates a custom profile from the current preview, including your edits. The built-in original stays intact.

- When you apply an edited built-in profile, choose **Create profile…** to name and save a copy before applying, or **Apply without saving** to change only the selected devices. Glowdesk records the applied lighting as **Device settings**.
- When switching away from an edited built-in profile, choose **Keep editing** to stay or **Discard and switch** to leave. Returning to the built-in profile restores its original settings in the preview.
- For custom profiles, use **Save profile** to save edits locally. The pencil beside the picker renames the profile without saving pending edits. The trash can asks for confirmation before deleting it. Neither action changes the lighting on your devices.

At startup Glowdesk requests the keyboard's live lighting settings and matches them to a profile when possible. The updated v2 and v3 firmware support this query. Earlier v2 firmware ignores it. The mouse integration cannot read back lighting.

When live settings are unavailable, Glowdesk previews the most recent successful device save among connected devices, or the most recent save if both are offline. It tracks each device separately in `applied.json` alongside your profiles. A preview, local edit, failed write or access grant never counts as a device save. Without history or a live response, the first profile is a preview only. **Device settings** shows a snapshot if the original profile changed. Startup never applies lighting.

If you customized a built-in profile in an older version, its edits appear in a separate custom copy.

### One-time keyboard setup

Only proceed with the **96% ANSI model** with horizontal Enter and WB32F3G71 controller. ISO, 65%, other controllers and other GMMK versions are unsupported. Check the [manufacturer's guide and factory recovery image](https://www.gloriousgaming.com/blogs/guides-resources/gmmk-2-qmk-installation-guide) before proceeding. A firmware change replaces factory functionality, can erase keyboard settings and can interrupt typing. Have another keyboard available for system prompts. Use stable USB power.

Keep **Keyboard setup** open and only one compatible board connected. Follow the instructions for the firmware already on your keyboard.

| Current firmware | Action |
| --- | --- |
| Factory | Unplug only the keyboard. Hold Spacebar + B while reconnecting it to the same USB port. Release both keys. |
| Glowdesk v1 | Solid and Breathe still work. Press Fn + Esc once to enter setup for the nine additional effects. |
| Glowdesk v2 | Keep v2 for standard effects. For Studio, grant access if prompted, then press Fn + Esc once with setup open. |
| Glowdesk v3 | Grant access if prompted. No update required. |

The updater accepts the tested 0x3A50A980 chip with 128 KiB flash and 28 KiB RAM. The WB32 bootloader temporarily stops typing. It cannot identify the keyboard model by itself. Verify your model, tick the confirmation and choose **Back up and install v3**. Approve the separate confirmation and USB prompt. Leave the monitor and keyboard powered and connected until the updater finishes. It checks the bundled image, tracks the same physical port, backs up the 96 KiB application region, checks its board identifiers and verifies the written bytes before restarting. A backup does not include settings in external storage.

If you entered setup accidentally, reconnect without holding keys **before starting a write**. If an update fails, read the status first. Do not interrupt an ongoing write. Once stopped, use the official recovery instructions linked above if the board cannot boot. A missing or unrecognized backup blocks the installer. It does not disable controller read protection.

## Effect Studio

**Try it without flashing.** Open **Effect Studio** above the preview and choose **Designs → Midnight rain**. Choose **Keypress** as the overlay, then **WASD** as the zone. Click individual keys or edge lights in the preview to include or exclude them. The preview simulates typing locally.

1. Pick the base pattern and three colors. Set direction and width where applicable. The fourth swatch controls the overlay.
2. Choose a steady, pulsing, sparkling or keypress overlay. Adjust opacity, speed and blending. **Normal** crossfades, **Add** brightens and clips, and **Screen** brightens more gently. The overlay can target any combination of 99 keys and 20 edge LEDs. Keypress lights respond to physical keys.
3. Choose **Save as…** to reuse the design or its palette in other profiles. **Export** shares the current design or your saved library as local JSON. **Import…** checks names and values before merging. A name conflict cancels the whole import. Imported files contain data only. No files are published automatically.
4. **Use design** returns to the profile preview. Base speed and brightness belong to the profile, so use **Duplicate** or **Save profile** to keep those too. Deleting a library item leaves saved profiles intact. **Remove design** returns the preview to the regular keyboard pattern.
5. **Apply to keyboard** writes the active design to a v3 board. An older keyboard can still preview, edit and save designs locally. To run them on the keyboard, use **Keyboard setup** and follow the optional v3 upgrade instructions above. Desktop installation never flashes a device.

The keyboard stores one active Studio design and renders it locally. It can resume after power loss without the desktop app. USB suspend, a monitor powering down its hub or a sleeping device can turn LEDs off. A powered monitor alone cannot guarantee continuous lighting after the laptop disconnects. The mouse runs its own supported mode. By default Studio pairs it with a fade between the first and third colors. Use **Mix effects** for independent settings.

### Live tint

After applying a Studio design to a v3 keyboard, open **Live tint** above the preview. The default is **Off**. CPU temperature uses cyan below 60 °C, amber from 60 °C and coral from 80 °C. Battery uses coral up to 20%, amber through 49% and mint from 50%. These are visual cues. Sensor availability depends on Linux drivers.

The app sends a temporary tint every 1.5 seconds. Turning it off, closing Glowdesk or losing the connection lets it fade out within three seconds. Live tints do not write persistent storage. Glowdesk starts with live monitoring disabled.

## Effect mixer

Choose **Mix effects** beside the effect selector. Pick a keyboard pattern and a mouse animation, then adjust their colors, brightness and speed independently. For example, try a slow pink **Sonar** on the keyboard and a faster **Two-color fade** between pink and cyan on the mouse.

**Use mix** updates the preview. The main controls now adjust the keyboard. Choose **Edit mix** to change the mouse or **Link mouse to keyboard** inside the mixer to restore the default pairing. **Duplicate** saves a named copy, and **Save profile** updates an existing custom profile. Use the Apply buttons to change device lighting.

The mixer pairs the 11 keyboard patterns with six mouse modes using the existing device firmware. It does not upload new animation code or stream frames. Each device runs its own animation independently.

## Effect library

These are the default pairings before you customize the mouse.

| Effect | Keyboard | Mouse | Try |
| --- | --- | --- | --- |
| Solid | Steady light | Steady light | Cyberpunk Neon, Late shift |
| Breathe | Gentle pulse | Gentle pulse | Twilight, Moonlit jade |
| Aurora | Folding bands sweep through neighboring hues | Two-color fade | Northern lights, Orchid veil |
| Embers | Random-looking sparks rise and fall independently | Two-color fade | Solar flare, Firefly garden |
| Sonar | Rings expand outward from the center | Pulse | Deep sonar, Red alert |
| Starfield | Scattered lights glint white | Two-color fade | Perseid, Diamond dust |
| Tideline | Diagonal crests move through a gradient | Two-color fade | Lagoon, Peach surf |
| Ripple | Each keypress launches a wave | Pulse | Ink drops, Laser keys |
| Rainbow | Horizontal spectrum | Rainbow wave | Prism express |
| Spectrum | All keys shift hue together | Spectrum cycle | Slow spectrum |
| Spiral | Rotating color vortex | Wave | Kaleidoscope |

Rainbow, Spectrum and Spiral use automatic colors. Other effects use the selected color. Both controllers render their own animations. Timing and physical LED colors can differ from the preview and each other. See [effect research and source links](docs/effects-research.md).

## Troubleshooting

- **Mouse missing** — connect its USB data cable directly and check for 258A:2011 with `lsusb`. Avoid running a second lighting utility while saving.
- **Keyboard setup is waiting** — reconnect normally, wait for detection, then enter setup on the same port. Only the installed copy includes the compiled updater.
- **No new effects** — close the running app and reopen it from Applications. On v1, the keyboard card offers **Setup help** for effects that require v2.
- **Permission denied** — ensure your desktop session has a polkit authentication agent. Never start the entire app with sudo.
- **Lights turn off when disconnected** — storing a scene and powering LEDs are separate. QMK honors USB suspend. On a Dell U2724DE, enable Other USB Charging in standby. The mouse can enter battery sleep. Check retention after reconnecting.
- **Keyboard controls** — Fn + ↑/↓ changes brightness, Fn + ←/→ moves between QMK effects, Fn + Z/X changes hue. Fn + Esc enters the bootloader.

Designs and palettes live in `~/.config/glowdesk/studio.json`, profiles in `~/.config/glowdesk/profiles.json` and backups in `~/.local/share/glowdesk/backups`. Standard XDG overrides apply. To uninstall, remove the `glowdesk/app` folder and `applications/io.glowdesk.Lighting.desktop` under your data directory. Remove `/etc/udev/rules.d/70-glowdesk.rules` only if you installed it. Uninstalling the desktop app leaves firmware and backups intact.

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

The output is `gmmk_gmmk2_p96_ansi_glowdesk.bin`. The build refreshes `assets/glowdesk-v3.fw` and checksums for both images for packaging. The build replaces only the glowdesk keymap in this dedicated QMK checkout. The local toolchain, backups and raw .bin outputs stay outside Git.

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

The GTK smoke test requires a display. It uses a temporary profile file. The image test checks the bundled USB identifiers. The installer test uses an isolated home directory. None of these tests write to a peripheral.

## Credits

Glowdesk is GPL-2.0-or-later. The [WB32 helper](vendor/wb32/README.md) is a separate Apache-2.0 program. The firmware is built from the pinned QMK revision above plus [our keymap and custom effects](firmware/). Keyboard layout adapted from Glorious LLC's QMK default keymap. Mouse report format based on Matt Silva's [OpenRGB SinowealthGMOWController](https://gitlab.com/CalcProgrammer1/OpenRGB/-/tree/be4e3c0f38e12f425b4c9a89775046df6ddb4f0f/Controllers/SinowealthController/SinowealthGMOWController). See LICENSE.
