"""Device snapshots are independent of editable profiles. Newest successful write goes last."""

import colorsys
import json
from dataclasses import asdict

from .devices import keyboard_report
from .lighting import EFFECTS, Scene, write_json
from .studio import decode, encode


def load_applied(path):
    try:
        data = json.loads(path.read_text())
        return {
            device: (item["name"], Scene.from_dict(item["scene"]))
            for device, item in data.items()
            if device in ("Keyboard", "Mouse") and isinstance(item["name"], str)
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def remember(path, applied, devices, name, scene):
    for device in devices:
        applied.pop(device, None)
        applied[device] = (name, scene)
    save_applied(path, applied)


def save_applied(path, applied):
    write_json(
        path,
        {
            device: {"name": label, "scene": asdict(snapshot)}
            for device, (label, snapshot) in applied.items()
        },
    )


def resolve(scenes, applied, connected, live):
    """Return a matching profile or a transient snapshot plus its source."""
    if live is not None:
        candidates = []
        if "Keyboard" in applied:
            candidates.append(applied["Keyboard"])
        candidates.extend(scenes.items())
        if len(live) == 48:
            try:
                design, brightness, speed = decode(live)
            except ValueError:
                return None, None, "Keyboard returned invalid Studio settings."
            for name, scene in candidates:
                if (
                    scene.studio is not None
                    and encode(scene.studio, scene.brightness, scene.speed) == live
                ):
                    return name, scene, "Keyboard · live settings"
            snapshot = Scene(design.colors[0], brightness, speed=speed, studio=design)
            return "Keyboard", snapshot, "Keyboard · live settings"
        for name, scene in candidates:
            if scene.studio is None and keyboard_report(scene)[4:9] == live:
                return name, scene, "Keyboard · live settings"
        mode, h, s, v, speed = live
        effect = next((name for name, spec in EFFECTS.items() if spec.keyboard == mode), None)
        if effect is None:
            return None, None, "Current QMK effect is outside the Glowdesk library."
        rgb = colorsys.hsv_to_rgb(h / 255, s / 255, 1)
        color = "#" + "".join(f"{round(n * 255):02X}" for n in rgb)
        return (
            "Keyboard",
            Scene(color, round(v * 100 / 255), effect, round(speed * 100 / 255)),
            "Keyboard · live settings",
        )
    for device in reversed(applied):
        if device in connected:
            return (*applied[device], f"{device} · last applied by Glowdesk")
    if applied:
        return (*next(reversed(applied.values())), "Last applied by Glowdesk · devices offline")
    return None, None, "Preview only. Apply to a device to remember its settings."
