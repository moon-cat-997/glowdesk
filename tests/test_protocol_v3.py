"""Exercise the wire protocol using a fake hidraw endpoint, never real devices."""

import hashlib
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from glowdesk import active, devices, setup, update
from glowdesk.lighting import Scene

V3 = bytes.fromhex("06 60 ff 09 49 a1 01")
V2 = bytes.fromhex("06 60 ff 09 48 a1 01")
DESIGN = (
    bytes.fromhex("123456 aa3311 dd7788 ff0000 4b 32 01 00 28 01 50 64 01 000000")
    + bytes.fromhex("01")
    + bytes(13)
    + b"\x40"
    + bytes(9)
)


class ProtocolTests(unittest.TestCase):
    def test_detect_reconnect_and_optional_upgrade(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            entry = root / "hidraw2"
            endpoint = root / "0003:320F:504B.0001"
            entry.mkdir()
            endpoint.mkdir()
            (entry / "device").symlink_to(endpoint)
            for descriptor, generation in ((V3, "READY"), (V2, "V2"), (V3, "READY")):
                (endpoint / "report_descriptor").write_bytes(descriptor)
                found = devices.discover(root)
                keyboard = found["Keyboard"]
                self.assertTrue(keyboard.extended)
                self.assertEqual(keyboard.studio, descriptor == V3)
                with (
                    patch.object(setup, "inspect_usb", return_value=setup.State.STOCK),
                    patch.object(setup, "discover", return_value=found),
                    patch.object(devices.os, "access", return_value=True),
                ):
                    self.assertEqual(setup.current_state().name, generation)
                    self.assertEqual(len(setup.instructions(setup.current_state())), 4)
            self.assertIsNone(devices.identify("258A:2011", V3))

    def test_v3_update_requires_correct_image_and_named_checksum(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(update, "ROOT", Path(folder)):
            assets = Path(folder) / "assets"
            assets.mkdir()
            image = update.BOARD + V3
            (assets / "glowdesk-v3.fw").write_bytes(image)
            sha = hashlib.sha256(image).hexdigest()
            checksums = assets / "SHA256SUMS"
            checksums.write_text(f"{'0' * 64}  glowdesk-v2.fw\n{sha}  glowdesk-v3.fw\n")
            self.assertEqual(update.checked_image(), image)
            checksums.write_text(f"{sha}  glowdesk-v2.fw\n")
            with self.assertRaises(OSError):
                update.checked_image()
            old = update.BOARD + V2
            (assets / "glowdesk-v3.fw").write_bytes(old)
            checksums.write_text(f"{hashlib.sha256(old).hexdigest()}  glowdesk-v3.fw\n")
            with self.assertRaises(OSError):
                update.checked_image()

    def test_refuse_reused_v2_descriptor_before_writing(self):
        def ioctl(fd, code, data):
            if code == 0x80084803:
                data[4:8] = update.BOARD
            else:
                data[4:11] = V2

        with tempfile.NamedTemporaryFile() as file:
            keyboard = devices.Device("Keyboard", Path(file.name), True, True)
            with (
                patch.object(devices, "discover", return_value={"Keyboard": keyboard}),
                patch.object(devices.fcntl, "ioctl", side_effect=ioctl),
            ):
                with self.assertRaises(OSError), devices.lighting_interface(keyboard):
                    self.fail("Should never use the swapped device")


class TransferTests(unittest.TestCase):
    def setUp(self):
        from glowdesk import studio

        design, brightness, speed = studio.decode(DESIGN)
        self.scene = Scene(studio=design, brightness=brightness, speed=speed)
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.keyboard = devices.Device("Keyboard", Path(directory), True, True)
        self.sent = []
        self.responses = []
        self.enterContext(patch.object(devices, "lighting_interface", return_value=nullcontext(7)))
        self.enterContext(patch.object(devices.os, "write", side_effect=self.write))
        self.enterContext(
            patch.object(devices.os, "read", side_effect=lambda fd, length: self.responses.pop(0))
        )
        self.enterContext(patch.object(devices.select, "select", return_value=([7], [], [])))
        self.enterContext(
            patch.object(devices.secrets, "token_bytes", side_effect=lambda size: b"x" * size)
        )

    def write(self, fd, data):
        self.sent.append(data)
        return len(data)

    def test_legacy_commands_remain_available_on_v3(self):
        payload = bytes([1, 234, 149, 191, 128]) + b"x" * 23
        self.responses = [b"ACK1" + payload, b"GLR1" + payload]
        devices.apply(self.keyboard, Scene())
        self.assertEqual(devices.read_keyboard(self.keyboard), payload[:5])
        self.assertEqual(self.sent, [b"\0GLW1" + payload, b"\0GLQ1" + bytes(5) + b"x" * 23])

    def test_bad_studio_settings_do_not_restore_old_history(self):
        history = {"Keyboard": ("Old", self.scene)}
        self.assertIsNone(active.resolve({}, history, {}, bytes(48))[1])

    def test_older_devices_never_receive_studio(self):
        self.assertTrue(devices.Device("Mouse", Path(".")).supports(self.scene))
        for old in (
            devices.Device("Keyboard", Path(".")),
            devices.Device("Keyboard", Path("."), True),
        ):
            with self.assertRaises(OSError):
                devices.apply(old, self.scene)
        self.assertFalse(self.sent)

    def test_stage_then_commit_with_shared_token(self):
        self.responses = [b"A3A1" + DESIGN[:24] + b"xxxx", b"A3B1" + DESIGN[24:] + b"xxxx"]
        devices.apply(self.keyboard, self.scene)
        self.assertEqual(
            self.sent, [b"\0G3A1" + DESIGN[:24] + b"xxxx", b"\0G3B1" + DESIGN[24:] + b"xxxx"]
        )

    def test_corrupt_stage_reply_never_commits(self):
        self.responses = [b"A3A1" + bytes(24) + b"xxxx"]
        with self.assertRaises(OSError):
            devices.apply(self.keyboard, self.scene)
        self.assertEqual(len(self.sent), 1)

    def test_studio_readback_preserves_profile_and_recovers_unmatched_snapshot(self):
        self.responses = [
            b"GLR1\x0c" + bytes(4) + b"x" * 23,
            b"R3A1" + DESIGN[:24] + b"xxxx",
            b"R3B1" + DESIGN[24:] + b"xxxx",
        ]
        data = devices.read_keyboard(self.keyboard)
        self.assertEqual(data, DESIGN)
        self.assertEqual([request[1:5] for request in self.sent], [b"GLQ1", b"Q3A1", b"Q3B1"])
        self.assertEqual(
            active.resolve({"Studio": self.scene}, {}, {}, data)[:2], ("Studio", self.scene)
        )
        self.assertEqual(active.resolve({}, {}, {}, data)[1].studio, self.scene.studio)
        legacy = devices.keyboard_report(Scene())[4:9]
        self.assertEqual(
            active.resolve({"Studio": self.scene, "Solid": Scene()}, {}, {}, legacy)[0], "Solid"
        )

    def test_ignore_stale_readback_token(self):
        self.responses = [b"GLR1\x0c" + bytes(4) + b"x" * 23, b"R3A1" + DESIGN[:24] + b"old!"]
        self.assertIsNone(devices.read_keyboard(self.keyboard))
        self.assertEqual(len(self.sent), 2)
