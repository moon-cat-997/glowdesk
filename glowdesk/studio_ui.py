"""Edit an offline keyboard effect without opening any USB interface."""

from dataclasses import replace
from pathlib import Path

import gi

from . import preview, studio

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402


def _mask(*leds):
    return sum(1 << led for led in leds)


# LED indexes follow the 96% ANSI board's QMK matrix order.
ZONES = {
    "All lights": studio.ALL_MASK,
    "All keys": _mask(*range(99)),
    "WASD": _mask(38, 55, 56, 57),
    "Arrows": _mask(82, 94, 95, 96),
    "Function keys": _mask(*range(1, 13)),
    "Numpad": _mask(*range(32, 36), *range(50, 54), 67, 68, 69, *range(83, 87), 97, 98),
    "Edges": _mask(*range(99, 119)),
    "Clear": 0,
    "Custom": None,
}

PALETTES = {
    "Neon arcade": ("#FF0088", "#7B30FF", "#00EEFF", "#FFFFFF"),
    "Midnight rain": ("#02051A", "#2444AB", "#00C7A4", "#AAFFEB"),
    "Molten copper": ("#510714", "#F14108", "#FFD26B", "#FFF3D0"),
    "Bloom": ("#35136F", "#EA5FBB", "#FFBD95", "#A9FFF0"),
}

TEMPLATES = {
    "Neon arcade": studio.Design(
        colors=PALETTES["Neon arcade"], overlay="Pulse", mask=ZONES["WASD"]
    ),
    "Midnight rain": studio.Design(
        colors=PALETTES["Midnight rain"],
        pattern="Rain",
        direction="Down",
        width=35,
        overlay="Sparkles",
        opacity=50,
    ),
    "Fire rings": studio.Design(
        colors=PALETTES["Molten copper"],
        pattern="Rings",
        overlay="Keypress",
        blend="Add",
        opacity=95,
    ),
    "Bloom": studio.Design(
        colors=PALETTES["Bloom"], pattern="Pulse", overlay="Solid", mask=ZONES["Edges"], opacity=80
    ),
}


def _box(*children, vertical=False, css=None, spacing=10):
    group = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
        spacing=spacing,
    )
    if css:
        group.add_css_class(css)
    for child in children:
        group.append(child)
    return group


def _label(text, style="meta", expand=False):
    return Gtk.Label(label=text, xalign=0, hexpand=expand, css_classes=[style])


def _button(text, callback, primary=False):
    control = Gtk.Button(label=text)
    control.connect("clicked", callback)
    if primary:
        control.add_css_class("primary")
    return control


def _dropdown(values, title):
    control = Gtk.DropDown.new_from_strings(list(values))
    control.set_tooltip_text(title)
    control.update_property([Gtk.AccessibleProperty.LABEL], [title])
    return control


def _selected(control):
    return control.get_selected_item().get_string()


def _scale(name, minimum=0):
    control = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimum, 100, 1)
    control.set_hexpand(True)
    control.set_draw_value(True)
    control.set_value_pos(Gtk.PositionType.RIGHT)
    control.update_property([Gtk.AccessibleProperty.LABEL], [name])
    return control


def _hex(control):
    color = control.get_rgba()
    return "#" + "".join(f"{round(v * 255):02X}" for v in (color.red, color.green, color.blue))


class StudioWindow(Gtk.Window):
    def __init__(self, editor):
        super().__init__(
            title="Effect Studio",
            transient_for=editor,
            modal=True,
            destroy_with_parent=True,
            default_width=850,
        )
        self.editor = editor
        self.current = editor.current
        self.path = editor.library_path
        self.loading = True
        self.designs = Gtk.MenuButton(label="Designs")
        self.palettes = Gtk.MenuButton(label="Palettes")
        self.message = _label("Preview only · Keyboard playback requires Glowdesk v3.", expand=True)
        self.message.set_wrap(True)
        self.message.set_max_width_chars(48)
        self.export_menu = Gtk.MenuButton(label="Export")
        options = Gtk.Popover()
        options.set_child(
            _box(
                _button("Current design…", lambda _: self.choose_file(export=self.export_design)),
                _button("Saved library…", lambda _: self.choose_file(export=self.export_library)),
                vertical=True,
                spacing=5,
            )
        )
        self.export_menu.set_popover(options)
        self.refresh_library()
        tools = _box(
            self.designs,
            self.palettes,
            _button("Save as…", self.ask_name),
            Gtk.Box(hexpand=True),
            _button("Import…", self.choose_file),
            self.export_menu,
        )

        self.stage = Gtk.DrawingArea(content_height=180, hexpand=True)
        self.stage.set_draw_func(preview.draw, self)
        self.gesture = Gtk.GestureClick.new()
        self.gesture.connect("pressed", self.click_key)
        self.stage.add_controller(self.gesture)
        self.selection = _label("")
        self.hint = _label("", expand=True)
        stage = _box(
            self.stage,
            _box(self.hint, self.selection),
            vertical=True,
            css="stage",
            spacing=4,
        )

        self.pattern = _dropdown(studio.PATTERNS, "Base pattern")
        self.direction = _dropdown(studio.DIRECTIONS, "Direction")
        self.overlay = _dropdown(studio.OVERLAYS, "Overlay pattern")
        self.blend = _dropdown(studio.BLENDS, "Blend mode")
        self.zone = _dropdown(ZONES, "Overlay zone")
        self.zone.set_hexpand(True)
        self.width = _scale("Width", 1)
        self.brightness = _scale("Brightness")
        self.speed = _scale("Base speed")
        self.opacity = _scale("Overlay opacity")
        self.overlay_speed = _scale("Overlay speed")
        self.swatches = []
        for name in ("First color", "Second color", "Third color", "Overlay color"):
            swatch = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
            swatch.update_property([Gtk.AccessibleProperty.LABEL], [name])
            swatch.connect("notify::rgba", self.update)
            self.swatches.append(swatch)
        base = _box(
            _box(_label("BASE", "section", True), self.pattern, self.direction),
            _box(*self.swatches[:3], _label("Width"), self.width, spacing=6),
            _box(_label("Speed"), self.speed),
            _box(_label("Brightness"), self.brightness),
            vertical=True,
            css="card",
        )
        overlay = _box(
            _box(_label("OVERLAY", "section", True), self.overlay, self.blend),
            _box(self.swatches[3], _label("Zone"), self.zone),
            _box(_label("Speed"), self.overlay_speed),
            _box(_label("Opacity"), self.opacity),
            vertical=True,
            css="card",
        )
        panels = _box(base, overlay)
        panels.set_homogeneous(True)
        for control in (self.pattern, self.direction, self.overlay, self.blend):
            control.connect("notify::selected", self.update)
        for control in (self.width, self.speed, self.brightness, self.opacity, self.overlay_speed):
            control.connect("value-changed", self.update)
        self.zone.connect("notify::selected", self.select_zone)
        self.use = _button("Use design", self.accept, True)
        self.remove = _button("Remove design", self.remove_design)
        self.remove.set_visible(editor.current.studio is not None)
        footer = _box(
            self.message, self.remove, _button("Cancel", lambda _: self.close()), self.use
        )
        layout = _box(tools, stage, panels, footer, vertical=True, spacing=12)
        for side in ("top", "bottom", "start", "end"):
            getattr(layout, "set_margin_" + side)(16)
        self.set_child(layout)
        self.speed.set_value(self.current.speed)
        self.brightness.set_value(self.current.brightness)
        self.load_design(self.current.studio or studio.Design())

    def load_design(self, design):
        self.loading = True
        self.pattern.set_selected(studio.PATTERNS.index(design.pattern))
        self.direction.set_selected(studio.DIRECTIONS.index(design.direction))
        self.overlay.set_selected(studio.OVERLAYS.index(design.overlay))
        self.blend.set_selected(studio.BLENDS.index(design.blend))
        self.width.set_value(design.width)
        self.opacity.set_value(design.opacity)
        self.overlay_speed.set_value(design.overlay_speed)
        for control, value in zip(self.swatches, design.colors, strict=True):
            color = Gdk.RGBA()
            color.parse(value)
            control.set_rgba(color)
        self.mask = design.mask
        self.loading = False
        self.update()

    def update(self, *_):
        if self.loading:
            return
        design = studio.Design(
            colors=tuple(_hex(control) for control in self.swatches),
            pattern=_selected(self.pattern),
            direction=_selected(self.direction),
            width=int(self.width.get_value()),
            overlay=_selected(self.overlay),
            blend=_selected(self.blend),
            opacity=int(self.opacity.get_value()),
            overlay_speed=int(self.overlay_speed.get_value()),
            mask=self.mask,
        )
        self.current = replace(
            self.current,
            studio=design,
            brightness=int(self.brightness.get_value()),
            speed=int(self.speed.get_value()),
        )
        for swatch, value in zip(self.swatches, design.colors, strict=True):
            swatch.set_tooltip_text(value)
        active = design.overlay != "None"
        self.speed.set_sensitive(design.pattern != "Gradient")
        self.width.set_sensitive(design.pattern not in ("Pulse", "Sparkles"))
        self.direction.set_sensitive(design.pattern in ("Wave", "Rain", "Gradient"))
        self.zone.set_sensitive(active)
        self.studio_selection = self.mask if active and self.mask != studio.ALL_MASK else 0
        if design.overlay == "Keypress":
            keys = (self.mask & ZONES["All keys"]).bit_count()
            self.selection.set_text(f"{keys} reactive keys")
            self.hint.set_text("Keypresses are simulated. Click keys to change the zone.")
        elif active:
            self.selection.set_text(f"{self.mask.bit_count()} lights selected")
            self.hint.set_text("Click keys or edge lights to change the overlay zone.")
        else:
            self.selection.set_text("Overlay off")
            self.hint.set_text("Choose an overlay to highlight individual keys or zones.")
        self.blend.set_sensitive(active)
        self.opacity.set_sensitive(active)
        self.swatches[3].set_sensitive(active)
        self.overlay_speed.set_sensitive(active and design.overlay != "Solid")
        current_zone = next((name for name, mask in ZONES.items() if mask == self.mask), "Custom")
        self.zone.set_selected(tuple(ZONES).index(current_zone))
        self.stage.queue_draw()

    def click_key(self, _, count, x, y):
        if count != 1 or not self.zone.get_sensitive():
            return
        led = preview.hit_test(self.stage.get_width(), self.stage.get_height(), x, y)
        if led is not None:
            self.mask ^= 1 << led
            self.update()

    def select_zone(self, *_):
        if self.loading:
            return
        mask = ZONES[_selected(self.zone)]
        if mask is not None and mask == self.mask:
            return
        if mask is not None:
            self.mask = mask
        self.update()

    def accept(self, *_):
        self.editor.use_studio(self.current)
        self.close()

    def remove_design(self, *_):
        self.editor.use_studio(replace(self.editor.current, studio=None))
        self.close()

    def refresh_library(self):
        try:
            designs, palettes = studio.load_library(self.path)
        except (OSError, ValueError) as error:
            self.message.set_text(f"Cannot read library. {error}")
            designs, palettes = {}, {}
        self.populate(self.designs, TEMPLATES, designs)
        self.populate(self.palettes, PALETTES, palettes)

    def populate(self, menu, defaults, saved):
        popover = Gtk.Popover()
        rows = _box(vertical=True, spacing=5)

        def choose(_, value):
            popover.popdown()
            if menu is self.palettes:
                value = replace(self.current.studio, colors=value)
            self.load_design(value)

        def delete(_, name, value):
            popover.popdown()
            self.confirm_delete(name, value, menu is self.palettes)

        for label, items in (("SAVED", saved), ("BUILT-IN", defaults)):
            if items:
                rows.append(_label(label, "section"))
                for name, value in items.items():
                    item = Gtk.Button(label=name)
                    item.connect("clicked", choose, value)
                    if items is saved:
                        item.set_hexpand(True)
                        remove = Gtk.Button(icon_name="user-trash-symbolic")
                        remove.add_css_class("delete-profile")
                        remove.set_tooltip_text(f"Delete “{name}” from the library")
                        remove.update_property([Gtk.AccessibleProperty.LABEL], [f"Delete {name}"])
                        remove.connect("clicked", delete, name, value)
                        rows.append(_box(item, remove, spacing=4))
                    else:
                        rows.append(item)
        scroll = Gtk.ScrolledWindow(
            max_content_height=360, propagate_natural_height=True, propagate_natural_width=True
        )
        scroll.set_child(rows)
        popover.set_child(scroll)
        menu.set_popover(popover)

    def confirm_delete(self, name, value, palette):
        kind = "palette" if palette else "design"
        dialog = Gtk.AlertDialog(
            message=f"Delete the {kind} “{name}”?",
            detail="This removes the saved library entry. Profiles, the preview and device lighting stay unchanged.",
            buttons=["Cancel", f"Delete {kind}"],
            cancel_button=0,
            default_button=0,
        )

        def respond(dialog, result):
            try:
                if dialog.choose_finish(result) != 1:
                    return
                designs, palettes = studio.load_library(self.path)
                items = palettes if palette else designs
                if items.get(name) != value:
                    raise ValueError("The library changed. Check the entry and try again.")
                del items[name]
                studio.save_library(self.path, designs, palettes)
                self.message.set_text(f"Removed “{name}” from the library.")
            except GLib.Error:
                return
            except (ValueError, OSError) as error:
                self.message.set_text(str(error))
            self.refresh_library()

        dialog.choose(self, None, respond)

    def ask_name(self, *_):
        dialog = Gtk.Window(
            title="Save to library",
            transient_for=self,
            modal=True,
            destroy_with_parent=True,
            default_width=340,
        )
        kind = _dropdown(("Design", "Palette"), "Save as")
        name = Gtk.Entry(placeholder_text="Name", max_length=36, activates_default=True)
        feedback = _label("Designs reuse your profile’s speed and brightness.")
        feedback.set_wrap(True)
        feedback.set_max_width_chars(40)

        def save(_):
            try:
                self.save_item(name.get_text().strip(), kind.get_selected() == 1)
            except (OSError, ValueError) as error:
                feedback.set_text(str(error))
                return
            dialog.close()

        submit = _button("Save", save, True)
        dialog.set_default_widget(submit)
        dialog.set_child(
            _box(
                kind,
                name,
                feedback,
                _box(Gtk.Box(hexpand=True), _button("Cancel", lambda _: dialog.close()), submit),
                vertical=True,
                css="card",
            )
        )
        dialog.present()
        dialog.set_focus(name)

    def save_item(self, name, palette):
        design = self.current.studio
        if palette:
            self.merge_library({}, {name: design.colors})
        else:
            self.merge_library({name: design}, {})
        self.message.set_text(f"Saved “{name}” to your library.")

    def merge_library(self, designs, palettes):
        saved, colors = studio.load_library(self.path)
        for current, incoming in ((saved, designs), (colors, palettes)):
            taken = {key.casefold() for key in current}
            for name in incoming:
                if name.casefold() in taken:
                    raise ValueError(f"“{name}” is already in your library.")
        studio.save_library(self.path, saved | designs, colors | palettes)
        self.refresh_library()

    def import_library(self, path):
        designs, palettes = studio.load_library(path)
        if not designs and not palettes:
            raise ValueError("The selected library is empty.")
        self.merge_library(designs, palettes)
        self.message.set_text(f"Imported {len(designs)} designs and {len(palettes)} palettes.")

    def check_destination(self, path):
        reserved = (
            self.path,
            self.path.with_name("profiles.json"),
            self.path.with_name("applied.json"),
        )
        if path.resolve() in (item.resolve() for item in reserved):
            raise ValueError("Choose a file outside Glowdesk’s settings.")

    def export_design(self, path):
        self.check_destination(path)
        studio.save_library(path, {path.stem[:36].strip(): self.current.studio}, {})
        self.message.set_text(f"Exported {path.name}.")

    def export_library(self, path):
        self.check_destination(path)
        designs, palettes = studio.load_library(self.path)
        if not designs and not palettes:
            raise ValueError("Save a design or palette before exporting your library.")
        studio.save_library(path, designs, palettes)
        self.message.set_text(f"Exported {path.name}.")

    def choose_file(self, *_, export=None):
        self.export_menu.popdown()
        title = "Export library" if export == self.export_library else "Export design"
        dialog = Gtk.FileDialog(title=title if export else "Import designs and palettes")

        def complete(dialog, result):
            try:
                file = dialog.save_finish(result) if export else dialog.open_finish(result)
                if not file.get_path():
                    raise ValueError("Choose a local JSON file.")
                path = Path(file.get_path())
                if export:
                    export(path)
                else:
                    self.import_library(path)
            except GLib.Error as error:
                if not error.matches(Gtk.dialog_error_quark(), Gtk.DialogError.DISMISSED):
                    self.message.set_text(str(error))
            except (OSError, ValueError) as error:
                self.message.set_text(str(error))

        if export:
            dialog.set_initial_name(
                "My library.json" if export == self.export_library else "My design.json"
            )
            dialog.save(self, None, complete)
        else:
            dialog.open(self, None, complete)
