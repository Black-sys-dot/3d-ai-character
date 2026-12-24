"""Refines the draped sleeves without changing their style: the wide puff and its large folds stay, sharp creases and pointed tips become soft.   polish.py DRAPED.f32 [SOFTNESS] [FILL]"""
import pickle, sys
import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree
from shape import adjacency, normals, smooth
from top import NF, NB, NS, NO, RA

if __name__ == "__main__":
    soft = float(sys.argv[2]) if len(sys.argv) > 2 else .05; rounds = 260      # shapes finer than about 4.4 / sqrt(soft) columns of the pattern go
    g = pickle.load(open("build/top-pattern.pickle", "rb")); b = pickle.load(open("build/skin-body.pickle", "rb")); p = np.fromfile(sys.argv[1], "<f4").reshape(-1, 3).astype(float); q, skin = g["quads"], g["skin"]; n = len(p); start = p.copy()
    much = np.zeros(n)
    for G in g["sleeves"].values():
        R = G.shape[0]
        for r in range(1, R - 1): k = G[r][G[r] >= 0]; much[k] = min(1, r / 5) * min(1, (R - 1 - r) / 3)
    A = adjacency(n, q); D = sparse.diags(1 / np.asarray(A.sum(1)).ravel()) @ A; much = np.maximum(much, 0); body = g["body"]
    for r in range(1, RA + 14): k = body[r][body[r] >= 0]; much[k] = np.maximum(much[k], .0)
    for _ in range(4): much = np.where(much > .99, much, np.maximum(much, .75 * (D @ much)))      # fades out into the blouse
    much[g["band"]] = 0; much[g["waist"]] = 0
    for G in g["sleeves"].values(): much[G[-1]] = 0
    sn = normals(skin, b["quads"]); tree = cKDTree(skin)
    for k in range(rounds):                                                 # smoothing there and back: small, sharp shapes go, large ones keep their size
        for step in (.6, 1 / (soft - 1 / .6)): p += step * much[:, None] * ((D @ p) - p)
        if k % 20 == 19 or k == rounds - 1:
            d, i = tree.query(p, k=4); w = 1 / (d + 1e-4); w /= w.sum(1, keepdims=True); m = np.einsum("ik,ikj->ij", w, sn[i]); m /= np.linalg.norm(m, axis=1, keepdims=True); deep = np.einsum("ik,ikj,ij->i", w, p[:, None] - skin[i], m); p += m * np.where((much > 0) & (deep < .009) & (d[:, 0] < .12), .009 - deep, 0)[:, None]
    fill = float(sys.argv[3]) if len(sys.argv) > 3 else .33; full = np.fromfile(sys.argv[1].replace(".f32", "-shaped.f32"), "<f4").reshape(-1, 3)      # sleeves.py: the same sleeve as a full, smooth puff
    p += (fill * np.clip(much, 0, 1))[:, None] * (full - p)                 # partly filled from inside: no pinch under the bow, no pointed wing; the large folds stay, softer
    far = np.linalg.norm(p - start, axis=1)[much > .5]; print("sleeves moved", (far.mean() * 410).round(1), "mm on average, at most", (far.max() * 410).round(1)); p.astype("<f4").tofile(sys.argv[1].replace(".f32", "-polished.f32"))
