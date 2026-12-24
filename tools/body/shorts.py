"""Her denim shorts: a shell around her hips, painted with the pictures' own denim. Writes app/web/denim.webp (three charts side by side: front, side, back) and returns the mesh."""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as nd
import views as V
from shape import MID, adjacency, normals, relax, smooth
ROOT = Path(__file__).resolve().parents[2]
TOP, LOW = -.885, -1.42                                    # her units; charts cover this height
WIDE = ([-1.42, -1.30, -1.25, -1.20, -1.15, -1.10, -1.05, -1.00, -.97, -.93, -.88], [.374, .372, .366, .357, .345, .328, .306, .280, .262, .247, .243])


def shell(b, arm):
    """The shell and, per point, where it lies on the charts: across the front (-1..1), height, front to back (1..-1)."""
    v, q, W, C = b["v"], b["quads"], b["W"], b["C"]; y = v[:, 1]; keep = ((y < TOP) & (y > LOW - .03) & (arm < .2))[q].all(1); used = np.unique(q[keep]); at = np.zeros(len(v), int); at[used] = range(len(used)); q = at[q[keep]]
    s = v[used]; n = normals(v, b["quads"])[used]; A = adjacency(len(s), q); rim = np.asarray(A.sum(1)).ravel() < 4; p = s + n * .014
    for turn in range(40):
        p = relax(p, A, np.where(rim, .0, 1.), 1); gap = np.einsum("ij,ij->i", p - s, n); p += n * np.maximum(.010 - gap, 0)[:, None]
        if turn % 5 == 4:                                   # as wide as in the picture at every height
            for k, side in ((1, p[:, 0] > MID), (-1, p[:, 0] <= MID)):
                ys = np.linspace(LOW, TOP, 45); have = np.array([np.abs(p[side & (np.abs(p[:, 1] - h) < .014), 0] - MID).max(initial=0) for h in ys]); have = nd.gaussian_filter1d(np.where(have > .1, have, np.nan_to_num(have)), 1); f = np.interp(ys, *WIDE) / np.maximum(have, .1); p[side, 0] = MID + (p[side, 0] - MID) * np.interp(p[side, 1], ys, np.clip(f, .95, 1.15))
    band = smooth(-.985, -.972, p[:, 1]); n = normals(p, q); p = p + n * (.006 * band)[:, None]                            # the waistband is a second layer
    wide = np.interp(p[:, 1], *WIDE); ys = np.linspace(LOW, TOP, 45); lo = np.array([p[np.abs(p[:, 1] - h) < .014, 2].min() for h in ys]); hi = np.array([p[np.abs(p[:, 1] - h) < .014, 2].max() for h in ys]); lo, hi = nd.gaussian_filter1d(lo, 2), nd.gaussian_filter1d(hi, 2); a, z = np.interp(p[:, 1], ys, lo), np.interp(p[:, 1], ys, hi)
    chart = np.c_[(p[:, 0] - MID) / (wide + .006 * band), (p[:, 1] - LOW) / (TOP - LOW), (p[:, 2] - (a + z) / 2) / ((z - a) / 2)]
    return p, q, W[used], C[used], chart


def sample(rgb, x, y): return np.stack([nd.map_coordinates(rgb[..., c], [y, x], order=1, mode="nearest") for c in range(3)], -1)


def denim_like(img, model):                                # brings a chart to the colour of the front picture
    a, b = img.reshape(-1, 3), model.reshape(-1, 3); return np.clip((img - a.mean(0)) / a.std(0) * b.std(0) * [.95, .95, .95] + b.mean(0), 0, 255)


def paint(size=1024):
    h = size; w = size; ys = TOP + (LOW - TOP) * (np.arange(h) + .5) / h; u = (np.arange(w) + .5) / w * 2 - 1; U = np.broadcast_to(u, (h, w)); Y = np.broadcast_to(ys[:, None], (h, w))
    rgb, to, s = V.frame("half-body.webp"); x0, y0 = to(0, 0); wide = np.interp(Y, *WIDE); end = -1.143; y_ = np.where(Y < end, end + (end - Y), Y); wide_ = np.interp(y_, *WIDE)
    px = lambda k: (MID + k * wide_ * .985 - x0) * s; py = (y0 - y_) * s; front = sample(rgb, px(U), py); mirror = sample(rgb, px(-U + .008), py)
    r, g, b_ = np.moveaxis(front, -1, 0); hair = nd.gaussian_filter(nd.binary_dilation((r > b_ + 4) & (r > g + 25) & (Y > -1.09) & (U < -.2), iterations=9).astype(np.float32), 4); m = np.clip(hair * 1.4, 0, 1)[..., None]; front = front * (1 - m) + mirror * m      # the end of her braid lies over this side: take the other side, mirrored
    # below the picture's edge the denim goes on: pieces of its plain parts laid over each other with soft edges, and the seams of the fly run on
    box = lambda x, y, n=52: rgb[int((y0 - y) * s):int((y0 - y) * s) + n, int((x - x0) * s):int((x - x0) * s) + n]; g = np.random.default_rng(4); spots = [(-.115, -1.035), (-.100, -1.05), (-.075, -1.06), (.105, -1.035), (.120, -1.05), (.09, -1.065)]; H_, W_ = 300, 620; sum_, wt = np.zeros((H_, W_, 3)), np.zeros((H_, W_, 1)); hat = np.outer(np.hanning(52), np.hanning(52))[..., None] ** .7 + 1e-4
    for _ in range(1500):
        q = box(*spots[g.integers(len(spots))]); q = q - nd.gaussian_filter(q, (9, 9, 0)); q = q[:, ::-1] if g.random() < .5 else q; a, b2 = g.integers(0, H_ - 52), g.integers(0, W_ - 52); keep = hat ** 3; sum_[a:a + 52, b2:b2 + 52] += q * keep; wt[a:a + 52, b2:b2 + 52] += keep
    grain = (sum_ / np.maximum(wt, 1e-3))[8:-8, 8:-8]; H_, W_ = grain.shape[:2]; grain = grain / grain.std() * np.concatenate([(box(*k) - nd.gaussian_filter(box(*k), (9, 9, 0))).ravel() for k in spots]).std(); plain = np.stack([nd.map_coordinates(grain[..., c], [((end + .06 - Y) * s).clip(0, H_ - 1), ((U + 1) * 300 + 4).clip(0, W_ - 1)], order=1, mode="reflect") for c in range(3)], -1)
    base = np.median(np.concatenate([box(*k).reshape(-1, 3) for k in spots]), 0); edge_row = int((TOP - (end + .008)) / (TOP - LOW) * h); seam = nd.gaussian_filter1d(front[edge_row - 14:edge_row].mean(0), 1.5, axis=0); fly = smooth(-.10, -.05, u) * smooth(.36, .31, u); seam = base + (seam - base) * fly[:, None]; round_ = 1 - .14 * np.abs(u) ** 3; low = (seam * round_[:, None])[None] * (1 - .06 * smooth(-1.18, -1.40, Y))[..., None]
    t = smooth(end + .012, end - .012, Y)[..., None]; front = front * (1 - t) + (low + plain) * t
    clean = front[int(h * .2):int(h * .45), int(w * .35):int(w * .45)]
    def other(name, xs, anchors):                         # xs: columns of the picture's left and right edge per row; anchors: her height -> picture row
        rgb2, _ = V.load(name); rows = np.interp(Y, *anchors); mask = V.outline(rgb2, None); left, right = xs(rgb2, mask); l, r_ = np.interp(rows, np.arange(len(left)), left), np.interp(rows, np.arange(len(right)), right); return sample(rgb2, l + (r_ - l) * (.5 + .5 * U * .96), rows), rgb2
    def denim_edges(rgb2, mask, lo, hi):
        blue = (rgb2[..., 2] > rgb2[..., 0] + 14) & mask; blue[:, :lo] = 0; blue[:, hi:] = 0; H = len(blue); l = np.array([np.nonzero(q)[0].min() if q.sum() > 30 else -1 for q in blue]); r_ = np.array([np.nonzero(q)[0].max() if q.sum() > 30 else -1 for q in blue]); ok = np.nonzero(l >= 0)[0]
        return tuple(nd.gaussian_filter1d(nd.median_filter(np.interp(np.arange(H), ok, e[ok]).astype(float), 15), 6) for e in (l, r_))
    back, _ = other("back.webp", lambda p, m_: denim_edges(p, m_, 280, 660), ([-1.42, -1.27, -1.04, -.965, -.885], [748, 712, 624, 589, 566])); side, _ = other("side.webp", lambda p, m_: denim_edges(p, m_, 372, 592), ([-1.42, -1.30, -1.039, -.965, -.885], [738, 728, 659, 612, 585]))
    good = lambda k: k[int(h * .22):int(h * .6), int(w * .38):int(w * .48)]; back = denim_like(back, clean) * 0 + np.clip((back - good(back).mean((0, 1))) * [1.25, 1.2, 1.1] + clean.mean((0, 1)), 0, 255); side = np.clip((side - good(side).mean((0, 1))) * [1.25, 1.2, 1.1] + clean.mean((0, 1)), 0, 255)
    return front, side, back


if __name__ == "__main__": Image.fromarray(np.concatenate(paint(512), 1).astype(np.uint8)).save("build/shorts.png")
