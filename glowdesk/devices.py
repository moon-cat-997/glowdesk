"""Linux hidraw access. Enumerating devices never opens input streams."""

import colorsys
import fcntl
import os
import secrets
import select
import time
from dataclasses import dataclass
from pathlib import Path

from .lighting import Scene

# VID:PID plus vendor usage page, usage and application collection.
INTERFACES = {
    "320F:504B": ("Keyboard", bytes.fromhex("06 60 ff 09 47 a1 01")),
    "258A:2011": ("Mouse", bytes.fromhex("06 ff ff 09 00 a1 01")),
}


def identify(usb_id, descriptor):
    if usb_id in INTERFACES:
        name, prefix = INTERFACES[usb_id]
        if descriptor.startswith(prefix):
            return name
    return None


@dataclass(frozen=True)
class Device:
    name: str
    node: Path | None

    @property
    def status(self):
        if not self.node:
            return "Needs Glowdesk firmware" if self.name == "Keyboard" else "Connect by USB"
        return "Ready" if os.access(self.node, os.R_OK | os.W_OK) else "Needs USB access"


def discover(root=Path("/sys/class/hidraw")):
    found = {}
    for entry in root.glob("hidraw*"):
        device = entry / "device"
        try:
            usb_id = device.resolve(strict=True).name[5:14].upper()
            if usb_id not in INTERFACES:
                continue
            name = INTERFACES[usb_id][0]
            descriptor = (device / "report_descriptor").read_bytes()
            found.setdefault(name, Device(name, None))
            if identify(usb_id, descriptor):
                found[name] = Device(name, Path("/dev") / entry.name)
        except OSError:
            continue  # Device unplugged during enumeration.
    return found


def keyboard_report(scene: Scene):
    hue, saturation, value = colorsys.rgb_to_hsv(*(n / 255 for n in scene.rgb))
    # QMK maps saturation with a division by 256. Compensate at midtones.
    values = (
        1 if scene.effect == "Solid" else 2,
        round(hue * 255),
        max(0, round(saturation * 256) - 2) if saturation < 1 else 255,
        round(value * 255 * scene.brightness / 100),
        round(scene.speed * 255 / 100),
    )
    return (b"GLW1" + bytes(values)).ljust(32, b"\0")


def mouse_reports(scene: Scene):
    # Model O Wireless via cable. See OpenRGB SinowealthGMOWController.
    solid = scene.effect == "Solid"
    speed = 9 if solid else 20 - round(scene.speed * 19 / 100)
    color = scene.rgb if any(scene.rgb) else b"\x01\x00\x00"
    mode = bytes([0, 0, 0, 2, 5 if solid else 8, 2, 0, 1, 255, 4 if solid else 5, 0, speed]) + color
    level = round(scene.brightness * 255 / 100) if any(scene.rgb) else 0
    brightness = bytes([0, 0, 0, 2, 2, 2, 2])
    return [
        packet.ljust(65, b"\0")
        for packet in (mode, brightness + bytes([1, level]), brightness + bytes([0, level]))
    ]


def apply(device: Device, scene: Scene):
    if device.node is None or discover().get(device.name) != device:
        raise OSError("Device changed. Reconnect and try again.")
    with device.node.open("r+b", buffering=0) as handle:
        fd = handle.fileno()
        # Recheck the open descriptor to avoid sending to a reused hidraw number.
        info = bytearray(8)
        fcntl.ioctl(fd, 0x80084803, info)  # HIDIOCGRAWINFO
        usb_id = (
            f"{int.from_bytes(info[4:6], 'little'):04X}:{int.from_bytes(info[6:], 'little'):04X}"
        )
        descriptor = bytearray(4100)
        descriptor[:4] = (7).to_bytes(4, "little")
        fcntl.ioctl(fd, 0x90044802, descriptor)  # HIDIOCGRDESC
        if identify(usb_id, descriptor[4:]) != device.name:
            raise OSError("Unexpected USB interface.")
        if device.name == "Mouse":
            for report in mouse_reports(scene):
                time.sleep(0.05)
                # HIDIOCSFEATURE, 65 bytes including the zero report ID.
                if fcntl.ioctl(fd, 0xC0414806, bytearray(report)) != 65:
                    raise OSError("Incomplete mouse transfer. Check lighting before retrying.")
            return "Mouse settings sent. Reconnect to confirm persistence."
        request = keyboard_report(scene)[:9] + secrets.token_bytes(23)
        if os.write(fd, b"\0" + request) != 33:
            raise OSError("Incomplete keyboard transfer.")
        if not select.select([fd], [], [], 1)[0] or os.read(fd, 32) != b"ACK1" + request[4:]:
            raise OSError("Keyboard did not confirm the save.")
        return "Keyboard confirmed the save command."
