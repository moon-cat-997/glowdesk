"""GTK integration with fake devices, no USB or user config access."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch

import glowdesk.__main__ as ui
from glowdesk.studio import Design

with (
    TemporaryDirectory() as d,
    patch.object(ui.devices, "discover", return_value={}) as discover,
    patch.object(ui.devices, "read_keyboard", return_value=None),
):
    ui.CONFIG = Path(d) / "profiles.json"
    app = ui.Gtk.Application()
    app.register(None)
    ui.activate(app)
    editor = app.get_active_window()
    assert editor.studio_button.get_sensitive()

    initial = editor.current
    editor.studio_button.emit("clicked")
    editor.studio_window.close()
    assert editor.current == initial
    scene = replace(initial, studio=Design(pattern="Rain"))
    editor.use_studio(scene)
    assert editor.edited_preset
    editor.brightness.set_value(48)
    assert editor.current.studio == scene.studio
    assert editor.current.brightness == 48
    editor.mix.emit("clicked")
    editor.mixer.use.emit("clicked")
    assert editor.current.studio == scene.studio
    editor.persist("Rainy nights")
    assert ui.library(ui.CONFIG)["Rainy nights"] == editor.current
    discover.return_value = {
        "Keyboard": ui.devices.Device("Keyboard", Path(d), True),
        "Mouse": ui.devices.Device("Mouse", Path(d)),
    }
    editor.refresh()
    assert not editor.sync.get_sensitive()
    assert editor.actions["Keyboard"][1].get_label() == "Setup help"
    assert editor.actions["Mouse"][1].get_sensitive()
    with patch.object(ui.devices.os, "access", return_value=False):
        editor.refresh()
        assert editor.actions["Keyboard"][1].get_label() == "Grant access"
        with patch.object(ui.threading, "Thread") as worker:
            editor.actions["Keyboard"][1].emit("clicked")
            assert editor.busy and worker.call_args.kwargs["args"][2]
            editor.finish("Test grant", [], "", scene)
    discover.return_value["Keyboard"] = ui.devices.Device("Keyboard", Path(d), True, True)
    editor.refresh()
    assert editor.sync.get_sensitive()
    assert not editor.live_panel.get_visible()
    editor.finish("OK", ["Keyboard"], "Rainy nights", editor.current)
    assert editor.live_panel.get_visible()
    assert editor.live_mode.get_selected() == 0
    with patch.object(ui.live, "send", return_value="Battery 82%") as send:
        editor.live_tick()
        send.assert_not_called()
        editor.live_mode.set_selected(ui.live.MODES.index("Battery"))
        deadline = monotonic() + 3
        while editor.live_pending:
            assert monotonic() < deadline
            ui.GLib.MainContext.default().iteration(False)
        assert editor.live_status.get_text() == "Battery 82%"
        send.assert_called_once_with(discover.return_value["Keyboard"], "Battery")
        editor.live_mode.set_selected(0)
    editor.profiles.set_selected(0)
    assert editor.current == initial
    editor.profiles.set_selected(list(editor.scenes).index("Rainy nights"))
    assert editor.current.studio == scene.studio
    editor.close()
    print("Studio preview, profiles, mixer, firmware gating and live opt-in passed")
