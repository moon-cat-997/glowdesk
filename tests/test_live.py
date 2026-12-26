"""Simulate Linux sensors and the live keyboard endpoint without opening a device."""

import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from glowdesk import devices, live


class LiveTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(folder)
        self.enterContext(patch.object(live, "SYS_CLASS", self.root))
        self.keyboard = devices.Device("Keyboard", self.root, extended=True, studio=True)
        self.enterContext(patch.object(devices, "lighting_interface", return_value=nullcontext(42)))
        self.exchange = self.enterContext(patch.object(devices, "exchange", autospec=True))
        self.enterContext(patch.object(live.secrets, "token_bytes", side_effect=lambda n: b"x" * n))

    def sensor(self, directory, **values):
        folder = self.root / directory
        folder.mkdir(exist_ok=True, parents=True)
        for name, value in values.items():
            (folder / name).write_text(f"{value}\n")

    def assert_live(self, mode, expected, rgb):
        self.assertEqual(live.send(self.keyboard, mode), expected)
        request = b"G3L1" + bytes.fromhex(rgb) + bytes([65]) + b"x" * 24
        self.exchange.assert_called_once_with(42, request, b"A3L1", timeout=0.25)
        self.exchange.reset_mock()

    def test_hottest_valid_cpu_sensor_ignores_gpu_and_bad_data(self):
        self.sensor("thermal/thermal_zone1", type="x86_pkg_temp", temp=58000)
        self.sensor("hwmon/hwmon1", name="amdgpu", temp1_input=91000)
        self.sensor("hwmon/hwmon2", name="k10temp", temp1_input="?", temp2_input=999999)
        self.assert_live("CPU temperature", "CPU 58 °C", "00d4ff")
        self.sensor("hwmon/hwmon2", temp1_input=60000)
        self.assert_live("CPU temperature", "CPU 60 °C", "ffad28")
        self.sensor("hwmon/hwmon3", name="coretemp", temp1_input=80000)
        self.assert_live("CPU temperature", "CPU 80 °C", "ff4058")

    def test_lowest_system_battery_ignores_peripherals(self):
        self.sensor("power_supply/BAT0", type="Battery", capacity=50)
        self.sensor("power_supply/BAT1", type="Battery", capacity=0, present=0)
        self.sensor("power_supply/mouse", type="Battery", capacity=4, scope="Device")
        self.assert_live("Battery", "Battery 50%", "00ed9f")
        self.sensor("power_supply/BAT1", present=1, capacity=21)
        self.assert_live("Battery", "Battery 21%", "ffad28")
        self.sensor("power_supply/BAT1", capacity=20)
        self.assert_live("Battery", "Battery 20%", "ff4058")

    def test_bad_or_missing_sensors_and_unknown_modes_do_not_send(self):
        self.sensor("power_supply/BAT0", type="Battery", capacity=101)
        self.sensor("thermal/thermal_zone0", type="acpitz", temp=42000)
        for mode in ("Battery", "CPU temperature", "Unknown"):
            with self.assertRaises(OSError):
                live.send(self.keyboard, mode)
        self.exchange.assert_not_called()

    def test_off_and_incompatible_devices_never_open_usb(self):
        self.sensor("power_supply/BAT0", type="Battery", capacity=23)
        with patch.object(devices, "lighting_interface") as usb:
            self.assertEqual(live.send(None, "Off"), "Off")
            for device in (
                None,
                devices.Device("Mouse", None),
                devices.Device("Keyboard", None, True),
            ):
                with self.assertRaises(OSError):
                    live.send(device, "Battery")
            usb.assert_not_called()

    def test_timeout_is_not_retried_or_reported_as_success(self):
        self.sensor("power_supply/BAT0", type="Battery", capacity=75)
        self.exchange.side_effect = TimeoutError()
        with self.assertRaises(OSError):
            live.send(self.keyboard, "Battery")
        self.assertEqual(self.exchange.call_count, 1)
