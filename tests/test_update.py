import tempfile
import unittest
from pathlib import Path

from glowdesk.update import checked_image, program, target


class UpdateTests(unittest.TestCase):
    def test_only_same_port_and_single_bootloader(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            device = root / "3-4"
            device.mkdir()
            for name, value in dict(
                idVendor="342d", idProduct="dfa0", busnum="3", devnum="52"
            ).items():
                (device / name).write_text(value)
            with self.assertRaises(OSError):
                target("3-5", root)
            self.assertEqual(target("3-4", root), Path("/dev/bus/usb/003/052"))
            other = root / "3-5"
            other.mkdir()
            (other / "idVendor").write_text("320f")
            (other / "idProduct").write_text("504b")
            with self.assertRaises(OSError):
                target("3-4", root)

    def test_backup_and_readback(self):
        image = checked_image()
        original = image.ljust(98304, b"\xff")
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            events = []

            def transfer(command, path=None):
                events.append(command)
                if command == "backup":
                    path.write_bytes(original)
                if command == "verify":
                    path.write_bytes(b"corrupt")

            with self.assertRaises(OSError):
                program(transfer, root, image)
            self.assertEqual(events, ["backup", "write", "verify"])
            self.assertEqual(next(root.glob("*.bin")).read_bytes(), original)

    def test_wrong_board_aborts_before_write(self):
        with tempfile.TemporaryDirectory() as folder:
            events = []

            def transfer(command, path):
                events.append(command)
                path.write_bytes(bytes(98304))

            with self.assertRaises(OSError):
                program(transfer, Path(folder), checked_image())
            self.assertEqual(events, ["backup"])

    def test_reset_after_exact_readback(self):
        image = checked_image()
        original = image.ljust(98304, b"\xff")
        with tempfile.TemporaryDirectory() as folder:
            events = []

            def transfer(command, path=None):
                events.append(command)
                if command == "backup":
                    path.write_bytes(original)
                elif command == "write":
                    self.assertEqual(path.read_bytes(), image)
                elif command == "verify":
                    path.write_bytes(image)

            backup = program(transfer, Path(folder), image)
            self.assertEqual(backup.read_bytes(), original)
            self.assertEqual(events, ["backup", "write", "verify", "reset"])
