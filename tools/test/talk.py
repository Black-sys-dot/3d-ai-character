"""Does the sound really come, and do her lips go with it? The real app speaks into a sink nobody hears; what comes out there is compared with her mouth.
WAIT=50 CUT=3000 desk.sh half x "tools/test/talk.py half hi2 down1 idle1" """
import sys, json, time, threading, subprocess; sys.path.insert(0, "app"); mode, names = sys.argv[1], sys.argv[2:]; sys.argv = ["companion.py"]
import numpy as np, companion as c; from gi.repository import GLib, Gtk; from pathlib import Path
c.SETTINGS = Path("build/tmp/settings-talk.json"); c.PLACE = Path("build/tmp/place-talk.json"); c.SETTINGS.write_text(json.dumps({"mode": mode})); c.PLACE.unlink(missing_ok=True)
Gtk.init(); loop = GLib.MainLoop(); w = c.Companion(); w.present(); out, heard, R = {}, [], 16000
ear = subprocess.Popen(["parec", "-d", f"her-test-{mode}.monitor", "--format=float32le", f"--rate={R}", "--channels=1", "--latency-msec=8", "--process-time-msec=4"], stdout=subprocess.PIPE)
def listen():
    while (b := ear.stdout.read1(4096)): heard.append((time.time(), b))
threading.Thread(target=listen, daemon=True).start()
def later(ms, f): GLib.timeout_add(ms, lambda: (f(), False)[1])
later(3500, lambda: w.run("window.V = window.her?.voice ?? voice_; V.log = []; { const s = V.step.bind(V); V.step = dt => { s(dt); V.log.push([Date.now(), +V.open.toFixed(3), V.now?.name ?? null]); }; }"))
later(4500, lambda: out.update(sinks=[l.split("\t")[1] for l in subprocess.run(["pactl", "list", "short", "sink-inputs"], capture_output=True, text=True).stdout.splitlines()]))
for i, n in enumerate(names): later(7000 + 4500 * i, lambda n=n: w.run(f"V.say('{n}')"))
def done():
    def got(v, r):
        log = json.loads(v.evaluate_javascript_finish(r).to_string()); ear.kill(); t0 = heard[0][0]; n = max(1, int((heard[-1][0] - t0) * R) + R); x = np.zeros(n + 8192, np.float32); end = None
        for t, b in heard:                                      # chunks follow each other without gaps; the arrival time only counts after a pause
            a = np.frombuffer(b, np.float32); i = max(0, int((t - t0) * R) - len(a)); i = end if end is not None and abs(i - end) < R * .06 else i; x[i:i + len(a)] = a[:len(x) - i]; end = i + len(a)
        T = np.array([l[0] / 1000 - t0 for l in log]); O = np.array([l[1] for l in log]); out["peak"] = float(np.abs(x).max().round(3)); out["fps"] = w.report.get("fps"); out["error"] = w.report.get("error")
        for n in names:
            on = [i for i, l in enumerate(log) if l[2] == n];
            if not on: out[n] = "not said"; continue
            t = np.arange(T[on[0]] - .3, T[on[-1]] + .3, .01); o = np.interp(t, T, O); best = []
            for lag in np.arange(-.25, .2501, .01):             # + : the lips come later than the sound
                e = np.array([np.sqrt((x[max(0, int((u - lag - .012) * R)):int((u - lag + .012) * R)] ** 2).mean()) if (u - lag - .012) * R > 0 else 0 for u in t]); best.append((np.corrcoef(np.convolve(e, np.ones(7) / 7, "same"), o)[0, 1], round(float(lag), 2)))
            k, lag = max(best); out[n] = dict(match=round(float(k), 2), lips_late_ms=round(lag * 1000), mouth=round(float(o.max()), 2), long=round(float(T[on[-1]] - T[on[0]]), 2))
        print("{" + json.dumps(out)[1:], flush=True); loop.quit()
    w.view.evaluate_javascript("JSON.stringify(V.log)", -1, None, None, None, got)
later(7000 + 4500 * len(names), done); loop.run(); ear.kill()
