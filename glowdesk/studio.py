"""Portable Effect Studio designs, v3 device representation and offline preview."""

import json
import math
import re
from dataclasses import asdict, dataclass, fields
from functools import lru_cache
from pathlib import Path

# Positions are stable firmware identifiers. Append new entries only.
PATTERNS = ("Gradient", "Wave", "Rain", "Rings", "Pulse", "Sparkles")
DIRECTIONS = ("Right", "Left", "Down", "Up")
OVERLAYS = ("None", "Solid", "Pulse", "Sparkles", "Keypress")
BLENDS = ("Normal", "Add", "Screen")
ALL_MASK = (1 << 119) - 1
MAX_FILE_SIZE = 256 * 1024
Palette = tuple[str, str, str, str]


def _palette(colors) -> Palette:
    if (
        not isinstance(colors, (list, tuple))
        or len(colors) != 4
        or any(
            not isinstance(color, str) or not re.fullmatch("#[0-9a-fA-F]{6}", color)
            for color in colors
        )
    ):
        raise ValueError("Choose four colors in #RRGGBB format.")
    return tuple(color.upper() for color in colors)


def _percent(value, minimum=0):
    if type(value) is not int or not minimum <= value <= 100:
        raise ValueError(f"Enter a whole number from {minimum} to 100.")


@dataclass(frozen=True)
class Design:
    colors: Palette = ("#FF0088", "#7B30FF", "#00EEFF", "#FFFFFF")
    pattern: str = "Wave"
    direction: str = "Right"
    width: int = 65
    overlay: str = "Sparkles"
    opacity: int = 75
    overlay_speed: int = 40
    blend: str = "Screen"
    mask: int = ALL_MASK

    def __post_init__(self):
        object.__setattr__(self, "colors", _palette(self.colors))
        for name, options in (
            ("pattern", PATTERNS),
            ("direction", DIRECTIONS),
            ("overlay", OVERLAYS),
            ("blend", BLENDS),
        ):
            if getattr(self, name) not in options:
                raise ValueError(f"Unknown {name}.")
        _percent(self.width, 1)
        _percent(self.opacity)
        _percent(self.overlay_speed)
        if type(self.mask) is not int or not 0 <= self.mask <= ALL_MASK:
            raise ValueError("Invalid LED selection.")

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or data.keys() != {field.name for field in fields(cls)}:
            raise ValueError("Invalid effect fields.")
        return cls(**data)


def encode(design: Design, brightness: int, speed: int) -> bytes:
    _percent(brightness)
    _percent(speed)
    colors = bytes.fromhex("".join(value[1:] for value in design.colors))
    settings = bytes(
        [
            brightness,
            speed,
            PATTERNS.index(design.pattern),
            DIRECTIONS.index(design.direction),
            design.width,
            OVERLAYS.index(design.overlay),
            design.opacity,
            design.overlay_speed,
            BLENDS.index(design.blend),
        ]
    )
    return (colors + settings).ljust(24, b"\0") + design.mask.to_bytes(15, "little") + bytes(9)


def decode(data: bytes) -> tuple[Design, int, int]:
    if len(data) != 48 or any(data[21:24]) or any(data[39:]):
        raise ValueError("Invalid Studio payload.")
    colors = tuple("#" + data[i : i + 3].hex().upper() for i in range(0, 12, 3))
    _percent(data[12])
    _percent(data[13])
    try:
        design = Design(
            colors,
            PATTERNS[data[14]],
            DIRECTIONS[data[15]],
            data[16],
            OVERLAYS[data[17]],
            data[18],
            data[19],
            BLENDS[data[20]],
            int.from_bytes(data[24:39], "little"),
        )
    except IndexError as error:
        raise ValueError("Unsupported Studio mode.") from error
    return design, data[12], data[13]


def _unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field in Studio library.")
    return result


def _collection(values, convert):
    if not isinstance(values, dict) or len(values) > 256:
        raise ValueError("A library supports up to 256 designs and 256 palettes.")
    seen = set()
    entries = {}
    for key, value in values.items():
        if (
            not isinstance(key, str)
            or not 1 <= len(key) <= 36
            or not key.isprintable()
            or key != key.strip()
        ):
            raise ValueError("Use a name with 1 to 36 printable characters.")
        if key.casefold() in seen:
            raise ValueError("Names must be unique within each collection.")
        seen.add(key.casefold())
        entries[key] = convert(value)
    return entries


def load_library(path: Path) -> tuple[dict[str, Design], dict[str, Palette]]:
    try:
        with path.open("rb") as file:
            raw = file.read(MAX_FILE_SIZE + 1)
    except FileNotFoundError:
        return {}, {}
    if len(raw) > MAX_FILE_SIZE:
        raise ValueError("Studio library exceeds 256 KiB.")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except RecursionError as error:
        raise ValueError("Studio library is nested too deeply.") from error
    if (
        not isinstance(data, dict)
        or data.keys() != {"version", "designs", "palettes"}
        or type(data["version"]) is not int
        or data["version"] != 1
    ):
        raise ValueError("Expected a version 1 Glowdesk Studio library.")
    return _collection(data["designs"], Design.from_dict), _collection(data["palettes"], _palette)


def save_library(path: Path, designs: dict[str, Design], palettes: dict[str, Palette]):
    from .lighting import write_json

    def serialize(value):
        if not isinstance(value, Design):
            raise ValueError("Expected a Studio design.")
        return asdict(value)

    contents = {
        "version": 1,
        "designs": _collection(designs, serialize),
        "palettes": _collection(palettes, _palette),
    }
    if len(json.dumps(contents, indent=2)) > MAX_FILE_SIZE:
        raise ValueError("Studio library exceeds 256 KiB.")
    write_json(path, contents)


@lru_cache(maxsize=64)
def _rgb(colors):
    return tuple(bytes.fromhex(value[1:]) for value in colors)


def _triangle(phase):
    return 2 * min(phase, 255 - phase)


def _spark(phase):
    return min(255, max(0, _triangle(phase) - 222) * 8)


def sample(design: Design, brightness, speed, x, y, elapsed, led):
    """Evaluate a normalized point using the board's integer phase and LED ordering."""
    x, y = round(224 * x), round(64 * y)
    ms = int(elapsed * 1000)
    t = ms * (speed + 10) // 500 % 256
    seed = led * 137 + led * led * 19
    direction = DIRECTIONS.index(design.direction)
    axis = (x, 224 - x, y * 3, (64 - y) * 3)[direction]
    phase = axis * 100 // design.width
    light = 255
    if design.pattern == "Wave":
        phase -= t
    elif design.pattern == "Rain":
        phase = (phase - t + (y if direction < 2 else x) * 37) % 256
        light = 255 - phase
    elif design.pattern == "Rings":
        phase = math.isqrt((x - 112) ** 2 + 4 * (y - 32) ** 2) * 100 // design.width - t
    elif design.pattern == "Pulse":
        phase, light = t, _triangle(t)
    elif design.pattern == "Sparkles":
        phase = (t + seed) % 256
        light = _spark(phase)

    ramp = _rgb(design.colors)
    index, fraction = divmod((phase % 256) * 3, 256)
    left, right = ramp[index], ramp[(index + 1) % 3]
    alpha = 0
    if design.overlay != "None" and design.mask & (1 << led):
        phase = ms * (design.overlay_speed + 10) // 500 % 256
        strength = 255
        if design.overlay == "Pulse":
            strength = _triangle(phase)
        elif design.overlay == "Sparkles":
            strength = _spark((phase + seed) % 256)
        elif design.overlay == "Keypress":
            # Simulate local presses without reading keystrokes from the desktop.
            duration = 2500 - 20 * design.overlay_speed
            age = (ms + seed) % 4500
            strength = max(0, 255 - age * 255 // duration) if led < 99 else 0
        alpha = strength * design.opacity // 100

    rgb = []
    for a, b, accent in zip(left, right, ramp[3], strict=True):
        base = ((a * (256 - fraction) + b * fraction) // 256) * light // 255
        if design.blend == "Normal":
            value = (base * (255 - alpha) + accent * alpha) // 255
        elif design.blend == "Add":
            value = min(255, base + accent * alpha // 255)
        else:
            value = base + (255 - base) * (accent * alpha // 255) // 255
        rgb.append(value / 255)
    return *rgb, brightness / 100
