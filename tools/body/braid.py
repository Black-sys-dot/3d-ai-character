"""Her long braid for the half-body mode: from the knot behind her head over her shoulder and down her chest to a metal ring, then a loose tail.
Woven by tools/strands.py like the short one, with the same start. Every point also knows how far along the braid it lies, so body.js can let the braid hang as a soft rope.

  braid.py LINE.json OUT.npz [IN_CACHE]     (run on Modal by braid_modal.py; LINE.json comes from braid_line.py)"""
import io, json, pickle, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2] if len(Path(__file__).resolve().parents) > 2 else Path("/work"); sys.path.insert(0, str(ROOT / "tools"))
import build, strands
from strands import unit, smooth, tone, wave


def jpg(img, wide=8192, tall=4096):
    img = img.convert("RGB"); s = min(1, wide / img.width, tall / img.height); img = img if s == 1 else img.resize((round(img.width * s), round(img.height * s)), 1); o = io.BytesIO(); img.save(o, "WEBP", quality=90, method=4); return np.frombuffer(o.getvalue(), np.uint8)


def tail(weave, line, face, colours, seed=5, locks=26, n=90):
    """Below the ring her hair opens into a loose brush: soft tapering locks and single hairs, longest in the middle."""
    g = np.random.default_rng(seed); p, half, s = strands.even(line, n); k = np.linspace(0, 1, n); t = unit(np.gradient(p, axis=0)); b = unit(np.asarray(face, float) - t * (t @ np.asarray(face, float))[:, None]); a = np.cross(t, b); P, O, K, W = [], [], [], []
    def hairs(count, spread, width, bright):
        th = g.uniform(-np.pi, np.pi, count); r = np.sqrt(g.random(count)) * spread; end = (1 - .42 * r ** 1.3 * g.uniform(.5, 1.25, count)).clip(.35, 1.0); at = k[None] * end[:, None]; bend_ = .10 * wave(g, count, n, 24) * smooth(.05, .5, k)[None]
        def on(q): return np.stack([np.interp(at, k, q[:, i]) for i in range(3)], -1)
        h_ = np.interp(at, k, half); x = np.sin(th)[:, None] * r[:, None] + bend_; z = np.cos(th)[:, None] * r[:, None] * .72 + .07 * wave(g, count, n, 24) * smooth(.05, .5, k)[None]; path = on(p) + on(a) * (x * h_)[..., None] + on(b) * (z * h_)[..., None]
        front = np.cos(th)[:, None] * r[:, None]; P.append(path); O.append(unit(on(b) * (.55 + z)[..., None] + on(a) * x[..., None] + .15 * g.normal(size=(count, 1, 3)))); K.append(tone(colours, .40 + .20 * front - .10 * np.abs(x) + .15 * np.exp(-((at - .30) / .16) ** 2) - .16 * smooth(.10, .0, at) + .10 * g.normal(size=(count, 1)).clip(-1.6, 1.8) + bright)); W.append(g.uniform(*width, count))
    hairs(900, .95, (.0022, .0040), -.02); hairs(1500, 1.05, (.0006, .0012), .05); hairs(90, 1.35, (.0004, .0007), .0)
    return strands.ribbons(np.concatenate(P), np.concatenate(O), np.concatenate(W), np.concatenate(K), tip=.12, root=.8, threads=.12)


def main(line, out, cache):
    keep = pickle.loads((Path(cache) / "back.pickle").read_bytes()); low = [tuple(p) for p in np.load(Path(cache) / "low.npy")]; made = json.loads(Path(line).read_text())
    short = strands.Weave(build.WAY + low, build.FACE, level=1176); way = build.WAY[:made["same"]] + [tuple(p) for p in made["way"]]; n = 420
    # the long one starts exactly like the short one, so the locks from her head still run into it: same turn of the weave at the start
    face = build.FACE[:made["same"]] + [tuple(f) for f in made["face"]]; old = strands.even; long = strands.Weave(way, face, level=1176, n=n)
    want, have = short.body[0][0][0], long.body[0][0][0]; shift = (want - have) / 1.
    class Same(strands.Weave): pass
    long = weave_with(way, face, n, short); plait, hairs = strands.plait(long, keep["colours"], keep["real"], inner=13); loose = tail(long, made["tail"], made["face"][-1], keep["colours"]); store = {}
    for name, (v, f, uv, img) in (("plait", plait), ("hairs", hairs), ("tail", loose)): store.update({name + "_v": v.astype("f4"), name + "_f": f.astype("u4"), name + "_uv": uv.astype("f4"), name + "_img": jpg(img)}); print(name, len(v), len(f), img.size, len(store[name + "_img"]) // 1000, "KB")
    np.savez(out, **store, line=np.c_[long.p, long.half, long.s]); print("length", long.s[-1])


def weave_with(way, face, n, short):
    """A weave along another way whose sections start where those of `short` start."""
    w = strands.Weave(way, face, level=1176, n=n); turn = short.body[0][0][0] - w.body[0][0][0]; rise = .20 + .80 * smooth(.022, .108, w.s); p, half, a, b = w.p, w.half, w.a, w.b; body = []
    for k in range(3):
        x = w.body[k][0] + turn; mid = p + a * (.50 * half * rise * np.sin(x))[:, None] + b * (.28 * half * rise * np.sin(2 * x))[:, None]; T = unit(np.gradient(mid, axis=0)); B = unit(b - T * np.sum(b * T, 1, keepdims=True)); A = np.cross(T, B); full = (1 + .10 * np.cos(2 * x - .5)) * rise; body.append((x, mid, A, B, half * .58 * full, half * .48 * full))
    w.body = body; return w


if __name__ == "__main__": main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "build")
