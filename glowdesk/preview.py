"""Scale a 96% layout and Model O silhouette to the preview area."""

import colorsys
import math
import time

from .lighting import EFFECTS


# Physical rectangles and LED coordinates follow GMMK 2 p96 ANSI QMK order.
# A row can skip matrix columns, so LED indices are not rectangular offsets.
def _layout():
    rows = [
        ([1] * 18, range(1, 19)),
        ([1] * 13 + [2] + [1] * 4, range(1, 19)),
        ([1.5] + [1] * 12 + [1.5] + [1] * 4, range(1, 19)),
        ([1.75] + [1] * 11 + [2.25] + [1] * 3, [*range(1, 13), 14, 15, 16, 17]),
        ([2.25] + [1] * 10 + [1.75] + [1] * 5, [1, *range(3, 19)]),
        ([1.25] * 3 + [6.25] + [1] * 8, [1, 2, 3, 7, *range(10, 18)]),
    ]
    for row, (keys, cols) in enumerate(rows):
        x = 0
        for index, (units, col) in enumerate(zip(keys, cols, strict=True)):
            if row == 0 and index in (1, 5, 9, 13, 14):
                x += 0.25
            if (row, index) in ((1, 14), (2, 14), (3, 13)):
                x = 15.25
            if (row, index) in ((4, 12), (5, 7), (4, 13), (5, 10)):
                x += 0.125
            arrow = (row == 4 and index == 12) or (row == 5 and 7 <= index <= 9)
            y = row + 0.125 * (row > 0) + 0.125 * arrow
            h = 2 if (row, index) in ((2, 17), (4, 16)) else 1
            yield (18 + x * 30, 4 + y * 30, units * 30 - 3, h * 30 - 3), (col * 11, row * 11)
            x += units
    for side in range(2):
        for i in range(10):
            yield (4 + 596 * side, 7 + 18 * i, 8, 15), (side * 209, 6 * i)


LIGHTS, POINTS = zip(*_layout(), strict=True)
LEGENDS = (
    "Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Del Ins Pg↑ Pg↓ "
    "` 1 2 3 4 5 6 7 8 9 0 - = Back Num / * - "
    "Tab Q W E R T Y U I O P [ ] \\ 7 8 9 + "
    "Caps A S D F G H J K L ; ' Enter 4 5 6 "
    "Shift Z X C V B N M , . / Shift ↑ 1 2 3 Ent "
    "Ctrl Win Alt Space Alt Fn Ctrl ← ↓ → 0 ."
).split()


def hit_test(width, height, x, y):
    scale = min(width / 760, height / 212)
    if scale <= 0:
        return None
    x = (x - width / 2) / scale + 366
    y = (y - height / 2) / scale + 96
    for led, (left, top, w, h) in enumerate(LIGHTS):
        if left <= x < left + w and top <= y < top + h:
            return led
    return None


def sample(scene, x, y, elapsed, mouse=False, led=0):
    """Preview a normalized point. Reactive presses are simulated locally."""
    if not mouse and scene.studio:
        from .studio import sample as render

        return render(scene.studio, scene.brightness, scene.speed, x, y, elapsed, led)
    if mouse and (scene.mouse or scene.studio):
        mix = scene.mouse_effect()
        phase = elapsed * (0.08 + mix.speed / 160)
        level = mix.brightness / 100
        rgb = tuple(c / 255 for c in bytes.fromhex(mix.color[1:]))
        pulse = (1 - math.cos(phase * math.tau)) / 2
        if mix.automatic:
            rgb = colorsys.hsv_to_rgb((phase + (0 if mix.code == 2 else y)) % 1, 1, 1)
        elif mix.code == 3:
            other = bytes.fromhex(mix.second[1:])
            rgb = tuple(a + (b / 255 - a) * pulse for a, b in zip(rgb, other, strict=True))
        elif mix.code == 5:
            level *= 0.12 + 0.88 * pulse
        return (*rgb, level)
    effect = EFFECTS[scene.effect]
    phase = elapsed * (0.08 + scene.speed / 160)
    hue, sat, value = colorsys.rgb_to_hsv(*(c / 255 for c in scene.rgb))
    level = scene.brightness / 100
    pulse = (1 - math.cos(phase * math.tau)) / 2
    if mouse:
        if effect.mouse in (3, 5):
            hue += effect.hue_step * (int(phase) % 2)
            level *= 0.12 + 0.88 * pulse
        elif effect.automatic:
            hue, sat, value = phase + (0 if effect.mouse == 2 else y), 1, 1
    elif effect.automatic:
        hue, sat, value = phase, 1, 1
        if scene.effect == "Rainbow":
            hue -= x
        elif scene.effect == "Spiral":
            hue += math.atan2(y - 0.5, x - 0.5) / math.tau + math.hypot(x - 0.5, y - 0.5)
    elif scene.effect == "Breathe":
        level *= 0.12 + 0.88 * pulse
    elif scene.effect in ("Aurora", "Tideline"):
        fold = math.sin(math.tau * (phase + y * 0.65))
        crest = 0.5 + 0.5 * math.sin(
            math.tau * (x - phase) + (fold if scene.effect == "Aurora" else y * 3)
        )
        hue += crest * effect.hue_step
        level *= 0.2 + 0.8 * crest
    elif scene.effect in ("Embers", "Starfield"):
        seed = (x * 137 + y * 19) % 1
        flicker = 0.5 + 0.5 * math.sin(math.tau * (seed + phase * (1 + int(seed * 4))))
        if scene.effect == "Starfield":
            light = flicker**16
            sat *= 1 - light
        else:
            light = flicker**2
            hue += light * 0.09
        level *= 0.06 + 0.94 * light
    elif scene.effect in ("Ripple", "Sonar"):
        origin = (
            (0.5, 0.5)
            if scene.effect == "Sonar"
            else ((0.28, 0.66), (0.7, 0.3), (0.45, 0.32))[int(phase) % 3]
        )
        distance = math.hypot(x - origin[0], (y - origin[1]) * 0.55)
        level *= 0.04 + 0.96 * max(0, 1 - abs(distance - phase % 1) * 8)
    return (*colorsys.hsv_to_rgb(hue % 1, sat, value), level)


def rounded(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    for i, (cx, cy) in enumerate(
        ((x + w - r, y + r), (x + w - r, y + h - r), (x + r, y + h - r), (x + r, y + r))
    ):
        ctx.arc(cx, cy, r, (i - 1) * math.pi / 2, i * math.pi / 2)
    ctx.close_path()


def draw(area, ctx, width, height, editor):
    scene = editor.current
    elapsed = time.monotonic()
    *rgb, strength = sample(scene, 0.5, 0.5, elapsed)
    scale = min(width / 760, height / 212)
    ctx.translate((width - 732 * scale) / 2, (height - 192 * scale) / 2)
    ctx.scale(scale, scale)

    def block(x, y, w, h, r, color):
        rounded(ctx, x, y, w, h, r)
        ctx.set_source_rgba(*color)
        ctx.fill()

    shell = (0.19, 0.20, 0.24)
    cap = (0.105, 0.11, 0.14)
    for i in range(12, 0, -1):
        block(-i, -i, 612 + i * 2, 192 + i * 2, 12 + i, (*rgb, strength * 0.025))
    block(0, 0, 612, 192, 12, shell)
    selection = getattr(editor, "studio_selection", None)
    ctx.set_font_size(9)
    for led, (x, y, w, h) in enumerate(LIGHTS):
        if scene.studio:
            px, py = POINTS[led]
            color = sample(scene, px / 224, py / 64, elapsed, led=led)
        else:
            color = sample(scene, (x + w / 2) / 612, y / 192, elapsed)
        selected = selection is not None and selection & (1 << led)
        if selected:
            block(x - 1, y - 1, w + 2, h + 2, 4, (1, 0.85, 0.94, 0.95))
        block(x, y, w, h, 4, color)
        if led >= 99:
            continue
        block(x + 1.5, y + 1.5, w - 3, h - 3, 3, cap)
        if scene.studio or selection is not None:
            text = LEGENDS[led]
            left, top, tw, th, *_ = ctx.text_extents(text)
            ctx.set_source_rgba(*color[:3], max(0.65, color[3]))
            if sum(color[:3]) * color[3] < 0.65:
                ctx.set_source_rgba(0.8, 0.81, 0.87, 0.8)
            ctx.move_to(x + (w - tw) / 2 - left, y + (h - th) / 2 - top)
            ctx.show_text(text)
        else:
            block(x + w / 2 - 2.5, y + h / 2 - 1, 5, 2, 1, color)
    ctx.translate(642, 19)
    block(0, 0, 90, 154, 44, shell)
    ctx.save()
    rounded(ctx, 1, 4, 88, 146, 43)
    ctx.clip()
    for i in range(50):
        ctx.set_source_rgba(*sample(scene, 0.5, i / 50, elapsed, True))
        ctx.rectangle(0, 3 * i, 90, 3)
        ctx.fill()
    ctx.restore()
    *rgb, strength = sample(scene, 0.5, 0.3, elapsed, True)
    block(4, 1, 82, 149, 41, cap)
    block(44, 0, 2, 66, 1, shell)
    block(38, 18, 14, 31, 6, (*rgb, strength))
    block(41, 19, 8, 29, 4, shell)
    for row in range(7):
        for col in range(7):
            x, y = 13 + col * 10 + (row % 2) * 5, 68 + row * 10
            if (x - 45) ** 2 + (y - 98) ** 2 < 34**2:
                block(x, y, 6, 6, 2, shell)
