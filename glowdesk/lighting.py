"""Lighting scenes shared by the preview, profiles and USB adapters."""

import colorsys
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

from .studio import Design

MOUSE_MODES = {
    "Solid": 4,
    "Breathe": 5,
    "Two-color fade": 3,
    "Rainbow": 1,
    "Spectrum": 2,
    "Wave": 8,
}


def validate_lighting(brightness, speed, *colors):
    for color in colors:
        if not isinstance(color, str) or not re.fullmatch("#[0-9a-fA-F]{6}", color):
            raise ValueError("Enter a hex color such as #FF69B4.")
    for value in (brightness, speed):
        if type(value) is not int or not 0 <= value <= 100:
            raise ValueError("Brightness and speed must be between 0 and 100.")


@dataclass(frozen=True)
class MouseEffect:
    mode: str = "Solid"
    color: str = "#FF69B4"
    second: str = "#00EEFF"
    brightness: int = 75
    speed: int = 50

    def __post_init__(self):
        validate_lighting(self.brightness, self.speed, self.color, self.second)
        if not isinstance(self.mode, str) or self.mode not in MOUSE_MODES:
            raise ValueError("Unknown mouse mode.")

    @property
    def code(self):
        return MOUSE_MODES[self.mode]

    @property
    def automatic(self):
        return self.code in (1, 2, 8)


@dataclass(frozen=True)
class Scene:
    color: str = "#FF69B4"
    brightness: int = 75
    effect: str = "Solid"
    speed: int = 50
    mouse: MouseEffect | None = None
    studio: Design | None = None

    def __post_init__(self):
        validate_lighting(self.brightness, self.speed, self.color)
        if not isinstance(self.effect, str) or self.effect not in EFFECTS:
            raise ValueError("Unknown lighting effect.")
        if self.mouse is not None and not isinstance(self.mouse, MouseEffect):
            raise ValueError("Invalid mouse settings.")
        if self.studio is not None and not isinstance(self.studio, Design):
            raise ValueError("Invalid Studio design.")

    @classmethod
    def from_dict(cls, settings):
        if not isinstance(settings, dict):
            raise ValueError("Invalid profile.")
        if isinstance(settings.get("mouse"), dict):
            settings = {**settings, "mouse": MouseEffect(**settings["mouse"])}
        if settings.get("studio") is not None:
            settings = {**settings, "studio": Design.from_dict(settings["studio"])}
        return cls(**settings)

    @property
    def rgb(self):
        return bytes.fromhex(self.color[1:])

    def mouse_effect(self):
        if self.mouse:
            return self.mouse
        if self.studio:
            return MouseEffect(
                "Two-color fade",
                self.studio.colors[0],
                self.studio.colors[2],
                self.brightness,
                self.speed,
            )
        effect = EFFECTS[self.effect]
        mode = next(key for key, code in MOUSE_MODES.items() if code == effect.mouse)
        second = "#00EEFF"
        if effect.hue_step:
            h, s, v = colorsys.rgb_to_hsv(*(channel / 255 for channel in self.rgb))
            rgb = colorsys.hsv_to_rgb((h + effect.hue_step) % 1, s, v)
            second = "#" + "".join(f"{round(channel * 255):02X}" for channel in rgb)
        return MouseEffect(mode, self.color, second, self.brightness, self.speed)


@dataclass(frozen=True)
class Effect:
    keyboard: int
    mouse: int
    hint: str
    hue_step: float = 0.0

    @property
    def automatic(self):
        return self.mouse in (1, 2, 8)


EFFECTS = {
    "Solid": Effect(1, 4, "One steady color on both devices."),
    "Breathe": Effect(2, 5, "A soft pulse on both devices."),
    "Rainbow": Effect(3, 1, "A moving spectrum across the keys and mouse."),
    "Spectrum": Effect(4, 2, "All lights drift through the color wheel together."),
    "Spiral": Effect(5, 8, "A rotating vortex on the keys and a wave on the mouse."),
    "Ripple": Effect(6, 5, "Typing sends rings across the keys. The mouse breathes."),
    "Aurora": Effect(7, 3, "Folding curtains of light and a two-color mouse fade.", 0.25),
    "Embers": Effect(8, 3, "Scattered sparks with a slow two-tone mouse glow.", 0.09),
    "Sonar": Effect(9, 5, "Concentric echoes from the center. The mouse pulses."),
    "Starfield": Effect(10, 3, "Pinpoints glint white. The mouse fades between two shades.", 0.13),
    "Tideline": Effect(11, 3, "Diagonal swells and a two-color mouse fade.", 0.125),
}

PRESETS = {
    "Hot pink": Scene(),
    "Ice": Scene("#65DFFF"),
    "Twilight": Scene("#AB81FF", 50, "Breathe"),
    "Cyberpunk Neon": Scene("#FF00A8", 85),
    "Northern lights": Scene("#00FF94", 85, "Aurora", 24),
    "Orchid veil": Scene("#8145FF", 70, "Aurora", 12),
    "Solar flare": Scene("#FF2804", 85, "Embers", 60),
    "Firefly garden": Scene("#BAFF22", 55, "Embers", 19),
    "Deep sonar": Scene("#00E5FF", 90, "Sonar", 35),
    "Red alert": Scene("#FF1538", 80, "Sonar", 72),
    "Perseid": Scene("#778CFF", 90, "Starfield", 32),
    "Diamond dust": Scene("#C8F7FF", 65, "Starfield", 14),
    "Lagoon": Scene("#00FFA3", 72, "Tideline", 27),
    "Peach surf": Scene("#FF5045", 60, "Tideline", 18),
    "Ink drops": Scene("#9966FF", 95, "Ripple", 52),
    "Laser keys": Scene("#FF0085", 100, "Ripple", 88),
    "Prism express": Scene("#FFFFFF", 80, "Rainbow", 67),
    "Kaleidoscope": Scene("#FFFFFF", 74, "Spiral", 36),
    "Slow spectrum": Scene("#FFFFFF", 48, "Spectrum", 10),
    "Moonlit jade": Scene("#22FFB8", 38, "Breathe", 10),
    "Late shift": Scene("#FF832A", 24),
}


def library(path: Path):
    # Older releases allowed overwriting presets. Keep those edits as user copies.
    saved = load(path)
    scenes = {}
    for name, scene in saved.items():
        if name in PRESETS and scene != PRESETS[name]:
            base = name
            name = f"{base} (custom)"
            number = 2
            while name in saved or name in scenes:
                name = f"{base} (custom {number})"
                number += 1
        scenes[name] = scene
    return scenes | {name: scene for name, scene in PRESETS.items() if name not in scenes}


def load(path: Path):
    if not path.exists():
        return PRESETS.copy()
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or not data:
        raise ValueError("Invalid profile file.")
    try:
        return {name: Scene.from_dict(settings) for name, settings in data.items()}
    except TypeError as error:
        raise ValueError("Invalid profile settings.") from error


def save(path: Path, scenes):
    write_json(path, {name: asdict(scene) for name, scene in scenes.items()})


def write_json(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(values, indent=2)
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)
