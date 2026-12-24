"""Opens the right-click menu, plays a move and switches modes there and back; run it through desk.sh."""
import sys, json; sys.path.insert(0, "app"); sys.argv = ["companion.py", "--selftest", "x", "--half"]
import companion as c; from gi.repository import GLib, Gtk
from pathlib import Path; c.SETTINGS = Path("build/tmp/settings-test.json"); c.PLACE = Path("build/tmp/place-test.json"); sys.argv = ["companion.py"]; c.SETTINGS.write_text('{"mode": "half"}')
Gtk.init(); loop = GLib.MainLoop(); w = c.Companion(); w.present(); out = {"mode": w.mode}
class G:
    def set_state(self, *_): pass
def buttons(p):
    b = p.get_child().get_first_child()
    while b:
        if isinstance(b, Gtk.Button): yield b
        b = b.get_next_sibling()
def press(label): w.on_menu(G(), 1, 300, 300); [b for b in buttons(w.menu) if b.get_label() == label][0].emit("clicked")
def said(name): w.view.evaluate_javascript("JSON.stringify([voice_.spoken, voice_.muted, voice_.ready])", -1, None, None, None, lambda v, q: out.update({name: json.loads(v.evaluate_javascript_finish(q).to_string())}))
eyes = lambda: (w.pos[c.Edge.RIGHT] + w.size[0] * (1 - w.eyes[0]), w.pos[c.Edge.BOTTOM] + w.size[1] * w.eyes[1])
def one(): w.place(200, 100); out["eyes0"] = eyes(); w.on_menu(G(), 1, 300, 300); return False
def two(): out["open"] = [w.menu.get_mapped(), w.menu.get_width(), w.menu.get_height()]; out["lines"] = [b.get_label() for b in buttons(w.menu)]; list(buttons(w.menu))[2].emit("clicked"); return False
def three(): out["after move"] = w.report.get("error", "ok"); out["fps half"] = [w.report.get("fps"), w.report.get("ms")]; said("said"); press("Mute her voice"); w.on_menu(G(), 1, 300, 300); list(buttons(w.menu))[0].emit("clicked"); w.report.pop("fps", None); return False
def four(): out.update(mode2=w.mode, eyes1=eyes(), size=[w.get_width(), w.get_height()], fps=w.report.get("fps"), ms=w.report.get("ms"), saved=c.SETTINGS.read_text(), error=w.report.get("error")); w.on_menu(G(), 1, 200, 200); out["lines2"] = [b.get_label() for b in buttons(w.menu)]; list(buttons(w.menu))[0].emit("clicked"); return False
def four_(): said("said muted"); press("Let her talk"); w.run("window.play('greet')"); GLib.timeout_add(1500, lambda: (said("said again"), False)[1]); return False
def five(): out.update(mode3=w.mode, eyes2=eyes(), size3=[w.get_width(), w.get_height()], fps3=w.report.get("fps"), error3=w.report.get("error")); print("{" + json.dumps(out)[1:], flush=True); loop.quit(); return False
for t, f in ((4, one), (5, two), (8, three), (12, four), (16, four_), (19, five)): GLib.timeout_add_seconds(t, f)
loop.run()
