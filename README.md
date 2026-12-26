# Glowdesk

**Linux RGB control for the Glorious GMMK 2 96% ANSI and Model O Wireless.**

Pick one of 21 profiles or create your own. You can send a pink wave across the keyboard, make WASD pulse and give the mouse a slower two-color fade. Once applied, the devices run those effects without Glowdesk open.

[Download ZIP](https://github.com/moon-cat-997/glowdesk/archive/refs/heads/main.zip) · [Install](#install) · [Keyboard setup](docs/guide.md#keyboard-setup) · [Troubleshooting](docs/guide.md#troubleshooting)

![Glowdesk Effect Studio preview showing a pink, violet and cyan wave with a white pulse on the W, A, S and D keys](docs/media/effect-studio.gif)

*Neon tide in Effect Studio. [Try this design](#try-neon-tide) without connecting a device or replacing any firmware.*

## Will it work with my setup?

| What you have | What you can do |
| --- | --- |
| A Linux desktop | Preview effects, design lighting and share files, even without either device. |
| Glorious Model O Wireless | Connect it with a **USB data cable**. The wireless receiver is unsupported. You can use the mouse on its own. |
| Glorious GMMK 2 **96% ANSI** | Use Glowdesk keyboard firmware to apply lighting. Version 2 supports all 11 standard effects. Version 3 adds custom Studio designs. |

**Check your keyboard before changing firmware.** The supported board has a number pad, a horizontal Enter key and a WB32F3G71 controller. The 65% and ISO models are unsupported. If you're unsure, stick to the preview and read the [keyboard guide](docs/guide.md#keyboard-setup).

## Install

1. [Download Glowdesk](https://github.com/moon-cat-997/glowdesk/archive/refs/heads/main.zip) and extract the ZIP.
2. Open the folder containing `install.sh`. Right-click an empty space and choose **Open in Terminal**.
3. Run this command as your usual desktop user.

   ```sh
   bash install.sh
   ```

4. Open **Glowdesk** from your applications menu.

The installer may ask for your password to install missing packages. It also offers an optional USB access rule. Accept it and reconnect your devices once, or decline and use **Grant access** in the app when needed. **Installing the app never replaces your keyboard firmware.**

Tested on Manjaro x86-64. Requires Python 3.11+ and GTK 4.10+. [Other Linux distributions, manual installation and updates](docs/guide.md#installation-and-updates)

## Try Neon tide

1. Select **Hot pink** in the profile menu. Open **Effect Studio → Import…** and select [`examples/neon-tide.json`](examples/neon-tide.json) from the extracted folder.
2. Choose **Designs → Neon tide**. Set **Speed** under **Base** to **25** and **Brightness** to **72** to match the demo.
3. Try switching **Zone** from **WASD** to **Arrows**, or click individual keys in the preview.
4. Click **Use design**, then **Duplicate** and give your profile a name.

**Save profile** keeps future edits on this computer. **Apply** changes the lights on your device.

## Change your lights

- **Mouse only** — Connect the cable, pick **Cyberpunk Neon** for hot pink and click **Apply to mouse**.
- **Keyboard** — Open **Keyboard setup** to check your firmware. When ready, choose a profile and click **Apply to keyboard**. [First-time setup and recovery](docs/guide.md#keyboard-setup)
- **Both** — Choose **Mix effects** to give the keyboard and mouse different colors or speeds. Click **Use mix**, then **Apply to both**.

Closing Glowdesk leaves saved lighting in place. Disconnecting a laptop can put a monitor's USB hub to sleep, which may turn the lights off. [Learn how power and saved settings differ](docs/guide.md#will-the-lights-stay-on).

## Help improve Glowdesk

If Glowdesk helped you get your lights working on Linux, **give it a star on GitHub**. If something went wrong, [open an issue](https://github.com/moon-cat-997/glowdesk/issues/new) with your device model, Linux distribution, connection type and the message you saw.

[User guide](docs/guide.md) · [Build and test](docs/build.md) · [GPL-2.0-or-later](LICENSE)

Glowdesk is an independent open-source project for Glorious hardware.
