"""Run with a GTK display. Never writes to USB or the user's profiles."""

from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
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
        ("CYBERPUNK", ["Cyberpunk Neon"]),
        ("nEoN", ["Cyberpunk Neon"]),
        ("dust", ["Diamond dust"]),
        ("missing123", []),
        ("", names),
    ):
        entry.set_text(query)
        deadline = monotonic() + 2
        while [item.get_string() for item in view.get_model()] != expected:
            assert monotonic() < deadline, query
            loop = ui.GLib.MainLoop()
            ui.GLib.timeout_add(30, loop.quit)
            loop.run()
    next(w for w in descendants(dropdown) if isinstance(w, ui.Gtk.Popover)).popdown()


def answer(alert, choice):
    dialog = alert.return_value
    dialog.choose_finish.return_value = choice
    dialog.choose.call_args.args[2](dialog, None)


def wait_for_transfer(editor):
    deadline = monotonic() + 3
    while editor.busy:
        assert monotonic() < deadline
        ui.GLib.MainContext.default().iteration(False)


def settle_dialog():
    # Let GTK attach its input context before submitting or destroying a new window.
    loop = ui.GLib.MainLoop()
    ui.GLib.timeout_add(120, loop.quit)
    loop.run()


def check_drafts(editor):
    editor.brightness.set_value(32)
    draft = ui.Scene("#FF00A8", 32)
    assert editor.current == draft
    with patch.object(ui.Gtk, "AlertDialog") as alert:
        editor.profiles.set_selected(0)
        answer(alert, 0)
        assert editor.current == draft
        assert editor.profiles.get_selected_item().get_string() == "Cyberpunk Neon"
        editor.profiles.set_selected(0)
        answer(alert, 1)
        assert editor.current == ui.Scene()
        editor.profiles.set_selected(list(editor.scenes).index("Cyberpunk Neon"))
        assert editor.current == ui.Scene("#FF00A8", 85)
        editor.brightness.set_value(32)
        devices = {
            key: ui.devices.Device(key, ui.CONFIG.parent, True) for key in ("Keyboard", "Mouse")
        }
        with (
            patch.object(ui.devices, "discover", return_value=devices),
            patch.object(ui.devices, "apply", return_value="OK") as apply,
        ):
            editor.refresh()
            editor.sync.emit("clicked")
            answer(alert, 0)
            assert not editor.busy and not apply.called
            editor.sync.emit("clicked")
            answer(alert, 1)
            wait_for_transfer(editor)
            assert [call.args for call in apply.call_args_list] == [
                (devices["Keyboard"], draft),
                (devices["Mouse"], draft),
            ]
            assert not ui.CONFIG.exists()
            assert editor.applied["Keyboard"] == ("Device settings", draft)
            apply.reset_mock()
            editor.actions["Mouse"][1].emit("clicked")
            answer(alert, 2)
            settle_dialog()
            assert not editor.busy and not apply.called
            editor.creator.name.set_text("My draft")
            with patch.object(ui, "save", side_effect=OSError("disk full")):
                editor.creator.create.emit("clicked")
            assert not editor.busy and not apply.called
            editor.creator.create.emit("clicked")
            wait_for_transfer(editor)
            apply.assert_called_once_with(devices["Mouse"], draft)
            assert editor.applied["Mouse"] == ("My draft", draft)
        assert ui.library(ui.CONFIG)["My draft"] == draft
        assert ui.library(ui.CONFIG)["Cyberpunk Neon"].brightness == 85
        editor.brightness.set_value(50)
        editor.rename.emit("clicked")
        settle_dialog()
        editor.creator.name.set_text("ICE")
        assert not editor.creator.create.get_sensitive()
        editor.creator.name.set_text("New name")
        editor.creator.create.emit("clicked")
        assert editor.current.brightness == 50
        assert ui.library(ui.CONFIG)["New name"] == draft
        assert "My draft" not in ui.library(ui.CONFIG)
        assert ui.active.load_applied(editor.applied_path)["Mouse"] == ("New name", draft)
        editor.profiles.set_selected(0)
        editor.brightness.set_value(33)
        editor.new_profile.emit("clicked")
        settle_dialog()
        editor.creator.name.set_text("Edited copy")
        editor.creator.create.emit("clicked")
        assert editor.current.brightness == ui.library(ui.CONFIG)["Edited copy"].brightness == 33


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
    assert not editor.store.get_sensitive()
    assert editor.brightness.is_sensitive()
    assert editor.hex.is_sensitive()
    assert editor.effect.is_sensitive()
    editor.store_profile()
    assert not ui.CONFIG.exists()
    reopened = ui.Editor(app)
    assert reopened.current == ui.Scene()
    reopened.close()
    assert not ui.CONFIG.exists()
    assert editor.mix.get_sensitive()
    editor.mix.emit("clicked")
    settle_dialog()
    mixer = editor.mixer
    mixer.pattern.set_selected(list(ui.EFFECTS).index("Sonar"))
    mixer.mode.set_selected(list(ui.MOUSE_MODES).index("Two-color fade"))
    mixer.mouse_speed.set_value(91)
    mixer.use.emit("clicked")
    assert editor.current.effect == "Sonar"
    assert editor.current.mouse.mode == "Two-color fade"
    assert editor.current.mouse.speed == 91
    editor.brightness.set_value(44)
    assert editor.current.mouse.speed == 91
    editor.mix.emit("clicked")
    settle_dialog()
    editor.mixer.reset.emit("clicked")
    assert editor.current.mouse is None
    editor.brightness.set_value(85)
    editor.effect.set_selected(0)
    assert editor.current == neon
    check_drafts(editor)
    editor.finish("OK", ["Keyboard"], "Cyberpunk Neon", neon)
    editor.finish("OK", ["Mouse"], "Ice", ui.Scene("#65DFFF"))
    editor.profiles.set_selected(list(editor.scenes).index("Diamond dust"))
    editor.profiles.activate()
    ui.GLib.timeout_add(300, loop.quit)
    loop.run()
    rows = [w for w in descendants(editor.profiles) if w.has_css_class("profile-row")]

    def badges(name):
        row = next(row for row in rows if row.get_first_child().get_text() == name)
        return [
            w.get_text()
            for w in descendants(row)
            if isinstance(w, ui.Gtk.Label) and w.get_visible()
        ]

    assert "Keyboard" in badges("Cyberpunk Neon") and "Mouse" not in badges("Cyberpunk Neon")
    assert "Mouse" in badges("Ice") and "Keyboard" not in badges("Ice")
    assert "Selected" in badges("Diamond dust")
    assert editor.sync.get_label() == "Apply to both"
    for name, (_, action) in editor.actions.items():
        assert action.has_css_class(f"apply-{name.lower()}")
    assert not editor.delete.get_visible()
    with patch.object(ui.Gtk, "AlertDialog") as alert:
        editor.delete.emit("clicked")
        alert.assert_not_called()
    assert not editor.store.get_visible()
    assert editor.new_profile.get_label() == "Duplicate"
    assert editor.help_button.get_label() == "?"
    assert editor.controls.get_sensitive()
    next(w for w in descendants(editor.profiles) if isinstance(w, ui.Gtk.Popover)).popdown()
    editor.finish("OK", ["Mouse"], "Cyberpunk Neon", neon)
    editor.profiles.set_selected(list(editor.scenes).index("Cyberpunk Neon"))
    editor.profiles.activate()
    ui.GLib.timeout_add(300, loop.quit)
    loop.run()
    rows = [w for w in descendants(editor.profiles) if w.has_css_class("profile-row")]
    assert set(badges("Cyberpunk Neon")) == {"Cyberpunk Neon", "Selected", "Keyboard", "Mouse"}
    next(w for w in descendants(editor.profiles) if isinstance(w, ui.Gtk.Popover)).popdown()
    editor.new_profile.emit("clicked")
    settle_dialog()
    editor.creator.name.set_text("Neon copy")
    editor.creator.create.emit("clicked")
    assert editor.current == neon and editor.brightness.is_sensitive()
    assert editor.store.get_visible() and editor.store.get_sensitive()
    assert editor.profiles.get_selected_item().get_string() == "Neon copy"
    editor.hex.set_text("#010203")
    editor.effect.set_selected(1)
    editor.brightness.set_value(40)
    assert editor.current == ui.Scene("#010203", 40, "Breathe")
    editor.speed.set_value(37)
    custom = ui.Scene("#010203", 40, "Breathe", 37)
    editor.new_profile.emit("clicked")
    settle_dialog()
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
    settle_dialog()
    editor.creator.name.set_text("Cancelled")
    editor.creator.close()
    assert "Cancelled" not in ui.library(ui.CONFIG)
    editor.hex.set_text("#X")
    assert not editor.new_profile.get_sensitive()
    assert not editor.sync.get_sensitive() and not editor.store.get_sensitive()
    with patch.object(ui.Gtk, "AlertDialog") as alert:
        editor.profiles.set_selected(0)
        answer(alert, 1)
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
    print("Setup guide, all setup status screens and live refresh passed")
    editor.profiles.set_selected(list(editor.scenes).index("My desk"))
    assert editor.delete.get_visible()
    with patch.object(ui.Gtk, "AlertDialog") as alert:
        dialog = alert.return_value
        editor.delete.emit("clicked")
        assert "My desk" in alert.call_args.kwargs["message"]
        respond = dialog.choose.call_args.args[2]
        dialog.choose_finish.return_value = 0
        respond(dialog, None)
        assert "My desk" in ui.library(ui.CONFIG)
        dialog.choose_finish.return_value = 1
        with patch.object(ui, "save", side_effect=OSError("disk full")):
            respond(dialog, None)
        assert "My desk" in editor.scenes and "disk full" in editor.message.get_text()
        respond(dialog, None)
    assert "My desk" not in ui.library(ui.CONFIG)
    assert "My desk" not in [item.get_string() for item in editor.profiles.get_model()]
    assert editor.applied["Mouse"] == ("My desk", custom)
    assert editor.profiles.get_selected_item().get_string() in editor.scenes
    editor.persist("W" * 36)
    header = editor.profiles.get_parent()
    assert header.measure(ui.Gtk.Orientation.HORIZONTAL, -1).minimum <= 850 - 48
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
    assert customized.scenes["Cyberpunk Neon"] == neon
    assert customized.scenes["Cyberpunk Neon (custom)"].color == "#00CCFF"
    customized.close()
