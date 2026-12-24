"""Started again while she is here: she says hi or changes mode, and stays the only one. Run it through desk.sh."""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, "app"); run = os.environ["XDG_RUNTIME_DIR"]      # her own runtime folder, so the real one on the desktop is left alone
os.environ.update(WAYLAND_DISPLAY=f"{run}/{os.environ['WAYLAND_DISPLAY']}", PULSE_SERVER=f"unix:{run}/pulse/native", XDG_RUNTIME_DIR=tempfile.mkdtemp())
sys.argv = ["companion.py"]; import companion as c; from gi.repository import GLib; from pathlib import Path
c.SETTINGS = Path("build/tmp/settings-twice.json"); c.PLACE = Path("build/tmp/place-twice.json"); c.SETTINGS.write_text('{"mode": "half"}')
out, her = {}, []; old = c.Companion.__init__
def init(self, *a, **k): old(self, *a, **k); her.append(self)
c.Companion.__init__ = init
def again(*args): p = subprocess.run([sys.executable, "app/companion.py", *args], capture_output=True, text=True, timeout=5); return [p.returncode, p.stderr.strip().splitlines()[-1]]
def look(name): her[0].view.evaluate_javascript("JSON.stringify(voice_.spoken)", -1, None, None, None, lambda v, q: out.update({name: [her[0].mode, json.loads(v.evaluate_javascript_finish(q).to_string()), her[0].report.get("error")]}))
steps = ((9, lambda: look("before")), (10, lambda: out.update(hi=again())), (13, lambda: look("after hi")), (14, lambda: out.update(head=again("--head"))), (19, lambda: look("after head")),
         (20, lambda: out.update(half=again("--half"))), (26, lambda: look("after half")), (27, lambda: (out.update(made=len(her)), print("{" + json.dumps(out)[1:], flush=True))))
for t, f in steps: GLib.timeout_add_seconds(t, lambda f=f: (f(), False)[1])
c.main()
