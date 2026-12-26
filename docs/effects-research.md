# Lighting effects on the GMMK 2 and Model O Wireless

## Which effects can keep running?

The keyboard and mouse each have a controller that can render effects locally. Pair related effects and send each device one setting on explicit save. The controllers have independent clocks, so the same speed setting cannot promise matched timing. Standby can interrupt lighting even when the devices remember the scene. The [GMMK 2 target](https://github.com/qmk/qmk_firmware/blob/6edd6171afbf32db7149817868f47aadf6259ebe/keyboards/gmmk/gmmk2/p96/info.json) enables RGB sleep, and the [Glorious mouse guide](https://www.gloriousgaming.com/pages/guide-model-o-wireless) describes battery-dependent LED shutdown.

### Keyboard

The [QMK RGB Matrix guide](https://docs.qmk.fm/features/rgb_matrix) covers built-in effects, custom effects and saving settings to EEPROM. The GMMK 2 target enables many effects. The original Glowdesk GLW1 firmware only accepts solid and breathing commands over USB. New commands require matching firmware even if an effect is accessible by keyboard shortcut.

| Visual idea | Onboard behavior | Design implication |
| --- | --- | --- |
| [Hue wave](https://github.com/qmk/qmk_firmware/blob/6edd6171afbf32db7149817868f47aadf6259ebe/quantum/rgb_matrix/animations/hue_wave_anim.h) | A small hue shift travels across the keyboard. | Let the user pick a base color. Slow speeds work well for subtle movement. |
| [Cycle spiral](https://github.com/qmk/qmk_firmware/blob/6edd6171afbf32db7149817868f47aadf6259ebe/quantum/rgb_matrix/animations/cycle_spiral_anim.h) | Distance and angle determine each key’s hue. | Preview a rotating spectrum. The selected hue does not control it. |
| [Pixel rain](https://github.com/qmk/qmk_firmware/blob/6edd6171afbf32db7149817868f47aadf6259ebe/quantum/rgb_matrix/animations/pixel_rain_anim.h) | Random individual LEDs change color or turn off. | Preview scattered points, distinct from falling columns. |
| [Typing heatmap](https://github.com/qmk/qmk_firmware/blob/6edd6171afbf32db7149817868f47aadf6259ebe/quantum/rgb_matrix/animations/typing_heatmap_anim.h) | Recent typing lights keys using a decaying heat map. | Simulate a few sample keystrokes in preview. No global input capture is needed. |

QMK [enables framebuffer and keypress support](https://github.com/qmk/qmk_firmware/blob/6edd6171afbf32db7149817868f47aadf6259ebe/quantum/rgb_matrix/post_config.h) based on the selected effects. In this revision, [Digital Rain](https://github.com/qmk/qmk_firmware/blob/6edd6171afbf32db7149817868f47aadf6259ebe/quantum/rgb_matrix/animations/digital_rain_anim.h) calculates decay by dividing by brightness. Avoid invoking it at zero brightness.

### Mouse

OpenRGB's [mode definitions](https://gitlab.com/CalcProgrammer1/OpenRGB/-/blob/be4e3c0f38e12f425b4c9a89775046df6ddb4f0f/Controllers/SinowealthController/SinowealthGMOWController/RGBController_SinowealthGMOW.cpp) mark these modes as automatically saved. The [driver constants](https://gitlab.com/CalcProgrammer1/OpenRGB/-/blob/be4e3c0f38e12f425b4c9a89775046df6ddb4f0f/Controllers/SinowealthController/SinowealthGMOWController/SinowealthGMOWController.h) and [report writer](https://gitlab.com/CalcProgrammer1/OpenRGB/-/blob/be4e3c0f38e12f425b4c9a89775046df6ddb4f0f/Controllers/SinowealthController/SinowealthGMOWController/SinowealthGMOWController.cpp) specify the following parameters.

| Mode | ID | User colors | Speed byte, slow to fast |
| --- | --- | --- | --- |
| Off | 0 | None | Fixed 9 |
| Rainbow Wave | 1 | None | 20 to 1 |
| Spectrum Cycle | 2 | None | 20 to 1 |
| Custom Breathing | 3 | 2–7 | 20 to 1 |
| Static | 4 | 1 | Fixed 9 |
| Breathing | 5 | 1 | 20 to 1 |
| Tail | 6 | None | 20 to 1 |
| Rave | 7 | 1–2 | 200 to 10 |
| Wave | 8 | None | 200 to 10 |

The driver sends three 65-byte reports, spacing them by 50 ms. The first selects the effect and the next two set wired and wireless brightness. Keep animation previews local. To validate retention on physical hardware, save a scene, close the app, unplug and reconnect, and compare each device independently.

## Original pairing sketches

- **Glacier Shelf** combines a slow turquoise hue wave with mouse breathing through mint, arctic blue and deep teal.
- **Meteor Garden** scatters pixel rain across the keys and runs a single moving tail on the mouse.
- **Kiln** pairs a typing heatmap with a low amber mouse glow. The keyboard brightens only as the user types.
- **Prism Well** pairs a rotating keyboard spiral with a slower mouse spectrum cycle. The color follows the same theme even when the devices drift apart.

These are design suggestions. Confirm individual scene availability in the installed app and firmware.
