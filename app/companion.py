#!/usr/bin/env python3
"""Transparent desktop overlay that hosts the character (KDE Plasma, Wayland).

The page in web/ draws her and reports the box she fills; only that box takes
mouse input, so clicks anywhere else reach the apps underneath.

  companion.py               run her the way she was last (right-click her to switch, or to ask for a move)
  companion.py --half        down to her hips, with arms and hands
  companion.py --head        only her head and shoulders
  companion.py --selftest F  run 4 s, save the page to F (PNG), print checks

Uses GTK4: the GTK3 layer-shell library never paints with gtk3 3.24.52.
"""
import fcntl
import json
import os
import socket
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
SETTINGS = WEB.parent / "settings.json"
# mode: window size, where her eyes are in it (share from the left and from the bottom)
MODES = {"head": ((440, 481), (.48, .62)), "half": ((1074, 770), (.495, .665))}
# Only her own window is see-through. A menu has the class "background" too, so it must never be named by that alone.
LOOK = """
window, window.background { background: none; background-color: transparent; box-shadow: none; }
popover.her-menu, popover.her-menu.background { background: none; opacity: 1; }
popover.her-menu > contents { background: none; background-color: #1d1a20; background-image: none; color: #ffffff; border: 1px solid #6b5a66; border-radius: 14px; padding: 8px; box-shadow: 0 6px 18px rgba(0, 0, 0, .45); opacity: 1; }
popover.her-menu button { background: none; border: none; box-shadow: none; min-height: 34px; padding: 3px 16px; border-radius: 9px; color: #ffffff; opacity: 1; }
popover.her-menu button label { color: #ffffff; font-size: 16px; font-weight: 500; opacity: 1; text-shadow: none; }
popover.her-menu button:hover, popover.her-menu button:focus-visible { background-color: #a83a52; }
popover.her-menu separator { background-color: #5b4d58; min-height: 1px; margin: 6px 8px; }
"""
CATCH, FREE = 340, 110      # carried this high (pixels under her window) she catches hold of the top edge and hangs from it; pulled down this far from it she turns upright again
HUNG = (.505, .467)      # where her eyes are in the window then
HOLD, PULL, TUG = .8, 90, .25      # seconds with the button down before she is really grabbed, or this many pixels of dragging; how far she can be pulled (parts of her window) before she comes along
MOVES = [("Say hi", "greet"), ("Pat her head", "pat"), ("Fold her arms", "fold"), ("Be annoyed", "annoyed")]
Edge = Shell.Edge


def settings():
    try:
        kept = json.loads(SETTINGS.read_text())
        return kept if isinstance(kept, dict) else {}
    except (OSError, ValueError):
        return {}


def remember(**new):
    SETTINGS.write_text(json.dumps({**settings(), **new}))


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
        self.moves, self.mouse, self.hanging = 0, None, False
        try:
            self.pos[Edge.RIGHT], self.pos[Edge.BOTTOM], *new = json.loads(PLACE.read_text())      # where you last put her
            self.hanging = new[1:] == ["top"] and self.wanted_mode() == "half"
            if not new and self.wanted_mode() == "half":
                self.pos[Edge.RIGHT] -= 147                 # saved when her window was narrower
        except (OSError, ValueError):
            pass
        self.mode = self.wanted_mode()
        self.size, self.eyes = MODES[self.mode]
        self.set_default_size(*self.size)

        css = Gtk.CssProvider()
        css.load_from_string(LOOK)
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
        self.view = WebKit.WebView(user_content_manager=content, website_policies=WebKit.WebsitePolicies(autoplay=WebKit.AutoplayPolicy.ALLOW))      # she may speak without being clicked first
        self.view.set_background_color(Gdk.RGBA(0, 0, 0, 0))      # Gdk.RGBA() alone would be solid white
        self.view.get_settings().set_allow_file_access_from_file_urls(True)
        self.view.connect("context-menu", lambda *_: True)
        self.view.load_uri(self.page())
        self.set_child(self.view)

        # Left button, seen before the page gets it: hold and move = carry her, short click = poke.
        self.held = self.dragging = None
        self.press = Gtk.GestureClick(button=1, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        self.press.connect("pressed", self.on_press)
        self.press.connect("end", lambda *_: self.drop())
        self.press.connect("cancel", lambda *_: self.drop())
        self.add_controller(self.press)
        self.menu = None
        ask = Gtk.GestureClick(button=3, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        ask.connect("pressed", self.on_menu)
        self.add_controller(ask)

    @staticmethod
    def wanted_mode():
        for mode in MODES:
            if f"--{mode}" in sys.argv:
                if "--selftest" not in sys.argv:
                    remember(mode=mode)
                return mode
        try:
            mode = settings()["mode"]
            return mode if mode in MODES else "head"
        except (KeyError, TypeError):
            return "head"

    def page(self):
        return (WEB / "index.html").as_uri() + f"?mode={self.mode}" + "&quiet" * bool(settings().get("quiet"))

    def hush(self, on):
        """Her voice off or on again. She remembers it."""
        remember(quiet=on)
        self.run(f"window.mute?.({str(on).lower()})")

    def on_menu(self, gesture, _count, x, y):
        """Right click: switch between the two modes, ask for a move, or send her away."""
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

        def line(label, act):
            button = Gtk.Button(label=label, has_frame=False)
            button.get_child().set_xalign(0)
            button.connect("clicked", lambda *_: (self.menu.popdown(), act()))
            box.append(button)

        other = "head" if self.mode == "half" else "half"
        line("Only head and shoulders" if other == "head" else "Down to her hips", lambda: self.switch(other))
        box.append(Gtk.Separator())
        for label, move in MOVES if self.mode == "half" else [("Pat her head", "pat"), ("Be annoyed", "annoyed")]:
            line(label, lambda move=move: self.run(f"window.play?.('{move}')"))
        box.append(Gtk.Separator())
        quiet = bool(settings().get("quiet"))
        line("Let her talk" if quiet else "Mute her voice", lambda: self.hush(not quiet))
        line("Goodbye", self.close)
        if self.menu:
            self.menu.unparent()
        self.menu = Gtk.Popover(child=box, has_arrow=False)
        self.menu.add_css_class("her-menu")
        self.menu.set_parent(self)
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = int(x), int(y), 1, 1
        self.menu.set_pointing_to(rect)
        self.menu.popup()

    def called(self, mode):
        """She was started a second time: she shows herself, in the mode that was asked for."""
        if mode in ("head", "half") and mode != self.mode:
            self.switch(mode)
        else:
            self.run("window.play?.('greet')")

    def switch(self, mode):
        """The other mode, with her eyes staying where they are on the screen."""
        (w0, h0), (ex0, ey0) = self.size, self.eyes
        if self.hanging:
            self.hanging, ey0 = False, HUNG[1]
        self.mode, (self.size, self.eyes) = mode, MODES[mode]
        (w, h), (ex, ey) = self.size, self.eyes
        right, bottom = self.pos[Edge.RIGHT] + w0 * (1 - ex0) - w * (1 - ex), self.pos[Edge.BOTTOM] + h0 * ey0 - h * ey
        self.set_default_size(w, h)
        self.queue_resize()
        self.place(right, 0 if self.pos[Edge.BOTTOM] <= 4 else bottom)
        remember(mode=mode)
        self.view.load_uri(self.page())

    def on_message(self, _manager, value):
        msg = json.loads(value.to_string())
        self.report.update(msg)
        if msg.get("webgl") and self.hanging:
            self.run("window.hang?.(true, true)")          # she was hanging when she left: so she still does
        if "box" in msg:
            self.place(self.pos[Edge.RIGHT], self.pos[Edge.BOTTOM])
        if "box" in msg:
            boxes = msg["box"] if isinstance(msg["box"][0], list) else [msg["box"]]
            self.get_surface().set_input_region(cairo.Region([cairo.RectangleInt(*(int(v) for v in b)) for b in boxes]))

    def on_pointer(self, x, y):
        """Tells her how many pixels right of and above her eyes the mouse is."""
        self.moves += 1
        self.mouse = (x, y)
        if self.held:
            self.carry()
        screen = self.get_display().get_monitors().get_item(0).get_geometry()
        eyes = HUNG if self.hanging else self.eyes
        eye_x = screen.width - self.pos[Edge.RIGHT] - self.size[0] * (1 - eyes[0])
        eye_y = screen.height - self.pos[Edge.BOTTOM] - self.size[1] * eyes[1]
        self.run(f"window.look?.({x - eye_x:.0f},{eye_y - y:.0f})")

    def on_press(self, gesture, _count, x, y):
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        self.grab(x, y)

    def grab(self, x=0, y=0):
        """A click pokes her. Keep the button down for HOLD seconds, or drag, and the spot under the mouse is yours: she is pulled by it."""
        self.held = held = {"mouse": self.mouse, "pos": dict(self.pos), "tug": False, "at": (x, y)}
        GLib.timeout_add(int(HOLD * 1000), lambda: (self.take_hold(held), False)[1])

    def take_hold(self, held):
        """Holds the spot that was pressed, not where the mouse has got to since: a hand never keeps still."""
        if self.held is not held or held["tug"]:
            return
        held["tug"] = True
        self.view.set_cursor_from_name("grabbing")
        x, y = held["at"]
        self.run(f"window.grabbed?.({x / self.size[0]:.4f},{y / self.size[1]:.4f})")
        print("took hold of her at", int(x), int(y), flush=True)
        held["goal"] = held["now"] = (held["pos"][Edge.RIGHT], held["pos"][Edge.BOTTOM])
        held["time"] = None
        self.dragging = held
        self.add_tick_callback(self.follow, held)
        self.carry()

    def follow(self, _widget, clock, held):
        """Every frame of a pull: her window comes after the hand with some weight, and she is pulled by what is left between them."""
        if self.dragging is not held:
            return False
        now, before = clock.get_frame_time() / 1e6, held["time"]
        held["time"] = now
        share = 1 - 2.718281828 ** (-13 * min(now - before, .05)) if before else 0
        old = self.pos[Edge.RIGHT], self.pos[Edge.BOTTOM]
        held["now"] = tuple(n + (g - n) * share for n, g in zip(held["now"], held["goal"]))
        if tuple(int(v) for v in held["now"]) != old:
            self.place(*held["now"])
            right, up = self.pos[Edge.RIGHT] - old[0], self.pos[Edge.BOTTOM] - old[1]
            if right or up:
                self.run(f"window.dragged?.({-right},{-up})")
        if self.held is held:
            dx, dy = self.mouse[0] - held["mouse"][0], self.mouse[1] - held["mouse"][1]
            dx, dy = dx + self.pos[Edge.RIGHT] - held["pos"][Edge.RIGHT], dy + self.pos[Edge.BOTTOM] - held["pos"][Edge.BOTTOM]
            self.run(f"window.tugged?.({dx / self.size[1]:.4f},{dy / self.size[1]:.4f})")
        elif max(abs(g - n) for g, n in zip(held["goal"], held["now"])) < 1.5:      # let go: she comes to rest softly
            self.dragging = None
            self.place(*(round(v) for v in held["goal"]))
            self.keep()
            return False
        return True

    def drop(self):
        held, self.held = self.held, None
        if held and held["tug"]:
            if self.hanging:                                  # she never let go of the edge: back up to it
                held["goal"] = held["goal"][0], self.top()
            self.view.set_cursor_from_name("default")
            self.run("window.letgo?.()")
            print("let go", flush=True)
        elif held and self.away(held) < 12:
            self.run("window.tapped?.()")
            print("poked", flush=True)

    def keep(self):
        PLACE.write_text(json.dumps([self.pos[Edge.RIGHT], self.pos[Edge.BOTTOM], self.size[0]] + ["top"] * self.hanging))

    def away(self, held):
        """How far the mouse is from where it was pressed."""
        if not self.mouse or not held["mouse"]:
            return 0
        return ((self.mouse[0] - held["mouse"][0]) ** 2 + (self.mouse[1] - held["mouse"][1]) ** 2) ** .5

    def carry(self):
        """The mouse moved with the button down. She holds against it; pulled further than she can stretch, she is dragged along."""
        held = self.held
        held["mouse"] = held["mouse"] or self.mouse
        if not self.mouse:
            return
        far, limit = self.away(held), self.size[1] * TUG
        if not held["tug"]:
            if far > PULL:
                self.take_hold(held)
            return
        dx, dy = self.mouse[0] - held["mouse"][0], self.mouse[1] - held["mouse"][1]
        over = max(0, 1 - limit / far) if far else 0
        held["goal"] = held["pos"][Edge.RIGHT] - dx * over, held["pos"][Edge.BOTTOM] - dy * over
        if self.mode == "half" and (held["goal"][1] < self.top() - FREE if self.hanging else held["goal"][1] > CATCH or self.mouse[1] < 60 and dy < -200):
            self.turn(held, not self.hanging)

    def top(self):
        """Her window's place when it touches the top of the screen."""
        return self.get_display().get_monitors().get_item(0).get_geometry().height - self.size[1]

    def turn(self, held, over):
        """She slips out of the hand: up at the edge she catches hold and hangs head down, further down she turns upright again."""
        self.held, self.hanging = None, over
        self.view.set_cursor_from_name("default")
        self.run(f"window.letgo?.(); window.hang?.({str(over).lower()})")
        held["goal"] = held["goal"][0], self.top() if over else min(held["goal"][1], self.top() - 60)      # follow() takes her there
        print("hangs from the top" if over else "upright again", flush=True)

    def place(self, right, bottom):
        """Keeps at least her face on the screen."""
        screen = self.get_display().get_monitors().get_item(0).get_geometry()
        side = self.size[0] * (1 - self.eyes[0]), self.size[0] * self.eyes[0]      # from her eyes to the window's edges
        self.pos[Edge.RIGHT] = int(max(155 - side[0], min(screen.width - 155 - side[1], right)))
        self.pos[Edge.BOTTOM] = int(max(-self.size[1] * .35, min(self.top() if self.mode == "head" else CATCH, bottom)))
        for edge, margin in self.pos.items():
            Shell.set_margin(self, edge, margin)
        self.run(f"window.lifted?.({str(self.pos[Edge.BOTTOM] < self.top() - 4 if self.hanging else self.pos[Edge.BOTTOM] > 4).lower()})")

    def run(self, script):
        self.view.evaluate_javascript(script, -1, None, None, None, None)

    def selftest(self, path, loop):
        def saved(view, res):
            view.get_snapshot_finish(res).save_to_png(path)
            image = cairo.ImageSurface.create_from_png(path)
            data, stride = bytes(image.get_data()), image.get_stride()
            x, y, w, h = (int(v) for v in (self.report["box"][0] if isinstance(self.report["box"][0], list) else self.report["box"]))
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


def only_one():
    """There is only one of her. Started again, this start tells the one who is here already, and ends.

    Not with signals: WebKit uses those itself. Keep the returned lock and door open.
    """
    here = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
    lock, door = open(here / "desktop-companion.lock", "a"), socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        try:
            door.sendto(b"head" if "--head" in sys.argv else b"half" if "--half" in sys.argv else b"hi", str(here / "desktop-companion.door"))
        except OSError:
            pass
        print("She is here already.")
        sys.exit(0)
    (here / "desktop-companion.door").unlink(missing_ok=True)
    door.bind(str(here / "desktop-companion.door"))
    return lock, door


def main():
    alone = None if "--selftest" in sys.argv else only_one()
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
    if alone:
        GLib.io_add_watch(alone[1].fileno(), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN, lambda *_: (window.called(alone[1].recv(16).decode()), True)[1])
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
