"""Lighting scenes shared by the preview, profiles and USB adapters."""

import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile


@dataclass(frozen=True)
class Scene:
    color: str = "#FF69B4"
    brightness: int = 75
    effect: str = "Solid"
    speed: int = 50

    def __post_init__(self):
        if not isinstance(self.color, str) or not re.fullmatch("#[0-9a-fA-F]{6}", self.color):
            raise ValueError("Enter a hex color such as #FF69B4.")
        if self.effect not in ("Solid", "Breathe"):
            raise ValueError("Unknown lighting effect.")
        for value in (self.brightness, self.speed):
            if type(value) is not int or not 0 <= value <= 100:
                raise ValueError("Brightness and speed must be between 0 and 100.")

    @property
    def rgb(self):
        return bytes.fromhex(self.color[1:])


def load(path: Path):
    if not path.exists():
        return {
            "Hot pink": Scene(),
            "Ice": Scene("#65DFFF"),
            "Twilight": Scene("#AB81FF", 50, "Breathe"),
        }
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or not data:
        raise ValueError("Invalid profile file.")
    try:
        return {name: Scene(**settings) for name, settings in data.items()}
    except TypeError as error:
        raise ValueError("Invalid profile settings.") from error


def save(path: Path, scenes):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps({name: asdict(scene) for name, scene in scenes.items()}, indent=2)
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)
