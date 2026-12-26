"""GTK session lifetime and device-change scheduling. No key event hooks."""
from concurrent.futures import ThreadPoolExecutor
import os
from gi.repository import Gio
from .gui import Gdk, GLib, Gtk, Dashboard, box, put, text
from . import caps, startup


class CapsController:
    """Serialize map operations. The adapter must rediscover devices on each call."""

    def __init__(self, apply, notify):
        self.apply = apply
        self.notify = notify
        self.preference = startup.config_home() / "k664" / "caps-enabled"
        self.active = self.preference.is_file()
        self.pending = None
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="k664-xkb")
        self.latest = None
        self.watch = None
        self.sync_watch()

    def set_active(self, active):
        if active:
            self.preference.parent.mkdir(parents=True, exist_ok=True)
            self.preference.touch()
        else:
            self.preference.unlink(missing_ok=True)
        self.active = active
        self.sync_watch()
        self.cancel()
        self.refresh("enable" if active else "disable")

    def sync_watch(self):
        # Login, resume and desktop layout resets may have no device event.
        if self.active and self.watch is None:
            self.watch = GLib.timeout_add_seconds(60, self.check_layout)
        elif not self.active and self.watch is not None:
            GLib.source_remove(self.watch)
            self.watch = None

    def check_layout(self):
        if self.active and self.pending is None and self.latest is None:
            self.refresh("enable", quiet=True)
        return GLib.SOURCE_CONTINUE

    def cancel(self):
        if self.pending is not None:
            GLib.source_remove(self.pending)
            self.pending = None

    def changed(self, *_):
        if self.active:
            self.cancel()
            self.pending = GLib.timeout_add(800, self.refresh)

    def refresh(self, action=None, quiet=False):
        self.cancel()
        if action is None:
            action = "enable" if self.active else "status"
        self.latest = self.worker.submit(self.apply, action)
        if not quiet:
            self.notify("Checking K664 layout…")
        self.latest.add_done_callback(lambda future: GLib.idle_add(self.finish, future))
        return GLib.SOURCE_REMOVE

    def finish(self, future):
        if self.latest is future:
            self.latest = None
            try:
                message = future.result()
            except Exception as error:
                message = f"Caps Lock operation failed. {error}"
            self.notify(message)
        return GLib.SOURCE_REMOVE

    def close(self):
        self.active = False
        self.sync_watch()
        self.cancel()
        # Finish any explicit restoration before exiting.
        self.worker.shutdown(wait=True)


class Application(Gtk.Application):
    def __init__(self, apply_caps=caps.reconcile):
        super().__init__(application_id="io.github.urovhoffline.K664",
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window = None
        self.caps = None
        self.caps_message = "Caps Lock correction requires an X11 session."
        self.apply_caps = apply_caps

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.hold()
        self.icon = Gtk.StatusIcon.new_from_icon_name("input-keyboard")
        self.icon.connect("activate", lambda *_: self.activate())
        self.menu = Gtk.Menu()
        for label, action in (("Open K664", self.activate), ("Quit", self.quit)):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _, callback=action: callback())
            self.menu.append(item)
        self.menu.show_all()
        self.icon.connect("popup-menu", self.popup)
        self.icon.set_visible(True)
        self.set_message(self.caps_message)
        if os.environ.get("XDG_SESSION_TYPE") == "x11" and os.getenv("DISPLAY"):
            self.caps = CapsController(self.apply_caps, self.set_message)
            self.seat = Gdk.Display.get_default().get_default_seat()
            for signal in ("device-added", "device-removed"):
                self.seat.connect(signal, self.caps.changed)
            if self.caps.active:
                self.set_message("Waiting for the K664 layout…")
                self.caps.changed()
            else:
                self.set_message("Automatic Caps Lock correction is off.")

    def do_shutdown(self):
        if self.caps:
            self.caps.close()
        self.icon.set_visible(False)
        self.release()
        Gtk.Application.do_shutdown(self)

    def popup(self, icon, button, timestamp):
        self.menu.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, timestamp)

    def do_command_line(self, command):
        if "background" not in command.get_arguments()[1:]:
            self.activate()
        return 0

    def do_activate(self):
        if self.window is None:
            self.window = Gtk.ApplicationWindow(application=self)
            self.window.connect("delete-event", lambda window, event: window.hide_on_delete())
            self.dashboard = Dashboard(self.window)
            panel = put(self.dashboard.body, box(True, 4, "panel"))
            self.dashboard.body.reorder_child(panel, 2)
            row = put(panel, box())
            self.login = put(row, Gtk.CheckButton(label="Start in tray at login"))
            self.toggle = put(row, Gtk.CheckButton(label="Fix Caps Lock timing"), True)
            self.toggle.set_sensitive(self.caps is not None)
            self.toggle.set_active(bool(self.caps and self.caps.active))
            self.caps_handler = self.toggle.connect("toggled", self.change_caps)
            self.retry = put(row, Gtk.Button())
            self.retry.set_sensitive(bool(self.caps and self.caps.latest is None))
            self.retry.connect("clicked", self.retry_caps)
            self.update_retry()
            put(row, Gtk.Button(label="Quit")).connect("clicked", lambda *_: self.quit())
            self.details = text(panel, self.caps_message)
            self.details.set_line_wrap(True)
            self.details.set_max_width_chars(90)
            self.login_error = text(panel)
            self.login_error.set_no_show_all(True)
            self.login_handler = self.login.connect("toggled", self.change_login)
            panel.show_all()
        try:
            self.login_error.hide()
            self.login.set_sensitive(True)
            with self.login.handler_block(self.login_handler):
                self.login.set_active(startup.enabled())
        except (OSError, ValueError) as error:
            self.login.set_sensitive(False)
            self.login_error.set_text(str(error))
            self.login_error.show()
        self.window.present()
        if self.caps and not self.caps.active and self.caps.latest is None:
            self.caps.refresh("status")

    def update_retry(self):
        self.retry.set_label("Reapply fix" if self.toggle.get_active() else "Restore layout")

    def retry_caps(self, button):
        self.caps.refresh("enable" if self.caps.active else "disable")

    def set_message(self, message):
        self.caps_message = message
        self.icon.set_tooltip_text("K664 Gloria Pro\n" + message)
        if self.window:
            self.details.set_text(message)
            self.retry.set_sensitive(bool(self.caps and self.caps.latest is None))

    def change_login(self, button):
        try:
            startup.configure(button.get_active())
            self.login_error.hide()
        except (OSError, ValueError) as error:
            with button.handler_block(self.login_handler):
                button.set_active(not button.get_active())
            self.login_error.set_text(f"Could not change startup. {error}")
            self.login_error.show()

    def change_caps(self, button):
        try:
            self.caps.set_active(button.get_active())
            self.update_retry()
        except OSError as error:
            with button.handler_block(self.caps_handler):
                button.set_active(self.caps.active)
            self.set_message(f"Could not save preference. {error}")
