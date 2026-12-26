import unittest

from glowdesk import preview


class LayoutTests(unittest.TestCase):
    def test_every_light_selectable_at_multiple_sizes(self):
        self.assertEqual(len(preview.LIGHTS), 119)
        for width, height in ((760, 212), (710, 160), (1250, 228)):
            scale = min(width / 760, height / 212)
            for led, (x, y, w, h) in enumerate(preview.LIGHTS):
                px = (width - 732 * scale) / 2 + (x + w / 2) * scale
                py = (height - 192 * scale) / 2 + (y + h / 2) * scale
                self.assertEqual(preview.hit_test(width, height, px, py), led)
            self.assertIsNone(preview.hit_test(width, height, width - 1, height / 2))
        self.assertIsNone(preview.hit_test(0, 0, 0, 0))

    def test_qmk_coordinates(self):
        self.assertEqual(preview.POINTS[38], (33, 22))
        self.assertEqual(preview.POINTS[90], (77, 55))
        self.assertEqual(preview.POINTS[118], (209, 54))
