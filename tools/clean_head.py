"""Rebuilds her head as clean layers from the generated one. Runs on Modal (see refine_head.py::clean).

Skin is stored as "distance from a centre" over a longitude/latitude grid, so gaps left by
the hair are filled smoothly and the mesh is a regular grid that can blink and smile.
"""
import io

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import splu

CENTRE = np.array([0, .10, 0.0])
X0 = .0138                                                   # her midline
EYES = [np.array([-.0625, .1085, .1535]), np.array([.0900, .1095, .1535])]
EYE_R = .046
STEP = .5
LON, LAT = np.arange(-180, 180, STEP), np.arange(88, -62, -STEP)

# The generator's camera, in pixels of references/face.webp.
F, D, U0, V0 = 4057.8, 2.8356, 599.5, 660.5
project = lambda p: (U0 + F * p[..., 0] / (D - p[..., 2]), V0 - F * p[..., 1] / (D - p[..., 2]))
# Eye openings traced on a 3.7209x zoom of the picture, starting at (410, 430).
Z = lambda pts: [(410 + x / 3.7209, 430 + y / 3.7209) for x, y in pts]
OPENING = [Z([(163, 274), (185, 252), (210, 235), (260, 213), (330, 206), (400, 214), (450, 239), (500, 276), (550, 312),
              (490, 317), (420, 324), (330, 329), (250, 321), (195, 300)]),
           Z([(1032, 299), (1075, 256), (1120, 216), (1170, 198), (1240, 193), (1310, 203), (1370, 223), (1410, 257),
              (1370, 293), (1300, 311), (1210, 317), (1120, 311), (1060, 304)])]


def dirs(lon, lat):
    lo, la = np.radians(lon), np.radians(lat)
    return np.stack([np.sin(lo) * np.cos(la), np.sin(la), np.cos(lo) * np.cos(la)], -1)


def smooth(a, b, x):                                        # also works downhill (a > b)
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fill(value, weight, base, stiff, wrap):
    """Smoothest surface through the trusted samples (weight > 0); bends like a thin sheet elsewhere."""
    h, w = value.shape
    n = h * w; idx = np.arange(n).reshape(h, w)
    rows, cols = [], []
    a, b = idx[1:].ravel(), idx[:-1].ravel()
    rows += [a, b]; cols += [b, a]
    a, b = (idx.ravel(), np.roll(idx, 1, 1).ravel()) if wrap else (idx[:, 1:].ravel(), idx[:, :-1].ravel())
    rows += [a, b]; cols += [b, a]
    r, c = np.concatenate(rows), np.concatenate(cols)
    A = coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)).tocsr()
    L = diags(np.asarray(A.sum(1)).ravel()) - A
    M = (diags(weight.ravel()) + stiff * (L @ L) + 1e-7 * diags(np.ones(n))).tocsc()
    rhs = weight * np.nan_to_num(value - base)
    return base + splu(M).solve(rhs.ravel()).reshape(h, w)


def push_pull(img, w):
    """Fills colour where w is 0 from the surroundings, coarse to fine."""
    levels = [(img * w[..., None], w)]
    while min(levels[-1][1].shape) > 4:
        c, a = levels[-1]
        c = c[: c.shape[0] // 2 * 2, : c.shape[1] // 2 * 2]; a = a[: a.shape[0] // 2 * 2, : a.shape[1] // 2 * 2]
        down = lambda x: (x[::2, ::2] + x[1::2, ::2] + x[::2, 1::2] + x[1::2, 1::2]) / 4
        levels.append((down(c), down(a)))
    c, a = levels[-1]; mean = c.sum((0, 1)) / max(a.sum(), 1e-6); out = np.where(a[..., None] > 1e-3, c / np.maximum(a, 1e-3)[..., None], mean)
    for c, a in levels[-2::-1]:
        h, k = a.shape
        up = np.stack([nd.zoom(out[..., i], (h / out.shape[0], k / out.shape[1]), order=1, mode="nearest", grid_mode=True) for i in range(3)], -1)
        t = np.clip(a * 3, 0, 1)[..., None]
        out = c / np.maximum(a, 1e-3)[..., None] * t + up * (1 - t)
    return out


def skinlike(c, light=100, red=.40):
    c = c.astype(np.float32); hi, lo = c.max(-1), c.min(-1)
    return (hi > light) & ((hi - lo) / np.maximum(hi, 1) < red)


def tidy(r, ok, jump, small):
    """Drops stray hair hits: anything off its neighbourhood's surface, and little islands."""
    v = np.where(ok, r, np.nan)
    med = nd.generic_filter(v, np.nanmedian, size=9) if v.size < 5e4 else nd.zoom(
        nd.generic_filter(v[::4, ::4], np.nanmedian, size=7), (v.shape[0] / v[::4, ::4].shape[0], v.shape[1] / v[::4, ::4].shape[1]), order=0)[: v.shape[0], : v.shape[1]]
    ok = ok & (np.abs(v - med) < jump)
    ok = nd.binary_erosion(ok, iterations=2)
    lab, k = nd.label(ok)
    return ok & (np.bincount(lab.ravel(), minlength=k + 1)[lab] > small) & (lab > 0)


# Half-width of the head in the picture (pixels), row by row: skull under the hair, cheeks, jaw, chin.
OUTLINE = np.array([(40, 40), (80, 105), (130, 150), (200, 186), (300, 206), (400, 211), (480, 209), (600, 208), (640, 206), (660, 203), (700, 190), (730, 175),
                    (760, 153), (780, 137), (800, 117), (815, 98), (830, 72), (840, 48), (847, 20), (860, 12)], float)
MIDDLE = 621.
JAW = np.array([(640, 417, 824), (660, 421, 818), (680, 428, 812), (700, 436, 804), (730, 451, 789), (760, 475, 769), (780, 498, 753),      # row, left edge, right edge
                (800, 525, 727), (820, 556, 697.5), (835, 582, 670), (843, 604, 648), (846.5, 624, 628)], float)


def beyond_jaw(u, v):
    """How many picture pixels a point lies outside her face (negative = inside)."""
    low = np.maximum(u - np.interp(v, JAW[:, 0], JAW[:, 2]), np.interp(v, JAW[:, 0], JAW[:, 1]) - u)
    return np.where(v > 640, np.where(v > 846.5, 40., low), np.abs(u - MIDDLE) - np.interp(v, OUTLINE[:, 0], OUTLINE[:, 1]))


# Where her face ends, all the way from the chin round to the ear: angle from the middle -> lowest picture row.
JAW_END = np.array([(0, 845.5), (22, 845.5), (28, 822), (32, 790), (38, 756), (46, 727), (54, 700), (60, 682), (66, 659), (74, 645), (84, 637), (180, 633)], float)


def past_jaw(lon, v):
    """Picture rows below the one smooth line where her face ends (positive = no skin there)."""
    return v - np.interp(np.where(lon > 0, lon, np.minimum(8 * smooth(0, -20, lon) - lon, 180)), np.arange(181), nd.gaussian_filter1d(np.interp(np.arange(181), *JAW_END.T), 3.5, mode="nearest"))


def under_chin(lo, la, facing, sigma):
    """The chin ends exactly at its round outline; further along the jaw more and more of the underside is kept."""
    f = nd.gaussian_filter(facing, sigma); t = np.interp(np.where(lo > 0, lo, 8 * smooth(0, -20, lo) - lo), (0, 20, 34, 44, 52, 62), (.05, .04, .02, -.05, -.5, -1.6))
    return smooth(.06, -.02, f - t) * smooth(-26, -34, la)


def fit_jaw(surface):
    """Draws the sides of the jaw in until they lie on the picture's jaw line, softly, so no edge has to be cut there."""
    lo, la = np.meshgrid(np.arange(surface.shape[1]) * STEP - 180, LAT[0] - np.arange(surface.shape[0]) * STEP)
    # The underside behind the jaw line came out lumpy: level it first, leaving the front of the face alone.
    level = surface
    for _ in range(3): level = nd.gaussian_filter(level, (7, 7), mode=("nearest", "wrap"))
    w = smooth(24, 40, np.abs(lo)) * smooth(110, 95, np.abs(lo)) * smooth(-22, -34, la); w = np.maximum(w, smooth(10, 24, np.abs(lo)) * smooth(110, 95, np.abs(lo)) * smooth(-50, -56, la))
    surface = surface * (1 - w) + level * w
    r = surface.copy(); G = dirs(lo, la)
    for _ in range(12):
        p = CENTRE + G * r[..., None]; u, v = project(p)
        out = np.maximum(beyond_jaw(u, np.clip(v, 641, 846)) + .8, 0) * smooth(620, 650, v) * (v < 850) * (np.abs(lo) < 100)
        pull = out / np.maximum(np.abs(u - MIDDLE), 40)
        r = r * (1 - np.maximum(nd.gaussian_filter(pull, 3), .5 * pull))
    change = nd.gaussian_filter(surface - r, 1.5); return surface - change


def carve(surface, G):
    """Cuts the head back until its outline is the picture's outline, seen from the picture's camera."""
    r = surface.copy()
    for _ in range(14):
        p = CENTRE + G * r[..., None]; u, v = project(p)
        half = np.interp(v, OUTLINE[:, 0], OUTLINE[:, 1]) - 3
        over = np.maximum(np.abs(u - MIDDLE) - half, 0) / np.maximum(np.abs(u - MIDDLE), 1)
        low = np.maximum(v - 846, 0) / np.maximum(v - (V0 - F * CENTRE[1] / D), 1)
        r = r * (1 - .6 * np.maximum(over, low))
    ease = nd.gaussian_filter(r, 1.2, mode=("nearest", "wrap")); cut = smooth(0, .006, surface - r)
    return np.minimum(r * (1 - cut) + ease * cut, surface)


def head_surface(peel):
    R, C, N = peel["R"], peel["C"], peel["N"]                 # 0.2 degree grid, lon -125..125, lat 88..-62
    lon, lat = np.arange(R.shape[1]) * .2 - 125, 88 - np.arange(R.shape[0]) * .2
    lo, la = np.meshgrid(lon, lat); d = dirs(lo, la)
    front = np.isfinite(R) & (N > .05)
    skin = front & skinlike(C)
    r = np.take_along_axis(R, skin.argmax(-1)[..., None], 2)[..., 0]
    colour = np.take_along_axis(C, skin.argmax(-1)[..., None, None], 2)[:, :, 0].astype(np.float32)
    p = CENTRE + d * R[..., :1]
    mouth = ((p[..., 0] - X0) / .062) ** 2 + ((p[..., 1] + .038) / .036) ** 2 < 1
    mouth &= np.abs(lo) < 40
    r = np.where(mouth, R[..., 0], r); colour = np.where(mouth[..., None], C[:, :, 0], colour)
    q = CENTRE + d * np.nan_to_num(r)[..., None]
    ok = (skin.any(-1) | mouth) & (lo > -57) & (lo < 61) & (la > -58)
    for e in EYES:
        ok &= ((q[..., 0] - e[0]) / .054) ** 2 + ((q[..., 1] - e[1] - .006) / .040) ** 2 > 1
    ok &= ~((np.abs(q[..., 0] - X0) < .034) & (np.abs(q[..., 1] - .012) < .013) & (N[..., 0] < .30))   # nostril holes
    ok = tidy(r, ok, .007, 2500)

    # To the full-circle working grid.
    gl, gt = np.meshgrid(LON, LAT)
    i, j = np.round((88 - gt) / .2).astype(int).clip(0, len(lat) - 1), np.round((gl + 125) / .2).astype(int)
    inside = (j >= 0) & (j < len(lon)); j = j.clip(0, len(lon) - 1)
    good = ok[i, j] & inside
    G = dirs(gl, gt)
    skull = 1 / np.linalg.norm(G / np.array([.205, .262, .225]), axis=-1)          # hidden under the hair
    skull = skull * (1 - .52 * smooth(6, -34, gt) * smooth(50, 74, np.abs(gl))) * (1 - .05 * smooth(35, 60, gt))
    surface = fill(np.where(good, r[i, j], skull), good * 1.0 + ~good * smooth(62, 100, np.abs(gl)) * .02 + ~good * (gt > 55) * .02, skull, .35, True)
    surface = nd.gaussian_filter(surface, .8, mode=("nearest", "wrap"))
    surface = carve(surface, G)
    # Eyelids wrap the new eyeballs.
    for e in EYES:
        oc = CENTRE - e; b = G @ oc; h = b * b - (oc @ oc - (EYE_R + .0016) ** 2)
        shell = np.where(h > 0, -b + np.sqrt(np.maximum(h, 0)), 0)
        q = CENTRE + G * surface[..., None]
        near = 1 - smooth(.75, 1.25, np.sqrt(((q[..., 0] - e[0]) / .050) ** 2 + ((q[..., 1] - e[1]) / .036) ** 2))
        k = .008; s = np.where(shell > 0, shell, surface - 1)
        t = np.clip(k - np.abs(surface - s), 0, None) / k
        surface = surface + near * (np.maximum(surface, s) + t * t * k / 4 - surface)
    return surface, (r, colour, ok, lon, lat)


def at(grid, lon, lat):
    """Bilinear lookup in a full-circle grid."""
    return nd.map_coordinates(np.concatenate([grid, grid[:, :1]], 1), [(LAT[0] - lat) / STEP, ((lon + 180) % 360) / STEP], order=3, mode="nearest")


TEX_LON, TEX_LAT, TEX = (-100, 100), (75, -61), (4096, 2784)


def head_texture(surface, picture, seen):
    w, h = TEX
    lo, la = np.meshgrid(np.linspace(*TEX_LON, w), np.linspace(*TEX_LAT, h))
    rr = at(surface, lo, la); p = CENTRE + dirs(lo, la) * rr[..., None]
    n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
    n *= np.sign(np.sum(n * dirs(lo, la), -1, keepdims=True))
    u, v = project(p)
    photo = np.stack([nd.map_coordinates(picture[..., i], [v, u], order=3, mode="nearest") for i in range(3)], -1).clip(0, 255)

    view = np.array([0, 0, D]) - p; view /= np.linalg.norm(view, axis=-1, keepdims=True)
    facing = np.sum(n * view, -1)
    eye = np.zeros_like(u)
    for ox in OPENING:
        cx, cy = np.mean([q[0] for q in ox]), np.mean([q[1] for q in ox])
        eye = np.maximum(eye, 1 - smooth(.80, 1.12, np.sqrt(((u - cx) / 84) ** 2 + ((v - cy + 3) / np.where(v < cy, 40, 36)) ** 2)))
    lips = 1 - smooth(.85, 1.05, np.sqrt(((u - 631) / 80) ** 2 + ((v - 722) / 48) ** 2))
    clean = nd.binary_erosion(skinlike(photo, 120, .36), iterations=5)
    clean = nd.gaussian_filter(clean.astype(np.float32), 5)
    box = smooth(416, 428, u) * (1 - smooth(814, 828, u)) * smooth(434, 450, v)
    trust = np.maximum(np.maximum(clean, lips) * box, eye) * np.maximum(smooth(.22, .50, facing), np.maximum(np.maximum(lips, eye), (1 - smooth(70, 105, np.abs(u - 631))) * smooth(500, 540, v) * (1 - smooth(800, 830, v)))) * (lo > -80) * (lo < 80)

    half = np.interp(v, OUTLINE[:, 0], OUTLINE[:, 1])
    jaw = smooth(620, 660, v) * (1 - smooth(-9, -4, beyond_jaw(u, v))) * (1 - smooth(840, 845, v)) * smooth(428, 438, u) * (1 - smooth(806, 816, u)) * (np.abs(lo) < 85) * (facing > .02)
    # Behind the jaw line the picture shows other things (hair, shade), never this skin.
    front = np.maximum(smooth(62, 54, np.abs(lo)), smooth(.02, .05, p[..., 1])); jaw = jaw * front
    pr = (picture[..., 0] - picture[..., 1:].mean(-1)) / np.maximum(picture[..., 0], 1); fine = (picture.max(-1) > 158) & (pr < .30); vv, uu = np.mgrid[:len(fine), :fine.shape[1]]
    fine |= (np.abs(uu - 631) < 110) | (vv < 560); fine = nd.gaussian_filter(nd.binary_erosion(nd.binary_opening(fine, iterations=2), iterations=3).astype(np.float32), 2.5)
    jaw = jaw * smooth(.4, .9, nd.map_coordinates(fine, [v, u], order=1, mode="nearest"))
    trust = np.maximum(trust * front, jaw)

    # Everywhere else: the generator's own skin tone, shifted to agree with the picture.
    r, colour, ok, lon, lat = seen
    i, j = (88 - la) / .2, (lo + 125) / .2
    pick = lambda a, o=1: nd.map_coordinates(a, [i, j], order=o, mode="nearest")
    okw = pick(nd.binary_erosion(ok, iterations=3).astype(np.float32)); okw[~((j > 0) & (j < len(lon) - 1))] = 0
    made = np.stack([pick(colour[..., c]) for c in range(3)], -1)
    both = (trust > .9) & (okw > .9) & (eye < .01) & (lips < .01)
    gain = np.median(photo[both], 0) / np.median(made[both], 0)
    print("picture/generated skin tone ratio", gain.round(3), "| painted straight from the picture: %.0f%% of the front" % (100 * (trust > .5)[np.abs(lo) < 45].mean()))
    made = (made * gain).clip(0, 255)
    small = lambda a: nd.zoom(a, (.25, .25) + (1,) * (a.ndim - 2), order=1)
    soft = small(np.where((trust > .3)[..., None], photo, made)); sw = small(np.maximum(trust * (eye < .01) * (lips < .01), okw * (trust < .05) * .6))
    rest = push_pull(soft, np.clip(sw, 0, 1) * (sw > .35))
    rest = np.stack([nd.gaussian_filter(rest[..., c], 5) for c in range(3)], -1)
    rest = np.stack([nd.zoom(rest[..., c], (h / rest.shape[0], w / rest.shape[1]), order=1) for c in range(3)], -1)
    out = photo * trust[..., None] + rest * (1 - trust[..., None])

    # Soft brows; the fringe hides most of them.
    brow = Image.new("L", (1199 * 2, 1312 * 2), 0); dr = ImageDraw.Draw(brow); g = np.random.default_rng(3)
    for s, (a, m, b) in ((-1, ((578, 452), (505, 428), (430, 447))), (1, ((688, 450), (760, 424), (832, 441)))):
        for _ in range(420):
            t = g.uniform(0, 1); q = [(1 - t) ** 2 * a[k] + 2 * t * (1 - t) * m[k] + t * t * b[k] for k in (0, 1)]
            thick = 7.5 * (1 - .75 * t) * min(1, .5 + t * 4); y = q[1] + g.normal(0, .5) * thick; ln = g.uniform(8, 17)
            ang = np.radians(-62 + 50 * t)
            dr.line([(2 * q[0], 2 * y), (2 * (q[0] + s * np.cos(ang) * ln), 2 * (y + np.sin(ang) * ln * .7))], fill=int(g.uniform(70, 150)), width=2)
    brow = np.asarray(brow.filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255
    bw = nd.map_coordinates(brow, [v * 2, u * 2], order=1, mode="constant") * (facing > .1) * (np.abs(lo) < 70) * (1 - eye)
    bw = bw * (1 - trust)
    out = out * (1 - bw[..., None]) + np.array([118, 66, 64]) * bw[..., None]

    below = smooth(842, 850, v) * (np.abs(lo) < 100) * (1 - jaw)            # underside of the chin is in shade, like the neck
    beside = smooth(640, 690, v) * smooth(-3, 3, np.abs(u - MIDDLE) - half); beside = np.maximum(beside, smooth(62, 76, np.abs(lo)) * smooth(.045, .0, p[..., 1]))
    below = np.maximum(below, beside * (1 - jaw))
    out = out * (1 - below[..., None]) + np.array([200, 160, 149]) * below[..., None]

    # Scalp under the hair takes the hair's shadow colour, so no skin shows between locks.
    y, side = p[..., 1], np.abs(lo)
    scalp = np.maximum(smooth(.262, .300, y), smooth(70, 80, side) * smooth(.105, .135, y)); scalp = np.maximum(scalp, smooth(86, 96, side) * smooth(.05, .09, y))
    out = out * (1 - scalp[..., None]) + np.array([74, 30, 35]) * scalp[..., None]

    # Eye openings become see-through.
    hole = Image.new("L", (1199 * 4, 1312 * 4), 0); dr = ImageDraw.Draw(hole)
    for ox in OPENING:
        c = np.array(ox); t = np.arange(len(c) + 1); k = np.linspace(0, len(c), 240)
        ring = [np.interp(k, t, np.r_[c[:, a], c[0, a]]) for a in (0, 1)]
        dr.polygon([(4 * x, 4 * y) for x, y in zip(*ring)], fill=255)
    sharp = np.asarray(hole, np.float32) / 255
    hole = nd.gaussian_filter(sharp, 5.5)
    # The upper lid and lashes throw a soft shadow on the eyeball; it stays with the lid when the eye turns.
    lid = np.zeros_like(sharp)
    for drop, weight in ((8, .34), (18, .24), (32, .14)): lid += weight * np.clip(sharp - np.roll(sharp, drop, 0), 0, 1)
    lid = nd.gaussian_filter(lid, 5) * hole
    at_px = lambda a: nd.map_coordinates(a, [v * 4, u * 4], order=1, mode="constant") * (np.abs(lo) < 60) * (facing > 0)
    open_, shade = at_px(hole), at_px(lid)
    alpha = np.maximum(1 - open_, shade)
    # Her face ends at the jaw line; behind it there is only the neck.
    over = np.maximum(smooth(-4, 3, past_jaw(lo, v)), under_chin(lo, la, facing, 12)); over = np.maximum.accumulate(over, axis=0); alpha = alpha * (1 - over)
    tint = np.clip(shade / np.maximum(alpha, .02), 0, 1) * smooth(.3, .9, open_)
    out = out * (1 - tint[..., None]) + np.array([46, 18, 22.]) * tint[..., None]
    # Where the head is under hair it gets hair roots instead of skin.
    hidden = np.maximum(smooth(.212, .240, y), smooth(37, 45, side) * smooth(.135, .165, y)); hidden = np.maximum(hidden, smooth(45, 52, side) * smooth(.118, .140, y)); hidden = np.maximum(hidden, smooth(82, 92, side) * smooth(.05, .09, y))
    streak = nd.gaussian_filter1d(np.random.default_rng(3).normal(size=out.shape[1]), 2.2); streak = streak / streak.std()
    roots = np.array([146, 72, 82.]) * (1 + .16 * streak[None, :, None])
    out = out * (1 - hidden[..., None]) + roots * hidden[..., None]
    return Image.fromarray(np.dstack([out, alpha * 255]).clip(0, 255).astype(np.uint8), "RGBA")


def sheet(pos, wrap):
    """Triangles for a grid of points; also returns smooth normals."""
    h, w = pos.shape[:2]
    idx = np.arange(h * w).reshape(h, w)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    return np.concatenate([np.stack([a, c, b], 1), np.stack([b, c, d], 1)])


def head_mesh(surface):
    def lines(lo, hi, dense, fine, coarse):
        out = [lo]
        while out[-1] < hi - 1e-6:
            x = out[-1]; far = max(dense[0] - x, x - dense[1], 0)
            out.append(min(hi, x + min(coarse, fine + far * .10)))
        return np.array(out)
    lon, lat = lines(-180, 180, (-48, 52), .42, 3), lines(-61, 88, (-42, 22), .42, 3)[::-1]
    lo, la = np.meshgrid(lon, lat)
    p = CENTRE + dirs(lo, la) * at(surface, lo, la)[..., None]
    uv = np.stack([(lo - TEX_LON[0]) / (TEX_LON[1] - TEX_LON[0]), 1 - (la - TEX_LAT[0]) / (TEX_LAT[1] - TEX_LAT[0])], -1)
    return p.reshape(-1, 3), sheet(p, True), uv.reshape(-1, 2).clip(.001, .999)


def eye_mesh(e):
    """Front of an eyeball with a slightly raised cornea; the picture is mapped straight on."""
    r, a = np.linspace(0, 1, 40), np.linspace(0, 2 * np.pi, 73)
    rr, aa = np.meshgrid(r ** .9 * np.radians(100), a, indexing="ij")
    p = np.stack([np.sin(rr) * np.cos(aa), np.sin(rr) * np.sin(aa), np.cos(rr)], -1)
    flat = np.linalg.norm(p[..., :2], axis=-1)
    p = p * (EYE_R * (1 + .030 * np.clip(1 - (flat / .42) ** 2, 0, 1) ** 2))[..., None]
    uv = np.stack([.5 + rr * np.cos(aa) / np.radians(200), .5 + rr * np.sin(aa) / np.radians(200)], -1)
    f = sheet(p, False)
    return p.reshape(-1, 3) + e, f, uv.reshape(-1, 2)


def eye_picture(size=2048):
    """Iris measured from the picture: pupil, two thin black rings, dark rim, gold that brightens downwards. The glints are drawn live by her.js, because they stay with the light, not with the gaze."""
    y, x = np.mgrid[:size, :size]; k = np.radians(100) * EYE_R / (size / 2)
    dx, dy = (x - size / 2) * k, (y - size / 2) * k
    d, a = np.hypot(dx, dy), np.arctan2(dy, dx)
    white, edge = np.array([203, 186, 193.]), np.array([176, 120, 126.])
    img = white + (edge - white) * smooth(.024, .044, d)[..., None]
    R = .0163; t = d / R; aa = k / R * 1.5
    g = nd.gaussian_filter1d(np.random.default_rng(5).normal(size=720), 1.0, mode="wrap")
    fibre = np.interp((a + np.pi) / (2 * np.pi) * 720, np.arange(720), g)
    iris = np.array([172, 100, 22.]) + (np.array([252, 192, 48.]) - np.array([172, 100, 22.])) * smooth(-.55, .50, dy / R)[..., None]; iris = iris * (1 - .20 * smooth(.62, .95, t))[..., None] + np.array([0, -14, -4.]) * smooth(.6, .95, t)[..., None]
    iris = iris * (1 + .05 * fibre * smooth(.2, .5, t))[..., None]
    band = lambda c, w: 1 - smooth(w * .55, w * 1.45, np.abs(t - c))
    ring = np.maximum(np.maximum(band(.33, .045), band(.63, .045)), 1 - smooth(.15, .21, t))
    ring = np.maximum(ring, .92 * smooth(.88, .97, t))
    iris = iris * (1 - ring[..., None]) + np.array([44, 24, 16.]) * ring[..., None]
    m = 1 - smooth(1 - .035, 1 + .035, t)[..., None]
    img = img * (1 - m) + iris * m
    return Image.fromarray(img.clip(0, 255).astype(np.uint8))


# ---------- neck and choker ----------
NECK_Y = np.arange(-.075, -.335, -.0022)
NECK_A = np.arange(0, 360, 1.0)
AXIS = np.array([X0, 0, -.045])
STONE = (599, 664, 913, 978)                                 # the choker's framed stone in the picture


def neck_surface(cast):
    a, y = np.meshgrid(np.radians(NECK_A), NECK_Y)
    d = np.stack([np.sin(a), np.zeros_like(a), np.cos(a)], -1)
    o = AXIS + np.stack([np.zeros_like(y), y, np.zeros_like(y)], -1)
    R, C, N = cast(o.reshape(-1, 3), d.reshape(-1, 3), 10)
    R, C, N = R.reshape(*a.shape, -1), C.reshape(*a.shape, -1, 3), N.reshape(*a.shape, -1)
    skin = np.isfinite(R) & (N > .15) & skinlike(C, 110, .42) & (C[..., 0].astype(int) - C[..., 2] > 22)
    k = skin.argmax(-1)[..., None]; r = np.take_along_axis(R, k, 2)[..., 0]; colour = np.take_along_axis(C, k[..., None], 2)[:, :, 0]
    band = np.abs(y + .185) < .026
    ok = skin.any(-1) & ~band & (r < .13 + 6 * np.clip(-.215 - y, 0, 1)) & (r > .05)
    ok = tidy(r, ok, .010, 60)
    base = .088 + .9 * np.clip(-.235 - y, 0, 1)
    s = fill(np.where(ok, r, 0), ok * 1.0, base, .8, True)
    tone = np.median(colour[ok], 0) if ok.any() else np.array([225, 190, 175])
    print("neck: %.0f%% seen, tone %s" % (100 * ok.mean(), tone))
    return s, o, d


CHOKER = lambda a: -.1747 - .019 * np.clip(np.cos(a), -1, 1)      # height of its middle: lowest at the front


def neck_tube(s):
    """Neck all the way round, from inside the head down to under the shoulders' edge."""
    s = s * (1 - .088 * smooth(-.172, -.215, NECK_Y)[:, None] * np.sin(np.radians(NECK_A))[None] ** 2)                    # under the strap it stays slim, as in the picture, and only then runs out into the shoulders
    s = s * (1 - .30 * smooth(-.222, -.262, NECK_Y))[:, None]               # dives under the shoulders, no ledge
    ring = nd.gaussian_filter(s, (2, 2), mode=("nearest", "wrap")); keep = NECK_Y > -.262; ring = ring[keep]; y = NECK_Y[keep]
    up = np.arange(.045, y[0], -.0044); ring = np.concatenate([np.repeat(ring[:1], len(up), 0), ring]); y = np.r_[up, y]; ring = ring * (1 - .22 * smooth(-.022, .012, y))[:, None]      # inside her head it draws in, out of sight
    a = np.radians(np.r_[NECK_A, 360]); r = np.c_[ring, ring[:, 0]]
    return np.stack([X0 + np.sin(a) * r, np.broadcast_to(y[:, None], r.shape), AXIS[2] + np.cos(a) * r], -1)


def front_depth(p, shape=(1312, 1199)):
    """The neck as the picture's camera sees it: its depth per pixel, nan beside it."""
    out = np.full(shape, np.nan); a = np.arange(p.shape[1]); f = (a <= 88) | (a >= 272); order = np.r_[a[a >= 272], a[a <= 88]]
    q = p[:, order]; u, v = project(q)
    from scipy.interpolate import griddata
    vv, uu = np.mgrid[700:1060:3, 380:900:3]; z = griddata((v.ravel(), u.ravel()), q[..., 2].ravel(), (vv, uu), method="linear")
    out[700:1060, 380:900] = np.repeat(np.repeat(z, 3, 0), 3, 1)[:360, :520]
    return out


LAND = ((0, 15, 30, 42, 55, 72, 95, 125, 180), (-.128, -.125, -.104, -.078, -.050, -.034, -.032, -.045, -.058))      # how high her head runs into her neck, by angle from the front


def neck_tone(way, y, land):
    """Her own skin at an angle round the neck (-180..180, minus = where the braid hangs) and a height. No picture is stretched here: one clear tone, deeper close under her head."""
    low = smooth(-.165, -.205, y)[..., None]; clear = np.array([223., 183, 175]) * (1 - low) + np.array([226., 189, 180]) * low
    dark = .14 * smooth(-10, -50, way) * smooth(-150, -80, way) * (1 - .6 * low[..., 0]) + np.interp(np.abs(way), (0, 40, 70, 95, 180), (.23, .21, .15, .11, .08)) * (1 - .45 * smooth(5, 45, way) * smooth(110, 70, way)) * np.exp(-np.clip(land - y, 0, None) / .055)
    return clear * (1 - dark[..., None] * np.array([1, 1.22, 1.25]))


def neck_texture(p):
    """The skin of the neck tube p, with the strap's soft shade."""
    h, w = 1024, 1536; q = np.stack([nd.zoom(p[..., c], (h / p.shape[0], w / p.shape[1]), order=1, grid_mode=True, mode="nearest") for c in range(3)], -1); way = np.broadcast_to(((np.linspace(0, 360, w) + 180) % 360 - 180)[None], (h, w)); y = q[..., 1]
    gap = np.abs(y - CHOKER(np.radians(way))) - .0215; return Image.fromarray((neck_tone(way, y, np.interp(np.abs(way), *LAND)) * (1 - .14 * np.exp(-np.maximum(gap, 0) / .0045))[..., None] * np.array([1, .99, .985])).clip(0, 255).astype(np.uint8))


def choker_mesh(p, photo):
    """A closed strap round the neck in the picture's own cloth, and its stone as a piece on top."""
    a = np.radians(np.arange(0, 361, 1.5)); half, thick = .0198, .0032
    y_, r = p[:, 0, 1], np.hypot(p[..., 0] - X0, p[..., 2] - AXIS[2]); ring = nd.gaussian_filter1d(r, 5, axis=0)
    prof = [(-.97, -.0004), (-1.0, .25 * thick), (-1.0, .65 * thick), (-.975, .92 * thick), (-.88, thick), (0, thick * 1.08), (.88, thick), (.975, .92 * thick), (1.0, .65 * thick), (1.0, .25 * thick), (.97, -.0004), (0, -.0004)][::-1]
    def at_(y, e, ang):
        i = np.interp(-y, -y_, np.arange(len(y_))); rr = nd.map_coordinates(ring, [i, np.degrees(ang)], order=1, mode="nearest")
        return np.stack([X0 + np.sin(ang) * (rr + e), y, AXIS[2] + np.cos(ang) * (rr + e)], -1)
    # The strap leans with the neck and touches it all round, so it neither cuts in nor stands off.
    ks = np.linspace(-1, 1, 9); own = np.array([np.hypot(*(at_(CHOKER(a) + k * half, 0, a)[:, [0, 2]] - (X0, AXIS[2])).T) for k in ks]); lean = nd.gaussian_filter1d((own[-1] - own[0]) / 2, 8, mode="wrap").clip(-.006, .006)
    flat = nd.gaussian_filter1d((own - ks[:, None] * lean).max(0), 4, mode="wrap") + .0009
    rows = [np.stack([X0 + np.sin(a) * (flat + k * lean + e), CHOKER(a) + k * half, AXIS[2] + np.cos(a) * (flat + k * lean + e)], -1) for k, e in prof]
    b = np.array(rows); n, w = b.shape[:2]; gy, gx = np.mgrid[:n, :w]; k = np.array([q for q, _ in prof])
    # Cloth: tone along the strap and shading across it, both measured in the picture.
    ang = np.linspace(-80, 80, 161); u, v = project(np.array([np.interp(np.radians(ang) % (2 * np.pi), a, b[n // 2, :, c]) for c in range(3)]).T)
    along = np.stack([np.mean([nd.map_coordinates(photo[..., c], [v + j, u], order=1) for j in range(-9, 10, 3)], 0) for c in range(3)], -1)
    ok = (np.ptp(along, axis=1) < 26) & (along.mean(1) > 165) & (np.abs(u - 635) > 44) & (np.abs(ang) < 62); print("choker: cloth seen at %d of 161 angles, tone %s" % (ok.sum(), along[ok].mean(0).round()))
    full = np.abs((np.arange(1024) / 1023 * 360 + 180) % 360 - 180) * np.where(np.arange(1024) < 512, 1, -1)
    tone = np.stack([nd.gaussian_filter1d(np.interp(full, ang[ok], along[ok, c]), 14, mode="wrap") for c in range(3)], -1) * (1 - .10 * smooth(60, 120, np.abs(full)))[:, None]; m_ = tone.mean(0); k_ = smooth(50, 100, np.abs(full))[:, None]; tone = tone * (1 - k_) + (m_ + (tone - m_) * .1) * k_
    tone = (tone.mean(1, keepdims=True) / tone.mean()) ** .45 * np.array([233., 230, 231])                                                              # clean white, with the picture's own shading
    # Fine white leather: a soft satin sheen, painted edges, and a row of small stitches along each side in the leather's own colour.
    hh, ww = 512, 8192; g = np.random.default_rng(6); t = np.linspace(1, -1, hh)[:, None]; q_ = np.abs(t); x = np.arange(ww)[None]
    across = 1 + .040 * np.exp(-((t - .30) / .42) ** 2) - .060 * smooth(.1, -1, t) + .050 * np.exp(-((q_ - .955) / .020) ** 2) - .11 * smooth(.972, 1, q_)
    grain = sum(a_ * (lambda f: f / f.std())(nd.gaussian_filter(g.normal(size=(hh, ww)), s_, mode=("nearest", "wrap"))) for s_, a_ in (((1.2, 1.2), .0050), ((4, 5), .0030), ((20, 160), .0040))) * smooth(.95, .88, q_)
    count = 118; phase = (x / ww * count) % 1; on = smooth(.10, .17, phase) * smooth(.74, .67, phase); slant = (phase - .42) * .012; row_ = q_ - .800 - slant
    seam = -.045 * np.exp(-(row_ / .046) ** 2) + on * (.085 * np.exp(-(row_ / .017) ** 2) - .085 * np.exp(-((row_ + .030 * np.sign(t)) / .012) ** 2)) - .09 * np.exp(-((phase - .92) / .045) ** 2 - (row_ / .018) ** 2)
    wide_ = np.stack([np.interp(np.linspace(0, 1023, ww), np.arange(1024), tone[:, c]) for c in range(3)], -1)
    u0, u1, v0, v1 = 597., 666., 911.5, 980.5; z = b[n // 2][0, 2]; c_ = ((u0 + u1) / 2 - U0) * (D - z) / F; mid = float(np.arcsin((c_ - X0) / flat[0])); wide1, tall1, slit = .0095, .0209, .0004          # two gold plates side by side, a hair taller than the strap
    ax = np.linspace(0, 2 * np.pi, ww); gap = np.abs(X0 + np.sin(ax) * np.interp(ax, a, flat) - c_) - 2 * wide1; near = np.where(np.cos(ax) > 0, .30 * np.exp(-np.clip(gap, 0, None) / .0018) + .07 * np.exp(-np.clip(gap, 0, None) / .008), 0)[None]          # the clasp's own shade on the leather
    light = (across + grain + seam) * (1 - near); img = Image.fromarray((wide_[None] * light[..., None] ** np.array([1, 1.06, 1.0])).clip(0, 255).astype(np.uint8))
    strap = (b.reshape(-1, 3), sheet(b, False), np.stack([gx / (w - 1), 1 - (1 - k[gy]) / 2 * .99 - .005], -1).reshape(-1, 2), img)
    # The clasp: two gold plates that meet in the middle, bent like the strap. The metal itself is drawn by her.js, which knows how the light falls.
    m_ = 96; an = np.linspace(0, 2 * np.pi, m_ + 1)[::-1]; ca, sa = np.cos(an), np.sin(an); q = 1 / (np.abs(ca) ** 16 + np.abs(sa) ** 16) ** (1 / 16); sq = np.stack([ca * q, sa * q], -1); V, Fc, UV, base = [], [], [], 0
    steps = ((0., -.0030), (0., .0024), (.0005, .0032), (.0012, .0035), (.0030, .0036), (.0060, .0036), (.0090, .0036))                       # in from the edge, height over the strap
    for side in (-1, 1):
        rows_ = []; uvs = []
        for inn, dz in steps:
            loc = sq * np.array([max(wide1 - inn, 0), tall1 - inn]); ang = mid + (side * (wide1 + slit) + loc[:, 0]) / flat[0]; k_ = loc[:, 1] / half; rr = np.interp(ang % (2 * np.pi), a, flat) + k_ * np.interp(ang % (2 * np.pi), a, lean) + thick + dz - .0010
            rows_.append(np.stack([X0 + np.sin(ang) * rr, CHOKER(ang) + loc[:, 1], AXIS[2] + np.cos(ang) * rr], -1)); uvs.append(np.stack([(.25 if side < 0 else .75) + loc[:, 0] / wide1 * .24, .5 + loc[:, 1] / tall1 * .49], -1))
        g_ = np.stack(rows_); V.append(g_.reshape(-1, 3)); f_ = sheet(g_, False) + base; Fc.append(f_); base += len(V[-1]); UV.append(np.stack(uvs).reshape(-1, 2))
        ring = np.arange(m_) + base - (m_ + 1); Fc.append(np.stack([np.full(m_, base), ring, ring + 1], -1)); V.append(g_[-1][:-1].mean(0, keepdims=True)); UV.append(np.stack(uvs)[-1][:-1].mean(0, keepdims=True)); base += 1
    stone = (np.concatenate(V), np.concatenate(Fc), np.concatenate(UV), Image.new("RGB", (8, 8), (205, 160, 90)))
    return strap, stone


def ear_mesh(side, surface):
    """A sculpted ear: folded rim, inner ridge, bowl, small front flap and lobe, on a leaf-shaped outline."""
    a, r = np.meshgrid(np.linspace(0, 2 * np.pi, 97), np.linspace(0, 1, 34))
    # Outline seen from the side: f towards the face, v up. Fuller at the top, narrow lobe.
    v = np.sin(a); f = np.cos(a)
    wide = .0285 * (1 + .20 * v - .16 * (v < 0) * v * v); lean = -.007 * v
    F_, V_ = r * f * wide + lean * r, r * v * .050
    bump = lambda f0, v0, sf, sv, h: h * np.exp(-((F_ - f0) / sf) ** 2 - ((V_ - v0) / sv) ** 2)
    rim = np.exp(-((r - .90) / .085) ** 2) * (.0062 * smooth(.95, .1, f) + .0015) * smooth(-.98, -.45, v)
    ridge = np.exp(-((r - .60) / .12) ** 2) * .0050 * smooth(.45, -.35, f) * smooth(-.85, -.3, v)
    h = rim + ridge + bump(.004, -.008, .0095, .0145, -.0125) + bump(.004, .017, .008, .006, -.0045) + bump(.0195, -.009, .0045, .0075, .0065) + bump(.003, -.040, .012, .010, .0030)
    h = h - .010 * smooth(.93, 1.0, r)                        # edge rolls back
    ang = np.radians(20); out = h + .010
    x = F_ * -np.sin(ang) + out * np.cos(ang); z = F_ * np.cos(ang) + out * np.sin(ang)
    front = np.stack([side * (x + .0165), V_, z], -1)
    back = np.stack([side * (x + .0165 - (.010 * (1 - r ** 3))), V_, z - .004 * (1 - r ** 3)], -1)
    p = np.concatenate([front, back[::-1]])
    p = p * .86 + (.176 - .0142 if side > 0 else -.152 + .0142, .074, .056)               # small, and close to her head
    # Its shading is worked out on a finer copy of the same shape: light from the front and above, dark hollows, warm thin skin.
    n, w = front.shape[:2]; a2, r2 = np.meshgrid(np.linspace(0, 2 * np.pi, 768), np.linspace(0, 1, 384)); at2 = [r2 * (n - 1), a2 / (2 * np.pi) * (w - 1)]
    big = lambda q: nd.map_coordinates(nd.gaussian_filter(q, 0), at2, order=3, mode="nearest"); y_, x_ = np.mgrid[-.058:.058:400j, -.040:.040:280j]; from scipy.interpolate import griddata
    Hh = griddata((V_.ravel(), F_.ravel()), h.ravel(), (y_, x_), method="linear"); hole = np.isnan(Hh); Hh = np.where(hole, np.nanmin(Hh), Hh); Hh = nd.gaussian_filter(Hh, 2.0); px = .116 / 399
    gy_, gx_ = np.gradient(Hh, px); nn = np.stack([-gx_, -gy_, np.ones_like(Hh)], -1); nn /= np.linalg.norm(nn, axis=-1, keepdims=True); lamp = np.array([.45, .55, .70]); lamp /= np.linalg.norm(lamp)
    light = .62 + .50 * np.clip(nn @ lamp, 0, 1); hollow = sum(np.clip(nd.gaussian_filter(Hh, q) - Hh, 0, None) * g_ for q, g_ in ((5, 95.), (14, 62.), (30, 26.))); light = nd.gaussian_filter(light * np.exp(-hollow), 1.2)
    shine = np.clip(nn @ (np.array([.3, .45, .84]) / np.linalg.norm([.3, .45, .84])), 0, 1) ** 40 * .10; pos = [(r2 * np.sin(a2) * .050 + .058) / px, (r2 * np.cos(a2) * np.interp(np.sin(a2), np.linspace(-1, 1, 201), .0285 * (1 + .20 * np.linspace(-1, 1, 201) - .16 * (np.linspace(-1, 1, 201) < 0) * np.linspace(-1, 1, 201) ** 2)) - .007 * np.sin(a2) * r2 + .040) / (.080 / 279)]
    L_ = np.clip(nd.map_coordinates(light, pos, order=1, mode="nearest"), .30, 1.08); S_ = nd.map_coordinates(shine, pos, order=1, mode="nearest")
    pink = np.stack([np.interp(L_, (.3, .6, .85, 1.08), c_) for c_ in ((116, 184, 222, 240), (50, 104, 160, 196), (52, 102, 157, 192))], -1) + 255 * S_[..., None]
    img = Image.fromarray(np.concatenate([pink, pink[::-1] * .92]).clip(0, 255).astype(np.uint8))
    gy, gx = np.mgrid[:2 * n, :w]; f_ = sheet(p, False); uv = np.stack([gx / (w - 1), 1 - (gy + .5) / (2 * n)], -1).reshape(-1, 2)
    # Its base runs from the rim straight onto the skin, a little wider all round: no gap, no floating edge.
    rim = p[n - 1]; mid = rim.mean(0); wide_ = mid + (rim - mid) * (1, 1.10, 1.22); c = wide_ - CENTRE; c = c / np.linalg.norm(c, axis=1, keepdims=True)
    root = CENTRE + c * (at(surface, np.degrees(np.arctan2(c[:, 0], c[:, 2])), np.degrees(np.arcsin(c[:, 1]))) - .003)[:, None]; k = np.linspace(0, 1, 12)[:, None]
    skirt = rim[None] + (root - rim)[None] * k[..., None]; skirt[..., 0] = rim[:, 0] + (root[:, 0] - rim[:, 0]) * k ** 1.25
    fy, fx = np.mgrid[:12, :w]; suv = np.stack([fx / (w - 1), 1 - (n - .5 + .9 * smooth(0, 6, fy)) / (2 * n)], -1)
    f2 = sheet(skirt, False) + 2 * n * w
    if side < 0: f_, f2 = f_[:, ::-1], f2[:, ::-1]
    # The base has its own strip of picture under the ear's: skin at the rim, sinking into the hair's shadow at the head.
    flat = np.asarray(img)[..., :3].astype(np.float32); H = len(flat); edge = nd.gaussian_filter1d(flat[H // 2 - 4:H // 2 + 4].mean(0), 6, axis=0, mode="wrap")
    fade = smooth(0, 1, np.linspace(-.05, 1.05, 72))[:, None, None]; ahead = smooth(-.75, .35, np.cos(np.linspace(0, 2 * np.pi, flat.shape[1])))[None, :, None]; sink = np.array([.86, .80, .79]) * (1 - ahead) + np.array([.50, .33, .34]) * ahead      # towards her face it lies in the lock's shadow
    fade = np.clip(fade * (1 + 1.6 * ahead), 0, 1); flat = np.concatenate([flat, edge[None] * (1 - fade) + edge[None] * sink * fade])
    uv[:, 1] = 1 - (1 - uv[:, 1]) * H / len(flat); suv = np.stack([fx / (w - 1), 1 - (H + 4 + fy / 11 * 64) / len(flat)], -1); flat = flat.clip(0, 255).astype(np.uint8); img = Image.fromarray(flat) if isinstance(img, Image.Image) else flat
    return np.concatenate([p.reshape(-1, 3), skirt.reshape(-1, 3)]), np.concatenate([f_, f2]), np.concatenate([uv, suv.reshape(-1, 2)]), img


# ---------- lashes ----------
def on_eyeball(px, e, lift=.0022):
    """Where a pixel of the picture lands on the eyelid (a sphere just over the eyeball)."""
    o = np.array([0, 0, D]); d = np.stack([(px[:, 0] - U0) / F, -(px[:, 1] - V0) / F, -np.ones(len(px))], -1)
    d /= np.linalg.norm(d, axis=1, keepdims=True); c = o - e
    b = d @ c; h = np.maximum(b * b - (c @ c - (EYE_R + lift) ** 2), 0)
    return o + d * (-b - np.sqrt(h))[:, None]


def lashes(seed=11):
    g = np.random.default_rng(seed); V, T = [], []
    def strand(root, out, length, bend, width):
        up = np.array([0, 1, 0.]); base = sum(len(v) for v in V); n = 7
        side = np.cross(out, up); side /= np.linalg.norm(side); nrm = np.cross(side, out)
        ring = []
        for t in np.linspace(0, 1, n):
            c = root + out * length * t + up * bend * length * t * t; w = width * (1 - t) ** .7 + 1e-5
            ring += [c + (side * np.cos(a) + nrm * np.sin(a)) * w for a in (0, 2.094, 4.189)]
        V.append(np.array(ring))
        for i in range(n - 1):
            for j in range(3):
                a, b = base + i * 3 + j, base + i * 3 + (j + 1) % 3
                T.extend([(a, b, a + 3), (b, b + 3, a + 3)])
    for e, ox, s, up, lo in ((EYES[0], OPENING[0], -1, range(0, 9), (9, 10, 11, 12, 13, 0)), (EYES[1], OPENING[1], 1, range(0, 8), (8, 9, 10, 11, 12, 13, 0))):
        # Order both rims from the inner corner outwards.
        for rim, idx, count, sign in (("up", up, 64, 1), ("low", lo, 0, -1)):
            if not count: continue
            idx = list(i for i in idx if i < len(ox)); c = np.array(ox)[idx]
            c = c[np.argsort(-s * c[:, 0])][::-1] if s > 0 else c[np.argsort(-c[:, 0])]
            if s > 0: c = c[np.argsort(c[:, 0])]
            k = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; k /= k[-1]
            t = np.sort(np.clip(np.linspace(.10, 1, count) + g.normal(0, .006, count), .08, 1))
            pts = on_eyeball(np.stack([np.interp(t, k, c[:, 0]), np.interp(t, k, c[:, 1]) - 3.2 * sign], -1), e)
            for q, p in zip(t, pts):
                n = (p - e) / np.linalg.norm(p - e)
                fan = np.array([s * (-.25 + 1.15 * q), sign * (.42 if sign > 0 else .55), 0]) + g.normal(0, .07, 3)
                out = n * .75 + fan * .8; out /= np.linalg.norm(out)
                size = (.011 + .013 * q ** 1.5) if sign > 0 else (.0055 + .0035 * q)
                strand(p - n * .0008, out, size * g.uniform(.8, 1.12), .42 if sign > 0 else -.15, .00042 if sign > 0 else .00026)
    return np.concatenate(V), np.array(T)
