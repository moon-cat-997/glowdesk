import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from glowdesk.setup import State, inspect_usb


class SetupTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def connect(self, port, vendor, product):
        path = self.root / port
        path.mkdir()
        (path / "idVendor").write_text(vendor + "\n")
        (path / "idProduct").write_text(product + "\n")
        return path

    def test_guide_follows_reconnect(self):
        self.connect("1-1", "258a", "2011")
        self.assertEqual(inspect_usb(self.root), State.ABSENT)
        keyboard = self.connect("3-2.4", "320f", "504b")
        self.assertEqual(inspect_usb(self.root), State.STOCK)
        (keyboard / "idVendor").write_text("342D")
        (keyboard / "idProduct").write_text("DFA0")
        self.assertEqual(inspect_usb(self.root), State.BOOTLOADER)
        (keyboard / "idProduct").unlink()
        self.assertEqual(inspect_usb(self.root), State.ABSENT)

    def test_ambiguous_devices(self):
        self.connect("1-1", "342d", "dfa0")
        self.connect("1-2", "320f", "504b")
        self.assertEqual(inspect_usb(self.root), State.MULTIPLE)

    def test_different_product_is_not_the_ansi_board(self):
        self.connect("1-1", "320f", "505a")
        self.assertEqual(inspect_usb(self.root), State.ABSENT)
