import json
import shutil
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from glowdesk import lighting, studio


class StudioTests(unittest.TestCase):
    colors = ("#002244", "#FFEEDD", "#ABCDEF", "#123456")

    def test_payload_matches_firmware_layout(self):
        design = studio.Design(
            self.colors, "Rain", "Up", 23, "Keypress", 75, 0, "Add", (1 << 118) | 0x101
        )
        expected = (
            bytes.fromhex("002244 ffeedd abcdef 123456")
            + bytes([88, 100, 2, 3, 23, 4, 75, 0, 1, 0, 0, 0])
            + bytes([1, 1])
            + bytes(12)
            + b"\x40"
            + bytes(9)
        )
        self.assertEqual(studio.encode(design, 88, 100), expected)
        self.assertEqual(studio.decode(expected), (design, 88, 100))

    def test_rejects_corrupt_payload(self):
        for offset, value in (
            (12, 101),
            (13, 101),
            (14, 6),
            (15, 4),
            (16, 0),
            (17, 5),
            (18, 101),
            (19, 101),
            (20, 3),
            (21, 1),
            (38, 128),
            (39, 1),
            (47, 1),
        ):
            data = bytearray(studio.encode(studio.Design(), 0, 0))
            data[offset] = value
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                studio.decode(bytes(data))
        for length in (0, 47, 49):
            with self.assertRaises(ValueError):
                studio.decode(bytes(length))

    def test_rejects_invalid_parameters(self):
        for setting in (
            {"colors": ("#fff",) * 4},
            {"colors": self.colors[:3]},
            {"blend": "Subtract"},
            {"width": True},
            {"mask": -1},
            {"mask": 1 << 119},
            {"opacity": 100.5},
        ):
            with self.subTest(setting=setting), self.assertRaises(ValueError):
                studio.Design(**setting)
        with self.assertRaises(ValueError):
            studio.encode(studio.Design(), 99, False)

    def test_scene_round_trip_preserves_mouse_and_legacy_defaults(self):
        self.assertIsNone(lighting.Scene.from_dict({"brightness": 49}).studio)
        custom = lighting.Scene(mouse=lighting.MouseEffect("Wave"), studio=studio.Design())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "profiles.json"
            lighting.save(path, {"Mix": custom})
            self.assertEqual(lighting.load(path), {"Mix": custom})

    def test_library_round_trip_and_failed_save_preserves_contents(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "effects.json"
            self.assertEqual(studio.load_library(path), ({}, {}))
            designs, palettes = {"雨": studio.Design()}, {"Cool": self.colors}
            studio.save_library(path, designs, palettes)
            for name in (" cool ", "COOL", "\x00", "", "x" * 37):
                with self.assertRaises(ValueError):
                    studio.save_library(path, {}, palettes | {name: self.colors})
            self.assertEqual(studio.load_library(path), (designs, palettes))

    def test_import_is_bounded_and_rejects_bad_data(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "library.json"
            studio.save_library(path, {"Rain": studio.Design()}, {})
            data = json.loads(path.read_text())
            for change in (
                {"extra": True},
                {"version": True},
                {"designs": {"Rain": {}}},
                {"palettes": {"bad": [1, 2, 3, 4]}},
                {"palettes": []},
            ):
                path.write_text(json.dumps(data | change))
                with self.subTest(change=change), self.assertRaises(ValueError):
                    studio.load_library(path)
            for text in (
                json.dumps(data) + " " * 1_000_000,
                '{"version":1,"version":1,"designs":{},"palettes":{}}',
                "[" * 10000 + "]" * 10000,
            ):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    studio.load_library(path)

    def test_overlay_only_affects_selected_leds(self):
        design = studio.Design(
            self.colors, "Gradient", overlay="Solid", opacity=100, blend="Normal", mask=1 << 118
        )
        bare = studio.sample(design, 100, 50, 0, 0, 0, 0)
        painted = studio.sample(design, 100, 50, 0, 0, 0, 118)
        self.assertEqual(bare, (0, 34 / 255, 68 / 255, 1))
        self.assertEqual(painted, (18 / 255, 52 / 255, 86 / 255, 1))
        for blend in studio.BLENDS:
            for pattern in studio.PATTERNS:
                varied = replace(design, pattern=pattern, blend=blend)
                for t in (0.1, 1, 500_000.6):
                    color = studio.sample(varied, 50, 75, 1, 0.5, t, 118)
                    self.assertTrue(all(0 <= c <= 1 for c in color))

    @unittest.skipUnless(shutil.which("cc"), "Host C compiler required")
    def test_preview_matches_firmware_patterns_and_blends(self):
        """Compare desktop pixels against the actual C renderer without device access."""
        source = """
            #include <math.h>
            #include <stdio.h>
            #include <stdint.h>
            static uint8_t sqrt16(uint16_t value) { return sqrt(value); }
            #include "studio.h"
            studio_live_t studio_live;
            int main(void) {
                uint8_t config[48], rgb[3];
                while (fread(config, 1, sizeof config, stdin) == sizeof config) {
                    studio_pixel(config, 33, 22, 38, 1125, UINT16_MAX, rgb);
                    fwrite(rgb, 1, 3, stdout);
                }
            }
        """
        firmware = Path(__file__).resolve().parents[1] / "firmware"
        designs = [
            studio.Design(self.colors, pattern, direction, 41, overlay, 66, 52, blend)
            for pattern in studio.PATTERNS
            for direction in studio.DIRECTIONS
            for overlay in ("None", "Solid", "Pulse", "Sparkles")
            for blend in studio.BLENDS
        ]
        payload = b"".join(studio.encode(d, 100, 31) for d in designs)
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "studio"
            subprocess.run(
                ["cc", "-x", "c", "-", "-I", firmware, "-o", binary, "-lm"],
                input=source,
                text=True,
                check=True,
            )
            expected = subprocess.check_output([binary], input=payload)
        for index, design in enumerate(designs):
            rgb = studio.sample(design, 100, 31, 33 / 224, 22 / 64, 1.125, 38)[:3]
            self.assertEqual(
                bytes(round(c * 255) for c in rgb), expected[index * 3 : index * 3 + 3], design
            )

    def test_spark_peak_is_bounded(self):
        design = studio.Design(("#FFFFFF",) * 4, pattern="Sparkles", overlay="None")
        self.assertEqual(studio.sample(design, 100, 54, 0, 0, 1, 0), (1, 1, 1, 1))
