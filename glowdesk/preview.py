"""Scale a 96% layout and Model O silhouette to the preview area."""

import math
import time


def rounded(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    for i, (cx, cy) in enumerate(
        ((x + w - r, y + r), (x + w - r, y + h - r), (x + r, y + h - r), (x + r, y + r))
    ):
        ctx.arc(cx, cy, r, (i - 1) * math.pi / 2, i * math.pi / 2)
    ctx.close_path()


def draw(area, ctx, width, height, editor):
    scene = editor.current
    strength = scene.brightness / 100
    if scene.effect == "Breathe":
        strength *= 0.55 + 0.45 * math.sin(time.monotonic() * (1 + scene.speed / 25))
    rgb = [n / 255 for n in scene.rgb]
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
            block(x, y, w, h, 4, (*rgb, strength))
            block(x + 1.5, y + 1.5, w - 3, h - 3, 3, cap)
            block(x + w / 2 - 2.5, y + h / 2 - 1, 5, 2, 1, (*rgb, strength))
            x += units * 30
    ctx.translate(642, 19)
    block(0, 0, 90, 154, 44, shell)
    block(1, 4, 88, 146, 43, (*rgb, strength))
    block(4, 1, 82, 149, 41, cap)
    block(44, 0, 2, 66, 1, shell)
    block(38, 18, 14, 31, 6, (*rgb, strength))
    block(41, 19, 8, 29, 4, shell)
    for row in range(7):
        for col in range(7):
            x, y = 13 + col * 10 + (row % 2) * 5, 68 + row * 10
            if (x - 45) ** 2 + (y - 98) ** 2 < 34**2:
                block(x, y, 6, 6, 2, shell)
