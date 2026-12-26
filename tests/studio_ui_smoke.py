"""Run with a GTK display. Keep all Studio edits in a temporary library."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from glowdesk import studio_ui as ui
from glowdesk.lighting import MouseEffect, Scene


class Host(ui.Gtk.Window):
    current = Scene(mouse=MouseEffect())

    def use_studio(self, scene):
        self.current = scene


def present(editor):
    window = ui.StudioWindow(editor)
    window.present()
    loop = ui.GLib.MainLoop()
    ui.GLib.timeout_add(220, loop.quit)
    loop.run()
    assert window.get_height() <= 700
    return window


with TemporaryDirectory() as folder:
    editor = Host()
    editor.library_path = Path(folder) / "studio.json"
    css = ui.Gtk.CssProvider()
    css.load_from_path(str(Path(ui.__file__).with_name("style.css")))
    ui.Gtk.StyleContext.add_provider_for_display(ui.Gdk.Display.get_default(), css, 600)
    window = present(editor)
    window.pattern.set_selected(ui.studio.PATTERNS.index("Gradient"))
    assert not window.speed.get_sensitive()
    window.pattern.set_selected(ui.studio.PATTERNS.index("Pulse"))
    assert not window.direction.get_sensitive() and not window.width.get_sensitive()
    window.overlay.set_selected(ui.studio.OVERLAYS.index("None"))
    assert not window.zone.get_sensitive()
    window.pattern.set_selected(ui.studio.PATTERNS.index("Rain"))
    assert window.direction.get_sensitive() and window.width.get_sensitive()
    window.width.set_value(43)
    window.overlay.set_selected(ui.studio.OVERLAYS.index("Keypress"))
    window.zone.set_selected(tuple(ui.ZONES).index("WASD"))
    assert window.current.studio.pattern == "Rain"
    assert window.current.studio.width == 43
    assert window.current.studio.overlay == "Keypress"
    wasd = sum(1 << n for n in (38, 55, 56, 57))
    assert window.current.studio.mask == wasd
    stage = window.stage
    x, y = stage.get_width(), stage.get_height()
    for i in range(x):
        if (led := ui.preview.hit_test(x, y, i, y / 2)) is not None:
            window.gesture.emit("pressed", 1, float(i), y / 2)
            assert window.current.studio.mask == wasd ^ (1 << led)
            break
    else:
        raise AssertionError("Expected a clickable key")
    assert editor.current.studio is None
    draft = window.current.studio
    window.save_item("My effect", False)
    window.save_item("My palette", True)
    designs, palettes = ui.studio.load_library(editor.library_path)
    assert designs == {"My effect": draft}
    assert palettes == {"My palette": draft.colors}
    try:
        window.save_item("MY EFFECT", False)
    except ValueError:
        pass
    else:
        raise AssertionError("Case-insensitive duplicates must be rejected")
    exported = Path(folder) / "cherry.json"
    window.export_library(exported)
    assert ui.studio.load_library(exported) == (designs, palettes)
    with patch.object(ui.Gtk, "AlertDialog") as alert:
        window.confirm_delete("My palette", draft.colors, True)
        dialog = alert.return_value
        respond = dialog.choose.call_args.args[2]
        dialog.choose_finish.return_value = 0
        respond(dialog, None)
        assert ui.studio.load_library(editor.library_path) == (designs, palettes)
        dialog.choose_finish.return_value = 1
        respond(dialog, None)
        assert ui.studio.load_library(editor.library_path) == (designs, {})
        assert window.current.studio == draft
        window.confirm_delete("My effect", draft, False)
        respond = dialog.choose.call_args.args[2]
        updated = {"My effect": ui.studio.Design()}
        ui.studio.save_library(editor.library_path, updated, {})
        respond(dialog, None)
        assert ui.studio.load_library(editor.library_path) == (updated, {})
    path = Path(folder) / "shared.json"
    window.export_design(path)
    window.close()
    assert editor.current.studio is None
    editor.library_path = Path(folder) / "other.json"
    window = present(editor)
    window.import_library(path)
    assert draft in ui.studio.load_library(editor.library_path)[0].values()
    saved = editor.library_path.read_bytes()
    path.write_text('{"version": 1}')
    try:
        window.import_library(path)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid data cannot become library entries")
    assert editor.library_path.read_bytes() == saved
    window.load_design(draft)
    window.use.emit("clicked")
    assert editor.current.studio == draft
    assert editor.current.mouse == MouseEffect()
    window = present(editor)
    window.remove.emit("clicked")
    assert editor.current.studio is None
    print("Studio preview, per-key masks, sharing, library, cancellation and acceptance passed")
