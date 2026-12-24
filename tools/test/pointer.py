# the real app on the hidden desktop: does a mouse position reach her as the right angle, and does she glance at it
import json, sys, importlib.util, math
from pathlib import Path
s = importlib.util.spec_from_file_location("companion", Path("app/companion.py").resolve()); c = importlib.util.module_from_spec(s); s.loader.exec_module(c)
from gi.repository import GLib, Gtk
Gtk.init(); loop = GLib.MainLoop(); w = c.Companion(); w.present(); n = [0]
def move():
    n[0] += 1; w.on_pointer(int(600 + 400 * math.sin(n[0] * .05)), 500); return n[0] < 1100
def done(v, r):
    print(json.dumps({"look": json.loads(v.evaluate_javascript_finish(r).to_string())})); loop.quit()
GLib.timeout_add(4000, lambda: GLib.timeout_add(12, move) and False)
GLib.timeout_add(6500, lambda: w.run("window.L=[];setInterval(()=>{const m=her.motion;L.push([m.follows?1:0,+m.s.aimX.x.toFixed(2),+(m.pointer?.[0]??0).toFixed(2)])},200)"))
GLib.timeout_add(17500, lambda: w.view.evaluate_javascript("JSON.stringify(L)", -1, None, None, None, done))
loop.run()
