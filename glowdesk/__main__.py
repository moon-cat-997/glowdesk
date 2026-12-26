import os
import subprocess
import threading
from pathlib import Path

import gi

from . import devices, preview, setup
from .lighting import Scene, load, save

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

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


def slider():
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
    scale.set_hexpand(True)
    scale.set_draw_value(True)
    scale.set_value_pos(Gtk.PositionType.RIGHT)
    return scale


class KeyboardGuide(Gtk.Window):
    """A read-only help window. USB status follows reconnects while it is open."""

    def __init__(self, parent):
        super().__init__(
            title="Keyboard setup",
            transient_for=parent,
            modal=True,
            destroy_with_parent=True,
            default_width=560,
        )
        self.state = None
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
        state = setup.current_state()
        if self.state != state:
            self.show_state(state)
        return True

    def show_state(self, state):
        self.state = state
        title, detail = setup.GUIDANCE[state]
        self.heading.set_text(title)
        self.detail.set_text(detail)
        section, *steps = setup.instructions(state)
        self.section.set_text(section)
        for widget, text in zip(self.steps, steps, strict=True):
            widget.set_text(text)


class Editor(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Glowdesk", default_width=850)
        self.current = Scene()
        self.busy = False
        self.message = label("Preview only. Save to a device to change its lighting.")
        self.message.set_wrap(True)
        self.read_only = False
        self.profile = Gtk.Entry(placeholder_text="Profile name", max_length=36, width_chars=14)
        self.profiles = Gtk.DropDown()
        self.store = button("Save profile", self.store_profile)
        try:
            self.scenes = load(CONFIG)
        except (ValueError, OSError):
            self.scenes = {"Hot pink": Scene()}
            self.store.set_sensitive(False)
            self.read_only = True
            self.message.set_text(f"Cannot read {CONFIG}. Repair the file to enable saving.")
        self.scenes.setdefault("Cyberpunk Neon", Scene("#FF00A8", 85))
        self.profiles.set_model(Gtk.StringList.new(list(self.scenes)))
        self.profiles.connect("notify::selected", self.select_profile)
        self.guide_button = button("Keyboard setup", self.open_guide)
        header = box(
            label("Glowdesk", "title", True),
            self.guide_button,
            self.profiles,
            self.profile,
            self.store,
        )
        self.stage = Gtk.DrawingArea(content_height=202, hexpand=True)
        self.stage.set_draw_func(preview.draw, self)
        self.color = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False))
        self.hex = Gtk.Entry(width_chars=9, max_length=7)
        self.effect = Gtk.DropDown.new_from_strings(["Solid", "Breathe"])
        self.brightness, self.speed = slider(), slider()
        self.color.connect("notify::rgba", self.pick)
        self.hex.connect("changed", self.update)
        self.brightness.connect("value-changed", self.update)
        self.speed.connect("value-changed", self.update)
        self.effect.connect("notify::selected", self.update)
        controls = box(
            box(
                label("COLOR", "section"),
                self.color,
                self.hex,
                label("EFFECT", "section"),
                self.effect,
            ),
            box(label("Brightness"), self.brightness, label("Speed"), self.speed),
            vertical=True,
            css="card",
        )
        self.actions = {}
        cards = box()
        for name, title in (("Keyboard", "GMMK 2  ·  96%"), ("Mouse", "Model O Wireless")):
            status = label("Checking USB…")
            action = button(
                "Save",
                lambda btn, key=name: self.device_action(key, btn),
            )
            self.actions[name] = (status, action)
            description = box(label(title, "heading", True), status, vertical=True, spacing=3)
            card = box(description, action, css="card")
            card.set_hexpand(True)
            cards.append(card)
        cards.set_homogeneous(True)
        self.sync = button("Save to both", lambda _: self.send(list(self.actions)), True)
        self.message.set_hexpand(True)
        self.message.set_max_width_chars(65)
        layout = box(
            header,
            box(
                label("LIGHTING PREVIEW", "section"),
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
        self.refresh()
        self.timer = GLib.timeout_add_seconds(2, self.refresh)
        self.animation = GLib.timeout_add(50, self.animate)
        self.connect("close-request", self.close_editor)

    def open_guide(self, *_):
        self.guide = KeyboardGuide(self)
        self.guide.present()

    def close_editor(self, *_):
        if self.busy:
            return True
        GLib.source_remove(self.timer)
        GLib.source_remove(self.animation)
        return False

    def animate(self):
        if self.current.effect == "Breathe" and self.is_visible():
            self.stage.queue_draw()
        return True

    def select_profile(self, *_):
        if not self.profiles.get_selected_item():
            return
        name = self.profiles.get_selected_item().get_string()
        scene = self.scenes[name]
        self.profile.set_text(name)
        self.hex.set_text(scene.color)
        self.effect.set_selected(int(scene.effect == "Breathe"))
        self.speed.set_value(scene.speed)
        self.brightness.set_value(scene.brightness)
        self.update()

    def store_profile(self, *_):
        name = self.profile.get_text().strip()
        if not name:
            self.message.set_text("Give your profile a name.")
            return
        scenes = {**self.scenes, name: self.current}
        try:
            save(CONFIG, scenes)
        except OSError as error:
            self.message.set_text(str(error))
            return
        self.scenes = scenes
        self.profiles.set_model(Gtk.StringList.new(list(scenes)))
        self.profiles.set_selected(list(scenes).index(name))
        self.message.set_text(f"Saved “{name}” on this laptop.")

    def pick(self, *_):
        c = self.color.get_rgba()
        value = "#" + "".join(f"{round(n * 255):02X}" for n in (c.red, c.green, c.blue))
        if self.hex.get_text().upper() != value:
            self.hex.set_text(value)

    def update(self, *_):
        try:
            self.current = Scene(
                self.hex.get_text(),
                int(self.brightness.get_value()),
                self.effect.get_selected_item().get_string(),
                int(self.speed.get_value()),
            )
        except ValueError:
            self.message.set_text("Enter a color such as #FF69B4.")
            self.valid = False
        else:
            self.valid = True
            color = Gdk.RGBA()
            color.parse(self.current.color)
            self.color.set_rgba(color)
            self.speed.set_sensitive(self.current.effect == "Breathe")
            self.stage.queue_draw()
            if not self.busy and not self.read_only:
                self.message.set_text("Preview only. Save to a device to change its lighting.")
        self.refresh()

    def refresh(self):
        found = devices.discover()
        ready = self.valid and not self.busy
        self.store.set_sensitive(self.valid and not self.busy and not self.read_only)
        for name, (status, action) in self.actions.items():
            device = found.get(name)
            state = device.status if device else "Disconnected"
            status.set_text(state)
            needs_access = state == "Needs USB access"
            if name == "Keyboard" and (not device or not device.node):
                action.set_label("Setup help")
                action.set_sensitive(not self.busy)
                ready = False
                continue
            action.set_label("Grant access" if needs_access else "Save to device")
            action.set_sensitive(
                not self.busy and (needs_access or (self.valid and state == "Ready"))
            )
            ready &= state == "Ready"
        self.sync.set_sensitive(ready)
        return True

    def device_action(self, name, control):
        if control.get_label() == "Setup help":
            self.open_guide()
        else:
            self.send([name], grant=control.get_label() == "Grant access")

    def send(self, names, grant=False):
        found = devices.discover()
        targets = [found.get(name) for name in names]
        expected = "Needs USB access" if grant else "Ready"
        if any(not d or d.status != expected for d in targets):
            self.refresh()
            return
        self.busy = True
        self.get_child().set_sensitive(False)
        self.refresh()
        self.message.set_text(
            "Waiting for device access…" if targets[0].status != "Ready" else "Saving…"
        )
        threading.Thread(
            target=self.transfer, args=(targets, self.current, grant), daemon=True
        ).start()

    def transfer(self, targets, scene, grant):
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
                    results.append("Access granted until unplugged. Click Save to device.")
                else:
                    results.append(devices.apply(device, scene))
            except (OSError, subprocess.SubprocessError) as error:
                results.append(f"{device.name} — {error}")
        GLib.idle_add(self.finish, " ".join(results))

    def finish(self, message):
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
