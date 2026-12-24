"""The drape's input: how far every spot around her is from her skin , and the top's threads."""
import pickle, sys
import numpy as np
from scipy.spatial import cKDTree
from shape import MID, normals, smooth
g = pickle.load(open("build/top-pattern.pickle", "rb")); b = pickle.load(open("build/skin-body.pickle", "rb")); out = sys.argv[1]
s = g["skin"]
lo, hi, step = np.array([-.80, -1.12, -.42]), np.array([.83, -.25, .52]), .012; dim = np.ceil((hi - lo) / step).astype(int) + 1; grid = np.stack(np.meshgrid(*[lo[i] + step * np.arange(dim[i]) for i in range(3)], indexing="ij"), -1).reshape(-1, 3)
n = normals(s, b["quads"]); d, i = cKDTree(s).query(grid, k=6, workers=6); w = 1 / (d + 1e-3) ** 2; w /= w.sum(1, keepdims=True); signed = np.einsum("ik,ik->i", w, np.einsum("ikj,ikj->ik", grid[:, None] - s[i], n[i])); far = np.where(signed < 0, -1, 1) * np.maximum(np.abs(signed), np.where(d[:, 0] > .03, d[:, 0], 0))
far.astype("<f4").tofile(out + ".sdf"); v, tag = g["v"], g["tag"]; threads = []
row = np.array([t[1] for t in tag]); part = np.array([t[0] for t in tag]); L = lambda a, b_: np.linalg.norm(v[a] - v[b_])
from top import NF, NB, NS, NO, RA, RT, RS
STRETCH, SHEAR, BEND = 2e-7, 6e-6, float(sys.argv[2]) if len(sys.argv) > 2 else 2.5e-5; PUFF = float(sys.argv[3]) if len(sys.argv) > 3 else BEND      # the sleeves are stiffer, so they stand out softly instead of collapsing
def tube(grid, closed_from, wide, tall, BEND=BEND):          # threads along rows and columns, crosswise, and over two squares (stiffness against folding)
    R, C = grid.shape; ok = lambda *q: all(k >= 0 for k in q)
    for r in range(R):
        for c in range(C):
            a = grid[r, c]
            if a < 0: continue
            wrap = lambda k: (c + k) % C if r >= closed_from else (c + k if c + k < C else -1)
            for k, soft in ((1, STRETCH), (2, BEND), (4, BEND * 3)):
                e = wrap(k); q = grid[r, e] if e >= 0 else -1
                if ok(q) and (r >= closed_from or all(grid[r, wrap(j)] >= 0 for j in range(k + 1))): threads.append((a, q, sum(L(grid[r, wrap(j)], grid[r, wrap(j + 1)]) for j in range(k)) * wide(r, c), soft))
                if r + k < R and ok(*[grid[r + j, c] for j in range(k + 1)]): threads.append((a, grid[r + k, c], sum(L(grid[r + j, c], grid[r + j + 1, c]) for j in range(k)) * tall(r, c), soft))
            if r + 1 < R:
                e = wrap(1)
                if e >= 0 and ok(grid[r, e], grid[r + 1, c], grid[r + 1, e]):
                    dw, dt = (L(a, grid[r, e]) + L(grid[r + 1, c], grid[r + 1, e])) / 2 * wide(r, c), (L(a, grid[r + 1, c]) + L(grid[r, e], grid[r + 1, e])) / 2 * tall(r, c); threads.append((a, grid[r + 1, e], np.hypot(dw, dt), SHEAR)); threads.append((grid[r, e], grid[r + 1, c], np.hypot(dw, dt), SHEAR))
body = g["body"]; n_ = len(body)
tube(body, RA, lambda r, c: np.interp(r, [0, 4, RA, n_ - 8, n_ - 1], [1.09, 1.06, 1.0, 1.05, 1.16]), lambda r, c: np.interp(r, [0, RA, n_ - 14, n_ - 1], [1.0, 1.0, 1.02, 1.32]))
for q in g["sleeves"].values(): tube(q, RA, lambda r, c: np.interp(r, [0, 5, RA, RA + RS - 6, RA + RS], [1.12, 1.07, 1.03, 1.08, 1.0]), lambda r, c: np.interp(r, [0, RA, RA + RS], [1.0, 1.0, 1.0]), PUFF)
pin = np.zeros(len(v)); pin[g["band"]] = 1; pin[g["waist"]] = 1
for q in g["sleeves"].values(): pin[q[-1]] = 1
np.array(threads, "<f4").tofile(out + ".threads"); v.astype("<f4").tofile(out + ".points"); (1 - pin).astype("<f4").tofile(out + ".free"); np.where(np.char.startswith(part, "sleeve"), 1., 0.).astype("<f4").tofile(out + ".puff")
import json; json.dump(dict(lo=lo.tolist(), step=step, dim=dim.tolist()), open(out + ".json", "w")); print(len(v), "points", len(threads), "threads", dim)
