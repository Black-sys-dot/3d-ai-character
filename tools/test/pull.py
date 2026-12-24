"""The real app: hover, click, press and hold, pull, let go, press and drag; run it through desk.sh: desk.sh half x "tools/test/pull.py half"."""
import sys, json, math; sys.path.insert(0, "app"); mode = sys.argv[1]
import companion as c; from gi.repository import GLib, Gtk
from pathlib import Path; c.SETTINGS = Path("build/tmp/settings-test.json"); c.PLACE = Path("build/tmp/place-test.json"); sys.argv = ["companion.py"]; c.SETTINGS.write_text(json.dumps({"mode": mode}))
class G:
    def set_state(self, *_): pass
Gtk.init(); loop = GLib.MainLoop(); w = c.Companion(); w.present(); out = {"mode": w.mode}; steps = []
W, H = w.size; ask = "JSON.stringify((t => ({ held: t.held, kind: t.kind ?? 'head', x: t.x.map(v => +v.toFixed(3)), k: +t.k.toFixed(2) }))((window.her ?? window.holding).tug))"
def note(name): return lambda: w.view.evaluate_javascript(ask, -1, None, None, None, lambda v, r: out.update({name: [json.loads(v.evaluate_javascript_finish(r).to_string()), dict(fps=w.report.get("fps"), ms=w.report.get("ms"))]}))
def go(x, y):
    s = w.get_display().get_monitors().get_item(0).get_geometry(); return s.width - at0[0] - W + x, s.height - at0[1] - H + y
at0 = [0, 0]
def base(): w.place(400, 100); at0[:] = [w.pos[c.Edge.RIGHT], w.pos[c.Edge.BOTTOM]]
def hover(x, y): return lambda: w.on_pointer(*go(x * W, y * H))
def press(x, y): return lambda: (w.on_pointer(*go(x * W, y * H)), w.on_press(G(), 1, x * W, y * H))
def slide(x, y, dx, dy, time=.3):
    def f():
        n = [0]; N = int(time * 60)
        def tick(): n[0] += 1; u = n[0] / N; w.on_pointer(*go((x + dx * u) * W, (y + dy * u) * H)); return n[0] < N
        GLib.timeout_add(16, tick)
    return f
t = 5.0
def at(d, f):
    global t; t += d; GLib.timeout_add(int(t * 1000), lambda: (f(), False)[1])
def snap(name): return lambda: w.view.get_snapshot(c.WebKit.SnapshotRegion.VISIBLE, c.WebKit.SnapshotOptions.TRANSPARENT_BACKGROUND, None, lambda v, r: v.get_snapshot_finish(r).save_to_png(f"build/tmp/pull-{mode}-{name}.png"))
def pos(name): return lambda: out.update({name: [w.pos[c.Edge.RIGHT], w.pos[c.Edge.BOTTOM]]})
spots = [("braid", .40, .70), ("top", .55, .72), ("arm", .77, .86), ("hair", .60, .33)] if mode == "half" else [("face", .5, .5), ("hair", .75, .4)]
at(0, base); at(.1, hover(.4, .3)); at(.1, slide(.4, .3, .1, .4)); at(.5, note("hovering"))
at(.2, press(.5, .5)); at(.3, note("pressed .3 s")); at(.05, w.drop)
for n, x, y in spots: at(1.2, press(x, y)); at(1.15, slide(x, y, *((.12, .02) if mode == 'half' else (.20, .06)))); at(.9, note(n + " pulled")); at(.05, snap(n)); at(.1, w.drop); at(1.6, note(n + " after"))
at(.2, pos("before drag")); at(.1, press(.5, .6)); at(.1, slide(.5, .6, .2, -.1)); at(.6, pos("dragged")); at(.1, w.drop); at(.3, note("after drag"))
at(.1, base); at(.1, press(spots[0][1], spots[0][2])); at(1.15, slide(spots[0][1], spots[0][2], -.6, 0, .6)); at(1, pos("pulled far")); at(.1, note("far")); at(.1, w.drop)
at(.6, lambda: (out.update(error=w.report.get("error")), print("{" + json.dumps(out)[1:], flush=True), loop.quit()))
loop.run()
