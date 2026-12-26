import os
import subprocess
import threading
from pathlib import Path

import gi

from . import active, devices, live, preview, setup, update
from .lighting import EFFECTS, MOUSE_MODES, PRESETS, MouseEffect, Scene, library, save

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk, Pango  # noqa: E402

CONFIG = Path(GLib.get_user_config_dir()) / "glowdesk" / "profiles.json"


def box(*children, vertical=False, css=None, spacing=12):
    group = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
        spacing=spacing,
    )
    if css:
        group.add_css_class(css)
    for child in children:
        group.append(child)
    return group


def label(text, style="meta", expand=False):
    return Gtk.Label(label=text, xalign=0, hexpand=expand, css_classes=[style])


def button(text, handler, primary=False):
    control = Gtk.Button(label=text)
    if primary:
        control.add_css_class("primary")
    control.connect("clicked", handler)
    return control


def profile_dropdown():
    # GTK needs an explicit expression to filter the string model.
    builder = Gtk.Builder.new_from_string(
        """
        <interface>
          <object class="GtkDropDown" id="profiles">
            <property name="enable-search">true</property>
            <property name="expression">
              <lookup name="string" type="GtkStringObject"/>
            </property>
          </object>
        </interface>
    """,
        -1,
    )
    dropdown = builder.get_object("profiles")
    if hasattr(dropdown, "set_search_match_mode"):
        dropdown.set_search_match_mode(Gtk.StringFilterMatchMode.SUBSTRING)

    def bind_selection(_, item):
        name = item.get_item().get_string()
        title = label(name, "profile-name", True)
        title.set_ellipsize(Pango.EllipsizeMode.END)
        title.set_max_width_chars(22)
        title.set_tooltip_text(name)
        item.set_child(title)

    selection = Gtk.SignalListItemFactory()
    selection.connect("bind", bind_selection)
    dropdown.set_factory(selection)
    return dropdown


def profile_rows(dropdown, applied, scenes):
    """Keep searchable names independent of the status badges in the popup."""
    factory = Gtk.SignalListItemFactory()

    def bind(_, item):
        name = item.get_item().get_string()
        title = label(name, "profile-name", True)
        title.set_max_width_chars(25)
        title.set_ellipsize(Pango.EllipsizeMode.END)
        title.set_tooltip_text(name)
        selected = label("Selected", "selected-badge")
        keyboard = label("Keyboard", "keyboard-badge")
        mouse = label("Mouse", "mouse-badge")
        row = box(title, selected, keyboard, mouse, css="profile-row", spacing=6)

        def update_row(*_):
            current = dropdown.get_selected_item()
            selected.set_visible(current is not None and current.get_string() == name)
            for device, badge in (("Keyboard", keyboard), ("Mouse", mouse)):
                record = applied.get(device)
                badge.set_visible(bool(record and record[0] == name))
                if record:
                    exact = record[1] == scenes.get(name)
                    badge.set_text(device if exact else f"{device} · earlier")
                    badge.set_tooltip_text(
                        f"Active on {device.lower()} according to Glowdesk"
                        if exact
                        else f"The {device.lower()} uses a previous version of this profile."
                    )

        row.connect("map", update_row)
        row.selection_handler = dropdown.connect("notify::selected", update_row)
        update_row()
        item.set_child(row)

    def unbind(_, item):
        dropdown.disconnect(item.get_child().selection_handler)

    factory.connect("bind", bind)
    factory.connect("unbind", unbind)
    return factory


def slider():
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
    scale.set_hexpand(True)
    scale.set_draw_value(True)
    scale.set_value_pos(Gtk.PositionType.RIGHT)
    return scale


class KeyboardGuide(Gtk.Window):
    """Follow one physical port across a user-confirmed installation."""

    def __init__(self, parent):
        super().__init__(
            title="Keyboard setup",
            transient_for=parent,
            modal=True,
            destroy_with_parent=True,
            default_width=560,
        )
        self.state = None
        self.port = None
        self.busy = False
        self.confirm = Gtk.CheckButton(
            label="I verified the 96% ANSI model and accept replacing its firmware."
        )
        self.confirm.connect("toggled", lambda _: self.refresh())
        self.install_button = button("Back up and install v3", self.confirm_install, True)
        self.report = self.paragraph()
        self.connect("close-request", lambda *_: self.busy)
        self.heading = label("", "heading")
        self.detail = self.paragraph()
        self.section = label("", "heading")
        self.steps = [self.paragraph() for _ in range(3)]
        link = Gtk.LinkButton(uri=setup.GUIDE_URL, label="Official guide and recovery files")
        content = box(
            label("GMMK 2   /   96% ANSI", "section"),
            box(self.heading, self.detail, vertical=True, css="card", spacing=6),
            self.section,
            *self.steps,
            self.report,
            self.confirm,
            self.install_button,
            box(link, Gtk.Box(hexpand=True), button("Close", lambda _: self.close(), True)),
            vertical=True,
            spacing=16,
        )
        for side in ("top", "bottom", "start", "end"):
            getattr(content, "set_margin_" + side)(22)
        self.set_child(content)
        self.refresh()
        self.connect("map", self.start_monitor)
        self.connect("unmap", self.stop_monitor)

    @staticmethod
    def paragraph():
        return Gtk.Label(wrap=True, xalign=0, max_width_chars=60, selectable=True)

    def start_monitor(self, *_):
        self.monitor = GLib.timeout_add_seconds(1, self.refresh)

    def stop_monitor(self, *_):
        GLib.source_remove(self.monitor)

    def refresh(self):
        if self.busy:
            return True
        state = setup.current_state()
        port = update.keyboard_port()
        if port:
            self.port = port
        elif state == setup.State.MULTIPLE:
            self.port = None
        boot = state == setup.State.BOOTLOADER
        self.confirm.set_visible(boot)
        self.install_button.set_visible(boot)
        if boot:
            try:
                update.target(self.port)
                if not update.TOOL.is_file():
                    raise OSError(
                        "Open the installed app or run ./install.sh to prepare the updater."
                    )
                update.checked_image()
            except OSError as error:
                self.install_button.set_sensitive(False)
                if state != self.state:
                    self.report.set_text(
                        f"{error} Connect normally first, then keep Setup open while entering the bootloader on the same port."
                    )
            else:
                self.install_button.set_sensitive(self.confirm.get_active())
        elif self.confirm.get_active():
            self.confirm.set_active(False)
        if self.state != state:
            if self.state == setup.State.BOOTLOADER and not self.report.get_text().startswith(
                "Verified"
            ):
                self.report.set_text("")
            self.show_state(state)
        return True

    def confirm_install(self, *_):
        dialog = Gtk.AlertDialog(
            message="Replace keyboard firmware?",
            detail="This replaces the GMMK 2 96% ANSI firmware. Typing will pause. Do not unplug the keyboard or monitor until verification finishes.",
            buttons=["Cancel", "Install v3"],
            cancel_button=0,
            default_button=0,
        )
        self.busy = True
        dialog.choose(self, None, self.decide)

    def decide(self, dialog, result):
        try:
            approved = dialog.choose_finish(result) == 1
        except GLib.Error:
            approved = False
        if not approved:
            self.busy = False
            self.confirm.set_active(False)
            return
        self.get_child().set_sensitive(False)
        self.get_transient_for().busy = True
        threading.Thread(target=self.write_firmware, args=(self.port,)).start()

    def write_firmware(self, port):
        folder = Path(GLib.get_user_data_dir()) / "glowdesk" / "backups"
        try:
            backup = update.install(
                port, folder, lambda text: GLib.idle_add(self.report.set_text, text)
            )
            message = f"Verified. Backup saved in {backup}. Wait for the keyboard to return."
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            message = f"{error} Check the connection and recovery guide before retrying."
        GLib.idle_add(self.complete, message)

    def complete(self, message):
        self.get_transient_for().busy = False
        self.get_child().set_sensitive(True)
        self.busy = False
        self.confirm.set_active(False)
        self.refresh()
        self.report.set_text(message)

    def show_state(self, state):
        self.state = state
        title, detail = setup.GUIDANCE[state]
        self.heading.set_text(title)
        self.detail.set_text(detail)
        section, *steps = setup.instructions(state)
        self.section.set_text(section)
        for widget, text in zip(self.steps, steps, strict=True):
            widget.set_text(text)


class ProfileCreator(Gtk.Window):
    """Name the current preview or rename an existing custom profile."""

    def __init__(self, editor, *, rename=False, targets=None):
        super().__init__(
            title="Rename profile" if rename else "New profile from selection",
            transient_for=editor,
            modal=True,
            destroy_with_parent=True,
            default_width=390,
        )
        self.editor = editor
        self.targets = targets
        self.original = editor.profile_name if rename else None
        self.name = Gtk.Entry(
            placeholder_text="Profile name", max_length=36, activates_default=True
        )
        self.feedback = label("")
        self.feedback.set_wrap(True)
        self.feedback.set_max_width_chars(45)
        if rename:
            self.name.set_text(self.original)
        action = "Rename" if rename else "Create and apply" if targets else "Create profile"
        self.create = button(action, self.submit, True)
        self.set_default_widget(self.create)
        scene = editor.current
        color = "Automatic colors" if EFFECTS[scene.effect].automatic else scene.color
        summary = f"{scene.effect}  ·  {color}  ·  {scene.brightness}% brightness"
        if scene.effect != "Solid":
            summary += f"  ·  {scene.speed}% speed"
        if scene.studio:
            summary = f"Studio · {scene.studio.pattern} · {scene.brightness}% brightness"
        if scene.mouse:
            summary += f"  ·  Mouse: {scene.mouse.mode}"
        controls = box(Gtk.Box(hexpand=True), button("Cancel", lambda _: self.close()), self.create)
        self.set_child(
            box(
                label("RENAME" if rename else "COPY FROM", "section"),
                label(editor.profiles.get_selected_item().get_string(), "heading"),
                label(summary),
                self.name,
                self.feedback,
                controls,
                vertical=True,
                css="card",
            )
        )
        self.name.connect("changed", self.validate)
        self.validate()
        self.set_focus(self.name)

    def validate(self, *_):
        name = self.name.get_text().strip()
        taken = (
            any(
                name.casefold() == key.casefold()
                for key in self.editor.scenes
                if key != self.original
            )
            or name.casefold() == "device settings"
        )
        self.create.set_sensitive(bool(name) and not taken and name != self.original)
        if taken:
            feedback = "That name is already in use. Choose another."
        elif self.original:
            feedback = "Renaming keeps your edits and leaves device lighting unchanged."
        elif self.targets:
            feedback = "Save a copy and apply it to " + " and ".join(self.targets) + "."
        else:
            feedback = "Saves a copy on this computer. Device lighting stays unchanged."
        self.feedback.set_text(feedback)

    def submit(self, *_):
        self.validate()
        if not self.create.get_sensitive():
            return
        try:
            name = self.name.get_text().strip()
            if self.original:
                self.editor.rename_profile(name)
            else:
                self.editor.persist(name)
        except (OSError, ValueError) as error:
            self.feedback.set_text(str(error))
            return
        self.close()
        if self.targets:
            self.editor.send(self.targets)


def swatch(value):
    color = Gdk.RGBA()
    color.parse(value)
    control = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
    control.set_rgba(color)
    return control


def color_text(control):
    c = control.get_rgba()
    return "#" + "".join(f"{round(n * 255):02X}" for n in (c.red, c.green, c.blue))


class EffectMixer(Gtk.Window):
    """Build a hardware-compatible pair without changing the editor until accepted."""

    def __init__(self, editor):
        super().__init__(
            title="Effect mixer",
            transient_for=editor,
            modal=True,
            destroy_with_parent=True,
            default_width=740,
        )
        self.editor = editor
        scene = editor.current
        mouse = scene.mouse_effect()
        self.stage = Gtk.DrawingArea(content_height=176, hexpand=True)
        self.stage.set_draw_func(preview.draw, self)
        self.pattern = Gtk.DropDown.new_from_strings(list(EFFECTS))
        self.pattern.set_selected(list(EFFECTS).index(scene.effect))
        self.pattern.set_visible(scene.studio is None)
        self.key_color_studio = label(scene.studio.pattern if scene.studio else "", "heading")
        self.key_color_studio.set_visible(scene.studio is not None)
        self.mode = Gtk.DropDown.new_from_strings(list(MOUSE_MODES))
        self.mode.set_selected(list(MOUSE_MODES).index(mouse.mode))
        self.key_color = swatch(scene.color)
        self.first = swatch(mouse.color)
        self.second = swatch(mouse.second)
        self.key_color.set_tooltip_text("Keyboard color")
        self.first.set_tooltip_text("Mouse color")
        self.second.set_tooltip_text("Second fade color")
        self.key_speed, self.mouse_speed = slider(), slider()
        self.key_level, self.mouse_level = slider(), slider()
        for control, value in (
            (self.key_speed, scene.speed),
            (self.mouse_speed, mouse.speed),
            (self.key_level, scene.brightness),
            (self.mouse_level, mouse.brightness),
        ):
            control.set_value(value)
            control.connect("value-changed", self.update)
        for control in (self.pattern, self.mode):
            control.connect("notify::selected", self.update)
        for control in (self.key_color, self.first, self.second):
            control.connect("notify::rgba", self.update)
        self.reset = button("Link mouse to keyboard", self.link)
        self.reset.set_tooltip_text("Use the keyboard pattern’s default mouse lighting")
        self.use = button("Use mix", self.accept, True)
        keyboard = box(
            box(
                label("KEYBOARD", "section", True),
                self.pattern,
                self.key_color_studio,
                self.key_color,
            ),
            box(label("Brightness"), self.key_level),
            box(label("Speed"), self.key_speed),
            vertical=True,
            css="card",
        )
        mouse_panel = box(
            box(label("MOUSE", "section", True), self.mode, self.first, self.second),
            box(label("Brightness"), self.mouse_level),
            box(label("Speed"), self.mouse_speed),
            vertical=True,
            css="card",
        )
        panels = box(keyboard, mouse_panel)
        panels.set_homogeneous(True)
        layout = box(
            self.stage,
            panels,
            label(
                "Use mix updates the preview. Duplicate or save the profile to keep your effect."
            ),
            box(
                self.reset,
                Gtk.Box(hexpand=True),
                button("Cancel", lambda _: self.close()),
                self.use,
            ),
            vertical=True,
            spacing=16,
        )
        for side in ("top", "bottom", "start", "end"):
            getattr(layout, "set_margin_" + side)(20)
        self.set_child(layout)
        self.update()

    def update(self, *_):
        pattern = self.pattern.get_selected_item().get_string()
        mode = self.mode.get_selected_item().get_string()
        mouse = MouseEffect(
            mode,
            color_text(self.first),
            color_text(self.second),
            int(self.mouse_level.get_value()),
            int(self.mouse_speed.get_value()),
        )
        self.current = Scene(
            color_text(self.key_color),
            int(self.key_level.get_value()),
            pattern,
            int(self.key_speed.get_value()),
            mouse,
            self.editor.current.studio,
        )
        self.key_color.set_visible(self.current.studio is None)
        self.key_color.set_sensitive(not EFFECTS[pattern].automatic)
        self.first.set_sensitive(not mouse.automatic)
        self.second.set_visible(mode == "Two-color fade")
        self.key_speed.set_sensitive(self.current.studio is not None or pattern != "Solid")
        self.mouse_speed.set_sensitive(mode != "Solid")
        self.stage.queue_draw()

    def link(self, *_):
        self.editor.load_controls(self.current, None)
        self.close()

    def accept(self, *_):
        self.editor.load_controls(self.current, self.current.mouse)
        self.close()


class Editor(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Glowdesk", default_width=850)
        self.current = Scene()
        self.busy = False
        self.message = label("Preview only. Apply to a device to change its lighting.")
        self.message.set_wrap(True)
        self.read_only = False
        self.new_profile = button("Duplicate", self.open_creator)
        self.new_profile.add_css_class("duplicate")
        self.new_profile.set_tooltip_text("Create an editable copy of the current lighting")
        self.profiles = profile_dropdown()
        self.store = button("Save profile", self.store_profile, True)
        self.rename = Gtk.Button(icon_name="document-edit-symbolic")
        self.rename.set_tooltip_text("Rename profile")
        self.rename.update_property([Gtk.AccessibleProperty.LABEL], ["Rename profile"])
        self.rename.connect("clicked", self.open_rename)
        self.delete = Gtk.Button(icon_name="user-trash-symbolic")
        self.delete.connect("clicked", self.confirm_delete)
        self.delete.add_css_class("delete-profile")
        self.delete.update_property([Gtk.AccessibleProperty.LABEL], ["Delete profile"])
        self.delete.set_tooltip_text("Delete the selected profile from this computer")
        try:
            self.scenes = library(CONFIG)
        except (ValueError, OSError):
            self.scenes = {"Hot pink": Scene()}
            self.store.set_sensitive(False)
            self.read_only = True
            self.message.set_text(f"Cannot read {CONFIG}. Repair the file to enable saving.")

        self.applied_path = CONFIG.with_name("applied.json")
        self.applied = active.load_applied(self.applied_path)
        found = devices.discover()
        live_report = devices.read_keyboard(found.get("Keyboard"))
        name, snapshot, source = active.resolve(self.scenes, self.applied, found, live_report)
        if live_report is not None:
            if snapshot:
                self.applied["Keyboard"] = (name, snapshot)
            else:
                self.applied.pop("Keyboard", None)
        self.snapshot = None
        names = list(self.scenes)
        if snapshot and self.scenes.get(name) != snapshot:
            self.snapshot = snapshot
            names.insert(0, "Device settings")
        self.profiles.set_list_factory(profile_rows(self.profiles, self.applied, self.scenes))
        self.profiles.set_model(Gtk.StringList.new(names))
        if snapshot and not self.snapshot:
            self.profiles.set_selected(names.index(name))
        self.selection_handler = self.profiles.connect("notify::selected", self.request_switch)
        self.guide_button = button("Keyboard setup", self.open_guide)
        self.help_button = button("?", self.help)
        self.help_button.set_tooltip_text("Help")
        self.help_button.add_css_class("help-button")
        self.profiles.add_css_class("profile-picker")
        self.profiles.set_tooltip_text("Search and select a profile to preview")
        self.guide_button.add_css_class("setup")
        spacer = Gtk.Box(hexpand=True)
        header = box(
            label("PROFILE", "section"),
            self.profiles,
            self.rename,
            self.new_profile,
            self.store,
            self.delete,
            spacer,
            self.guide_button,
            self.help_button,
            spacing=8,
        )
        self.library_path = CONFIG.with_name("studio.json")
        self.studio_button = button("Effect Studio", self.open_studio)
        self.studio_button.add_css_class("duplicate")
        self.studio_button.set_tooltip_text("Design layered keyboard lighting for Glowdesk v3")
        self.profile_type = label("")
        self.stage = Gtk.DrawingArea(content_height=180, hexpand=True)
        self.stage.set_draw_func(preview.draw, self)
        self.color = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
        self.hex = Gtk.Entry(width_chars=9, max_length=7)
        self.effect = Gtk.DropDown.new_from_strings(list(EFFECTS))
        self.effect_label = label("EFFECT", "section")
        self.mix = button("Mix effects", self.open_mixer)
        self.mix.set_tooltip_text("Set separate keyboard and mouse patterns, colors and speeds")
        self.hint = label("", expand=True)
        self.hint.set_wrap(True)
        self.hint.set_max_width_chars(38)
        self.brightness, self.speed = slider(), slider()
        self.color.connect("notify::rgba", self.pick)
        self.hex.connect("changed", self.update)
        self.brightness.connect("value-changed", self.update)
        self.speed.connect("value-changed", self.update)
        self.effect.connect("notify::selected", self.update)
        self.standard = box(
            label("COLOR", "section"),
            self.color,
            self.hex,
            self.effect_label,
            self.effect,
        )
        self.design_title = label("", "heading")
        controls = box(
            box(
                self.standard,
                self.design_title,
                self.hint,
                self.mix,
            ),
            box(label("Brightness"), self.brightness, label("Speed"), self.speed),
            vertical=True,
            css="card",
        )
        self.controls = controls
        self.actions = {}
        cards = box()
        for name, title in (("Keyboard", "GMMK 2  ·  96%"), ("Mouse", "Model O Wireless")):
            status = label("Checking USB…")
            action = button(
                "Apply",
                lambda btn, key=name: self.device_action(key, btn),
            )
            action.add_css_class(f"apply-{name.lower()}")
            self.actions[name] = (status, action)
            description = box(label(title, "heading", True), status, vertical=True, spacing=3)
            card = box(description, action, css="card")
            card.set_hexpand(True)
            cards.append(card)
        cards.set_homogeneous(True)
        self.sync = button("Apply to both", lambda _: self.apply_profiles(list(self.actions)), True)
        self.message.set_hexpand(True)
        self.message.set_max_width_chars(65)
        self.io_lock = threading.Lock()
        self.live_pending = False
        self.live_mode = Gtk.DropDown.new_from_strings(list(live.MODES))
        self.live_status = label("Temporary tint while Glowdesk is open", expand=True)
        self.live_status.set_max_width_chars(34)
        self.live_status.set_wrap(True)
        self.live_panel = Gtk.MenuButton(label="Live tint")
        popover = Gtk.Popover()
        popover.set_child(
            box(label("KEYBOARD · V3", "section"), self.live_mode, self.live_status, vertical=True)
        )
        self.live_panel.set_popover(popover)
        self.live_panel.set_tooltip_text(
            "Temporarily tint the active Studio effect using a system sensor"
        )
        self.live_mode.connect("notify::selected", self.live_changed)
        self.live_timer = GLib.timeout_add(1500, self.live_tick)
        layout = box(
            header,
            box(
                box(
                    label("LIGHTING PREVIEW", "section", True),
                    self.profile_type,
                    self.live_panel,
                    self.studio_button,
                ),
                self.stage,
                vertical=True,
                css="stage",
                spacing=2,
            ),
            controls,
            cards,
            box(self.message, self.sync),
            vertical=True,
            spacing=16,
        )
        for side in ("top", "bottom", "start", "end"):
            getattr(layout, "set_margin_" + side)(24)
        self.set_child(layout)
        self.select_profile()
        if not self.read_only:
            self.message.set_text(
                source if live_report is not None else self.preview_message(source)
            )
        self.refresh()
        self.timer = GLib.timeout_add_seconds(2, self.refresh)
        self.animation = GLib.timeout_add(50, self.animate)
        self.connect("close-request", self.close_editor)

    def help(self, *_):
        dialog = Gtk.AlertDialog(
            message="Using Glowdesk",
            detail=(
                "1. Connect the Model O Wireless by USB cable. Effect Studio requires v3 on the keyboard. Preview and save designs on any version. Open Keyboard setup to upgrade.\n\n"
                "2. Search by any part of a profile name. Selected marks the preview. Keyboard and Mouse show the last applied profiles separately. Rainbow, Spectrum and Spiral use their own palettes. Ripple previews simulated keystrokes.\n\n"
                "3. Use Mix effects for separate keyboard and mouse patterns, speeds and colors. Edit a built-in profile to preview changes. Duplicate copies the preview. Apply lets you create a profile first or use the edits without saving. Switching asks before discarding edits. For custom profiles, use Save profile, the pencil to rename or the trash can to delete.\n\n"
                "4. Startup uses live keyboard settings when available, otherwise the last successful device save. Previewing a profile does not activate it. USB standby or battery sleep can switch off LEDs. Test saved colors after reconnecting.\n\n"
                "5. In Effect Studio, pick a base pattern and overlay, then click keys to change the overlay area. Live tints need Glowdesk running. The keyboard stores the design. USB suspend can turn off its lights until wake.\n\n"
                "Missing access after reconnecting? Rerun the installer and accept its USB rule, or use Grant access again."
            ),
        )
        dialog.show(self)

    def open_guide(self, *_):
        self.live_mode.set_selected(0)
        self.guide = KeyboardGuide(self)
        self.guide.present()

    def close_editor(self, *_):
        if self.busy:
            return True
        GLib.source_remove(self.live_timer)
        GLib.source_remove(self.timer)
        GLib.source_remove(self.animation)
        return False

    def animate(self):
        if hasattr(self, "studio_window") and self.studio_window.is_visible():
            self.studio_window.stage.queue_draw()
        if hasattr(self, "mixer") and self.mixer.is_visible():
            self.mixer.stage.queue_draw()
        moving_mouse = self.current.mouse and self.current.mouse.mode != "Solid"
        if (
            self.current.studio or self.current.effect != "Solid" or moving_mouse
        ) and self.is_visible():
            self.stage.queue_draw()
        return True

    @property
    def edited_preset(self):
        return self.profile_name in PRESETS and (
            not self.valid or self.current != PRESETS[self.profile_name]
        )

    def request_switch(self, *_):
        index = self.profiles.get_selected()
        if index == self.loaded_index or not self.profiles.get_selected_item():
            return
        if not self.edited_preset:
            self.select_profile()
            return

        # Keep the dropdown and preview in sync until the user confirms.
        self.profiles.set_selected(self.loaded_index)
        dialog = Gtk.AlertDialog(
            message=f"Discard changes to “{self.profile_name}”?",
            detail="Your edits won’t be saved if you switch profiles. Choose Duplicate to keep a copy.",
            buttons=["Keep editing", "Discard and switch"],
            cancel_button=0,
            default_button=0,
        )

        def respond(dialog, result):
            try:
                if dialog.choose_finish(result) == 1:
                    self.select_profile(index)
            except GLib.Error:
                return

        dialog.choose(self, None, respond)

    def select_profile(self, index=None):
        if index is not None:
            with self.profiles.handler_block(self.selection_handler):
                self.profiles.set_selected(index)
        self.loaded_index = self.profiles.get_selected()
        self.profile_name = self.profiles.get_selected_item().get_string()
        snapshot = self.snapshot is not None and self.loaded_index == 0
        scene = self.snapshot if snapshot else self.scenes[self.profile_name]
        self.custom = not snapshot and self.profile_name not in PRESETS
        for control in (self.delete, self.rename, self.store):
            control.set_visible(self.custom)
        self.controls.set_sensitive(not snapshot)
        self.controls.set_tooltip_text("Choose Duplicate to edit a copy." if snapshot else None)
        self.profile_type.set_text("Device settings · Read only" if snapshot else "Custom profile")
        self.load_controls(scene, scene.mouse)

    def open_studio(self, *_):
        from .studio_ui import StudioWindow

        self.studio_window = StudioWindow(self)
        self.studio_window.present()

    def use_studio(self, scene):
        self.load_controls(scene, scene.mouse)

    def live_changed(self, *_):
        self.live_panel.set_label(
            "Live tint" if self.live_mode.get_selected() == 0 else "Live · On"
        )
        self.live_status.set_tooltip_text(None)
        self.live_status.set_text("Temporary tint while Glowdesk is open")
        self.live_tick()

    def live_tick(self):
        mode = live.MODES[self.live_mode.get_selected()]
        if (
            mode != "Off"
            and not self.busy
            and not self.live_pending
            and self.live_panel.get_visible()
        ):
            self.live_pending = True
            threading.Thread(target=self.live_transfer, args=(mode,), daemon=True).start()
        return True

    def live_transfer(self, mode):
        try:
            with self.io_lock:
                result = live.send(devices.discover().get("Keyboard"), mode)
            error = False
        except OSError as exc:
            result, error = str(exc), True
        GLib.idle_add(self.live_result, mode, result, error)

    def live_result(self, mode, message, error):
        self.live_pending = False
        if mode == live.MODES[self.live_mode.get_selected()]:
            if error:
                self.live_mode.set_selected(0)
                self.message.set_text(message)
            self.live_status.set_text(message)
            self.live_status.set_tooltip_text(message)

    def open_mixer(self, *_):
        self.mixer = EffectMixer(self)
        self.mixer.present()

    def load_controls(self, scene, mouse):
        self.design = scene.studio
        self.mouse_override = mouse
        self.hex.set_text(scene.color)
        self.effect.set_selected(list(EFFECTS).index(scene.effect))
        self.speed.set_value(scene.speed)
        self.brightness.set_value(scene.brightness)
        self.update()

    def open_creator(self, *_):
        self.creator = ProfileCreator(self)
        self.creator.present()

    def open_rename(self, *_):
        if self.rename.get_sensitive():
            self.creator = ProfileCreator(self, rename=True)
            self.creator.present()

    def rename_profile(self, name):
        old = self.profile_name
        if not self.custom or self.read_only or self.busy:
            raise PermissionError("Only custom profiles can be renamed.")
        if any(key != old and key.casefold() == name.casefold() for key in self.scenes):
            raise ValueError("That name is already in use.")
        renamed = {name if key == old else key: value for key, value in self.scenes.items()}
        save(CONFIG, renamed)
        self.scenes.clear()
        self.scenes.update(renamed)
        self.profile_name = name
        message = f"Renamed “{old}” to “{name}”."
        if any(label == old for label, _ in self.applied.values()):
            for device, (label, scene) in self.applied.items():
                if label == old:
                    self.applied[device] = (name, scene)
            try:
                active.save_applied(self.applied_path, self.applied)
            except OSError as error:
                message += f" Could not update device history. {error}"
        with self.profiles.handler_block(self.selection_handler):
            self.profiles.get_model().splice(self.loaded_index, 1, [name])
            self.profiles.set_selected(self.loaded_index)
        self.refresh()
        self.message.set_text(message)

    def store_profile(self, *_):
        if not self.store.get_sensitive():
            return
        try:
            self.persist(self.profiles.get_selected_item().get_string())
        except OSError as error:
            self.message.set_text(str(error))

    def confirm_delete(self, *_):
        if not self.delete.get_sensitive():
            return
        name = self.profiles.get_selected_item().get_string()
        dialog = Gtk.AlertDialog(
            message=f"Delete “{name}”?",
            detail="This permanently removes the profile and any unsaved edits from this computer. Device lighting stays unchanged.",
            buttons=["Cancel", "Delete profile"],
            cancel_button=0,
            default_button=0,
        )

        def respond(dialog, result):
            try:
                if dialog.choose_finish(result) == 1:
                    self.delete_profile(name)
            except GLib.Error:
                return
            except OSError as error:
                self.message.set_text(f"Could not delete “{name}”. {error}")

        dialog.choose(self, None, respond)

    def delete_profile(self, name):
        if (
            name in PRESETS
            or not self.delete.get_sensitive()
            or self.profiles.get_selected_item().get_string() != name
        ):
            return
        remaining = self.scenes.copy()
        del remaining[name]
        save(CONFIG, remaining)
        del self.scenes[name]
        model = self.profiles.get_model()
        index = self.profiles.get_selected()
        with self.profiles.handler_block(self.selection_handler):
            model.remove(index)
        self.select_profile(min(index, model.get_n_items() - 1))
        self.message.set_text(f"Deleted “{name}”. Device lighting is unchanged.")

    def persist(self, name):
        if name in PRESETS or self.read_only:
            raise PermissionError("This profile is read-only. Choose Duplicate.")
        scenes = {**self.scenes, name: self.current}
        save(CONFIG, scenes)
        new = name not in self.scenes
        self.scenes[name] = self.current
        if new:
            model = self.profiles.get_model()
            model.append(name)
            self.select_profile(model.get_n_items() - 1)
        self.message.set_text(f"Saved “{name}” on this laptop.")

    def pick(self, *_):
        value = color_text(self.color)
        if self.hex.get_text().upper() != value:
            self.hex.set_text(value)

    def preview_message(self, fallback="Preview only. Apply to a device to change its lighting."):
        keyboard = self.applied.get("Keyboard")
        if keyboard and keyboard == self.applied.get("Mouse"):
            name, scene = keyboard
            if scene == self.current:
                return f"Matches “{name}”, last applied to both devices."
            return f"Both devices last used “{name}”. Choose Apply to both to change both devices."
        return fallback

    def update(self, *_):
        try:
            self.current = Scene(
                self.hex.get_text(),
                int(self.brightness.get_value()),
                self.effect.get_selected_item().get_string(),
                int(self.speed.get_value()),
                self.mouse_override,
                self.design,
            )
        except ValueError:
            self.message.set_text("Enter a color such as #FF69B4.")
            self.valid = False
        else:
            self.valid = True
            color = Gdk.RGBA()
            color.parse(self.current.color)
            self.color.set_rgba(color)
            self.standard.set_visible(self.design is None)
            self.design_title.set_visible(self.design is not None)
            if self.design:
                self.design_title.set_text(
                    f"Studio · {self.design.pattern}  /  {self.design.overlay}"
                )
            self.speed.set_sensitive(self.design is not None or self.current.effect != "Solid")
            effect = EFFECTS[self.current.effect]
            self.effect_label.set_text("KEYBOARD" if self.current.mouse else "EFFECT")
            if self.current.mouse:
                self.hint.set_text(
                    f"Mouse · {self.current.mouse.mode} · {self.current.mouse.brightness}%"
                )
                self.mix.set_label("Edit mix")
            else:
                self.hint.set_text(
                    f"Mouse · {self.current.mouse_effect().mode}" if self.design else effect.hint
                )
                self.mix.set_label("Mix effects")
            self.color.set_sensitive(not effect.automatic)
            self.hex.set_sensitive(not effect.automatic)
            self.stage.queue_draw()
            if not self.busy and not self.read_only:
                self.message.set_text(self.preview_message())
        if self.profile_name in PRESETS:
            self.profile_type.set_text(
                "Built-in · Unsaved changes" if self.edited_preset else "Built-in"
            )
        self.refresh()

    def refresh(self):
        found = devices.discover()
        ready = self.valid and not self.busy
        can_save = self.valid and not self.busy and not self.read_only
        self.studio_button.set_sensitive(
            self.valid and not self.busy and self.controls.get_sensitive()
        )
        keyboard = found.get("Keyboard")
        record = self.applied.get("Keyboard")
        can_tint = bool(
            keyboard
            and keyboard.studio
            and keyboard.status == "Ready"
            and record
            and record[1].studio
        )
        self.live_panel.set_visible(can_tint)
        if not can_tint:
            self.live_mode.set_selected(0)
        self.mix.set_sensitive(self.valid and not self.busy)
        self.new_profile.set_sensitive(can_save)
        can_manage = self.custom and not self.busy and not self.read_only
        self.delete.set_sensitive(can_manage)
        self.rename.set_sensitive(can_manage)
        self.store.set_sensitive(can_manage and self.valid)
        for name, (status, action) in self.actions.items():
            device = found.get(name)
            state = device.status if device else "Disconnected"
            if name in self.applied:
                status.set_text(f"{state} · {self.applied[name][0]}")
                status.set_tooltip_text("Last successfully applied by Glowdesk")
                status.set_max_width_chars(29)
                status.set_ellipsize(Pango.EllipsizeMode.END)
            else:
                status.set_text(state)
            needs_access = state == "Needs USB access"
            if device and device.node and not needs_access and not device.supports(self.current):
                status.set_text(
                    "Studio needs v3" if self.current.studio else "Needs firmware v2 or newer"
                )
                action.set_label("Setup help")
                action.set_sensitive(not self.busy)
                ready = False
                continue
            if name == "Keyboard" and (not device or not device.node):
                action.set_label("Setup help")
                action.set_sensitive(not self.busy)
                ready = False
                continue
            action.set_label("Grant access" if needs_access else f"Apply to {name.lower()}")
            action.set_sensitive(
                not self.busy and (needs_access or (self.valid and state == "Ready"))
            )
            ready &= state == "Ready"
        self.sync.set_sensitive(ready)
        return True

    def device_action(self, name, control):
        if control.get_label() == "Setup help":
            self.open_guide()
        elif control.get_label() == "Grant access":
            self.send([name], grant=True)
        else:
            self.apply_profiles([name])

    def apply_profiles(self, names):
        if not self.valid or self.busy:
            return
        if not self.edited_preset or self.read_only:
            self.send(names)
            return
        dialog = Gtk.AlertDialog(
            message="Create a profile before applying?",
            detail=f"Keep your changes to “{self.profile_name}” in a new profile or apply them only to the selected devices.",
            buttons=["Cancel", "Apply without saving", "Create profile…"],
            cancel_button=0,
            default_button=2,
        )

        def respond(dialog, result):
            try:
                choice = dialog.choose_finish(result)
            except GLib.Error:
                return
            if choice == 1:
                self.send(names)
            elif choice == 2:
                self.creator = ProfileCreator(self, targets=names)
                self.creator.present()

        dialog.choose(self, None, respond)

    def send(self, names, grant=False):
        found = devices.discover()
        targets = [found.get(name) for name in names]
        expected = "Needs USB access" if grant else "Ready"
        if any(
            not d or d.status != expected or (not grant and not d.supports(self.current))
            for d in targets
        ):
            self.refresh()
            return
        self.busy = True
        self.get_child().set_sensitive(False)
        self.refresh()
        self.message.set_text(
            "Waiting for device access…" if targets[0].status != "Ready" else "Saving…"
        )
        threading.Thread(
            target=self.transfer,
            args=(
                targets,
                self.current,
                grant,
                "Device settings" if self.edited_preset else self.profile_name,
            ),
            daemon=True,
        ).start()

    def transfer(self, targets, scene, grant, name):
        successful = []
        results = []
        for device in targets:
            try:
                if grant:
                    if devices.discover().get(device.name) != device:
                        raise OSError("Device disconnected.")
                    subprocess.run(
                        [
                            "/usr/bin/pkexec",
                            "/usr/bin/setfacl",
                            "-m",
                            f"u:{os.getuid()}:rw",
                            str(device.node),
                        ],
                        check=True,
                        timeout=90,
                    )
                    results.append(
                        "Access granted until unplugged. Choose Apply to change the lighting."
                    )
                else:
                    with self.io_lock:
                        results.append(devices.apply(device, scene))
                    successful.append(device.name)
            except (OSError, subprocess.SubprocessError) as error:
                results.append(f"{device.name} — {error}")
        GLib.idle_add(self.finish, " ".join(results), successful, name, scene)

    def finish(self, message, successful, name, scene):
        if successful:
            try:
                active.remember(self.applied_path, self.applied, successful, name, scene)
            except OSError:
                message += " Could not record applied settings on this laptop."
        self.busy = False
        self.get_child().set_sensitive(True)
        self.message.set_text(message)
        self.refresh()


def activate(app):
    css = Gtk.CssProvider()
    css.load_from_path(str(Path(__file__).with_name("style.css")))
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 600)
    (app.get_active_window() or Editor(app)).present()


if __name__ == "__main__":
    application = Gtk.Application(application_id="io.glowdesk.Lighting")
    application.connect("activate", activate)
    application.run()
