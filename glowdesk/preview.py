"""Scale a 96% layout and Model O silhouette to the preview area."""

import colorsys
import math
import time

from .lighting import EFFECTS


def sample(scene, x, y, elapsed, mouse=False):
    """Preview a normalized point. Reactive presses are simulated locally."""
    if mouse and scene.mouse:
        mix = scene.mouse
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
    rows = [
        [1] * 18,
        [1] * 13 + [2] + [1] * 4,
        [1.5] + [1] * 12 + [1.5] + [1] * 4,
        [1.75] + [1] * 11 + [2.25] + [1] * 3,
        [2.25] + [1] * 10 + [1.75] + [1] * 5,
        [1.25] * 3 + [6.25] + [1] * 8,
    ]
    for row, keys in enumerate(rows):
        x = 6
        for index, units in enumerate(keys):
            if row == 0 and index in (1, 5, 9, 13):
                x += 7.5
            y, w = 6 + row * 30, units * 30 - 3
            h = 57 if (row, index) in ((2, 16), (4, 16)) else 27
            *rgb, strength = sample(scene, (x + w / 2) / 612, row / 5, elapsed)
            block(x, y, w, h, 4, (*rgb, strength))
            block(x + 1.5, y + 1.5, w - 3, h - 3, 3, cap)
            block(x + w / 2 - 2.5, y + h / 2 - 1, 5, 2, 1, (*rgb, strength))
            x += units * 30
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
