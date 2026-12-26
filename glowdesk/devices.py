"""Linux hidraw access. Enumerating devices never opens input streams."""

import colorsys
import fcntl
import os
import secrets
import select
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .lighting import EFFECTS, Scene
from .studio import encode

# VID:PID plus vendor usage page, usage and application collection.
INTERFACES = {
    "320F:504B": ("Keyboard", bytes.fromhex("06 60 ff 09 47 a1 01")),
    "258A:2011": ("Mouse", bytes.fromhex("06 ff ff 09 00 a1 01")),
}


V2 = bytes.fromhex("06 60 ff 09 48 a1 01")
V3 = bytes.fromhex("06 60 ff 09 49 a1 01")


def identify(usb_id, descriptor):
    if usb_id == "320F:504B" and descriptor.startswith((V2, V3)):
        return "Keyboard"
    if usb_id in INTERFACES:
        name, prefix = INTERFACES[usb_id]
        if descriptor.startswith(prefix):
            return name
    return None


@dataclass(frozen=True)
class Device:
    name: str
    node: Path | None
    extended: bool = False
    studio: bool = False

    def supports(self, scene):
        if self.name == "Mouse":
            return True
        if scene.studio is not None:
            return self.studio
        return self.extended or EFFECTS[scene.effect].keyboard <= 2

    @property
    def status(self):
        if not self.node:
            return "Needs Glowdesk firmware" if self.name == "Keyboard" else "Connect by USB"
        return "Ready" if os.access(self.node, os.R_OK | os.W_OK) else "Needs USB access"


def _endpoint(name, node, descriptor):
    return Device(name, node, descriptor.startswith((V2, V3)), descriptor.startswith(V3))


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
                found[name] = _endpoint(name, Path("/dev") / entry.name, descriptor)
        except OSError:
            continue  # Device unplugged during enumeration.
    return found


def keyboard_report(scene: Scene):
    hue, saturation, value = colorsys.rgb_to_hsv(*(n / 255 for n in scene.rgb))
    # QMK maps saturation with a division by 256. Compensate at midtones.
    values = (
        EFFECTS[scene.effect].keyboard,
        round(hue * 255),
        max(0, round(saturation * 256) - 2) if saturation < 1 else 255,
        round((1 if EFFECTS[scene.effect].automatic else value) * 255 * scene.brightness / 100),
        round(scene.speed * 255 / 100),
    )
    return (b"GLW1" + bytes(values)).ljust(32, b"\0")


def mouse_reports(scene: Scene):
    # Model O Wireless via cable. See OpenRGB SinowealthGMOWController.

    effect = scene.mouse_effect()
    code = effect.code
    speed = 20 - round(effect.speed * 19 / 100)
    if code == 4:
        speed = 9
    if code == 8:
        speed *= 10
    color = bytes.fromhex(effect.color[1:])
    payload = color if any(color) else bytes([1, 0, 0])
    if effect.automatic:
        payload = bytes([255]) if code == 2 else b""
    elif code == 3:
        payload += bytes.fromhex(effect.second[1:])
    length = 5 + (len(payload) if code in (3, 5) else 0)
    mode = bytes([0, 0, 0, 2, length, 2, 0, 1, 255, code, 0, speed]) + payload
    lit = effect.automatic or any(color) or (code == 3 and any(payload[3:]))
    level = round(effect.brightness * 255 / 100) if lit else 0
    brightness = bytes([0, 0, 0, 2, 2, 2, 2])
    return [
        packet.ljust(65, b"\0")
        for packet in (mode, brightness + bytes([1, level]), brightness + bytes([0, level]))
    ]


@contextmanager
def lighting_interface(device):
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
        prefix = descriptor[4:]
        if (
            identify(usb_id, prefix) != device.name
            or _endpoint(device.name, device.node, prefix) != device
        ):
            raise OSError("Unexpected USB interface.")
        yield fd


def _request(fd, request, timeout):
    if len(request) != 32 or os.write(fd, b"\0" + request) != 33:
        raise OSError("Incomplete keyboard transfer.")
    if not select.select([fd], [], [], timeout)[0]:
        raise OSError("Keyboard response timed out.")
    reply = os.read(fd, 32)
    if len(reply) != 32:
        raise OSError("Incomplete keyboard response.")
    return reply


def exchange(fd, request, ack, timeout=1):
    """Send one lighting command and require a byte-for-byte acknowledged payload."""
    if _request(fd, request, timeout) != ack + request[4:]:
        raise OSError("Keyboard did not confirm the lighting command.")


def _query(fd, tag, response, token):
    reply = _request(fd, tag + bytes(28 - len(token)) + token, 0.15)
    if reply[:4] != response or not reply.endswith(token):
        raise OSError("Unexpected keyboard response.")
    return reply[4 : -len(token)]


def read_keyboard(device):
    """Return five legacy parameters or a full Studio payload from a verified endpoint."""
    if not device or device.name != "Keyboard" or not device.extended or device.status != "Ready":
        return None
    try:
        with lighting_interface(device) as fd:
            params = _query(fd, b"GLQ1", b"GLR1", secrets.token_bytes(23))
            if params[0] != 12 or not device.studio:
                return params
            token = secrets.token_bytes(4)
            return _query(fd, b"Q3A1", b"R3A1", token) + _query(fd, b"Q3B1", b"R3B1", token)
    except OSError:
        return None


def apply(device: Device, scene: Scene):
    if not device.supports(scene):
        raise OSError("Update the keyboard from Setup for this effect.")
    with lighting_interface(device) as fd:
        if device.name == "Mouse":
            for report in mouse_reports(scene):
                time.sleep(0.05)
                # HIDIOCSFEATURE, 65 bytes including the zero report ID.
                if fcntl.ioctl(fd, 0xC0414806, bytearray(report)) != 65:
                    raise OSError("Incomplete mouse transfer. Check lighting before retrying.")
            return "Mouse settings sent. Reconnect to confirm persistence."
        if scene.studio is not None:
            data = encode(scene.studio, scene.brightness, scene.speed)
            token = secrets.token_bytes(4)
            exchange(fd, b"G3A1" + data[:24] + token, b"A3A1")
            exchange(fd, b"G3B1" + data[24:] + token, b"A3B1")
        else:
            exchange(fd, keyboard_report(scene)[:9] + secrets.token_bytes(23), b"ACK1")
        return "Keyboard confirmed the save command."
