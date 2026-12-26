"""Read-only USB setup detection, including devices without a hidraw endpoint."""

from enum import Enum, auto
from pathlib import Path

from .devices import discover


class State(Enum):
    ABSENT = auto()
    STOCK = auto()
    BOOTLOADER = auto()
    MULTIPLE = auto()
    LEGACY = auto()
    V2 = auto()
    ACCESS = auto()
    READY = auto()


def inspect_usb(root=Path("/sys/bus/usb/devices")):
    matches = []
    for vendor in root.glob("*/idVendor"):
        try:
            pair = (
                vendor.read_text().strip().lower(),
                vendor.with_name("idProduct").read_text().strip().lower(),
            )
        except OSError:
            continue
        if pair == ("320f", "504b"):
            matches.append(State.STOCK)
        elif pair == ("342d", "dfa0"):
            matches.append(State.BOOTLOADER)
    if len(matches) > 1:
        return State.MULTIPLE
    return matches[0] if matches else State.ABSENT


def current_state():
    state = inspect_usb()
    if state == State.STOCK:
        keyboard = discover().get("Keyboard")
        if keyboard and keyboard.node:
            if not keyboard.extended:
                return State.LEGACY
            if keyboard.status != "Ready":
                return State.ACCESS
            return State.READY if keyboard.studio else State.V2
    return state


GUIDE_URL = "https://www.gloriousgaming.com/blogs/guides-resources/gmmk-2-qmk-installation-guide"

GUIDANCE = {
    State.V2: (
        "Glowdesk v2 connected",
        "Built-in effects work now. Studio designs require v3 on the keyboard. To upgrade, keep Setup open and press Fn + Esc once to enter the bootloader.",
    ),
    State.LEGACY: (
        "Glowdesk v1 connected",
        "Solid and Breathe work now. To unlock all keyboard effects with v3, keep this window open and press Fn + Esc once to enter the bootloader. No update is needed for the mouse.",
    ),
    State.ABSENT: (
        "Waiting for the keyboard",
        "Connect the keyboard normally first. If it stays disconnected, try a direct USB port on your laptop.",
    ),
    State.STOCK: (
        "Glowdesk controls unavailable",
        "The keyboard is connected without the Glowdesk lighting interface. Keep this guide open and use the same port throughout installation. A laptop keyboard may be needed for authorization.",
    ),
    State.BOOTLOADER: (
        "WB32 bootloader detected",
        "Typing stops in this mode. The bootloader ID alone cannot confirm the model. Verify the board before installing. To cancel before a write starts, unplug and reconnect without holding keys.",
    ),
    State.MULTIPLE: (
        "Multiple compatible devices",
        "Leave only the intended keyboard connected before setup. Never unplug a device during a firmware write.",
    ),
    State.ACCESS: (
        "Glowdesk firmware detected",
        "Close this guide and click Grant access on the keyboard card. Approve the system prompt using your laptop keyboard. Access may need renewal after reconnecting.",
    ),
    State.READY: (
        "Glowdesk v3 ready",
        "Choose a color and click Apply to keyboard. No firmware installation is needed. Save profile keeps a copy on this laptop.",
    ),
}


def instructions(state):
    if state in (State.READY, State.ACCESS, State.LEGACY, State.V2):
        return (
            "Using your keyboard",
            "Fn + ↑ / ↓ adjusts brightness. Fn + ← / → changes effects. Fn + Z / X changes hue for standard effects. Use Studio to edit palettes.",
            "After saving, reconnect normally to check the color. USB standby can switch off the LEDs while preserving your settings.",
            "Fn + Esc enters the bootloader. If pressed by accident, reconnect without holding keys when no write is in progress.",
        )
    if state == State.BOOTLOADER:
        return (
            "Before installation",
            "Check that you have the GMMK 2 96% ANSI with a horizontal Enter key. Keep a recovery image and another keyboard available.",
            "The updater backs up the keyboard, writes v3 and checks the result. Replacing firmware may erase settings and interrupt typing.",
            "Keep power connected during the entire write. After the updater restarts the board, this status changes automatically.",
        )
    return (
        "Enter setup from factory firmware",
        "1. Unplug only the keyboard. Leave the monitor and mouse connected.",
        "2. Hold Spacebar and B together while plugging the keyboard back into the same USB port.",
        "3. Release both keys. Look for the bootloader status above. Use your laptop keyboard while the external one is in setup.",
    )
