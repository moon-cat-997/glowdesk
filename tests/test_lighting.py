import tempfile
import unittest
from pathlib import Path

from glowdesk.devices import identify, keyboard_report, mouse_reports
from glowdesk.lighting import Scene, load, save


class LightingTests(unittest.TestCase):
    def test_pink(self):
        scene = Scene("#FF69B4", 100, "Solid", 50)
        packet = keyboard_report(scene)
        self.assertEqual(len(packet), 32)
        self.assertEqual(packet[:9], b"GLW1" + bytes([1, 234, 149, 255, 128]))
        mode, wired, wireless = mouse_reports(scene)
        self.assertEqual(mode[:15], bytes.fromhex("00 00 00 02 05 02 00 01 ff 04 00 09 ff 69 b4"))
        self.assertEqual(wired[7:9], bytes([1, 255]))
        self.assertEqual(wireless[7:9], bytes([0, 255]))
        self.assertEqual(list(map(len, (mode, wired, wireless))), [65] * 3)

    def test_breathe(self):
        scene = Scene("#00ffaa", 40, "Breathe", 100)
        mode, wired, _ = mouse_reports(scene)
        self.assertEqual((mode[4], mode[9], mode[11], wired[8]), (8, 5, 1, 102))
        self.assertEqual(keyboard_report(scene)[4], 2)

    def test_reject_invalid(self):
        for args in [("red", 60), ("#123456", 101), ("#ff0000", -1), ("#123456", True)]:
            with self.assertRaises(ValueError):
                Scene(*args)

    def test_profiles(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profiles.json"
            scenes = {"Office": Scene(), "Night": Scene("#9090FF", 25)}
            save(path, scenes)
            self.assertEqual(load(path), scenes)
            path.write_text("[]")
            with self.assertRaises(ValueError):
                load(path)

    def test_never_route_to_stock_or_typing_interfaces(self):
        self.assertIsNone(identify("320F:504B", bytes.fromhex("06 01 ff 09 01 a1 01")))
        self.assertIsNone(identify("258A:2011", bytes.fromhex("05 01 09 02")))
        self.assertEqual(identify("320F:504B", bytes.fromhex("06 60 ff 09 47 a1 01")), "Keyboard")
        self.assertEqual(identify("258A:2011", bytes.fromhex("06 ff ff 09 00 a1 01")), "Mouse")

    def test_discovery_after_reconnect(self):
        from glowdesk.devices import discover

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            endpoint = root / "0003:320F:504B.0051"
            endpoint.mkdir()
            entry = root / "hidraw21"
            entry.mkdir()
            (entry / "device").symlink_to(endpoint)
            descriptor = endpoint / "report_descriptor"
            descriptor.write_bytes(bytes.fromhex("05 01 09 06"))
            self.assertIsNone(discover(root)["Keyboard"].node)
            descriptor.write_bytes(bytes.fromhex("06 60 ff 09 47 a1 01"))
            self.assertEqual(discover(root)["Keyboard"].node, Path("/dev/hidraw21"))
            entry.rename(root / "hidraw5")
            self.assertEqual(discover(root)["Keyboard"].node, Path("/dev/hidraw5"))
            descriptor.unlink()
            self.assertEqual(discover(root), {})

    def test_black_turns_down_both_mouse_brightness_banks(self):
        _, cable, battery = mouse_reports(Scene("#000000"))
        self.assertEqual((cable[8], battery[8]), (0, 0))

    def test_firmware_interface_if_built(self):
        image = Path("gmmk_gmmk2_p96_ansi_glowdesk.bin")
        if not image.exists():
            self.skipTest("Run bash build.sh to check the firmware image")
        data = image.read_bytes()
        self.assertLessEqual(len(data), 96 * 1024)
        self.assertIn(bytes.fromhex("0f 32 4b 50"), data)
        self.assertIn(bytes.fromhex("06 60 ff 09 47 a1 01"), data)
        self.assertIn(keyboard_report(Scene())[:4], data)
        self.assertIn(b"ACK1", data)
