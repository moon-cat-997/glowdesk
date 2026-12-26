"""Opt-in GMMK 2 ANSI firmware update. Discovery and preview never call the writer."""

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

from .devices import V3
from .setup import State, inspect_usb

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "assets" / "wb32"
USB = Path("/sys/bus/usb/devices")
SIZE = 96 * 1024  # QMK application region. Never touch the rest of flash.
BOARD = bytes.fromhex("0f 32 4b 50")


def checked_image():
    path = ROOT / "assets" / "glowdesk-v3.fw"
    image = path.read_bytes()
    checksums = path.with_name("SHA256SUMS").read_bytes().splitlines()
    expected = [hashlib.sha256(image).hexdigest().encode(), path.name.encode()]
    if (
        not any(line.split() == expected for line in checksums)
        or not 0 < len(image) < SIZE
        or BOARD not in image
        or V3 not in image
    ):
        raise OSError("Firmware validation failed. Reinstall Glowdesk.")
    return image


def keyboard_port(root=USB):
    if inspect_usb(root) != State.STOCK:
        return None
    for item in root.glob("*/idVendor"):
        try:
            if (
                item.read_text().strip().lower() == "320f"
                and item.with_name("idProduct").read_text().strip().lower() == "504b"
            ):
                return item.parent.name
        except OSError:
            continue
    return None


def target(port, root=USB):
    if not port or inspect_usb(root) != State.BOOTLOADER:
        raise OSError("Connect exactly one keyboard in setup mode.")
    device = root / port
    if (
        (device / "idVendor").read_text().strip().lower(),
        (device / "idProduct").read_text().strip().lower(),
    ) != ("342d", "dfa0"):
        raise OSError("Use the original keyboard port.")
    bus = int((device / "busnum").read_text())
    address = int((device / "devnum").read_text())
    return Path(f"/dev/bus/usb/{bus:03d}/{address:03d}")


def program(transfer, backups, image):
    backups.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        before = folder / "before.bin"
        transfer("backup", before)
        data = before.read_bytes()
        if len(data) != SIZE or BOARD not in data or "GMMK V2 96".encode("utf-16-le") not in data:
            raise OSError(
                "Backup does not match the expected GMMK 2 96 ANSI firmware. No write attempted."
            )
        with tempfile.NamedTemporaryFile(
            dir=backups, prefix="gmmk2-96-", suffix=".bin", delete=False
        ) as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        saved = Path(f.name)
        if saved.read_bytes() != data:
            raise OSError("Backup verification failed.")
        payload = folder / "glowdesk.bin"
        payload.write_bytes(image)
        transfer("write", payload)
        after = folder / "after.bin"
        transfer("verify", after)
        if after.read_bytes() != image:
            raise OSError("Readback mismatch. Keep power connected and use recovery help.")
        transfer("reset")
        return saved


def install(port, backups, progress):
    image = checked_image()
    node = target(port)
    if not TOOL.is_file():
        raise OSError("Run ./install.sh to build the keyboard updater first.")
    if not os.access(node, os.R_OK | os.W_OK):
        progress("Approve USB access using your laptop keyboard.")
        subprocess.run(
            ["/usr/bin/pkexec", "/usr/bin/setfacl", "-m", f"u:{os.getuid()}:rw", str(node)],
            check=True,
            timeout=120,
        )
    env = {**os.environ, "GLOWDESK_BUS": node.parent.name, "GLOWDESK_DEVICE": node.name}

    def transfer(step, path=None):
        if target(port) != node:
            raise OSError("USB device changed. Stopped.")
        message, args, marker = {
            "backup": (
                "Backing up the keyboard…",
                ["-U", path, "-Z", str(SIZE)],
                "Upload successed!",
            ),
            "write": (
                "Installing… Keep the keyboard connected.",
                ["-D", path],
                "Download completed!",
            ),
            "verify": (
                "Verifying every written byte…",
                ["-U", path, "-Z", str(len(image))],
                "Upload successed!",
            ),
            "reset": ("Restarting the keyboard…", ["-R"], "Reset device completed!"),
        }[step]
        progress(message)
        result = subprocess.run(
            [TOOL, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True
        )
        if result.returncode or marker not in result.stdout:
            raise OSError(f"Keyboard {step} failed. {result.stderr.strip()[-180:]}")

    return program(transfer, backups, image)
