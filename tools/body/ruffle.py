"""The ruffle below her neckline: a sheet of points that lies on the cloth ("foot") and stands off it a little ("lift"), so it moves exactly as the live cloth does and needs no movement of its own."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

UNIT = .080                                               # waves are counted in these steps, in her units


def around(p, n):
    """Even steps around a closed line -> which two old points, and how far between them."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.roll(p, -1, 0) - p, axis=1))]; t = np.arange(n) / n * s[-1]; i = np.clip(np.searchsorted(s, t, "right") - 1, 0, len(p) - 1); f = (t - s[i]) / (s[i + 1] - s[i]); return (lambda a: a[i] * (1 - f)[:, None] + np.roll(a, -1, 0)[i] * f[:, None]), t, s[-1]


class Finery:
    def __init__(self, cloth, normal, parts): self.p, self.n, self.parts, self.tree = cloth, normal, parts, cKDTree(cloth); self.out = []

    def near(self, q, r, k=48):
        d, i = self.tree.query(q, k=k); w = np.exp(-(d / r) ** 2) + 1e-9; w /= w.sum(1, keepdims=True); return lambda a: np.einsum("ik,ikj->ij", w, a[i])

    def add(self, foot, lift, weights, strip):
        """foot, lift: rows x columns x 3; strip: (around in waves, 0..1 down, how much of its length it has here)"""
        R, N = foot.shape[:2]; i, c = np.meshgrid(np.arange(R - 1), np.flatnonzero((self.part > .04) & (np.roll(self.part, -1) > .04)), indexing="ij"); e = c + 1; N1 = N + 1
        wrap = lambda a: np.concatenate([a, a[:, :1]], 1).reshape(R * N1, -1); u = np.concatenate([strip[0], [strip[0][0] + strip[3]]]); q = np.stack([i * N1 + c, i * N1 + e, (i + 1) * N1 + e, (i + 1) * N1 + c], -1).reshape(-1, 4)
        self.out.append((wrap(foot), wrap(lift), [wrap(w) for w in weights], q, np.stack([np.tile(u, R), np.repeat(strip[1], N1), np.tile(np.append(strip[2], strip[2][0]), R)], -1)))

    def ruffle(self, band, face, weights, long, flat, share, columns=720, rows=13):
        """Hangs from the neckline all the way around. flat(points): 0..1, where something lies on it and presses it down; share(points): 0..1, how much of its length it has there (0: no ruffle)"""
        at, s, total = around(band, columns); p = at(band); n0 = at(face); down = np.array([0, -1., 0]); part = gaussian_filter1d(share(p), 4, mode="wrap"); self.part = part; path, normal, step = [p], [n0 / np.linalg.norm(n0, axis=1, keepdims=True)], long / (rows - 1)
        for k in range(1, rows + 7):
            f = self.near(p, .030); n = f(self.n); n = gaussian_filter1d(n, 5, axis=0, mode="wrap"); n /= np.linalg.norm(n, axis=1, keepdims=True); d = down - n * (n @ down)[:, None]; d /= np.linalg.norm(d, axis=1, keepdims=True); p = p + d * step * np.maximum(part, .02)[:, None]; f = self.near(p, .016); p = p - n * np.einsum("ij,ij->i", p - f(self.p), n)[:, None]; p = gaussian_filter1d(p, 1.5 + 3. * min(1, k / rows), axis=0, mode="wrap"); path.append(p); normal.append(n)
        path, normal = np.array(path), np.array(normal); self.edge = (path, np.arange(rows + 7) / (rows - 1)); foot, n, t = path[:rows], normal[:rows], np.arange(rows) / (rows - 1)
        low = np.linalg.norm(np.roll(foot[-1], -1, 0) - foot[-1], axis=1); s1 = np.r_[0, np.cumsum(low)]; count = 2 * round(s1[-1] / UNIT / 2); u = s1[:-1] / s1[-1] * count; waves = round(count * 1.5); drift = gaussian_filter1d(np.random.default_rng(4).normal(size=columns), 18, mode="wrap"); drift *= .9 / np.abs(drift).max(); size = gaussian_filter1d(np.random.default_rng(9).normal(size=columns), 14, mode="wrap"); size = 1 + .35 * size / np.abs(size).max()
        tall = np.clip(part * 3, 0, 1); wave = .5 + .5 * np.sin(2 * np.pi * waves * np.arange(columns) / columns + 2.2 * drift); press = 1 - .88 * gaussian_filter1d(flat(foot[rows // 2]), 4, mode="wrap"); height = .006 + .004 * t[:, None] + (.0195 * t ** 1.15)[:, None] * (wave * size * press)[None]; height = height * tall[None]; first = [at(w) for w in weights]; got = [np.array([self.near(q, .022)(w) for q in foot]) for w in self.parts]
        mix = np.clip(t / .30, 0, 1)[:, None, None]; W = [gaussian_filter1d(a[None] * (1 - mix) + b * mix, 3, axis=1, mode="wrap") for a, b in zip(first, got)]
        self.add(foot, n * height[..., None], W, (u, t, part, count)); print("ruffle", count, "scallops,", waves, "waves")

    def joined(self):
        V, L, Q, S, at = [], [], [], [], 0; W = [[] for _ in self.parts]
        for v, l, w, q, s in self.out: V.append(v); L.append(l); Q.append(q + at); S.append(s); at += len(v); [a.append(b) for a, b in zip(W, w)]
        return np.concatenate(V), np.concatenate(L), np.concatenate(Q), [np.concatenate(w) for w in W], np.concatenate(S)

