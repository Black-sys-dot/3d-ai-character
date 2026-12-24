"""The real app with a real (test) mouse through KWin and GTK, with a hand that trembles: hold and pull, drag at once, click, stroke her for long.
sh tools/test/mouse/build.sh; WAIT=50 desk.sh half x "tools/test/real.py half\""""
import sys, json, math, random, subprocess; sys.path.insert(0, "app"); mode = sys.argv[1]; argv_ = list(sys.argv)
import companion as c; from gi.repository import GLib, Gtk
from pathlib import Path; c.SETTINGS = Path("build/tmp/settings-test.json"); c.PLACE = Path("build/tmp/place-test.json"); sys.argv = ["companion.py"]; c.SETTINGS.write_text(json.dumps({"mode": mode})); c.PLACE.unlink(missing_ok=True)
Gtk.init(); loop = GLib.MainLoop(); w = c.Companion(); w.present(); follow = c.Mouse(w.on_pointer); hand = subprocess.Popen(["build/tmp/mouse"], stdin=subprocess.PIPE, text=True); random.seed(4)
W, H = w.size; out = {"mouse": follow.ok}; at = [900., 300.]; t = [5000]
def tell(s): hand.stdin.write(s + "\n"); hand.stdin.flush()
def later(ms, f): t[0] += ms; GLib.timeout_add(t[0], lambda: (f(), False)[1])
def move(x, y): at[:] = [x, y]; tell(f"m {x:.1f} {y:.1f}")
def spot(u, v): return 1920 - w.pos[c.Edge.RIGHT] - W + (u + 1.30) / 2.63 * W, 1080 - w.pos[c.Edge.BOTTOM] - H + (.74 - v) / 1.885 * H      # her units (half mode)
if mode == "head": spot = lambda u, v: (1920 - w.pos[c.Edge.RIGHT] - W + (.48 + u) * W, 1080 - w.pos[c.Edge.BOTTOM] - H + (.40 - v) * H)
def path(ms, f):      # f(0..1) -> position, 60 times a second
    n = ms // 16; start = t[0]
    for i in range(1, n + 1): GLib.timeout_add(start + i * 16, lambda i=i: (move(*f(i / n)), False)[1])
    t[0] += n * 16
ask = "(() => { const T = (window.her ?? window.holding), g = T.tug, m = T.motion ?? g.motion, s = m.s, B = window.her?.body; return JSON.stringify({ held: g.held, kind: g.kind ?? 'head', pull: g.x.map(v => +v.toFixed(2)), smile: +s.smile.x.toFixed(2), frown: +s.frown.x.toFixed(2), hand: window.her ? +window.her.pet.on.toFixed(2) : null, act: m.action?.name ?? null, said: voice_.spoken.join(" "), wristR: B ? B.rig.spot('wrist.R', B.rig.at[B.rig.i['wrist.R']]).map(v => +v.toFixed(2)) : null }) })()"
def note(name): later(1, lambda: w.view.evaluate_javascript(ask, -1, None, None, None, lambda v, r: out.setdefault(name, []).append(json.loads(v.evaluate_javascript_finish(r).to_string()))))
def snap(name): later(1, lambda: w.view.get_snapshot(c.WebKit.SnapshotRegion.VISIBLE, c.WebKit.SnapshotOptions.TRANSPARENT_BACKGROUND, None, lambda v, r: v.get_snapshot_finish(r).save_to_png(f"build/tmp/real-{mode}-{name}.png")))
later(0, lambda: w.place(300, 60)); base = [0, 0]
def go(u, v, ms=250): later(1, lambda: base.__setitem__(slice(None), spot(u, v))); a = [None]; path(ms, lambda k: (a.__setitem__(0, a[0] or tuple(at)), (a[0][0] + (base[0] - a[0][0]) * k, a[0][1] + (base[1] - a[0][1]) * k))[1])
shiver = lambda: (random.uniform(-9, 9), random.uniform(-9, 9))
def pull(name, u, v, dx, dy, wait):
    go(u, v); later(60, lambda: tell("d")); path(wait, lambda k: (lambda s: (base[0] + s[0] + 14 * k, base[1] + s[1]))(shiver())) if wait else None
    path(350, lambda k: (base[0] + dx * k, base[1] + dy * k)); later(700, lambda: None); note(name); snap(name); later(150, lambda: tell("u")); later(1500, lambda: None); note(name + " after")
if "hang" in argv_:      # carried up to the top edge she hangs from it; pull and pat her there, then pull her down again
    stand = spot
    def up(u, v):
        if not w.hanging: return stand(u, v)
        x, y = (u + 1.30) / 2.63, (.74 - v) / 1.885
        return 1920 - w.pos[c.Edge.RIGHT] - W + (1 - x) * W, 1080 - w.pos[c.Edge.BOTTOM] - H + (1 - y - .25 / 1.885) * H      # where a spot of her is while she hangs
    where = lambda name: later(1, lambda: out.setdefault(name, []).append([w.hanging, w.pos[c.Edge.RIGHT], w.pos[c.Edge.BOTTOM]]))
    go(.1, -.6); later(60, lambda: tell("d")); path(900, lambda k: (base[0] + 40 * k, base[1] - 540 * k)); later(250, lambda: None); snap("hang-turning"); later(500, lambda: tell("u")); later(2500, lambda: None); where("caught"); note("hanging"); snap("hang"); spot = up
    go(-.30, .30); later(60, lambda: tell("d")); path(900, lambda k: (lambda s: (base[0] + s[0], base[1] + s[1]))(shiver())); path(350, lambda k: (base[0] + 150 * k, base[1] - 60 * k)); later(600, lambda: None); note("pulled"); snap("hang-pull"); later(150, lambda: tell("u")); later(1600, lambda: None); where("still up")
    go(.0, .36); path(4000, lambda k: (base[0] + 75 * math.sin(k * 21), base[1] + 5 * math.sin(k * 18))); note("patting"); snap("hang-pat"); go(1.0, -.2, 600); later(2600, lambda: None); later(1, lambda: w.run("window.play('greet')")); later(1100, lambda: None); snap("hang-hi"); later(1800, lambda: None)
    go(.05, -.55); later(60, lambda: tell("d")); path(700, lambda k: (base[0], base[1] + 380 * k)); later(500, lambda: tell("u")); later(2600, lambda: None); where("down"); snap("hang-over"); note("upright")
    later(300, lambda: (out.update(error=w.report.get("error"), fps=w.report.get("fps"), ms=w.report.get("ms"), saved=c.PLACE.read_text()), print("{" + json.dumps(out)[1:], flush=True), follow.stop(), loop.quit())); loop.run(); sys.exit()
if mode == "half": S = [("braid", -.24, -.45, -170, 20, 1000), ("top", .12, -.62, 160, 40, 1000), ("arm at once", .55, -.90, 170, -90, 0)] if "far" not in argv_ else [("braid", -.24, -.45, -170, 20, 1000), ("far", .1, -.6, -500, -100, 0)]
else: S = [("face", .02, -.05, 90, 20, 1000)]
for s in S: pull(*s)
if "far" in argv_: go(.1, -.6); later(50, lambda: tell("d")); later(120, lambda: tell("u")); later(500, lambda: None); note("clicked")
later(100, lambda: out.update(before=dict(right=w.pos[c.Edge.RIGHT], bottom=w.pos[c.Edge.BOTTOM])))
top = (.0, .33) if mode == "half" else (.02, .28); go(*top); LONG = 2500 if "far" in argv_ else 9000; path(LONG, lambda k: (base[0] + 75 * math.sin(k * 9 * 5.2), base[1] + 5 * math.sin(k * 40)))
end = t[0]
for ms in range(1500, LONG + 1, 1500): t[0] = end - LONG + ms; note("patting")
t[0] = end - 1000; snap("patting"); t[0] = end + 3200; note("patting over")
later(300, lambda: (out.update(error=w.report.get("error"), fps=w.report.get("fps"), ms=w.report.get("ms"), end=dict(right=w.pos[c.Edge.RIGHT], bottom=w.pos[c.Edge.BOTTOM])), print("{" + json.dumps(out)[1:], flush=True), follow.stop(), loop.quit()))
loop.run()
