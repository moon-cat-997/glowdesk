import tempfile
import unittest
from pathlib import Path

from glowdesk import active, lighting, preview
from glowdesk.devices import keyboard_report, mouse_reports


class MixerTests(unittest.TestCase):
    def test_independent_mouse_with_static_keyboard(self):
        mouse = lighting.MouseEffect("Two-color fade", "#FF0088", "#00FFBB", 40, 100)
        scene = lighting.Scene(mouse=mouse)
        self.assertEqual(keyboard_report(scene), keyboard_report(lighting.Scene()))
        mode, wired, wireless = mouse_reports(scene)
        self.assertEqual(mode[9:18], bytes.fromhex("03 00 01 ff0088 00ffbb"))
        self.assertEqual((wired[8], wireless[8]), (102, 102))
        self.assertNotEqual(
            preview.sample(scene, 0, 0, 0, True), preview.sample(scene, 0, 0, 1, True)
        )
        self.assertEqual(preview.sample(scene, 0, 0, 0), preview.sample(scene, 0, 0, 1))

    def test_mixed_profile_and_applied_history_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mix.json"
            scene = lighting.Scene(effect="Rainbow", mouse=lighting.MouseEffect("Solid", "#AA0011"))
            lighting.save(path, {"Mix": scene})
            self.assertEqual(lighting.load(path)["Mix"], scene)
            active.remember(path, {}, ["Mouse"], "Mix", scene)
            self.assertEqual(active.load_applied(path)["Mouse"], ("Mix", scene))
            self.assertEqual(mouse_reports(scene)[0][12:15], bytes.fromhex("aa0011"))

    def test_linked_studio_mouse_uses_design_palette(self):
        from glowdesk.studio import Design

        scene = lighting.Scene(studio=Design(colors=("#FF0000", "#FFFF00", "#0000FF", "#000000")))
        self.assertEqual(mouse_reports(scene)[0][12:18], bytes.fromhex("ff0000 0000ff"))
        self.assertEqual(preview.sample(scene, 0, 0, 0, True), (1, 0, 0, 0.75))

    def test_invalid_custom_modes_and_values(self):
        for change in (
            dict(mode="Unknown"),
            dict(speed=101),
            dict(second="oops"),
            dict(brightness=True),
        ):
            with self.assertRaises(ValueError):
                lighting.MouseEffect(**change)
