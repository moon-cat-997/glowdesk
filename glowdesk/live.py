"""Optional Linux status colors, held for two seconds and faded out by v3 firmware.

A 65% overlay leaves the underlying Studio design visible. CPU is cyan below
60 °C, amber from 60 °C and coral from 80 °C. Battery is coral up to 20%,
amber up to 49% and mint from 50%. These are display choices, not alarms.
"""

import secrets
from pathlib import Path

from . import devices

MODES = ("Off", "CPU temperature", "Battery")
SYS_CLASS = Path("/sys/class")

CYAN = bytes.fromhex("00d4ff")
AMBER = bytes.fromhex("ffad28")
CORAL = bytes.fromhex("ff4058")
MINT = bytes.fromhex("00ed9f")


def _read(path):
    try:
        return path.read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        # Linux can remove a sensor between enumeration and reading.
        return ""


def _cpu_inputs():
    for sensor in (SYS_CLASS / "hwmon").glob("hwmon*"):
        if _read(sensor / "name") in {"coretemp", "k10temp", "zenpower", "cpu_thermal"}:
            yield from sensor.glob("temp*_input")
    for zone in (SYS_CLASS / "thermal").glob("thermal_zone*"):
        if _read(zone / "type") in {"x86_pkg_temp", "cpu-thermal", "cpu_thermal"}:
            yield zone / "temp"


def _battery_inputs():
    for supply in (SYS_CLASS / "power_supply").glob("*"):
        if (
            _read(supply / "type") == "Battery"
            and _read(supply / "scope") != "Device"
            and _read(supply / "present") != "0"
        ):
            yield supply / "capacity"


def _values(paths, maximum):
    for path in paths:
        try:
            value = int(_read(path))
        except ValueError:
            continue
        if 0 <= value <= maximum:
            yield value


def _sample(mode):
    if mode == "CPU temperature":
        hottest = max(_values(_cpu_inputs(), 150_000), default=None)
        if hottest is None:
            raise OSError("No readable CPU temperature sensor.")
        degrees = hottest // 1000
        color = CYAN if degrees < 60 else AMBER if degrees < 80 else CORAL
        return f"CPU {degrees} °C", color
    if mode == "Battery":
        level = min(_values(_battery_inputs(), 100), default=None)
        if level is None:
            raise OSError("No readable system battery.")
        color = CORAL if level <= 20 else AMBER if level < 50 else MINT
        return f"Battery {level}%", color
    raise OSError("Unknown live mode.")


def send(device: devices.Device | None, mode: str) -> str:
    """Send one volatile overlay. Off lets the firmware fade back without I/O."""
    if mode == "Off":
        return "Off"
    if not device or device.name != "Keyboard" or not device.studio:
        raise OSError("Live colors require a Glowdesk v3 keyboard running a Studio effect.")
    status, rgb = _sample(mode)
    request = b"G3L1" + rgb + bytes([65]) + secrets.token_bytes(24)
    with devices.lighting_interface(device) as fd:
        devices.exchange(fd, request, b"A3L1", timeout=0.25)
    return status
