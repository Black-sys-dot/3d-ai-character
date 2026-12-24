"""Hair made of separate strands: thin ribbons, each wearing its own column of colour taken along its own path."""
import numpy as np
from PIL import Image
from scipy import ndimage as nd

import clean_head as h
from clean_head import D, F, U0, V0, smooth
from solid import look

ACROSS = 8                                                   # texture columns per strand


def ribbons(paths, out, width, colour, tip=.30, root=.6, threads=.11):
    """paths, out: (strands, points, 3), out = the way each ribbon faces; colour: (strands, points, 3)."""
    N, n = paths.shape[:2]; t = np.gradient(paths, axis=1); t /= np.linalg.norm(t, axis=-1, keepdims=True) + 1e-9
    side = np.cross(t, out); side /= np.linalg.norm(side, axis=-1, keepdims=True) + 1e-9; k = np.linspace(0, 1, n)
    slim = (root + (1 - root) * smooth(0, .12, k)) * (tip + (1 - tip) * smooth(1, .72, k)); w = (width[:, None] / 2 * slim[None])[..., None]
    v = np.stack([paths - side * w, paths + side * w], 2)                      # strand, point, edge
    i = np.arange(N * n * 2).reshape(N, n, 2); a, b, c, d = i[:, :-1, 0], i[:, :-1, 1], i[:, 1:, 0], i[:, 1:, 1]
    f = np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([b, c, d], -1).reshape(-1, 3)])
    # Every ribbon shows several fine hairs. The columns are stacked in bands so the picture stays within what a graphics card takes.
    g = np.random.default_rng(N); per = 8192 // ACROSS; bands = -(-N // per); tall, pad = 160, 4; y = np.clip((np.arange(tall) - pad) / (tall - 1 - 2 * pad), 0, 1) * (n - 1); lo = np.minimum(y.astype(int), n - 2); m = (y - lo)[None, :, None]
    c_ = colour[:, lo] * (1 - m) + colour[:, lo + 1] * m; hair = nd.gaussian_filter1d(g.normal(size=(N, ACROSS)), .75, axis=1, mode='nearest') * 1.55; hair = 1 + threads * hair.clip(-1.8, 2.0); hair[:, [0, -1]] *= .95; hair /= hair.mean(1, keepdims=True)
    img = np.zeros((bands * tall, 8192 if bands > 1 else N * ACROSS, 3), np.uint8); at = np.arange(N); row, col = at // per, at % per
    for q in range(bands): s_ = at[row == q]; img[q * tall:(q + 1) * tall, :len(s_) * ACROSS] = (c_[s_][:, None] * hair[s_][:, :, None, None]).reshape(-1, tall, 3).transpose(1, 0, 2).clip(0, 255)
    u = (col[:, None, None] * ACROSS + np.array([.5, ACROSS - .5])[None, None]) / img.shape[1]; w_ = (row[:, None, None] * tall + pad + k[None, :, None] * (tall - 1 - 2 * pad) + .5) / img.shape[0]
    return v.reshape(-1, 3), f, np.stack(np.broadcast_arrays(u, 1 - w_), -1).reshape(-1, 2), Image.fromarray(img)


def wave(g, N, n, soft):
    """Slow wandering, a different one for every strand."""
    a = nd.gaussian_filter1d(g.normal(size=(N, n)), soft, axis=1, mode="nearest"); return a / a.std()


def lock(rgb, l, r, top, deep, behind, rows, push, count=1500, n=48, seed=1):
    """A hanging lock as a bundle. rgb = clean hair colour of the picture; behind = how far it reaches back per row."""
    g = np.random.default_rng(seed); ang = np.sort(g.uniform(-np.pi, np.pi, count)); rho = g.uniform(0, 1, count) ** .30; idx = np.arange(len(l)); k = np.linspace(0, 1, n)
    first = rows[0] + g.uniform(0, 40, count); last = np.where(g.random(count) < .45, g.uniform(rows[1] - 420, rows[1], count), rows[1] - np.array([190, 90, 0, 40, 120, 230])[np.clip(((rho * np.sin(ang) + 1) / 2 * 6).astype(int), 0, 5)] - 120 * g.random(count) ** 1.5)
    v = first[:, None] + (last - first)[:, None] * k[None]; L, R, T, Dp, B = (np.interp(v, idx, a) for a in (l, r, top, deep, behind))
    # The place in the bundle stays, it only breathes a little on the way down.
    x = rho[:, None] * np.sin(ang)[:, None] + .13 * wave(g, count, n, 9) * (.5 + k); c = rho[:, None] * np.cos(ang)[:, None] + .10 * wave(g, count, n, 9); x = np.clip(x, -1.06, 1.06)
    # Towards the end it comes apart into a few thin wisps of their own length, and some hairs never joined in.
    q = np.clip(((rho * np.sin(ang) + 1) / 2 * 6).astype(int), 0, 5); home = (np.linspace(-1.0, 1.0, 6) + g.normal(0, .12, 6))[q]; part = smooth(.50, 1, k)[None]; x = x * (1 - part) + (home[:, None] + .16 * x) * part
    stray = np.where(g.random(count) < .03, g.uniform(.10, .45, count), 0) * np.sign(np.sin(ang)); x = x + stray[:, None] * smooth(.15, .6, k)[None]
    z = T - Dp + np.where(c > 0, Dp * .92, B) * c - .0012; u = (L + R) / 2 + (R - L) / 2 * .86 * x
    p = np.stack([(u - U0) * (D - z) / F, -(v - V0) * (D - z) / F, z], -1); p = push(p, None, .0075); p = np.stack([nd.gaussian_filter1d(p[..., i], 2.2, axis=1, mode='nearest') for i in range(3)], -1)
    out = np.stack([np.sin(ang)[:, None] + 0 * x, .12 * g.normal(size=(count, 1)) + 0 * x, np.cos(ang)[:, None] + 0 * x], -1) + .35 * g.normal(size=(count, 1, 3))
    fold = np.clip(np.abs(x), 0, 1); s = np.sign(x) * np.where(fold > .86, 1.72 - fold, fold); col = look(rgb, (L + R) / 2 + (R - L) / 2 * s, v)
    col = threads_of(col, g, .07, 2.5); soft = np.stack([nd.gaussian_filter1d(col[..., i], 5, axis=1) for i in range(3)], -1); front = smooth(-.6, .9, c)
    q_ = np.array([.3, .59, .11]); hue = np.median(col.reshape(-1, 3), 0); hue = hue / (hue @ q_); own_ = soft @ q_; soft = hue * np.clip(own_, .62 * np.median(own_), 1.25 * np.median(own_))[..., None]
    lit = (.82 + .18 * front) * (.80 + .20 * smooth(.35, .95, rho))[:, None] * (1 + .10 * g.normal(size=(count, 1)).clip(-1.8, 1.8) * (1 - .6 * front)) * (1 + .05 * wave(g, count, n, 5))
    col = (col * front[..., None] + soft * (1 - front[..., None])) * lit[..., None] * (1 - .16 * smooth(.12, 0, k))[None, :, None]
    return ribbons(p, out, g.uniform(.0006, .0013, count), col, tip=.10, threads=.20)


# Wisps of her own that the picture does not show: way = (column, row, depth) from root to tip, hairs, spread at root / belly / tip in picture pixels.
SIDE_WISPS = [([(300, 330, -.052), (256, 520, -.062), (262, 690, -.074), (330, 846, -.094)], 13, (16, 13, 7)), ([(284, 420, -.076), (246, 590, -.088), (243, 720, -.094), (216, 806, -.090)], 6, (12, 10, 9)),
              ([(906, 380, -.054), (930, 560, -.062), (920, 750, -.070), (872, 916, -.068)], 13, (16, 13, 8)), ([(910, 450, -.076), (932, 640, -.088), (920, 810, -.094), (946, 922, -.088)], 7, (12, 10, 9)),
              ([(812, 740, -.092), (818, 850, -.084), (802, 915, -.070), (782, 956, -.060)], 9, (12, 10, 8))]
LOCK_WISPS = [(0, [(392, 560), (416, 720), (440, 870), (480, 1020)], 11, (6, 9, 9)), (0, [(372, 640), (356, 780), (352, 900), (376, 1010)], 7, (6, 8, 8)),
              (1, [(842, 560), (820, 740), (800, 890), (764, 1060)], 11, (6, 9, 9)), (1, [(868, 640), (888, 790), (896, 930), (876, 1060)], 8, (6, 9, 9))]


def wisps(ways, push=None, n=40, seed=31):
    """Thin locks that left the bundle: each follows its own curve, gathers towards the tip and ends at its own length."""
    from scipy.interpolate import CubicSpline
    g = np.random.default_rng(seed); P, O, K = [], [], []; k = np.linspace(0, 1, n)
    for way, count, (a, b, c) in ways:
        way = np.array(way, float); far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way[:, :2], axis=0), axis=1))]; line = CubicSpline(far / far[-1], way); end = 1 - .34 * g.random(count) ** 1.6; begin = .22 * g.random(count); at = begin[:, None] + k[None] * (end - begin)[:, None]; q = line(at)
        wide = np.interp(at, (0, .5, 1), (a, b, c)); place = g.normal(0, .6, (count, 2)); u = q[..., 0] + wide * (place[:, :1] + .42 * wave(g, count, n, 9)); z = q[..., 2] + wide * (place[:, 1:] + .28 * wave(g, count, n, 7)) * .0007; v = q[..., 1]
        P.append(np.stack([(u - U0) * (D - z) / F, -(v - V0) * (D - z) / F, z], -1)); O.append(np.stack([.5 * g.normal(size=(count, 1)) + 0 * u, 0 * u, 1 + 0 * u], -1)); light = .86 + .30 * g.random((count, 1)); K.append((np.array([122, 58, 66.]) + np.array([62, 40, 42.]) * smooth(.0, .75, k)[None, :, None]) * light[..., None])
    P = np.concatenate(P); P = P if push is None else push(P, None, .0075); return ribbons(P, np.concatenate(O), g.uniform(.0004, .0008, len(P)), np.concatenate(K), tip=.12, root=.4, threads=.20)


def middle(alpha, tubes):
    """Where the picture itself may lie on the front locks: their calm middle. Edges, gaps and tips belong to the strands."""
    vv, uu = np.mgrid[:alpha.shape[0], :alpha.shape[1]]; out = np.zeros(alpha.shape, np.float32)
    for l, r, *_ in tubes: m, w = ((l + r) / 2)[:, None], ((r - l) / 2)[:, None]; out = np.maximum(out, smooth(1.02, .52, np.abs(uu - m) / np.maximum(w, 1)))
    solid = nd.binary_erosion(nd.binary_opening(alpha > .86, structure=np.ones((21, 5))), structure=np.ones((3, 5))); return out * smooth(.25, .95, nd.gaussian_filter(solid.astype(np.float32), (9, 2.6))) * smooth(1030, 880, vv)


# Fine loose hairs that leave the front locks and come to rest on the choker, her neck and her chest: lock, way in picture pixels, hairs, spread at root / middle / tip.
STRAYS = [(0, [(428, 740), (446, 860), (466, 960), (488, 1040), (506, 1104), (512, 1150)], 3, (5, 8, 11)), (0, [(436, 800), (458, 930), (482, 1030), (520, 1112), (562, 1168)], 3, (5, 7, 11)), (0, [(452, 960), (478, 1060), (518, 1150), (566, 1214), (588, 1228)], 7, (6, 7, 9)),
          (0, [(430, 700), (452, 800), (468, 890), (478, 980), (480, 1060)], 2, (4, 6, 7)),
          (1, [(818, 800), (812, 930), (794, 1026), (768, 1094), (730, 1150)], 3, (6, 8, 11)), (1, [(826, 900), (822, 1010), (802, 1100), (770, 1166), (728, 1206)], 6, (7, 8, 10)), (1, [(852, 860), (868, 970), (866, 1064), (840, 1150), (800, 1216)], 4, (7, 8, 10)),
          (1, [(812, 700), (796, 790), (786, 878), (786, 960), (792, 1040)], 2, (5, 6, 7))]


def strays(tubes, skin, n=56, seed=57):
    """skin = depth of her neck and chest per picture pixel. Every hair keeps its own curve, falls onto what lies under it and stays a hair's breadth above."""
    from scipy.interpolate import CubicSpline
    g = np.random.default_rng(seed); skin = nd.gaussian_filter(np.nan_to_num(skin, nan=-.1), 3); k = np.linspace(0, 1, n); P, O, K, B = [], [], [], []
    for side, way, count, (a, b, c) in STRAYS:
        way = np.array(way, float); far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]; line = CubicSpline(far / far[-1], way); l, r, top, deep, _ = tubes[side]
        for _ in range(count):
            at = g.uniform(0, .16) + k * (g.uniform(.74, 1.0) - .10); q = line(at); wide = np.interp(at, (0, .5, 1), (a, b, c)); own = g.normal(0, .55); curl = nd.gaussian_filter1d(g.normal(size=n), 12, mode="nearest"); curl /= np.abs(curl).max()
            u = q[:, 0] + wide * (own + .26 * curl) + (1 if side == 0 else -1) * g.uniform(-.2, 1) * 6 * smooth(.6, 1, k) ** 2; v = q[:, 1] + 3 * curl
            strap = .0058 * smooth(896, 908, v) * smooth(992, 980, v); rest = nd.map_coordinates(skin, [v, u], order=1, mode="nearest") + strap + .0022; root = np.interp(v, np.arange(len(top)), top - .3 * deep); fall = smooth(.42, 1.0, k); z = root * (1 - fall) + rest * fall
            z = nd.gaussian_filter1d(np.maximum(z, rest), 2.2, mode="nearest"); P.append(np.stack([(u - U0) * (D - z) / F, -(v - V0) * (D - z) / F, z], -1)); O.append(np.stack([.4 * g.normal() + 0 * k, 0 * k, 1 + 0 * k], -1))
            K.append((np.array([150, 74, 82.]) + np.array([52, 34, 36.]) * smooth(0, .8, k)[:, None]) * g.uniform(.84, 1.14)); B.append(g.uniform(.00042, .00080))
    return ribbons(np.stack(P), np.stack(O), np.array(B), np.stack(K), tip=.10, root=.5, threads=.12)


# Hair that runs low round her nape into the start of the braid: (x, y, z), locks, spread along the way.
SWEEPS = [([(.186, -.020, -.082), (.156, -.084, -.122), (.092, -.113, -.178), (.010, -.114, -.208), (-.062, -.096, -.206), (-.104, -.112, -.188)], 4, (.007, .013, .017, .017, .013, .008))]


def fibres(photo, part):
    """Real hair to put on other shapes: both front locks of the close-up, straightened, as light and dark around their own soft tone."""
    out = []
    for l, r, *_ in part["tubes"]:
        y = np.arange(492, 1000); w = int(np.median((r - l)[y])) - 12; u = (l[y] + 6)[:, None] + (r - l - 12)[y][:, None] * np.linspace(0, 1, w)[None]; a = look(photo, u, np.repeat(y[:, None], w, 1), 1)
        out.append((a / np.stack([nd.gaussian_filter(a[..., i], (42, 13), mode="nearest") for i in range(3)], -1)).clip(.45, 1.8))
    a, b = out; n = 12; t = np.linspace(0, 1, n)[None, :, None]; out = np.concatenate([a[:, :-n], a[:, -n:] * (1 - t) + b[:, :n] * t, b[:, n:]], 1); return .8 * out.mean(-1, keepdims=True) + .2 * out      # light and dark only: its own colour differences turn grey on other hair


def wear(real, x, y):
    """The real hair at x across, y along (both in picture pixels), endless by mirroring."""
    y, x = np.broadcast_arrays(y, x); return np.stack([nd.map_coordinates(real[..., i], [y, x], order=1, mode="mirror") for i in range(3)], -1)


def threads(real, x, y, power=.45, amount=.105, seed=7):
    """Hair on solid locks: the real hair's light and dark, held back, with fine straight threads through it. Real hair alone wobbles and looks like wood grain."""
    g = np.random.default_rng(seed); many = nd.gaussian_filter1d(g.normal(size=(8, 4096)), .8, axis=1, mode="wrap"); many /= many.std(); y, x = np.broadcast_arrays(np.asarray(y, float), np.asarray(x, float)); turn = lambda q: 7 - np.abs(q % 14 - 7); a = wear(real, x, y) ** power
    return a * (1 + amount * nd.map_coordinates(many, [turn(y / 420), (x * 1.7) % 4095], order=1, mode="nearest").clip(-2, 2.2) + .8 * amount * nd.map_coordinates(many, [turn(y / 900 + 2.5), (x * .33 + 811) % 4095], order=1, mode="nearest").clip(-2, 1.6))[..., None]


PIXEL = .000705                                              # size of one close-up pixel on her


def bundles(parts, real, colours, seed, around=48, wide=288, tall=1536, rough=1.12):
    """Solid locks of hair. parts: (middle line, A, B, ra, rb, light(e, k) on a grid, twist per point). One mesh, one picture."""
    g = np.random.default_rng(seed); V, Fc, UV, img = [], [], [], []; e = np.linspace(0, 2 * np.pi, around + 1); et = (np.arange(wide) + .5) / wide * 2 * np.pi; total = len(parts) * (wide + 8); base = 0
    for q, (mid, A, B, ra, rb, light, twist) in enumerate(parts):
        n = len(mid); k = np.linspace(0, 1, n); kt = np.linspace(0, 1, tall); ridge = nd.gaussian_filter(g.normal(size=(n, around)), (n / 9, 1.1), mode=("nearest", "wrap")); ridge = 1 + .045 * ridge / ridge.std(); ridge = np.concatenate([ridge, ridge[:, :1]], 1)
        V.append((mid[:, None] + A[:, None] * (np.sin(e)[None] * ra[:, None] * ridge)[..., None] + B[:, None] * (np.cos(e)[None] * rb[:, None] * ridge)[..., None]).reshape(-1, 3))
        a = np.arange(n * (around + 1)).reshape(n, -1) + base; base += a.size; Fc.append(np.concatenate([np.stack([a[:-1, :-1], a[1:, :-1], a[:-1, 1:]], -1).reshape(-1, 3), np.stack([a[:-1, 1:], a[1:, :-1], a[1:, 1:]], -1).reshape(-1, 3)]))
        UV.append(np.stack(np.broadcast_arrays((q * (wide + 8) + 4 + e[None] / (2 * np.pi) * wide) / total, (1 - k)[:, None]), -1).reshape(-1, 2))
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(mid, axis=0), axis=1))]; turn = np.interp(kt, k, twist)[:, None]; size = np.median((ra + rb) / 2) / PIXEL
        # Unrolled from the back seam: mirrored halves, so the hair meets itself without a cut.
        x = np.abs((et[None] + turn + np.pi) % (2 * np.pi) - np.pi) * size + 61 * q + (et[None] > np.pi) * 0; hair = threads(real, x + 5 * np.sin(kt * 5 + q)[:, None], np.repeat((np.interp(kt, k, s) / PIXEL + 173 * q)[:, None], wide, 1), .72, .15)
        clump = nd.gaussian_filter(g.normal(size=(tall // 4, wide)), (46, 5), mode=("nearest", "wrap")); clump = nd.zoom(clump / clump.std(), (4, 1), order=1); c = tone(colours, light(et[None], kt[:, None]) + .055 * clump) * hair ** rough
        c = np.concatenate([c[:, -4:], c, c[:, :4]], 1); img.append(c)
    return np.concatenate(V), np.concatenate(Fc), np.concatenate(UV), Image.fromarray(np.concatenate(img, 1).clip(0, 255).astype(np.uint8))


def sweeps(colours, form, real, n=44, seed=41):
    from scipy.interpolate import CubicSpline
    from cap import C, angles
    k = np.linspace(0, 1, n); shell = form[2]; parts = []
    for way, tufts_, wide in SWEEPS:
        way = np.array(way); far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]; far /= far[-1]; line = CubicSpline(far, way)(k); t = np.gradient(line, axis=0); t /= np.linalg.norm(t, axis=-1, keepdims=True)
        out = (line - C) * np.array([1, .35, 1]); out -= t * np.sum(out * t, -1, keepdims=True); out /= np.linalg.norm(out, axis=-1, keepdims=True); up = np.cross(t, out); w = np.interp(k, far, wide)
        for a in np.linspace(-1, 1, tufts_) * .8:
            q = line + up * (w * (a + .10 * np.sin(k * 5 + 9 * a)))[:, None]; T, A = angles(q); idx = [np.clip(T, 0, len(shell) - 1), (A + 180) % 360]; s = np.stack([nd.map_coordinates(shell[..., i], idx, order=1, mode="nearest") for i in range(3)], -1)
            r, rs = np.linalg.norm(q - C, axis=-1), np.linalg.norm(s - C, axis=-1); lift = np.maximum(rs + .001 + .0012 * np.cos(7 * a) - r, 0) * smooth(1, .85, k) * smooth(.05 + .10 * (a + 1), .55 + .10 * (a + 1), k) + (rs - .012 - r) * smooth(.55, .10, k); q = q + (q - C) / r[:, None] * nd.gaussian_filter1d(lift, 2., mode="nearest")[:, None]
            body = (.10 + .90 * smooth(0, .55, k)) * (.55 + .45 * smooth(1, .8, k)); light = lambda e, m, a=a: .30 + .30 * np.cos(e).clip(0) ** 1.4 + .16 * np.exp(-((m - .5 - .08 * a) / .16) ** 2) - .30 * smooth(.80, 1, m) - .22 * smooth(.55, 1, np.abs(np.sin(e))) - .15 * smooth(.3, 0, m)
            parts.append((q, up, out, w * 1.25 / tufts_ * body, .0052 * body * smooth(.05, .75, k) + .0002, light, .25 * np.sin(k * 4 + a)))
    return bundles(parts, real, colours, seed, around=24, wide=200, tall=900)


def threads_of(c, g, amount, along=4.):
    """Each strand keeps one calm colour along its length, lighter or darker than its neighbours, as single hairs do."""
    c = np.stack([nd.gaussian_filter1d(c[..., i], along, axis=1, mode="nearest") for i in range(3)], -1); e = g.normal(size=(len(c), 1, 1)).clip(-1.7, 2.2); e = 1 + amount * (e + .22 * (e ** 2 - 1)); return c * e * np.array([1, .985, .985]) ** ((e - 1) * -8)


# Lower lid line of each eye (right, left), from one corner to the other: x range, height, depth. The same numbers close the lids in her.js.
LIDS = [((-.0943, -.0288), (.1005, .0968, .0947, .0934, .0929, .0923, .0925, .0927, .0930, .0935, .0940, .0945, .0949), (.1927, .1957, .1985, .2008, .2024, .2035, .2042, .2045, .2044, .2041, .2038, .2036, .2038)),
        ((.0579, .1227), (.0969, .0962, .0956, .0953, .0949, .0945, .0944, .0949, .0952, .0959, .0972, .0988, .1033), (.2054, .2047, .2044, .2042, .2040, .2037, .2033, .2025, .2013, .1996, .1973, .1945, .1915))]


def lashes(count=96, n=14, seed=21):
    """The lashes of her shut eyes: a soft fan along the lid line, longer towards the outer corner, curling up a little at the tips."""
    g = np.random.default_rng(seed); P, O = [], []; k = np.linspace(0, 1, n)[None]
    for side, ((x0, x1), low, deep) in zip((-1, 1), LIDS):
        out = np.sort(g.uniform(.24, .99, count)); s = out if side > 0 else 1 - out                        # 1 = outer corner
        x = x0 + (x1 - x0) * s; y = np.interp(s, np.linspace(0, 1, 13), low) - .0010; z = np.interp(s, np.linspace(0, 1, 13), deep) + .0012
        long_ = (.0035 + .0092 * smooth(.2, .80, out)) * g.uniform(.72, 1.1, count); lean = side * (np.interp(out, (0, .3, 1), (-.35, .05, 1.15)) + g.normal(0, .10, count))
        d = long_[:, None] * k; P.append(np.stack([x[:, None] + lean[:, None] * d * (.75 + .35 * k), y[:, None] - d * (1 - .52 * k), z[:, None] + d * (.55 + .30 * k)], -1)); O.append(np.broadcast_to([0, .25, 1.], P[-1].shape))
    P = np.concatenate(P); col = np.broadcast_to(np.array([46, 24, 26.]), P.shape) * (1 + .5 * k[..., None]); return ribbons(P, np.concatenate(O), np.full(len(P), .00080), col, tip=.12, root=1., threads=.05)


def calm_(c, k=.10):
    q = c @ np.array([.3, .59, .11]); return c * (1 - k) + q[..., None] * k


def ramp(rgb, ok, steps=64):
    """The braid's colours in the picture, from its darkest groove to its brightest strand."""
    c = rgb[ok]; q = c @ np.array([.3, .59, .11]); o = np.argsort(q); parts = np.array_split(c[o], steps); r = np.array([p.mean(0) for p in parts]); return nd.gaussian_filter1d(r, 1.5, axis=0, mode="nearest")


def tone(colours, q):
    q = .09 + .91 * np.clip(q, 0, 1) * (len(colours) - 1); return np.stack([np.interp(q, np.arange(len(colours)), colours[:, i]) for i in range(3)], -1)


def even(way, n):
    from scipy.interpolate import CubicSpline, PchipInterpolator
    way = np.asarray(way, float); k = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way[:, :3], axis=0), axis=1))]; p = CubicSpline(k, way[:, :3])(np.linspace(0, k[-1], 2000)); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    w = PchipInterpolator(k, way[:, 3])(np.linspace(0, k[-1], 2000)); at = np.linspace(0, s[-1], n); return np.stack([np.interp(at, s, p[:, i]) for i in range(3)], -1), np.interp(at, s, w), at


def braid(way, face, colours, real, level, pitch=.235, over=1, count=130, n=220, seed=2):
    """Three solid bundles woven round one line, with single hairs over them. way: x, y, z, half width; face: which way the flat side of the braid looks, per point; level: picture row where a bundle reaches the outer side, so the weave falls in with the picture's."""
    g = np.random.default_rng(seed); p, half, s = even(way, n); f = np.stack([np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(face)), np.asarray(face, float)[:, i]) for i in range(3)], -1); k_ = np.linspace(0, 1, n)
    t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); b = f - t * np.sum(f * t, 1, keepdims=True); b = nd.gaussian_filter1d(b, 14, axis=0, mode="nearest"); b /= np.linalg.norm(b, axis=1, keepdims=True); a = np.cross(t, b)
    row = V0 - F * p[:, 1] / (D - p[:, 2]); low = np.arange(n) > n // 2; start = np.pi / 2 - 2 * np.pi * np.interp(level, row[low], s[low]) / pitch
    parts, paths, outs, cols, widths = [], [], [], [], []
    for k in range(3):
        w = 2 * np.pi * (s / pitch + k / 3) + start; mid = p + a * (.50 * half * np.sin(w))[:, None] + b * (over * .27 * half * np.sin(2 * w))[:, None]
        T = np.gradient(mid, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); B = b - T * np.sum(b * T, 1, keepdims=True); B /= np.linalg.norm(B, axis=1, keepdims=True); A = np.cross(T, B); ra, rb = half * .53, half * .41
        # Light: the crown of a bundle shines, its edges and the places where it dives under the next one are deep.
        def light(e, m, w=w, A=A, B=B):
            at = lambda q: np.interp(m[..., 0], k_, q)[:, None] if np.ndim(m) == 2 else np.interp(m, k_, q)
            w_ = at(w); sa, cb = np.sin(e), np.cos(e); face_ = cb / np.sqrt(cb ** 2 + .10); lies = over * np.sin(2 * w_) * face_; along = np.cos(w_); up = sa * at(A[:, 1]) + cb * at(B[:, 1])
            return .25 - .22 * smooth(.16, .03, np.asarray(m)) + .32 * np.abs(cb) ** 1.8 + .30 * lies * np.abs(cb) + .10 * up - .40 * smooth(.60, 1.0, np.abs(sa)) - .26 * smooth(.1, -.9, lies) + .20 * np.exp(-((along * face_ - .1) / .34) ** 2) * smooth(-.35, .25, lies)
        parts.append((mid, A, B, ra, rb, light, .55 * np.sin(w)))
        ang = g.uniform(-np.pi, np.pi, count); loose = g.random(count) < .30; rr = 1.0 + .035 * g.random((count, 1)) + loose[:, None] * np.abs(wave(g, count, n, 26)) * .13; th = ang[:, None] + .55 * np.sin(w)[None] + .16 * wave(g, count, n, 16); sa, cb = np.sin(th), np.cos(th)
        paths.append(mid[None] + A[None] * (rr * sa * ra)[..., None] + B[None] * (rr * cb * rb)[..., None]); o = A[None] * (sa * rb)[..., None] + B[None] * (cb * ra)[..., None]; outs.append(o / np.linalg.norm(o, axis=-1, keepdims=True) + .2 * g.normal(size=(count, 1, 3)))
        shine = np.stack([light(th[i], k_) for i in range(count)]); cols.append(tone(colours, shine + .10 + .12 * g.normal(size=(count, 1)).clip(-1.5, 2))); widths.append(g.uniform(.0004, .0009, count))
    return bundles(parts, real, colours, seed), ribbons(np.concatenate(paths), np.concatenate(outs), np.concatenate(widths), np.concatenate(cols), tip=.8, root=.8, threads=.10)


unit = lambda q: q / (np.linalg.norm(q, axis=-1, keepdims=True) + 1e-12)
SUN = np.array([-.30, .80, .52]) / np.linalg.norm([-.30, .80, .52])


def tuck(p, back=False):
    """At the nape her hair draws in towards her neck, so the braid starts there and not at the back of her skull (as in side.webp). back = undo it. her.js knows the same numbers."""
    p = np.array(p, float); t = ((.17 - p[..., 1]) / .30).clip(0, 1); s = .55 * np.sqrt(1 - .75 * t * t) + .45 * (1 - .5 * t * t * (3 - 2 * t)); z = p[..., 2]; p[..., 2] = np.where(z < -.04, -.04 + (z + .04) * (1 / s if back else s), z); return p


class Weave:
    """Where the three sections of the braid run, and how light falls on them."""
    def __init__(self, way, face, level, pitch=.277, n=260):
        self.n = n; self.p, self.half, self.s = p, half, s = even(way, n); f = np.stack([np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(face)), np.asarray(face, float)[:, i]) for i in range(3)], -1)
        t = unit(np.gradient(p, axis=0)); self.b = b = unit(nd.gaussian_filter1d(f - t * np.sum(f * t, 1, keepdims=True), 14, axis=0, mode="nearest")); self.a = a = np.cross(t, b); row = V0 - F * p[:, 1] / (D - p[:, 2]); low = np.arange(n) > n // 2; each = pitch * (1 - .22 * smooth(.34, .16, s)); phase = 2 * np.pi * np.r_[0, np.cumsum(np.diff(s) * 2 / (each[1:] + each[:-1]))]; start = np.pi / 2 - np.interp(level, row[low], phase[low])                       # woven a little tighter at the back
        rise = .20 + .80 * smooth(.022, .108, s); self.p = p = p - b * (.040 * smooth(.075, .0, s))[:, None]; self.body = []                       # the sections start thin and deep inside her hair: what shows there are the locks that run into them
        for k in range(3):
            w = phase + 2 * np.pi * k / 3 + start; mid = p + a * (.50 * half * rise * np.sin(w))[:, None] + b * (.28 * half * rise * np.sin(2 * w))[:, None]; T = unit(np.gradient(mid, axis=0)); B = unit(b - T * np.sum(b * T, 1, keepdims=True)); A = np.cross(T, B)
            full = (1 + .10 * np.cos(2 * w - .5)) * rise; self.body.append((w, mid, A, B, half * .58 * full, half * .48 * full))

    def hidden(self, P, own, rows):
        """How deep points P (rows x m x 3) lie in the other sections: below 1 = inside one."""
        out = np.full(P.shape[:2], 9.)
        for j, (_, m_, A_, B_, ra_, rb_) in enumerate(self.body):
            if j == own: continue
            for off in range(-30, 31, 6):
                i = np.clip(rows + off, 0, self.n - 1).astype(int); q = P - m_[i][:, None]; along = np.abs(np.sum(q * np.cross(A_[i], B_[i])[:, None], -1)) / self.half[i][:, None]; out = np.minimum(out, np.sqrt((np.sum(q * A_[i][:, None], -1) / ra_[i][:, None]) ** 2 + (np.sum(q * B_[i][:, None], -1) / rb_[i][:, None]) ** 2 + (2.2 * along) ** 2))
        return out

    def shine(self, P, N, T, own, out, rows=None):
        """Brightness 0..1 at points P (rows x m x 3) of section `own`; out = away from the middle of that section."""
        press = smooth(.98, 1.95, self.hidden(P, own, np.linspace(0, self.n - 1, len(P)) if rows is None else rows)) ** 1.25; rise = np.sum(N * out, -1); L = SUN * np.array([1, 1, 0]) + np.array([0, 0, 1.]) * .52 * np.sign(N[..., 2:3]) * smooth(0, .4, np.abs(N[..., 2:3])); L = unit(L); H_ = unit(L + N * 1.1); th = np.sum(T * H_, -1); gloss = np.sqrt((1 - th ** 2).clip(0, 1)); lit = np.sum(N * L, -1).clip(-1, 1)
        return -.05 + press * (.23 + .20 * lit + .20 * smooth(.1, 1., rise) + .34 * gloss ** 18 + .12 * gloss ** 6) - .16 * smooth(.35, -.4, rise)


def plait(weave, colours, real, seed=2, inner=13):
    """The braid as it is in life: three sections, each a handful of smaller locks that run side by side, spread over the crown and dive under the next section.
    Light is worked out per spot: sheen across the hairs, deep shade where sections press on each other. Same weave as the picture's, so its front can lie on it."""
    g = np.random.default_rng(seed); n, p, half, s, a, b, body, shine = (getattr(weave, q) for q in ("n", "p", "half", "s", "a", "b", "body", "shine"))
    tall, wide = 420, 30; kt = np.linspace(0, 1, tall); et = (np.arange(wide) + .5) / wide * 2 * np.pi; row_ = kt * (n - 1); one = lambda q: np.interp(row_, np.arange(n), q); parts, paths, outs, cols, widths = [], [], [], [], []
    for k, (w, mid, A, B, ra, rb) in enumerate(body):
        # The body of the section: one full piece of hair, so no dark gap opens between the locks lying on it.
        eb = (np.arange(wide) + .5) / wide * 2 * np.pi; c_, A_, B_, T_ = (np.stack([one(q[:, i]) for i in range(3)], -1)[:, None] for q in (mid, A, B, np.gradient(mid, axis=0))); T_ = unit(T_); sb, cb_ = np.sin(eb)[None, :, None], np.cos(eb)[None, :, None]; ra1, rb1 = one(ra)[:, None, None], one(rb)[:, None, None]
        Pt = c_ + A_ * sb * ra1 + B_ * cb_ * rb1; N = unit(A_ * sb * rb1 + B_ * cb_ * ra1); q0 = nd.gaussian_filter(shine(Pt, N, T_ + 0 * Pt, k, N) - .03, (2, 1), mode=("nearest", "wrap")); q0 = np.concatenate([q0[:, -1:], q0, q0[:, :1]], 1)
        parts.append((mid, A, B, ra * .95, rb * .95, lambda e, m, q=q0: nd.map_coordinates(q, np.broadcast_arrays(np.asarray(m, float) * (tall - 1), np.asarray(e, float) / (2 * np.pi) * wide + .5), order=1, mode="nearest"), .5 * np.sin(w)))
        turn = .50 * np.sin(w) + .35 * k; seat = np.linspace(0, 2 * np.pi, inner, endpoint=False) + g.normal(0, .10, inner)
        for j in range(inner):
            deep = .73 + .025 * g.normal() + .025 * wave(g, 1, n, 22)[0]; th = seat[j] + turn + .08 * wave(g, 1, n, 30)[0]; fat = g.uniform(.92, 1.12) * (1 + .07 * wave(g, 1, n, 18)[0]); c = mid + A * (np.sin(th) * ra * deep)[:, None] + B * (np.cos(th) * rb * deep)[:, None]
            O = unit(A * (np.sin(th) * rb)[:, None] + B * (np.cos(th) * ra)[:, None]); T = unit(np.gradient(c, axis=0)); O = unit(O - T * np.sum(O * T, 1, keepdims=True)); X = np.cross(T, O); rx, ro = (ra + rb) / 2 * .47 * fat, (ra + rb) / 2 * .275 * fat
            c_, X_, O_, T_, m_ = (np.stack([one(q[:, i]) for i in range(3)], -1)[:, None] for q in (c, X, O, T, mid)); se, ce = np.sin(et)[None, :, None], np.cos(et)[None, :, None]; Pt = c_ + X_ * se * one(rx)[:, None, None] + O_ * ce * one(ro)[:, None, None]; N = unit(X_ * se * one(ro)[:, None, None] + O_ * ce * one(rx)[:, None, None]); away = unit(Pt - m_)
            v_ = shine(Pt, N, T_ + 0 * Pt, k, away) + .032 * g.normal(); groove = smooth(.60, 1., np.abs(np.sin(et)))[None] * .085 + smooth(.1, -.5, np.cos(et))[None] * .10; v_ = nd.gaussian_filter(v_ - groove, (3, 1.1), mode=("nearest", "wrap")); wrap_ = np.concatenate([v_[:, -1:], v_, v_[:, :1]], 1)
            parts.append((c, X, O, rx, ro, lambda e, m, q=wrap_: nd.map_coordinates(q, np.broadcast_arrays(np.asarray(m, float) * (tall - 1), np.asarray(e, float) / (2 * np.pi) * wide + .5), order=1, mode="nearest"), .5 * np.sin(w + j)))
        # Single hairs over it; some leave the section for a while, a few stand off for good.
        count = 430; ang = g.uniform(-np.pi, np.pi, count); th = ang[:, None] + turn[None] + .18 * wave(g, count, n, 18); free = g.random(count) < .16; lift = 1.0 + .022 * g.random((count, 1)) + free[:, None] * np.abs(wave(g, count, n, 30)) * .11; sa, cb = np.sin(th), np.cos(th)
        path = mid[None] + A[None] * (lift * sa * ra)[..., None] + B[None] * (lift * cb * rb)[..., None]; o = unit(A[None] * (sa * rb)[..., None] + B[None] * (cb * ra)[..., None]); q = shine(path.transpose(1, 0, 2), o.transpose(1, 0, 2), unit(np.gradient(path, axis=1)).transpose(1, 0, 2), k, o.transpose(1, 0, 2)).T
        paths.append(path); outs.append(o + .2 * g.normal(size=(count, 1, 3))); cols.append(tone(colours, np.maximum(q, .10) + .05 + .075 * g.normal(size=(count, 1)).clip(-1.3, 2))); widths.append(g.uniform(.0003, .00065, count))
    # Flyaways: short hairs that spring out of the weave and curve back towards it.
    many = 150; base = g.uniform(.04, .97, many); long = g.uniform(.05, .13, many); e = np.linspace(0, 1, n); path = []; outw = []
    for i in range(many):
        at = np.clip(base[i] + long[i] * e, 0, 1) * (n - 1); q = lambda m: np.stack([np.interp(at, np.arange(n), m[:, j]) for j in range(3)], -1); h_ = np.interp(at, np.arange(n), half); th = g.uniform(-np.pi, np.pi) + .7 * g.normal() * e; out = q(a) * np.sin(th)[:, None] + q(b) * np.cos(th)[:, None] * .8
        r_ = h_ * (.86 + g.uniform(.06, .27) * np.sin(np.pi * e * g.uniform(.55, 1.)) ** 1.2 + .03 * np.sin(e * g.uniform(4, 9))); path.append(q(p) + out * r_[:, None]); outw.append(unit(out))
    paths.append(np.stack(path)); outs.append(np.stack(outw)); cols.append(tone(colours, g.uniform(.38, .72, (many, 1)) + .10 * np.sin(np.pi * e)[None])); widths.append(g.uniform(.0003, .0006, many))
    return bundles(parts, real, colours, seed, around=14, wide=84, tall=1536, rough=1.05), ribbons(np.concatenate(paths), np.concatenate(outs), np.concatenate(widths), np.concatenate(cols), tip=.5, root=.7, threads=.10)


def front_of(points, sigma=6.):
    """The side of a shape that faces the picture's camera, as a depth per picture pixel, for the picture itself to lie on."""
    q = points.reshape(-1, 3); u, v = U0 + F * q[:, 0] / (D - q[:, 2]), V0 - F * q[:, 1] / (D - q[:, 2]); hi = np.full((1312 // 4, 1199 // 4 + 1), -1.); i, j = (v / 4).astype(int), (u / 4).astype(int); good = (i >= 0) & (i < len(hi)) & (j >= 0) & (j < hi.shape[1]); np.maximum.at(hi, (i[good], j[good]), q[good, 2])
    hi = nd.maximum_filter(hi, 15); on = (hi > -.9).astype(float); soft = sum(nd.gaussian_filter(np.where(on > 0, hi, 0), k) * w for k, w in ((sigma, 1), (16, 1e-3), (60, 1e-6))); hi = soft / np.maximum(sum(nd.gaussian_filter(on, k) * w for k, w in ((sigma, 1), (16, 1e-3), (60, 1e-6))), 1e-12) + .002; return nd.zoom(hi, 4, order=1, grid_mode=True, mode="nearest")[:1312, :1199]


def edge_hairs(alpha, z, colours, count=95, n=36, seed=12):
    """Fine loose hairs along both outlines of the braid as the picture shows it, so it doesn't end in a cut line."""
    g = np.random.default_rng(seed); rows = np.nonzero((alpha > .5).sum(1) > 40)[0]; rows = rows[rows > 900]; k = np.linspace(0, 1, n); P, O, K = [], [], []
    for side in (-1, 1):
        edge = np.array([(np.nonzero(alpha[r] > .5)[0][[0, -1]])[(side + 1) // 2] for r in rows], float); edge = nd.gaussian_filter1d(nd.median_filter(edge, 15, mode="nearest"), 5, mode="nearest")
        for _ in range(count):
            long = g.uniform(45, 150); top = g.uniform(rows[0] - 10, rows[-1] - 20); v = top + long * k; u = np.interp(v, rows, edge); u = u * .45 + nd.gaussian_filter1d(u, 9, mode="nearest") * .55      # cuts across the dips, as loose hair does
            u = u + side * (g.uniform(-5, 1.5) + abs(g.normal()) * 6 * np.sin(np.pi * k) ** 1.3 - 5 * (1 - np.sin(np.pi * k)) + 1.2 * np.sin(k * g.uniform(3, 7) + g.uniform(0, 6)))
            v_ = v.clip(0, 1311); d = nd.map_coordinates(z, [v_, u.clip(0, 1198)], order=1, mode="nearest") + .0015; P.append(np.stack([(u - U0) * (D - d) / F, -(v - V0) * (D - d) / F, d], -1)); O.append(np.stack([.35 * side + 0 * k, 0 * k, 1 + 0 * k], -1)); K.append(tone(colours, g.uniform(.25, .72) + .12 * np.sin(np.pi * k)))
    return ribbons(np.stack(P), np.stack(O), g.uniform(.00035, .0008, len(P)), np.stack(K), tip=.9, root=.9, threads=.10)


def solids(parts, around, tall):
    """Several locks as one mesh and one picture. parts: (points n x around+1 x 3, colours tall x wide x 3)."""
    V, Fc, UV, base = [], [], [], 0; wide = parts[0][1].shape[1]; total = len(parts) * (wide + 8); img = []
    for q, (p, c) in enumerate(parts):
        n = len(p); V.append(p.reshape(-1, 3)); a = np.arange(n * (around + 1)).reshape(n, -1) + base; base += a.size; Fc.append(np.concatenate([np.stack([a[:-1, :-1], a[1:, :-1], a[:-1, 1:]], -1).reshape(-1, 3), np.stack([a[:-1, 1:], a[1:, :-1], a[1:, 1:]], -1).reshape(-1, 3)]))
        UV.append(np.stack(np.broadcast_arrays((q * (wide + 8) + 4 + np.linspace(0, 1, around + 1)[None] * wide) / total, 1 - np.linspace(0, 1, n)[:, None]), -1).reshape(-1, 2)); img.append(np.concatenate([c[:, :1].repeat(4, 1), c, c[:, -1:].repeat(4, 1)], 1))
    return np.concatenate(V), np.concatenate(Fc), np.concatenate(UV), Image.fromarray(np.concatenate(img, 1).clip(0, 255).astype(np.uint8))


def calm_cap(img):
    """The hair cap's picture without its blotches: at the back every hair keeps its own light, but large dark and red patches even out."""
    a = np.asarray(img.convert("RGBA"), np.float32); c, al = a[..., :3], a[..., 3:]; n = len(c); s = 4; small = c[::s, ::s]; ok = (al[::s, ::s, 0] > 128).astype(np.float32); L = np.array([.3, .59, .11], np.float32)
    y, x = (np.mgrid[:n:s, :n:s] / n - .5) * 2; back = smooth(55, 95, np.abs(np.degrees(np.arctan2(x, y)))) * smooth(.30, .50, np.hypot(x, y)); low = lambda q, r: nd.gaussian_filter(q * ok, r) / np.maximum(nd.gaussian_filter(ok, r), .02); lum = small @ L; near, wide = low(lum, 7), low(lum, 60); wide = np.maximum(wide, .88 * np.median(lum[(back > .9) & (ok > 0)]))
    even_ = (wide / np.maximum(near, 8)).clip(.6, 2.2) ** (.85 * back * smooth(.55, .80, np.hypot(x, y)) + .15 * back); hue = np.median(small[(back > .9) & (ok > 0) & (np.hypot(x, y) < .62)], 0); hue = hue / (hue @ L); own = np.stack([low(small[..., i], 7) for i in range(3)], -1); own = own / np.maximum(own @ L, 4)[..., None]; fix = even_[..., None] * (hue / np.maximum(own, .05)).clip(.6, 1.7) ** (.85 * back[..., None])
    red = np.stack([nd.gaussian_filter(small[..., i], 1.2) for i in range(3)], -1); pale = red[..., 1] / np.maximum(red[..., 0], 8); usual = np.median(pale[(back > .9) & (ok > 0)]); skin = nd.gaussian_filter(nd.maximum_filter(smooth(.09, .17, pale - usual) * ok, 5), 2) * smooth(.45, .60, np.hypot(x, y))      # bits of her face's picture at its rim: they get the hair's colour
    fix = fix * (1 - skin[..., None]) + (hue * np.minimum(lum, .95 * np.median(lum[(back > .9) & (ok > 0)]))[..., None] / np.maximum(small, 8)).clip(.3, 1.6) * skin[..., None]
    fix = np.stack([np.asarray(Image.fromarray(fix[..., i].astype(np.float32)).resize((n, n), Image.BILINEAR)) for i in range(3)], -1); return Image.fromarray(np.concatenate([c * fix, al], -1).clip(0, 255).astype(np.uint8), "RGBA")


# Where the locks at the back start (angle round her head), how far down they rise out of the rest, how thick they get, how high they lie on each other.
GATHERS = [(-52, .56, .0046, 0), (-74, .50, .0056, 1), (-100, .46, .0058, 0), (-128, .36, .0064, 1), (-146, .44, .0056, 0), (196, .30, .0064, 1), (174, .42, .0058, 0), (150, .34, .0068, 1), (124, .44, .0058, 0), (98, .46, .0060, 1), (72, .56, .0052, 0), (48, .62, .0048, 1)]


SEAM = 7 / 16                                                # share of a lock (and of the hairs on it) that lies on her head; the rest runs into the braid. her.js moves the two parts differently


def sheet_of(flows, img, real, colours, weave, ground, outside, C, END, nc, cols=361, tall=1800, wide=3600, seed=23):
    """The hair at the back as one smooth sheet: it grows from her parting (at the sides out of the cap, hair by hair), sweeps round her head and draws together where the braid begins. Only thin partings run through it, no separate locks."""
    g = np.random.default_rng(seed); n = len(flows[0]["line"]); last = len(flows) - 1; edge = .7; U = np.linspace(-edge, last + edge, cols); col = lambda u: (np.asarray(u) + edge) / (last + 2 * edge) * (cols - 1); k = np.arange(n) / (n - 1); kh = np.clip(k / SEAM, 0, 1)
    def between(a):                                              # a value of each lock, run together smoothly from one to the next and a little past the outer two
        a = np.asarray(a, float); a = np.concatenate([a[:1] + (a[:1] - a[1:2]) * .8, a, a[-1:] + (a[-1:] - a[-2:-1]) * .8]); at = np.interp(U, np.r_[-.8, np.arange(last + 1), last + .8], np.arange(last + 3)); a = nd.map_coordinates(a.reshape(len(a), -1), np.stack(np.broadcast_arrays(at[:, None], np.arange(a[0].size)[None])), order=1).reshape((cols,) + a.shape[1:]); return nd.gaussian_filter1d(a, cols / (last + 2 * edge) * .55, axis=0, mode="nearest")
    P = between([fl["line"] for fl in flows]).swapaxes(0, 1); O = unit(between([fl["out"] for fl in flows]).swapaxes(0, 1)); s = between([np.interp(fl["rows"], np.arange(weave.n), weave.s) * (np.arange(n) >= nc) for fl in flows]).T
    side = smooth(-edge, -edge + .8, U) * smooth(last + edge, last + edge - .8, U)
    rough = nd.zoom(nd.gaussian_filter(g.normal(size=(n, cols)), (26, 5)), (1, 1)); rough /= rough.std(); near = smooth(.25, 1, k / .75)[:, None]
    gap = -.0040 + (.0062 + .0009 * rough.clip(-2, 2) * near) * smooth(.0, .14, kh)[:, None] * side[None] ** .6; calm_ = nd.gaussian_filter1d(P, 16, axis=0, mode="nearest"); P = P + (calm_ - P) * (smooth(.055, .02, s) * smooth(0, .12, kh)[:, None])[..., None]; on = smooth(.110, .080, s)
    for i in range(4): P = P + (outside(P, gap) - P) * on[..., None]; P[1:-1] = P[1:-1] + .5 * (nd.gaussian_filter1d(nd.gaussian_filter1d(P, 1.2, axis=0, mode="nearest"), 1.5, axis=1, mode="nearest") - P)[1:-1]
    m = smooth(.62, 1, kh)[:, None, None]; gr, T, A = ground(P); lying = gr + unit(gr - C) * gap[..., None]; P = lying * (1 - m) + P * m
    P = P - O * (.024 * smooth(.080, .112, s))[..., None]; stop = np.array([np.flatnonzero(np.r_[s[:, j] > .114, True])[0] for j in range(cols)]); stop = np.minimum(stop, n - 1); P = np.stack([P[np.minimum(np.arange(n), stop[j]), j] for j in range(cols)], 1)          # it ends inside the braid
    kt, ut = np.linspace(0, n - 1, tall), np.linspace(0, cols - 1, wide); row, cl = np.meshgrid(kt, ut, indexing="ij"); big = lambda a: nd.map_coordinates(a.astype(np.float32), [row, cl], order=1, mode="nearest").astype(np.float32)
    _, T, A = ground(P); A = np.degrees(np.unwrap(np.unwrap(np.radians(A), axis=0), axis=1)); T, A = big(T), big(A); tex = np.asarray(img, np.float32)[..., :3]; size = len(tex); R = np.clip(T, 0, END - 1) / END; x, y = size * (.5 + .5 * R * np.sin(np.radians(A))), size * (.5 + .5 * R * np.cos(np.radians(A)))
    sharp, soft = (np.stack([nd.map_coordinates(q, [y, x], order=1, mode="nearest") for q in src], -1) for src in ([tex[..., i] for i in range(3)], [nd.gaussian_filter(tex[..., i], 30) for i in range(3)]))
    far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, cols // 2], axis=0), axis=1))] / PIXEL; Uw = np.linspace(-edge, last + edge, wide)[None]; hair = threads(real, 120 + Uw * 62, np.interp(kt, np.arange(n), far)[:, None] + 90); K, S = big(k[:, None] * np.ones(cols)), big(s); close = smooth(.20, .78, K)
    def streaks(along, across): a = nd.gaussian_filter(g.normal(size=(tall // 12, wide // 2)), (along / 12, across / 2)); a = nd.zoom(a / a.std(), (12, 2), order=1); return a[:tall, :wide]
    n1, n2, n3 = streaks(520, 24), streaks(420, 10), streaks(300, 60); parting = np.exp(-(n1 / .10) ** 2) * (.5 + .5 * np.tanh(n3)) + .6 * np.exp(-(n2 / .09) ** 2) * (.5 - .5 * np.tanh(n3))
    light = 1 + .040 * n1.clip(-2, 2) * (.4 + .6 * close) + .030 * n2.clip(-2, 2) - (.05 + .24 * close) * parting - .16 * smooth(.045, .095, S) + .07 * np.exp(-((K - .52) / .10) ** 2)
    rag = nd.gaussian_filter1d(g.normal(size=wide), 1.2); rag = rag / rag.std() * .05; mine = smooth(.10, .38, K + rag[None])[..., None]; light = 1 + (light - 1) * smooth(.02, .20, K); there = sharp * light[..., None] * (1 - mine) + soft * light[..., None] ** np.array([1, 1.10, 1.08]) * hair ** .9 * mine
    turn = smooth(.050, .100, S)[..., None]; colour = there * (1 - turn) + tone(colours, .36 + .05 * n1 - .20 * parting) * hair ** 1.05 * turn
    return dict(pts=P, colour=colour.astype(np.float32), col=col)


def gathers(form, img, real, colours, weave, n=129, tall=1800, wide=220, around=20, seed=17):
    """The hair at the back runs together in soft, overlapping locks. Each one goes on past the place where the braid begins, lies down on one of its three sections and sinks into the weave.
    Returns the mesh, and the locks themselves for the single hairs that follow them."""
    from hair import swept
    from cap import C, END, angles
    shell = form[2]; g = np.random.default_rng(seed); tex = np.asarray(img, np.float32)[..., :3]; size = tex.shape[0]; own = [tex[..., i] for i in range(3)]; calm = [nd.gaussian_filter(q, 30) for q in own]; nc = int(round(SEAM * (n - 1))) + 1; k = np.linspace(0, 1, n); kc = np.linspace(0, 1, nc)
    onto = lambda T, A: np.stack([nd.map_coordinates(shell[..., i], [np.clip(T, 0, len(shell) - 1), (A + 180) % 360], order=1, mode="nearest") for i in range(3)], -1)
    def ground(P):
        T, A = angles(tuck(P, back=True).reshape(-1, 3)); return onto(T, A).reshape(P.shape), T.reshape(P.shape[:-1]), A.reshape(P.shape[:-1])
    def outside(P, gap, w=1.):
        U = tuck(P, back=True); return tuck(U + unit(U - C) * ((np.linalg.norm(tuck(ground(P)[0], back=True) - C, axis=-1) + gap - np.linalg.norm(U - C, axis=-1)).clip(0) * w)[..., None])
    combed = []
    for phi, *_ in GATHERS:
        T, A = angles(swept(phi, 1., np.random.default_rng(3), 120)); A = np.degrees(np.unwrap(np.radians(A))); soft_ = 16 if 28 < abs(phi) < 90 else 9; combed.append((nd.gaussian_filter1d(T, soft_, mode="nearest"), nd.gaussian_filter1d(A, soft_, mode="nearest")))
    def comb(q, at):
        T, A = (np.interp(np.atleast_1d(at) * 119, np.arange(120), m) for m in combed[q]); p = onto(T, A); return p if np.ndim(at) else p[0]
    # As in life: the locks keep their order round her head and run together into a smooth throat; a little further on its hair parts into the three sections of the braid.
    flows = [None] * len(GATHERS); h = np.linspace(0, 1, 30)[:, None]; at_s = lambda m, s: np.stack([np.interp(s, weave.s, m[:, c]) for c in range(3)], -1) if m.ndim == 2 else np.interp(s, weave.s, m); s0, s1, s2 = .062, .084, .124
    for q in range(len(GATHERS)):
        psi = np.radians(np.interp(q, (0, len(GATHERS) - 1), (-108, 108))); run = np.linspace(s0, .235, 80); grown = smooth(.03, .12, run); ha, hb = at_s(weave.half, run) * (.74 + .22 * grown), at_s(weave.half, run) * (.60 + .14 * grown); A_, B_, axis = at_s(weave.a, run), at_s(weave.b, run), at_s(weave.p, run)
        throat = axis + A_ * (np.sin(psi) * ha)[:, None] + B_ * (np.cos(psi) * hb)[:, None]; n1 = unit(A_ * (np.sin(psi) * hb)[:, None] + B_ * (np.cos(psi) * ha)[:, None]); idx = np.interp(run, weave.s, np.arange(weave.n)); look_ = int(np.argmin(np.abs(run - .105))); best = None
        for own_, bare in enumerate(weave.body):                 # the section that passes closest under it, there where it lies open
            w, mid, A, B, ra, rb = (at_s(m, run) for m in bare)
            for th in np.arange(36) * np.pi / 18:
                ang = th + .50 * (np.sin(w) - np.sin(w[look_])); skin_ = mid + A * (np.sin(ang) * ra)[:, None] + B * (np.cos(ang) * rb)[:, None]; cover = weave.hidden(skin_[look_:look_ + 1, None], own_, idx[look_:look_ + 1])[0, 0]; price = np.linalg.norm(skin_[look_] - throat[look_]) + .05 * max(0, 1.15 - cover)
                if best is None or price < best[0]: best = (price, own_, ang, skin_)
        _, own_, ang, skin_ = best; w, mid, A, B, ra, rb = (at_s(m, run) for m in weave.body[own_]); n2 = unit(A * (np.sin(ang) * rb)[:, None] + B * (np.cos(ang) * ra)[:, None]); m = smooth(s1, s2, run)[:, None]; ride = nd.gaussian_filter1d(throat * (1 - m) + skin_ * m, 2.5, axis=0, mode="nearest"); nrm = unit(n1 * (1 - m) + n2 * m)
        cover = weave.hidden(ride[:, None], own_, idx)[:, 0]; gone = np.flatnonzero((cover < 1.0) & (run > .105)); stop = min(len(run), gone[0] + 6 if len(gone) else len(run)); ride, nrm, idx = ride[:stop], nrm[:stop], idx[:stop]; ride = ride - nrm * (.0010 + .013 * smooth(.45, 1, np.linspace(0, 1, stop)))[:, None]
        for _ in range(8):                                       # beside the knot it lies on her head, not in it
            ride = outside(ride, .002, .6 * smooth(.120, .085, run[:stop])); ride[1:-1] = nd.gaussian_filter1d(ride, 1.5, axis=0, mode="nearest")[1:-1]
        grid = np.linspace(.34, .94, 90); reach = .100 + .105 * np.cos(psi * .8) ** 2; a0 = float(grid[np.argmin(np.abs(np.linalg.norm(comb(q, grid) - ride[0], axis=1) - reach))]); P0 = comb(q, a0); t0 = unit(comb(q, a0 + .015) - comb(q, a0 - .015)); t1 = unit(ride[6] - ride[0]); far = np.linalg.norm(ride[0] - P0) * (1.15 + .5 * max(0, -float(np.dot(t0, t1))))
        way = (2 * h ** 3 - 3 * h ** 2 + 1) * P0 + (h ** 3 - 2 * h ** 2 + h) * t0 * far + (-2 * h ** 3 + 3 * h ** 2) * ride[0] + (h ** 3 - h ** 2) * t1 * far
        for _ in range(20):                                      # over her head, not through it
            way[1:-1] = outside(way, .001, .6)[1:-1]; way[1:-1] = nd.gaussian_filter1d(way, 1.8, axis=0, mode="nearest")[1:-1]
        i = idx[0]; both = np.concatenate([way, ride[1:]]); both[1:-1] = nd.gaussian_filter1d(both, 2.0, axis=0, mode="nearest")[1:-1]; way, ride = both[:len(way)], both[len(way) - 1:]; d = unit(np.diff(both, axis=0)); bend = np.degrees(np.arccos(np.sum(d[1:] * d[:-1], -1).clip(-1, 1))); bent = bend.sum(), bend.max()
        full = np.concatenate([way, ride[1:]]); normal = np.concatenate([unit(unit(way - C) * (1 - smooth(.1, 1, h)) + nrm[:1] * smooth(.1, 1, h)), nrm[1:]]); onit = np.r_[smooth(.35, 1, h[:, 0]), np.ones(stop - 1)]; rows = np.r_[np.linspace(max(i - 26, 0), i, len(way)), idx[1:stop]]
        s_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(full, axis=0), axis=1))]; at_ = np.linspace(0, s_[-1], n - nc + 1)[1:]; get = lambda m: np.stack([np.interp(at_, s_, m[:, c]) for c in range(3)], -1) if m.ndim == 2 else np.interp(at_, s_, m)
        start = .06 + .50 * smooth(.85, 1.70, abs(psi)); head = comb(q, start + (a0 - start) * kc); line = np.concatenate([head, get(full)]); near = np.exp(-((np.arange(n) - nc) / 12.) ** 2)[:, None]; line = line * (1 - near) + nd.gaussian_filter1d(line, 3.5, axis=0, mode="nearest") * near; out = np.concatenate([unit(head - C), get(normal)]); out = nd.gaussian_filter1d(out, 2.5, axis=0, mode="nearest")
        flows[q] = dict(start=start, a0=a0, line=line, out=out, on=np.r_[np.zeros(nc), get(onit)], rows=np.r_[np.zeros(nc) + max(i - 40, 0), get(rows)], own=own_, r=.028); print("lock %4d leaves at %.2f, section %d, bends %.0f degrees, sharpest %.0f, %.3f long" % (GATHERS[q][0], a0, own_, *bent, s_[-1]))
    cover_ = sheet_of(flows, img, real, colours, weave, ground, outside, C, END, nc); parts = []; e = np.linspace(-np.pi, np.pi, around + 1); kt = np.linspace(0, 1, tall); ew = np.linspace(-np.pi, np.pi, wide); kh = np.clip(k / SEAM, 0, 1); kb = np.clip((k - SEAM) / (1 - SEAM), 0, 1)
    for q, (phi, _, fat, over) in enumerate(GATHERS):
        fl = flows[q]; p, out = fl["line"], fl["out"]; gap = np.mean([np.linalg.norm(flows[j]["line"][:nc][:, None] - p[None, :nc], axis=-1).min(0) for j in (q - 1, q + 1) if 0 <= j < len(flows)], 0)                  # to its neighbours: the locks always cover the ground between them
        t = unit(np.gradient(p, axis=0)); out = unit(out - t * np.sum(out * t, -1, keepdims=True)); side = np.cross(t, out)
        half = np.r_[np.clip(gap * .92, .0100, .036) * (.12 + .88 * smooth(0, .50, kc)), np.zeros(n - nc)]; half[nc:] = half[nc - 1] * (1 - smooth(0, .40, kb[nc:])) + .0135 * smooth(0, .40, kb[nc:]) - .0100 * smooth(.62, 1, kb[nc:]); half = nd.gaussian_filter1d(half, 4, mode="nearest")
        thick = fat * (.10 + .75 * smooth(.55, 1, kh)) * smooth(.02, .5, kh) - .0036 * smooth(.6, 1, kb); high = -.0075 * smooth(.38, 0, kh) + (.0008 + .0016 * over) * smooth(.15, .65, kh); wob = (.03 * half * np.sin(kh * 4 + 2.1 * q) * (1 - smooth(.7, 1, kh)))[:, None]
        across = np.sin(e / 2)[None] * half[:, None]; dome = np.cos(e / 2)[None] ** .8 * thick[:, None]; flat = (p + side * wob)[:, None] + side[:, None] * across[..., None]; gr, Tq, Aq = ground(flat); o2 = unit(gr - C)
        lying = gr + o2 * (high[:, None] - .0045 * (1 - np.cos(e / 2)[None]) ** 2 + dome)[..., None]                                   # on her head
        riding = flat + out[:, None] * ((high * (1 - fl["on"]))[:, None] + dome - np.minimum(.42 * across ** 2 / fl["r"], .010) * (.4 + .6 * fl["on"][:, None]) - .0030 * (1 - np.cos(e / 2)[None]) ** 2)[..., None]; m = smooth(.72, 1, kh)[:, None, None]; pts = lying * (1 - m) + riding * m
        S_ = np.interp(fl["rows"], np.arange(weave.n), weave.s); m = (smooth(.066, .092, S_) * (np.arange(n) >= nc))[:, None, None]; row_, col_ = np.broadcast_arrays(np.arange(n)[:, None], cover_["col"](q + .52 * np.sin(e / 2))[None]); pts = np.stack([nd.map_coordinates(cover_["pts"][..., i], [row_, col_], order=1, mode="nearest") for i in range(3)], -1) * (1 - m) + pts * m       # on her head a lock is only a part of the one smooth sheet
        row, col = np.interp(kt, k, np.arange(n))[:, None] + 0 * ew[None], np.interp(ew, e, np.arange(around + 1))[None] + 0 * kt[:, None]; big = lambda a: np.stack([nd.map_coordinates(a[..., i], [row, col], order=1) for i in range(a.shape[-1])], -1)
        Ag = np.degrees(np.unwrap(np.unwrap(np.radians(Aq), axis=0), axis=1)); Tt, At = big(Tq[..., None])[..., 0], big(Ag[..., None])[..., 0]; R = np.clip(Tt, 0, END - 1) / END; x, y = size * (.5 + .5 * R * np.sin(np.radians(At))), size * (.5 + .5 * R * np.cos(np.radians(At)))
        soft, sharp = (np.stack([nd.map_coordinates(m_, [y, x], order=1, mode="nearest") for m_ in src], -1) for src in (calm, own)); far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))] / PIXEL
        hair = threads(real, 99 + np.sin(ew / 2)[None] * .020 / PIXEL + 57 * q, np.interp(kt, k, far)[:, None] + 211 * q); s_ = np.abs(np.sin(ew / 2))[None]; Kh, Kb = np.interp(kt, k, kh)[:, None], np.interp(kt, k, kb)[:, None]; on = smooth(.10, .65, Kh)
        clump = nd.gaussian_filter(g.normal(size=(tall // 4, wide)), (60, 7)); clump = nd.zoom(clump / clump.std(), (4, 1), order=1); light = (1 + on * (.05 * (1 - s_ ** 2) - (.12 + .16 * smooth(.7, 1, Kh)) * smooth(.80, 1, s_)) + .06 * np.exp(-((Kh - .60 - .06 * np.sin(2.2 * q)) / .16) ** 2) * (1 - s_ ** 2) - .10 * smooth(.75, 1, Kh)) * (1 + .05 * clump)
        rag = g.normal(size=wide); rag = nd.gaussian_filter1d(rag, 1.2); rag = rag / rag.std() * .10; mine = smooth(.62, 1.0, Kh + rag[None])[..., None]; there = sharp * (light[..., None] ** np.array([1, 1.08, 1.06])) * (1 - mine) + soft * light[..., None] ** np.array([1, 1.10, 1.08]) * hair ** .9 * mine            # it starts as the very hair it rises from, hair by hair
        N = unit(np.cross(np.gradient(pts, axis=0), np.gradient(pts, axis=1))); N *= np.sign(np.sum(N * out[:, None], -1, keepdims=True).mean(0, keepdims=True)); mid_ = weave.body[fl["own"]][1]; away = unit(pts - np.stack([np.interp(fl["rows"], np.arange(weave.n), mid_[:, i]) for i in range(3)], -1)[:, None])
        v_ = weave.shine(pts, N, t[:, None] + 0 * pts, fl["own"], away * fl["on"][:, None, None] + N * (1 - fl["on"][:, None, None]), fl["rows"]); v_ = nd.gaussian_filter(v_, (2, .8)); v_ = np.minimum(v_, .62 + .4 * (v_ - .62)); lit = big(v_[..., None])[..., 0] - .11 * smooth(.70, 1, s_) + .035 * clump; braided = tone(colours, lit) * hair ** 1.05
        turn = smooth(.02, .48, Kb + rag[None] * .8)[..., None]; c = there * (1 - turn) + braided * turn; m_ = np.interp(kt, k, m[:, 0, 0])[:, None, None]; rr, cc = np.broadcast_arrays(kt[:, None] * (len(cover_["colour"]) - 1), cover_["col"](q + .52 * np.sin(ew / 2))[None] / (cover_["pts"].shape[1] - 1) * (cover_["colour"].shape[1] - 1)); c = np.stack([nd.map_coordinates(cover_["colour"][..., i], [rr, cc], order=1, mode="nearest") for i in range(3)], -1) * (1 - m_) + braided * m_; parts.append((pts - out[:, None] * .0030 * (1 - m), c)); fl.update(pts=pts, colour=c, phi=phi)
    return solids([(cover_["pts"], cover_["colour"])], cover_["pts"].shape[1] - 1, 0), solids(parts, around, tall), flows


def on_lock(fl, k, u):
    """The spot k along (0..1) and u across (-1..1) on a lock: place, outwards, colour."""
    pts, c = fl["pts"], fl["colour"]; e = (2 * np.arcsin(np.clip(u, -1, 1)) + np.pi) / (2 * np.pi); at = [k * (len(pts) - 1), e * (pts.shape[1] - 1)]; put = [k * (len(c) - 1), e * (c.shape[1] - 1)]
    return np.stack([nd.map_coordinates(pts[..., i], at, order=1) for i in range(3)], -1), unit(np.stack([np.interp(at[0], np.arange(len(pts)), fl["out"][:, i]) for i in range(3)], -1)), np.stack([nd.map_coordinates(c[..., i], put, order=1) for i in range(3)], -1)


def lock_hairs(flows, each=84, n=44, seed=51):
    """Single hairs on the locks at the back, from her head right into the braid, so nothing stops where it begins."""
    g = np.random.default_rng(seed); P, O, K, W = [], [], [], []; t = np.linspace(0, 1, n)
    for fl in flows:
        for _ in range(each):
            lo, hi = g.uniform(.02, .75) * SEAM, SEAM + (1 - SEAM) * g.uniform(.45, 1); k = np.where(t < SEAM, lo + (SEAM - lo) * t / SEAM, SEAM + (hi - SEAM) * (t - SEAM) / (1 - SEAM)); u = g.uniform(-.93, .93) + .10 * np.sin(k * g.uniform(3, 7) + g.uniform(0, 6)); p, o, c = on_lock(fl, k, u)
            wild = g.random() < .12; lift = .0004 + .0010 * g.random() + (.0045 * g.random() * np.sin(np.pi * t) ** .8 if wild else 0); p = p + o * np.broadcast_to(lift, n)[:, None] * smooth(0, .12, t)[:, None]; P.append(np.stack([nd.gaussian_filter1d(p[:, i], .8, mode="nearest") for i in range(3)], -1)); O.append(o + .2 * g.normal(size=3)); K.append(c * (1.02 + .05 * g.normal())); W.append(g.uniform(.0004, .0008))
    return ribbons(np.array(P), np.array(O), np.array(W), threads_of(calm_(np.array(K)), g, .08, 2.), tip=.25, root=.3, threads=.10)


def nape(colours, n=44, seed=29):
    """Loose fine hairs that escaped below her hairline and beside the braid."""
    g = np.random.default_rng(seed); k = np.linspace(0, 1, n); P, O, K, W = [], [], [], []
    for x, y, z, long, bend, count in ((.070, -.108, -.176, .085, .012, 6), (-.128, -.086, -.158, .105, -.015, 7), (.124, -.090, -.136, .110, .012, 7)):
        for _ in range(count):
            a, l, c = g.normal(0, .0035, 3), long * g.uniform(.55, 1.15), bend * g.uniform(.5, 1.4); out = np.array([x - .0138, 0, z + .045]); out /= np.linalg.norm(out); across = np.cross(out, (0, 1, 0)); fan = g.normal(0, .0035)
            q = np.array([x, y, z]) + a + np.outer(-k * l, (0, 1, 0)) + np.outer(c * np.sin(k * 2.6) * k ** .6 + fan * k ** 1.5 + .0015 * np.sin(k * g.uniform(5, 9) + g.uniform(0, 6)), across) + np.outer(.004 + .010 * np.sin(k * 2.2) - .016 * k ** 2, out); P.append(q); O.append(np.repeat(out[None], n, 0)); K.append(tone(colours, g.uniform(.45, .80) + 0 * k)); W.append(g.uniform(.0003, .0006))
    return ribbons(np.stack(P), np.stack(O), np.array(W), np.stack(K), tip=.25, root=.7, threads=.10)


def crown(form, img, flows, known, count=1700, loose=460, n=30, seed=9):
    """Strands over the whole head of hair: they lie just above the cap, wear its colours, join the locks at the back and run into the braid with them.
    Returns two meshes: the hairs that stay on her head, and those that go into the braid."""
    from hair import swept
    from cap import C, END, angles
    g = np.random.default_rng(seed); th, ph, P, _ = form; N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)); N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-12; N *= np.sign(np.sum(N * (P - C), -1, keepdims=True).mean())
    clump = nd.gaussian_filter1d(g.normal(size=1440), 4, mode="wrap"); clump /= clump.std(); tex = np.asarray(img, np.float32); size = tex.shape[0]; layers = [tex[..., q].copy() for q in range(4)]; paths, outs, cols = [], [], []; t = np.linspace(0, 1, n)
    wild, into = [], []; angle = np.array([fl["phi"] for fl in flows], float)
    for i_, phi in enumerate(np.r_[np.linspace(33, 327, count) + g.normal(0, .5, count), g.uniform(33, 327, loose // 3), g.uniform(66, 118, loose // 3), g.uniform(242, 294, loose // 3)]):
        free = i_ >= count
        phi = phi - 360 if phi > 212 else phi; T, A = angles(swept(phi, 1., g, 40)); A = np.degrees(np.unwrap(np.radians(A))); T, A = nd.gaussian_filter1d(T, 1.5, mode="nearest"), nd.gaussian_filter1d(A, 1.5, mode="nearest")
        lo, hi = (g.uniform(0, .45), 1.) if g.random() < .75 else (g.uniform(0, .3), g.uniform(.55, .95)); ends = hi == 1. and not free; joins = ends and sum(into) < 1000 and g.random() < .78; q_ = int(np.argmin(np.abs((phi - angle + 180) % 360 - 180))); fl = flows[q_]; a0 = fl["a0"]; u_ = np.clip(((phi - angle[q_] + 180) % 360 - 180) / 12, -1, 1) * .8 + g.normal(0, .08)
        end_ = SEAM + (1 - SEAM) * (g.uniform(.40, 1.) if joins else g.uniform(.05, .60)); at = (np.where(t < SEAM, lo + (a0 - lo) * t / SEAM, a0) if ends else lo + (min(hi, a0) - lo) * t) * 39; T, A = np.interp(at, np.arange(40), T), np.interp(at, np.arange(40), A)
        A = A + g.normal(0, .8) * np.sin(t * 3 + g.uniform(0, 6)); R = np.clip(T, 0, END - 1) / END; x, y = size * (.5 + .5 * R * np.sin(np.radians(A))), size * (.5 + .5 * R * np.cos(np.radians(A))); c = np.stack([nd.map_coordinates(q, [y, x], order=1, mode="nearest") for q in layers], -1)
        bad = np.flatnonzero(c[:, 3] < 200)
        if len(bad):                                            # never over the opening for her face
            if bad[-1] > n - 9: continue
            k = np.linspace(bad[-1] + 1, n - 1, n); T, A, at = (np.interp(k, np.arange(n), q) for q in (T, A, at)); c = np.stack([np.interp(k, np.arange(n), c[:, i]) for i in range(4)], -1)
        idx = [np.clip(T, 0, END) / END * (len(P) - 1), (A + 180) % 360]; get = lambda a: np.stack([nd.map_coordinates(a[..., i], idx, order=1, mode="nearest") for i in range(3)], -1)
        lift = .0004 + .0030 * g.random() ** 1.4 if not free else (.0015 + .013 * g.random() ** 3) * np.sin(np.pi * t) ** .8 + .0008 * (1 + wave(g, 1, n, 5)[0]); s, o = get(P), get(N); first = max(fl["start"] + .04, a0 - .26); w = smooth(first, a0 - .02, at / 39)[:, None]; p = s + o * (lift * smooth(0, .15, t) + .0003)[:, None]; tall = float(np.max(lift)) if not free else .0045; wild.append(free); into.append(joins)
        if not free:                                           # where the picture shows this hair itself, the strand stays under it
            uu, vv = U0 + F * s[:, 0] / (D - s[:, 2]), V0 - F * s[:, 1] / (D - s[:, 2]); to = np.array([0, 0, D]) - s; face = np.sum(o * to, -1) / np.linalg.norm(to, axis=-1)
            shown = nd.map_coordinates(known, [vv, uu], order=1, cval=0) * smooth(.10, .28, face) * (s[:, 2] > C[2]); shown = nd.gaussian_filter1d(shown, 1.2); p = p * (1 - shown[:, None]) + (s - o * .003) * shown[:, None]; kl = np.clip((at / 39 - fl["start"]) / (a0 - fl["start"]), 0, 1) * SEAM; kl = np.where(ends & (t >= SEAM), SEAM + (end_ - SEAM) * (t - SEAM) / (1 - SEAM), kl); spot, o_, c_ = on_lock(fl, kl, np.clip(u_ + .06 * np.sin(kl * 9 + phi), -.95, .95)); p = p + (spot + o_ * (.0004 + .3 * np.minimum(lift, .004))[..., None] - p) * w; o = unit(o * (1 - w) + o_ * w); c[:, :3] = c[:, :3] * (1 - w) + c_ * w
        p = np.stack([nd.gaussian_filter1d(p[:, i], 1.0, mode="nearest") for i in range(3)], -1); paths.append(p); outs.append(o + .25 * g.normal(size=3))
        cols.append(c[:, :3] * (.90 + .20 * tall / .0048 + .05 * np.clip(g.normal(), -1.7, 1.9) + .045 * clump[int((phi + 150) * 4) % 1440]))
    P, O, K, W = np.array(paths), np.array(outs), threads_of(calm_(np.array(cols)), g, .075, 2.), np.where(wild, g.uniform(.0006, .0011, len(paths)), g.uniform(.0004, .0009, len(paths))); into = np.array(into)
    return [ribbons(P[m], O[m], W[m], K[m], tip=.25, root=.3, threads=.10) for m in (~into, into)]
