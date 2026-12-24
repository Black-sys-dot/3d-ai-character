"""Where her long braid lies: over the shoulder as before, then hanging down over the top as in half-body.webp. Writes build/braid-line.json for braid.py."""
import json, pickle, sys
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import ConvexHull, cKDTree
from shape import normals
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
WAY = [(-.045, -.045, -.100, .042), (-.084, -.092, -.126, .050), (-.124, -.147, -.126, .053), (-.158, -.189, -.096, .054), (-.174, -.213, -.042, .054), (-.170, -.230, .014, .053), (-.162, -.242, .062, .053)]; SAME = 5
Y, X, HALF = np.array([(-.230, -.166, .053), (-.30, -.166, .053), (-.40, -.168, .051), (-.50, -.172, .048), (-.60, -.175, .042), (-.66, -.176, .034), (-.690, -.176, .024)]).T
RING = -.700; TAIL = [(-.712, .022), (-.745, .031), (-.80, .040), (-.86, .042), (-.92, .034), (-.97, .022), (-1.005, .010)]

g = pickle.load(open("build/top-pattern.pickle", "rb")); drape = np.fromfile("build/top-draped.f32", "<f4").reshape(-1, 3).astype(float); skin = g["skin"]
cloud = np.concatenate([drape, skin[(skin[:, 1] > -.46)]])
def front(x, y, r=.030):                                   # how far forward her body and top reach around this spot
    m = (np.abs(cloud[:, 0] - x) < r) & (np.abs(cloud[:, 1] - y) < .014) & (cloud[:, 2] > -.05); return cloud[m, 2].max() if m.any() else np.nan
ys = np.linspace(-.245, -1.02, 80); xs = np.interp(-ys, -np.r_[Y, RING, [t[0] for t in TAIL]], np.r_[X, -.176, np.linspace(-.176, -.158, len(TAIL))]); half = np.interp(-ys, -np.r_[Y, RING, [t[0] for t in TAIL]], np.r_[HALF, .021, [t[1] for t in TAIL]])
z = np.array([front(x, y) for x, y in zip(xs, ys)]); ok = np.isfinite(z); z = np.interp(np.arange(80), np.nonzero(ok)[0], z[ok]); pts = np.c_[ys, z + half * .60 + .006]
top = np.array([-.213, .010]); hull = np.concatenate([[top], pts]); h = ConvexHull(np.concatenate([hull, [[-1.02, -1.], [-.213, -1.]]])); keep = sorted(i for i in h.vertices if i < len(hull)); keep = sorted(set(keep) | {1}, key=lambda i: -hull[i, 0]); line = np.interp(-ys, -hull[keep, 0], hull[keep, 1]); line = nd.gaussian_filter1d(line, 4, mode="nearest")      # it hangs taut over her chest and never follows a hollow
low = np.interp(-ys, [.90, 1.02], [0, .010]); line = line - low
at = lambda y: (float(np.interp(-y, -ys, xs)), y, float(np.interp(-y, -ys, line)), float(np.interp(-y, -ys, half)))
way = [at(y) for y in (-.262, -.32, -.38, -.44, -.50, -.56, -.62, -.665, -.695)]; tail = [at(-.700)] + [(*at(y)[:3], w) for y, w in TAIL]
tree = cKDTree(cloud); n = normals(skin, pickle.load(open("build/skin-body.pickle", "rb"))["quads"]); st = cKDTree(skin)
for p in WAY[:SAME] + way: d, i = st.query(p[:3]); print(np.round(p, 3), "to skin", round(d, 3), "to anything", round(tree.query(p[:3])[0], 3))
made = dict(same=SAME, way=way, face=[(-.50, .62, .60), (-.36, .34, .87), (-.22, .20, .96)] + [(-.12, .10, 1.)] * (len(way) - 3), tail=tail, ring=at(RING)); Path("build/braid-line.json").write_text(json.dumps(made)); print("tail", np.round(tail, 3).tolist())
