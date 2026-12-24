"""Soft shading baked into her body: how much open sky every point sees past cloth, arms and folds near it (1 open, 0 buried)."""
import hashlib
from pathlib import Path
import numpy as np


def dense(p, quads):                                     # points, edge middles and face middles: enough to close the surface for the grid below
    c = p[quads]; p = np.concatenate([p, c.mean(1), (c[:, 0] + c[:, 1]) / 2, (c[:, 1] + c[:, 2]) / 2]); return p[np.unique(np.floor(p / .0045).astype(int) @ [1, 4096, 4096 ** 2], return_index=True)[1]]


def open_sky(points, normals, solids, rays=96, cell=.0075, near=.013, reach=.24):
    """Looks at everything from many directions; whatever lies more than near and less than about reach in front of a point covers it."""
    points, normals, solids = (np.asarray(x, np.float32) for x in (points, normals, solids)); name = Path("build/sky") / hashlib.sha1(b"".join(x.round(4).tobytes() for x in (points, normals, solids)) + repr((rays, cell, near, reach)).encode()).hexdigest()[:16]
    if name.with_suffix(".npy").exists(): return np.load(name.with_suffix(".npy"))
    k = np.arange(rays) + .5; y = 1 - 2 * k / rays; a = k * 2.399963; r = np.sqrt(1 - y * y); D = np.c_[r * np.cos(a), y, r * np.sin(a)].astype(np.float32); seen, whole = np.zeros(len(points)), np.zeros(len(points)); low = np.minimum(solids.min(0), points.min(0)) - .05
    for d in D:
        side = np.cross(d, [0, 0, 1.] if abs(d[2]) < .9 else [1., 0, 0]); side /= np.linalg.norm(side); up = np.cross(d, side); M = np.stack([side, up, d], 1).astype(np.float32); s, p = (solids - low) @ M, (points - low) @ M; o = np.minimum(s[:, :2].min(0), p[:, :2].min(0)); size = np.ceil((np.maximum(s[:, :2].max(0), p[:, :2].max(0)) - o) / cell).astype(int) + 3
        at = ((s[:, :2] - o) / cell + 1).astype(int); order = np.argsort(s[:, 2]); g = np.full(size.prod(), -9., np.float32); g[(at[:, 0] * size[1] + at[:, 1])[order]] = s[order, 2]      # the highest one wins
        w = np.maximum(normals @ d, 0) ** 1.0; f = (p[:, :2] - o) / cell + .5; i = f.astype(int); t = f - i; cover = 0
        for dx in (0, 1):
            for dy in (0, 1): h = g[(i[:, 0] + dx) * size[1] + i[:, 1] + dy] - p[:, 2]; cover = cover + np.where(dx, t[:, 0], 1 - t[:, 0]) * np.where(dy, t[:, 1], 1 - t[:, 1]) * ((h > near) * np.clip(1.6 - h / reach, 0, 1).clip(0, 1))
        seen += w * (1 - cover); whole += w
    name.parent.mkdir(exist_ok=True); out = seen / np.maximum(whole, 1e-6); np.save(name.with_suffix(".npy"), out); return out
