# Glowdesk Effect Studio implementation plan

**Goal** — Build and share original lighting that keeps running on a powered GMMK 2 without a desktop host while USB remains awake. Suspend can blank the LEDs.

**Architecture** — A constrained two-layer renderer runs on QMK. GTK edits a self-contained design and previews it without USB writes. Use the existing mouse mixer and explicit Apply flow. Python 3.11, GTK 4, Cairo and C, no new runtime dependencies.

## Scope and review focus

Preserve v1/v2 profiles and HID commands, never send Studio commands to older hardware, never flash during installation. Validate imported data before use. Avoid per-frame EEPROM writes. Preserve typing and reject incomplete transfers. Community sharing starts with portable JSON files. Live desktop events are an opt-in separate runtime, outside the disconnected renderer. Verify device results separately from simulated tests.

## Shared contract

Use RAW_USAGE_ID 0x49 for v3, same VID, PID, product, legacy commands. Studio designs are 48 bytes. First half bytes 0..11 are four RGB triplets, 12 brightness, 13 speed (0..100), 14 pattern index (Gradient, Wave, Rain, Rings, Pulse, Sparkles), 15 direction (Right, Left, Down, Up), 16 width (1..100), 17 overlay (None, Solid, Pulse, Sparkles, Keypress), 18 opacity, 19 overlay speed (0..100), 20 blend (Normal, Add, Screen), 21..23 zero. Second half bytes 24..38 are 120 little-endian LED mask bits for the overlay (keys 0..98, edge LEDs 99..118, bit 119 zero). Bytes 39..47 are zero. First three colors form cyclic gradient, fourth is overlay. Two 32-byte reports each include 4-byte tag + 24-byte half + same 4-byte random token. Stage G3A1, commit G3B1, echo A3A1/A3B1 with identical payload. GLQ1 returns GLR1 with mode 12 for Studio. Read halves via Q3A1/Q3B1 with token in last four bytes; R3A1/R3B1 replies contain halves and echo token.

## Implementation sequence

1. [x] Measure QMK flash, RAM and user EEPROM. Test firmware packet validation and rendering with a host harness, implement firmware/ and build.sh and build assets/glowdesk-v3.fw. Check limits and retain v2 image.
2. [x] Test malformed configurations, serialization, legacy commands and generation routing. Implement glowdesk/studio.py, lighting.py, devices.py and active.py. Test with python3 -m unittest and simulated transfers.
3. [x] Build a GTK Studio with palette and design libraries, per-key zones, blending, animation and local reactive input. Test cancel, edit, save, share, reload and previews without device access.
4. [x] Integrate optional v3 setup, verify checksums, test upgrade isolation with bash tests/install.sh. Verify all GTK flows with python3 -m tests.ui_smoke. Document compatibility, limits and physical acceptance checks. Review and commit locally.


## Verification record

The reproducible v3 image occupies 47,352 of 98,304 application bytes. The linker reports 19,396 bytes of heap. Two alternating 52-byte records with generation counters and CRCs fit in 128 bytes of user EEPROM space. Invalid transfers and incomplete records are covered by the host harness. A live overlay is a G3L1 command with three RGB bytes, opacity and a 24-byte token. A3L1 acknowledges the payload. No persistent record is written for it.

55 Python tests, the C harness with undefined behavior checks, GTK profile, editor and integration tests, a two-pass isolated install, both checksums and Ruff passed. The tests use simulated transports. Hardware verification remains separate.

## Physical acceptance after a user-confirmed upgrade

- [ ] Confirm model, backup and firmware readback in Keyboard setup. Verify normal typing, Fn shortcuts, standard effects and keyboard discovery after reconnect.
- [ ] Apply a Studio design with a distinct WASD overlay and verify all four keys, numpad and side strips. Check keypress fade, speed and brightness.
- [ ] Close the app and reconnect power. Confirm the same design resumes and matches the active profile. Test monitor USB suspend and wake separately.
- [ ] Enable Live tint and check that the saved animation returns within three seconds of closing the app. Confirm that a mouse-only apply leaves the keyboard unchanged.
