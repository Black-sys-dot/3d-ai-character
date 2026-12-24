#!/usr/bin/env python3
"""Transparent desktop overlay that hosts the character (KDE Plasma, Wayland).

The page in web/ draws her and reports the box she fills; only that box takes
mouse input, so clicks anywhere else reach the apps underneath.

  companion.py               run her
  companion.py --selftest F  run 4 s, save the page to F (PNG), print checks

Uses GTK4: the GTK3 layer-shell library never paints with gtk3 3.24.52.
"""
import json
import os
import sys
from ctypes import CDLL
from pathlib import Path

# Draw her on the NVIDIA card when there is one; otherwise the desktop's own card is used.
NVIDIA = Path("/usr/share/glvnd/egl_vendor.d/10_nvidia.json")
if NVIDIA.exists() and Path("/proc/driver/nvidia/version").exists():
    os.environ.setdefault("__EGL_VENDOR_LIBRARY_FILENAMES", str(NVIDIA))
    os.environ.setdefault("__NV_PRIME_RENDER_OFFLOAD", "1")
    os.environ.setdefault("__GLX_VENDOR_LIBRARY_NAME", "nvidia")
    os.environ.setdefault("GSK_RENDERER", "gl")      # the window is put together on the same card; GTK's own choice copied every frame to the Intel chip

CDLL("libgtk4-layer-shell.so")  # has to load before GTK pulls in libwayland-client

import cairo  # noqa: E402
import gi  # noqa: E402

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
gi.require_version("WebKit", "6.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Gtk4LayerShell as Shell, WebKit  # noqa: E402

WEB = Path(__file__).resolve().parent / "web"
PLACE = WEB.parent / "place.json"
WIDTH, HEIGHT = 440, 481
Edge = Shell.Edge


BUS = "local.desktopcompanion"
KWIN = ("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting")


class Mouse:
    """Follows the mouse over the whole desktop. Wayland only tells apps about their own window, so a small
    script inside KWin sends the position; it is loaded while she runs and removed again on exit."""

    def __init__(self, moved):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        node = Gio.DBusNodeInfo.new_for_xml(
            f'<node><interface name="{BUS}"><method name="Pointer"><arg type="s" direction="in"/></method></interface></node>')

        def call(_bus, _sender, _path, _iface, _method, args, invocation):
            x, y = args.unpack()[0].split(",")
            moved(int(x), int(y))
            invocation.return_value(None)

        self.bus.register_object("/", node.interfaces[0], call, None, None)
        self.name = Gio.bus_own_name_on_connection(self.bus, BUS, Gio.BusNameOwnerFlags.NONE, None, None)
        self.kwin("unloadScript", "(s)", BUS)
        number = self.kwin("loadScript", "(ss)", str(WEB.parent / "pointer.kwin.js"), BUS)
        self.ok = number is not None and number >= 0
        if self.ok:
            self.kwin("run", None, path=f"/Scripting/Script{number}", iface="org.kde.kwin.Script")

    def kwin(self, method, kind, *args, path=KWIN[1], iface=KWIN[2]):
        try:
            result = self.bus.call_sync(KWIN[0], path, iface, method, GLib.Variant(kind, args) if kind else None, None,
                                        Gio.DBusCallFlags.NONE, 2000, None)
            return result.unpack()[0] if result.n_children() else None
        except GLib.Error as error:
            print("mouse following is off:", error.message, file=sys.stderr)
            return None

    def stop(self):
        self.kwin("unloadScript", "(s)", BUS)


class Companion(Gtk.Window):
    def __init__(self):
        super().__init__(decorated=False)
        self.report = {}
        self.pos = {Edge.RIGHT: 24, Edge.BOTTOM: 0}
        self.moves, self.mouse = 0, None
        try:
            self.pos[Edge.RIGHT], self.pos[Edge.BOTTOM] = json.loads(PLACE.read_text())      # where you last put her
        except (OSError, ValueError):
            pass
        self.set_default_size(WIDTH, HEIGHT)

        css = Gtk.CssProvider()
        css.load_from_string("window, window.background, .background { background: none; background-color: transparent; box-shadow: none; }")
        Gtk.StyleContext.add_provider_for_display(
            self.get_display(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 100)      # the desktop's own colours would paint a box behind her

        Shell.init_for_window(self)
        Shell.set_namespace(self, "desktop-companion")
        Shell.set_layer(self, Shell.Layer.TOP)
        Shell.set_keyboard_mode(self, Shell.KeyboardMode.NONE)
        for edge, margin in self.pos.items():
            Shell.set_anchor(self, edge, True)
            Shell.set_margin(self, edge, margin)

        content = WebKit.UserContentManager()
        content.connect("script-message-received::host", self.on_message)
        content.register_script_message_handler("host", None)
        self.view = WebKit.WebView(user_content_manager=content)
        self.view.set_background_color(Gdk.RGBA(0, 0, 0, 0))      # Gdk.RGBA() alone would be solid white
        self.view.get_settings().set_allow_file_access_from_file_urls(True)
        self.view.connect("context-menu", lambda *_: True)
        self.view.load_uri((WEB / "index.html").as_uri())
        self.set_child(self.view)

        # Left button, seen before the page gets it: hold and move = carry her, short click = poke.
        self.held = None
        self.press = Gtk.GestureClick(button=1, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        self.press.connect("pressed", self.on_press)
        self.press.connect("end", lambda *_: self.drop())
        self.press.connect("cancel", lambda *_: self.drop())
        self.add_controller(self.press)

    def on_message(self, _manager, value):
        msg = json.loads(value.to_string())
        self.report.update(msg)
        if "box" in msg:
            self.place(self.pos[Edge.RIGHT], self.pos[Edge.BOTTOM])
        if "box" in msg:
            rect = cairo.RectangleInt(*(int(v) for v in msg["box"]))
            self.get_surface().set_input_region(cairo.Region(rect))

    def on_pointer(self, x, y):
        """Turns a screen position into how far it is from her eyes, -1..1 each way."""
        self.moves += 1
        self.mouse = (x, y)
        if self.held:
            self.carry()
        screen = self.get_display().get_monitors().get_item(0).get_geometry()
        eye_x = screen.width - self.pos[Edge.RIGHT] - WIDTH * .48
        eye_y = screen.height - self.pos[Edge.BOTTOM] - HEIGHT * .62
        far = lambda d, reach: max(-1.0, min(1.0, d / reach))  # noqa: E731
        self.run(f"window.look?.({far(x - eye_x, 750):.3f},{far(eye_y - y, 520):.3f})")

    def on_press(self, gesture, _count, _x, _y):
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        self.grab()

    def grab(self):
        self.held = {"mouse": self.mouse, "pos": dict(self.pos), "moved": False}

    def drop(self):
        held, self.held = self.held, None
        if held and held["moved"]:
            PLACE.write_text(json.dumps([self.pos[Edge.RIGHT], self.pos[Edge.BOTTOM]]))
            self.run("window.carried?.(false)")
            print("put down at", self.pos[Edge.RIGHT], self.pos[Edge.BOTTOM], flush=True)
        elif held:
            self.run("window.tapped?.()")
            print("poked", flush=True)

    def carry(self):
        """Moves her by exactly as much as the mouse has moved over the whole screen since she was picked up."""
        held = self.held
        held["mouse"] = held["mouse"] or self.mouse
        dx, dy = self.mouse[0] - held["mouse"][0], self.mouse[1] - held["mouse"][1]
        if not held["moved"] and abs(dx) + abs(dy) < 6:
            return
        if not held["moved"]:
            held["moved"] = True
            self.run("window.carried?.(true)")
        self.place(held["pos"][Edge.RIGHT] - dx, held["pos"][Edge.BOTTOM] - dy)

    def place(self, right, bottom):
        """Keeps at least her face on the screen."""
        screen = self.get_display().get_monitors().get_item(0).get_geometry()
        self.pos[Edge.RIGHT] = int(max(-WIDTH * .3, min(screen.width - WIDTH * .7, right)))
        self.pos[Edge.BOTTOM] = int(max(-HEIGHT * .35, min(screen.height - HEIGHT, bottom)))
        for edge, margin in self.pos.items():
            Shell.set_margin(self, edge, margin)
        self.run(f"window.lifted?.({str(self.pos[Edge.BOTTOM] > 4).lower()})")

    def run(self, script):
        self.view.evaluate_javascript(script, -1, None, None, None, None)

    def selftest(self, path, loop):
        def saved(view, res):
            view.get_snapshot_finish(res).save_to_png(path)
            image = cairo.ImageSurface.create_from_png(path)
            data, stride = bytes(image.get_data()), image.get_stride()
            x, y, w, h = (int(v) for v in self.report["box"])
            self.report["corner_alpha"] = data[2 * stride + 2 * 4 + 3]
            self.report["body_alpha"] = data[(y + h // 2) * stride + (x + w // 2) * 4 + 3]
            self.report["window"] = [self.get_width(), self.get_height()]
            self.report["mouse_moves"] = self.moves
            # Pick her up, carry her 300 left and 120 up, put her down: she must end exactly there.
            before, kept, real = dict(self.pos), PLACE.read_text() if PLACE.exists() else None, self.mouse
            self.mouse = (1000, 600); self.press.emit("pressed", 1, 200., 200.)
            for step in range(1, 11):
                self.mouse = (1000 - 30 * step, 600 - 12 * step); self.carry()
            self.press.emit("end", None); self.report["carried"] = [self.pos[Edge.RIGHT] - before[Edge.RIGHT], self.pos[Edge.BOTTOM] - before[Edge.BOTTOM]]
            PLACE.write_text(kept) if kept else PLACE.unlink(missing_ok=True)
            print(json.dumps(self.report))
            loop.quit()

        self.view.get_snapshot(
            WebKit.SnapshotRegion.VISIBLE,
            WebKit.SnapshotOptions.TRANSPARENT_BACKGROUND, None, saved)
        return False


def main():
    Gtk.init()
    if not Shell.is_supported():
        sys.exit("This needs a Wayland desktop with layer-shell support (KDE Plasma has it).")
    loop = GLib.MainLoop()
    window = Companion()
    window.connect("close-request", lambda *_: loop.quit())
    window.present()
    mouse = Mouse(window.on_pointer)
    for sig in (2, 15):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, sig, loop.quit)
    if "--selftest" in sys.argv:
        path = sys.argv[sys.argv.index("--selftest") + 1]
        window.report["mouse_script"] = mouse.ok
        GLib.timeout_add(6000, window.selftest, path, loop)
        GLib.timeout_add_seconds(15, loop.quit)
    try:
        loop.run()
    finally:
        mouse.stop()


if __name__ == "__main__":
    main()
