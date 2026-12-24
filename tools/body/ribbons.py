"""The sewn parts of her top: the elastic band at the neckline, two straps over the shoulders, a tied bow on each sleeve."""
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from shape import MID


def curve(ps, n):
    ps = np.asarray(ps, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ps, axis=0), axis=1))]; f = CubicSpline(s, ps); t = np.linspace(0, s[-1], n); return f(t)


def ribbon(path, face, wide, thick, closed=False, ring=12, power=3.2):
    """A soft flat band along a path. face = which way its flat side looks at every step; wide and thick are half sizes. -> points, quads, (along, across)"""
    path = np.asarray(path, float); n = len(path); d = (np.roll(path, -1, 0) - np.roll(path, 1, 0)) if closed else np.gradient(path, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); f = np.broadcast_to(np.asarray(face, float), path.shape); f = f - d * np.einsum("ij,ij->i", f, d)[:, None]; f = f / np.linalg.norm(f, axis=1, keepdims=True); side = np.cross(d, f)
    wide, thick = np.broadcast_to(wide, n), np.broadcast_to(thick, n); a = np.arange(ring) / ring * 2 * np.pi; r = lambda x: np.sign(x) * np.abs(x) ** (2 / power); v = path[:, None] + side[:, None] * (r(np.cos(a))[None] * wide[:, None])[..., None] + f[:, None] * (r(np.sin(a))[None] * thick[:, None])[..., None]
    m = n if closed else n - 1; i, k = np.meshgrid(np.arange(m), np.arange(ring), indexing="ij"); i2 = (i + 1) % n; k2 = (k + 1) % ring; q = np.stack([i * ring + k, i * ring + k2, i2 * ring + k2, i2 * ring + k], -1).reshape(-1, 4)
    e1, e2 = v.reshape(-1, 3)[q[:, 1]] - v.reshape(-1, 3)[q[:, 0]], v.reshape(-1, 3)[q[:, 2]] - v.reshape(-1, 3)[q[:, 0]]; out = v.reshape(-1, 3)[q].mean(1) - path[q[:, 0] // ring]; q = q if (np.cross(e1, e2) * out).sum() > 0 else q[:, ::-1]      # outside is outside
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; return v.reshape(-1, 3), q, np.c_[np.repeat(along, ring), np.tile(np.cos(a), n)]


def join(parts):
    V, Q, U, at = [], [], [], 0
    for v, q, u in parts: V.append(v); Q.append(q + at); U.append(u); at += len(v)
    return np.concatenate(V), np.concatenate(Q), np.concatenate(U)


def around(points, skin, skin_n, tree, lift):
    """Lays a path on her skin at a given distance."""
    d, i = tree.query(points, k=6); w = 1 / (d + .004); w /= w.sum(1, keepdims=True); s, n = np.einsum("ik,ikj->ij", w, skin[i]), np.einsum("ik,ikj->ij", w, skin_n[i]); n /= np.linalg.norm(n, axis=1, keepdims=True); return points + n * (lift - np.einsum("ij,ij->i", points - s, n))[:, None], n


def strap(side, skin, skin_n, tree, drape_front, drape_back):
    """From the band in front straight up over the shoulder and down to the band at the back."""
    x = MID + side * .205; f, b = np.asarray(drape_front), np.asarray(drape_back); t = np.linspace(0, 1, 70); way = curve([f + [0, -.010, .001], [x, -.335, .115], [x - side * .004, -.262, .035], [x - side * .010, -.262, -.055], [x - side * .012, -.340, -.140], b + [0, -.012, -.001]], 70)
    for _ in range(12): on, n = around(way, skin, skin_n, tree, .0055); k = np.minimum(1, np.minimum(t, 1 - t) * 14)[:, None]; way = way + (on - way) * k * .7; way[1:-1] = .5 * way[1:-1] + .25 * (way[2:] + way[:-2])
    n = gaussian_filter1d(around(way, skin, skin_n, tree, .005)[1], 2, axis=0); return ribbon(way, n, .0098, .0022)


def bow(knot, out, up, side):
    """Tied from one narrow cord: two drooping loops, two hanging ends, a knot. out = away from the sleeve; side = the way round the arm (towards her front)."""
    K = lambda a, u, o: knot + side * a + up * u + out * o; parts, ends = [], []; w = .0112; t = .0015
    for s, size in ((1, 1.), (-1, .94)):
        loop = curve([K(0, 0, .006), K(s * .026 * size, .014, .016), K(s * .060 * size, .002, .020), K(s * .078 * size, -.034, .017), K(s * .066 * size, -.066, .013), K(s * .040 * size, -.058, .012), K(s * .018 * size, -.026, .013), K(0, -.002, .012)], 44); parts.append((*ribbon(loop, np.gradient(loop, axis=0) @ np.zeros((3, 3)) + np.cross(np.gradient(loop, axis=0), out) + out * .0004, w, t),))
    for s, long, lean in ((1, .112, .30), (-1, .130, .10)):
        end = curve([K(s * .004, -.004, .012), K(s * (.012 + .10 * lean), -.035, .022), K(s * (.016 + .16 * lean), -.074, .026), K(s * (.020 + .20 * lean), -long, .028)], 30); parts.append(ribbon(end, out + side * .15 * s, w * .96, t * .75)); ends.append(end)
    a = np.linspace(0, 2 * np.pi, 21)[:-1]; ringk = np.stack([knot + out * (.010 + .0095 * np.cos(x)) + side * .0105 * np.sin(x) + up * .001 for x in a]); v, q, u = ribbon(ringk, up * 0 + (ringk - (knot + out * .010)), .0105, .0040, closed=True); parts.append((v, q, u + [100, 0]))      # along + 100: the clasp, drawn in gold
    return parts, ends
