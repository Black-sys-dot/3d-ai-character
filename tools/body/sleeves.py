"""Shapes her sleeves on purpose, after the drape: a smooth puff stretched between the band, the blouse and the cuff. Falling cloth alone made one big slanted lump with a pinch above it.   sleeves.py DRAPED.f32 [PUFF]"""
import pickle, sys
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree
from shape import adjacency, normals, smooth
from top import NF, NB, NS, NO, RA

PUFF = float(sys.argv[2]) if len(sys.argv) > 2 else .19
if __name__ == "__main__":
    g = pickle.load(open("build/top-pattern.pickle", "rb")); b = pickle.load(open("build/skin-body.pickle", "rb")); p = np.fromfile(sys.argv[1], "<f4").reshape(-1, 3).astype(float); q, skin = g["quads"], g["skin"]; n = len(p)
    free = np.zeros(n, bool)
    for s, G in g["sleeves"].items(): free[G[1:-1][G[1:-1] >= 0]] = True
    body = g["body"]; seam = [NF - 1, NF + NS, NF + NS + NB - 1, 0]; cols = body.shape[1]
    for r in range(1, RA + 34):                                              # the blouse next to the armholes gives way too, so no crease stays there
        for c0, side in zip(seam, (-1, 1, -1, 1)):
            for k in range(0, int(round(7 + 5 * smooth(RA, RA + 8, r) - 11 * smooth(RA + 18, RA + 34, r)))):
                i = body[r, (c0 + side * k) % cols]; free[i] = i >= 0 or free[i]
        if r > RA: free[body[r, NF:NF + NS]] = True; free[body[r, NF + NS + NB:]] = True
    A = adjacency(n, q); D = sparse.diags(1 / np.asarray(A.sum(1)).ravel()) @ A; L = (sparse.identity(n) - D).tocsr(); M = (L.T @ L).tocsr(); f, h = np.nonzero(free)[0], np.nonzero(~free)[0]; solve = splu((M[f][:, f] + 1e-9 * sparse.identity(len(f))).tocsc()).solve
    press = np.zeros(n)                                                      # how much the puff stands out: most at the outside and a little below the middle, nothing towards her body
    for s, G in g["sleeves"].items():
        R = G.shape[0]; t = np.arange(R) / (R - 1)
        for r in range(1, R - 1): u = np.r_[np.arange(NO + 2) / (NO + 1), np.zeros(NS)]; ok = G[r] >= 0; press[G[r][ok]] = (np.maximum(np.sin(np.pi * np.clip(u, 0, 1)) ** .8, .45 * (r > RA)) * np.sin(np.pi * t[r] ** .85))[ok]
    way = np.sign(np.einsum("ij,ij->i", normals(p, q), normals(skin, b["quads"])[cKDTree(skin).query(p)[1]]).mean()); sn = normals(skin, b["quads"]); tree = cKDTree(skin); start = p.copy()
    for k in range(12):
        N = normals(p, q) * way; load = L.T @ (N * (press * .0016 * PUFF)[:, None]); p[f] = solve((load - M[:, h] @ p[h])[f])
        d, i = tree.query(p, k=4); w = 1 / (d + 1e-4); w /= w.sum(1, keepdims=True); m = np.einsum("ik,ikj->ij", w, sn[i]); m /= np.linalg.norm(m, axis=1, keepdims=True); deep = np.einsum("ik,ikj,ij->i", w, p[:, None] - skin[i], m); out = np.where(free & (deep < .014) & (d[:, 0] < .12), .014 - deep, 0); p += m * out[:, None]
    for _ in range(6): p[f] += .4 * ((D @ p) - p)[f]
    pits = np.array([p[[i for i in G[RA, NO + 2:]]].mean(0) for G in g["sleeves"].values()]); close = np.exp(-(cKDTree(pits).query(p)[0] / .085) ** 2) * free
    for k in range(60):                                                      # where sleeve and blouse meet under her arm: one soft hollow, no crumple
        p += (.5 * close)[:, None] * ((D @ p) - p)
        if k % 6 == 5: d, i = tree.query(p, k=4); w = 1 / (d + 1e-4); w /= w.sum(1, keepdims=True); m = np.einsum("ik,ikj->ij", w, sn[i]); m /= np.linalg.norm(m, axis=1, keepdims=True); deep = np.einsum("ik,ikj,ij->i", w, p[:, None] - skin[i], m); p += m * np.where(free & (deep < .008) & (d[:, 0] < .12), (.008 - deep) * .5, 0)[:, None]
    for s, G in g["sleeves"].items(): print(s, "moved", np.linalg.norm(p - start, axis=1)[G[1:-1]].mean().round(4), "largest", np.linalg.norm(p - start, axis=1)[G[1:-1]].max().round(4), "lifted off skin", int((out[G[1:-1]] > .0005).sum()))
    p.astype("<f4").tofile(sys.argv[1].replace(".f32", "-shaped.f32"))
