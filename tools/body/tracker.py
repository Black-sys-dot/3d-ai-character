"""The fitness band on her left wrist: a woven strap without a screen; a slim sensor under the fabric on the back of her wrist, and a small gold clasp beside it."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from ribbons import ribbon
from shape import smooth

UP, LONG, WIDE = .066, .034, .0178                        # how far above the wrist joint it sits; half length of the sensor around the wrist; half width of the strap


def tracker(v, W, C, names, joints, side="L", n=260, ring=24):
    """-> points, quads, bone shares, turning points, chart: (around from the middle of the sensor, along the arm, 1 outside / 0 against the skin)"""
    J = lambda k: joints[f"{k}.{side}"][0]; el, wr = J("lowerarm01"), J("wrist"); a = (wr - el) / np.linalg.norm(wr - el)
    knuckles = J("finger2-1") - J("finger5-1"); back = np.cross(a, knuckles); back /= np.linalg.norm(back); back *= -np.sign((J("finger3-3") - J("finger3-1")) @ back); across = np.cross(a, back)      # fingers curl away from the back of the hand
    c = wr - a * UP; r = v - c; near = (np.abs(r @ a) < .020) & (np.linalg.norm(r, axis=1) < .07); q = r[near]; x, y = q @ across, q @ back; mx, my = (x.min() + x.max()) / 2, (y.min() + y.max()) / 2; turn = np.arctan2(x - mx, y - my); far = np.hypot(x - mx, y - my)
    th = np.linspace(-np.pi, np.pi, n, endpoint=False); rad = np.array([np.quantile(far[np.abs((turn - t + np.pi) % (2 * np.pi) - np.pi) < .35], .92) for t in th]); rad = gaussian_filter1d(rad, 8, mode="wrap") + .0035
    out = np.sin(th)[:, None] * across + np.cos(th)[:, None] * back; path = c + mx * across + my * back + out * rad[:, None]; step = np.linalg.norm(np.roll(path, -1, 0) - path, axis=1); arc = np.r_[0, np.cumsum(step)][:-1]; arc = arc - arc[n // 2]
    on = smooth(LONG + .012, LONG - .004, np.abs(arc)); clasp = smooth(.0050, .0038, np.abs(arc - .042)); thick = (.0040 + .0030 * on) + .0012 * clasp; path = path + out * (thick - .0040)[:, None]
    p, quads, u = ribbon(path, out, WIDE + .0012 * clasp, thick, closed=True, ring=ring, power=4.); o = np.repeat(out, ring, 0); m = np.repeat(path, ring, 0)
    w = W[near].mean(0); return p, quads, np.tile(w / w.sum(), (len(p), 1)), np.tile(C[near].mean(0), (len(p), 1)), np.c_[np.repeat(arc, ring), (p - m) @ a, (np.einsum("ij,ij->i", p - m, o) > 0).astype(float)]
