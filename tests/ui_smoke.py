"""Run with a GTK display. Never writes to USB or the user's profiles."""

from pathlib import Path
from tempfile import TemporaryDirectory

import cairo

import glowdesk.__main__ as ui

with TemporaryDirectory() as folder:
    ui.CONFIG = Path(folder) / "profiles.json"
    app = ui.Gtk.Application()
    app.register(None)
    ui.activate(app)
    editor = app.get_active_window()
    loop = ui.GLib.MainLoop()
    ui.GLib.timeout_add(350, loop.quit)
    loop.run()
    assert editor.current == ui.Scene(), editor.current
    neon = ui.Scene("#FF00A8", 85)
    assert "Cyberpunk Neon" in editor.scenes
    editor.profiles.set_selected(list(editor.scenes).index("Cyberpunk Neon"))
    assert editor.current == neon
    editor.profiles.set_selected(0)
    editor.hex.set_text("#010203")
    editor.effect.set_selected(1)
    editor.brightness.set_value(40)
    assert editor.current == ui.Scene("#010203", 40, "Breathe")
    editor.profile.set_text("Testing")
    editor.store.emit("clicked")
    assert ui.library(ui.CONFIG)["Testing"] == editor.current
    editor.hex.set_text("#X")
    assert not editor.sync.get_sensitive() and not editor.store.get_sensitive()
    editor.profiles.set_selected(0)
    assert editor.current == ui.Scene()
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 760, 212)
    ui.preview.draw(editor.stage, cairo.Context(surface), 760, 212, editor)
    assert any(surface.get_data())
    print("GTK controls, profile round trip and render passed")
    for name, scene in ui.library(ui.CONFIG).items():
        editor.profiles.set_selected(list(editor.scenes).index(name))
        assert editor.current == scene, name
        ui.preview.draw(editor.stage, cairo.Context(surface), 760, 212, editor)
    editor.guide_button.emit("clicked")
    guide = editor.guide
    assert guide.is_visible()
    for state in ui.setup.State:
        guide.show_state(state)
        assert guide.heading.get_text() and all(step.get_text() for step in guide.steps)
    guide.show_state(ui.setup.State.STOCK)
    assert "Spacebar" in guide.steps[1].get_text()
    guide.refresh()
    assert guide.state == ui.setup.current_state()
    guide.close()
    print("Setup guide, all seven status screens and live refresh passed")
    editor.close()
    ui.save(ui.CONFIG, {"Office": ui.Scene("#113355")})
    existing = ui.Editor(app)
    assert existing.current.color == "#113355"
    assert existing.scenes["Cyberpunk Neon"] == neon
    existing.close()
    ui.save(ui.CONFIG, {"Cyberpunk Neon": ui.Scene("#00CCFF")})
    customized = ui.Editor(app)
    assert customized.current.color == "#00CCFF"
    customized.close()
