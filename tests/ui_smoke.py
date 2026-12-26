"""Run with a GTK display. Never writes to USB or the user's profiles."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cairo

import glowdesk.__main__ as ui


def descendants(widget):
    yield widget
    child = widget.get_first_child()
    while child:
        yield from descendants(child)
        child = child.get_next_sibling()


def check_search(dropdown, names):
    dropdown.activate()
    entry = next(w for w in descendants(dropdown) if isinstance(w, ui.Gtk.SearchEntry))
    view = next(w for w in descendants(dropdown) if isinstance(w, ui.Gtk.ListView))
    for query, expected in (
        ("nEoN", ["Cyberpunk Neon"]),
        ("dust", ["Diamond dust"]),
        ("missing123", []),
        ("", names),
    ):
        entry.set_text(query)
        loop = ui.GLib.MainLoop()
        ui.GLib.timeout_add(300, loop.quit)
        loop.run()
        assert [item.get_string() for item in view.get_model()] == expected, query
    next(w for w in descendants(dropdown) if isinstance(w, ui.Gtk.Popover)).popdown()


with TemporaryDirectory() as folder:
    reads = patch.object(ui.devices, "read_keyboard", return_value=None, create=True)
    reads.start()
    ui.CONFIG = Path(folder) / "profiles.json"
    app = ui.Gtk.Application()
    app.register(None)
    ui.activate(app)
    editor = app.get_active_window()
    loop = ui.GLib.MainLoop()
    ui.GLib.timeout_add(350, loop.quit)
    loop.run()
    check_search(editor.profiles, list(editor.scenes))
    assert editor.current == ui.Scene(), editor.current
    neon = ui.Scene("#FF00A8", 85)
    assert "Cyberpunk Neon" in editor.scenes
    editor.profiles.set_selected(list(editor.scenes).index("Cyberpunk Neon"))
    assert editor.current == neon
    reopened = ui.Editor(app)
    assert reopened.current == ui.Scene()
    reopened.close()
    assert not ui.CONFIG.exists()
    editor.profiles.set_selected(0)
    editor.hex.set_text("#010203")
    editor.effect.set_selected(1)
    editor.brightness.set_value(40)
    assert editor.current == ui.Scene("#010203", 40, "Breathe")
    editor.speed.set_value(37)
    custom = ui.Scene("#010203", 40, "Breathe", 37)
    editor.new_profile.emit("clicked")
    dialog = editor.creator
    assert not dialog.create.get_sensitive()
    for invalid in ("   ", "  HOT pink "):
        dialog.name.set_text(invalid)
        assert not dialog.create.get_sensitive()
    dialog.name.set_text("  My desk  ")
    assert dialog.create.get_sensitive()
    dialog.create.emit("clicked")
    assert editor.profiles.get_selected_item().get_string() == "My desk"
    assert ui.library(ui.CONFIG)["My desk"] == editor.current == custom
    assert ui.library(ui.CONFIG)["Hot pink"] == ui.Scene()
    editor.finish("Saved", ["Keyboard", "Mouse"], "My desk", custom)
    editor.brightness.set_value(55)
    editor.store.emit("clicked")
    editor.profiles.set_selected(1)
    assert "My desk" in editor.message.get_text()
    editor.finish("Failed", [], "Ice", editor.current)
    reopened = ui.Editor(app)
    assert reopened.current == custom
    assert ui.library(ui.CONFIG)["My desk"].brightness == 55
    reopened.close()
    editor.new_profile.emit("clicked")
    editor.creator.name.set_text("Cancelled")
    editor.creator.close()
    assert "Cancelled" not in ui.library(ui.CONFIG)
    editor.hex.set_text("#X")
    assert not editor.new_profile.get_sensitive()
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
    editor.profiles.set_selected(list(editor.scenes).index("My desk"))
    editor.close()
    ui.CONFIG.with_name("applied.json").unlink()
    # No device history should fall back to the first available profile.
    ui.save(ui.CONFIG, {"Office": ui.Scene("#113355")})
    existing = ui.Editor(app)
    assert existing.current.color == "#113355"
    assert existing.scenes["Cyberpunk Neon"] == neon
    existing.close()
    ui.save(ui.CONFIG, {"Cyberpunk Neon": ui.Scene("#00CCFF")})
    customized = ui.Editor(app)
    assert customized.current.color == "#00CCFF"
    customized.close()
