import tempfile
import unittest
from pathlib import Path

from glowdesk.active import load_applied, remember, resolve
from glowdesk.devices import keyboard_report
from glowdesk.lighting import PRESETS, Scene


class ActiveTests(unittest.TestCase):
    def test_live_keyboard_beats_saved_history(self):
        past = {"Keyboard": ("Ice", PRESETS["Ice"])}
        live = keyboard_report(PRESETS["Northern lights"])[4:9]
        name, scene, _ = resolve(PRESETS, past, {"Keyboard"}, live)
        self.assertEqual(name, "Northern lights")
        self.assertEqual(scene, PRESETS[name])

    def test_snapshot_survives_profile_changes_and_partial_saves(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "applied.json"
            applied = {}
            remember(path, applied, ["Keyboard", "Mouse"], "Work", Scene("#FF5566"))
            remember(path, applied, ["Mouse"], "Ice", PRESETS["Ice"])
            restored = load_applied(path)
            self.assertEqual(resolve(PRESETS, restored, {"Keyboard"}, None)[1], Scene("#FF5566"))
            self.assertEqual(resolve(PRESETS, restored, {"Mouse"}, None)[0], "Ice")
            self.assertEqual(resolve(PRESETS, restored, {"Keyboard", "Mouse"}, None)[0], "Ice")

    def test_unknown_live_effect_does_not_show_old_state_as_active(self):
        self.assertIsNone(
            resolve(PRESETS, {"Keyboard": ("Old", Scene())}, {"Keyboard"}, bytes(5))[1]
        )

    def test_unsaved_live_color(self):
        _, scene, _ = resolve(PRESETS, {}, {"Keyboard"}, bytes([1, 0, 255, 255, 51]))
        self.assertEqual(scene, Scene("#FF0000", 100, "Solid", 20))

    def test_read_command_in_bundled_firmware(self):
        image = Path("assets/glowdesk-v2.fw").read_bytes()
        self.assertIn(b"GLQ1", image)
        self.assertIn(b"GLR1", image)
