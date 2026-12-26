# Glowdesk user guide

[Back to the quick start](../README.md) · [Keyboard setup](#keyboard-setup) · [Profiles](#profiles) · [Effect Studio](#effect-studio) · [Troubleshooting](#troubleshooting)

## Installation and updates

Start with [the ZIP instructions](../README.md#install). If you already use Git, you can install from a terminal instead.

```sh
git clone https://github.com/moon-cat-997/glowdesk.git
cd glowdesk
bash install.sh
```

Close the old window before updating. Extract a fresh ZIP or run `git pull --ff-only` in your existing clone, then run `bash install.sh` again. Your profiles and firmware backups are stored separately. No Windows software or firmware build tools are needed.

### What the installer needs

The installer checks for Python 3.11 or later, GTK 4.10 or later, PyGObject with Cairo, a C compiler, libusb development headers, polkit and ACL tools. It can request packages using pacman, apt or dnf. Package availability depends on the distribution and version. If your system provides older versions, installing those packages alone won't meet the requirements.

If you already have the dependencies, `bash install.sh --local` skips package management and USB rule installation. Glowdesk installs for your user. The default launcher runs `~/.local/share/glowdesk/app/run.sh`.

### Why does Linux ask for permission?

- The optional [USB rule](../70-glowdesk.rules) lets the person using the local desktop access the supported lighting interfaces on reconnect. Installing it requires administrator permission. Unplug and reconnect your devices once afterward.
- **Grant access** gives your account temporary access to one device. Reconnecting or restarting the keyboard can trigger a new prompt. A firmware update can also request separate permission for setup mode.
- Approve prompts in the Linux authentication window. Run the app as your usual user. Never run it with `sudo`.

## Keyboard setup

Firmware is the software inside your keyboard. Glowdesk can replace it so the keyboard can save and play your designs. **Skip this entire section for mouse control or previews.**

### Before you start

- Confirm **GMMK 2 96% ANSI**, with a horizontal Enter key, number pad and **WB32F3G71** controller. An ID or a similar model name alone cannot identify the right board. Stop if you cannot confirm the exact version.
- Read the [Glorious firmware and recovery guide](https://www.gloriousgaming.com/blogs/guides-resources/gmmk-2-qmk-installation-guide) and have the correct factory recovery image available. Replacing firmware changes factory functionality and may erase settings.
- Keep a laptop keyboard or another keyboard available for password prompts. The external keyboard temporarily stops typing in setup mode. Use stable USB power and leave only one compatible GMMK 2 connected.

### Check your version

Connect normally and open **Keyboard setup** in the installed app. Keep the window open so it can follow the keyboard on the same USB port.

| What you see | What to do |
| --- | --- |
| Glowdesk v3 ready | Close setup and apply a design. |
| Glowdesk v2 connected | Keep v2 for standard effects. To upgrade for Studio, press **Fn + Esc** once. |
| Glowdesk v1 connected | You can use Solid and Breathe. Press **Fn + Esc** once to upgrade. |
| Factory firmware | Unplug the keyboard. Hold **Spacebar + B** while reconnecting it to the same port, then release the keys. |
| Access needed | Return to the keyboard card, choose **Grant access** and open setup again. |

### Install v3

1. Wait for **WB32 bootloader detected**. The bootloader is the keyboard's update mode. If you entered it by mistake and no write has started, unplug and reconnect normally.
2. Verify the board again, tick the confirmation and choose **Back up and install v3**. Approve the separate confirmation and any Linux permission prompt.
3. **Keep the keyboard, monitor and laptop connected and powered throughout the write and verification.** The updater checks the image and port, saves the old firmware, then reads back the new firmware to verify it before restart.
4. Wait for the keyboard to return. Select **Grant access** again if requested. Confirm that you can type normally, then try **Apply to keyboard**.

The updater checks for the tested chip ID `0x3A50A980` with 128 KiB flash and 28 KiB RAM. It backs up the 96 KiB application region. That backup excludes settings in external storage. A failed or unrecognized backup stops the update before writing. The updater leaves controller read protection in place.

If an update fails, read the status and keep power connected while any write is in progress. Once the updater has stopped, follow the [manufacturer's recovery instructions](https://www.gloriousgaming.com/blogs/guides-resources/gmmk-2-qmk-installation-guide) if the board cannot boot.

## Profiles

A **profile** is a named setup for the keyboard and mouse. You can keep both devices in sync or apply different profiles to each one.

| Action | What changes |
| --- | --- |
| Choose a profile | The preview changes. Type any part of a name to search, in any capitalization. |
| Duplicate | A new profile opens with your current edits. Built-in originals stay intact. |
| Save profile | Your custom profile is updated on this computer. |
| Pencil or trash can | Rename or delete a custom profile. Deletion asks for confirmation. Device lighting stays unchanged. |
| Apply to keyboard or mouse | Glowdesk sends the current lighting to that device. |
| Apply to both | Glowdesk writes to each device separately. Check both results if one fails. |

You can edit a built-in profile temporarily. When applying it, choose **Create profile…** to keep a copy or **Apply without saving** to change the device only. If you switch profiles, **Keep editing** cancels the switch. **Discard and switch** leaves the original preset unchanged. Save any edits to a custom profile before switching.

### Which profile is active?

**Selected** is the preview. The blue **Keyboard** and green **Mouse** badges show which profile Glowdesk associates with each device. Both badges can appear together. **Earlier** means the device received a previous version.

On startup, Glowdesk asks the keyboard for its current settings. Version 3 and newer v2 builds can reply. The mouse cannot report its current lighting. When a live reading is unavailable, Glowdesk uses the most recent successful save among connected devices, or its saved history if both are offline. **Device settings** is a snapshot that no longer matches a saved profile. Duplicate it to edit a copy.

Opening the app never applies a profile. A failed write, access grant or preview doesn't count as a successful save. Older edits to built-in profiles appear as custom copies.

## Effect Studio

Open **Effect Studio** above the preview. Pick **Designs → Midnight rain** to start. Try **Keypress** and **WASD** to see four keys respond to simulated typing. Glowdesk doesn't capture your desktop keystrokes. The v3 keyboard handles real keypresses locally.

- **Base** controls the main pattern. Pick three colors, then tune movement, width and direction where available.
- **Overlay** adds a fourth color. Try Pulse, Sparkles, Solid or Keypress. Choose a preset zone or click individual keys and edge lights. You can select from 99 keys and 20 edge LEDs. Only keys can trigger Keypress.
- **Blend** controls how the layers combine. Normal mixes the colors, Add brightens them up to full intensity and Screen brightens them more gently.
- **Use design** returns to the profile preview. **Remove design** restores the standard keyboard pattern. **Cancel** leaves the profile unchanged.

### What should I save?

| To keep… | Choose… |
| --- | --- |
| Just the four colors | **Save as… → Palette** |
| The pattern, overlay, zone and colors | **Save as… → Design** |
| Everything, including base speed, brightness and mouse settings | **Use design**, then **Duplicate** or **Save profile** |
| One design on the physical keyboard | **Use design**, then **Apply to keyboard** on v3 |

Saved designs and palettes appear under **Designs** and **Palettes**. Removing a library item leaves saved profiles intact.

### Share a design

Choose **Export → Current design…** for one effect or **Export → Saved library…** for all your saved designs and palettes. Send the resulting JSON file to a friend. Nothing is uploaded automatically.

Choose **Import…** to add a local JSON file, then pick the new design from **Designs**. If any name is already in use in that category, the import stops without replacing your library. The example from the README is also installed at `~/.local/share/glowdesk/app/examples/neon-tide.json` by default. Press **Ctrl + H** in the file picker to show hidden folders.

### Live tint

After you apply a Studio design to a v3 keyboard, **Live tint** appears above the preview. It starts **Off**. The optional tint depends on Linux sensor availability.

| Reading | Color |
| --- | --- |
| CPU temperature | Cyan below 60 °C, amber from 60 °C, coral from 80 °C |
| System battery | Coral up to 20%, amber from 21% to 49%, mint from 50% |

Glowdesk updates the tint every 1.5 seconds while open. It fades within three seconds of switching it off, closing the app or losing the connection. Live tints never overwrite the saved design.

## Will the lights stay on?

You can close Glowdesk after applying an effect. The keyboard stores one active Studio design and plays it locally. The mouse runs one of its own supported modes. With a linked Studio design it fades between the first and third palette colors.

The lights still need power. When you disconnect a laptop, a monitor may suspend its USB hub even if the screen is on. The keyboard honors USB suspend and the mouse can sleep on battery. Check the lighting again after reconnecting. If it returns, the settings were saved. Continuous illumination through every monitor and power cycle hasn't been verified.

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

Rainbow, Spectrum and Spiral use automatic colors. Other effects use the selected color. Both controllers render their own animations. Timing and physical LED colors can differ from the preview and each other. See [effect research and source links](effects-research.md).

## Troubleshooting

| Problem | Try this |
| --- | --- |
| Mouse missing | Use a USB data cable instead of the wireless receiver. Try a direct port. If available, run `lsusb` and look for `258a:2011`. Close other lighting utilities before applying. |
| Keyboard setup is waiting | Connect normally first. Open the installed app's setup guide, then enter update mode using the same port. Only the installed copy contains the compiled updater. The expected USB ID is `320f:504b`. |
| Permission denied | Choose **Grant access** and approve the Linux prompt. If no prompt appears, check that your desktop runs a polkit authentication agent. |
| Effect Studio is missing | Close the running app, install the latest download and reopen Glowdesk from Applications. Keyboard playback requires v3. |
| Controls are dimmed | Duplicate a read-only device snapshot. Some effects choose their own colors or have no speed setting. |
| Lights turn off after unplugging the laptop | Check the monitor's USB standby settings and [how device power works](#will-the-lights-stay-on). |

**Keyboard shortcuts** — **Fn + ↑/↓** changes brightness. **Fn + ←/→** cycles effects. **Fn + Z/X** changes hue on supported standard effects. **Fn + Esc** enters update mode and temporarily stops typing.

For more help, click **?** in the app or [report a problem](https://github.com/moon-cat-997/glowdesk/issues/new). Include your Linux distribution, device and connection type, what you clicked, and the exact error. Leave out passwords, firmware backups and personal files.

## Files and removal

These are the default locations. Glowdesk respects the XDG configuration and data directories if you have changed them.

| Contents | Location |
| --- | --- |
| Profiles, Studio library and device history | `~/.config/glowdesk/` contains `profiles.json`, `studio.json` and `applied.json` |
| Keyboard firmware backups | `~/.local/share/glowdesk/backups/` |
| Application | `~/.local/share/glowdesk/app/` |
| Desktop shortcut | `~/.local/share/applications/io.glowdesk.Lighting.desktop` |

To uninstall, close Glowdesk and remove the application folder and desktop shortcut. Keep the backups and configuration if you want to use them again. If you installed the optional USB rule, remove `/etc/udev/rules.d/70-glowdesk.rules` with administrator permission. Uninstalling the app leaves keyboard firmware and saved device lighting in place.
