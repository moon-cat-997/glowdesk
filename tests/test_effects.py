import unittest

from glowdesk.devices import keyboard_report, mouse_reports
from glowdesk.lighting import EFFECTS, PRESETS, Scene
from glowdesk.preview import sample


class EffectTests(unittest.TestCase):
    def test_profiles(self):
        self.assertGreaterEqual(len(PRESETS), 16)
        self.assertEqual(set(EFFECTS), {s.effect for s in PRESETS.values()})
        for scene in PRESETS.values():
            self.assertEqual(len(keyboard_report(scene)), 32)
            mode, *levels = mouse_reports(scene)
            self.assertEqual([len(i) for i in (mode, *levels)], [65] * 3)
            self.assertEqual(mode[9], EFFECTS[scene.effect].mouse)
            for side in (False, True):
                for t in (0, 0.6, 3):
                    for value in sample(scene, 0.3, 0.4, t, side):
                        self.assertTrue(0 <= value <= 1)

    def test_palette_and_speed(self):
        mode = mouse_reports(Scene("#FF0088", 80, "Aurora", 100))[0]
        self.assertEqual(mode[9], 3)
        self.assertEqual(mode[11], 1)
        self.assertEqual(mode[4], 11)
        self.assertEqual(mode[12:15], bytes.fromhex("ff0088"))
        self.assertNotEqual(mode[15:18], mode[12:15])
        self.assertEqual(mouse_reports(Scene(effect="Spectrum"))[0][12], 255)
        self.assertEqual(mouse_reports(Scene(effect="Spiral", speed=0))[0][11], 200)
        self.assertEqual(keyboard_report(Scene(effect="Aurora"))[4], 7)
        with self.assertRaises(ValueError):
            Scene(effect="invalid")

    def test_v1_still_accepts_two_original_modes(self):
        from glowdesk.devices import Device, identify

        self.assertEqual(identify("320F:504B", bytes.fromhex("06 60 ff 09 47 a1 01")), "Keyboard")
        legacy = Device("Keyboard", None)
        self.assertTrue(legacy.supports(Scene()))
        self.assertTrue(legacy.supports(Scene(effect="Breathe")))
        self.assertFalse(legacy.supports(Scene(effect="Aurora")))
        self.assertTrue(Device("Keyboard", None, True).supports(Scene(effect="Aurora")))

    def test_automatic_effects_ignore_the_selected_color(self):
        for effect in ("Spiral", "Spectrum", "Rainbow"):
            scene = Scene("#000000", 90, effect)
            self.assertEqual(keyboard_report(scene)[7], 230)
            self.assertEqual(mouse_reports(scene)[1][8], 230)

    def test_animated_previews_move(self):
        for effect in set(EFFECTS) - {"Solid"}:
            scene = Scene(effect=effect)
            frames = {
                tuple(sample(scene, x, 0.3, t / 5) for x in (0.1, 0.45, 0.9)) for t in range(18)
            }
            self.assertGreater(len(frames), 1, effect)
