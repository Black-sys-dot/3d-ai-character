"""One closed, full head of hair under the fringe: temples, sides, crown and back, without gaps.

Its outline is the hair's outline in the picture. Where the picture shows this hair it wears the picture's own
pixels; everywhere else thousands of single strands are painted from the parting to the braid, in the picture's
colours and with the picture's contrast. Texture: the head seen from above, unrolled (centre = crown, rim = nape).
"""
import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as nd

from clean_head import D, F, U0, V0, push_pull, smooth
from hair import C, swept

TOP, LOW, FRONT, BACK, TUCKED = .3565, .262, .292, .262, .085
END = 176.                                                   # degrees from the crown at the texture's rim


def row_y(v): return -(v - V0) * (D - C[2]) / F


def outline(hair, h=1312):
    """Middle and half width of the head of hair for every picture row."""
    thick = nd.binary_opening(hair > .8, np.ones((13, 13))); v = np.arange(h); l, r = np.full(h, np.nan), np.full(h, np.nan)
    for y in range(38, 780):
        x = np.flatnonzero(thick[y])
        if len(x): l[y], r[y] = x[0], x[-1]
    ok = np.isfinite(l); l, r = np.interp(v, v[ok], l[ok]), np.interp(v, v[ok], r[ok])
    l, r = (nd.gaussian_filter1d(nd.median_filter(a, 31), 14) for a in (l, r)); mid, half = (l + r) / 2, (r - l) / 2
    c = np.clip((row_y(v) - C[1]) / TOP, 0, 1); near = 52
    top = half[near] * np.sqrt(np.clip(1 - c * c, 0, 1) / (1 - c[near] ** 2)); half = np.where(v < near, top, half); mid = np.where(v < near, mid[near], mid)
    low = V0 + F * (LOW - C[1]) / (D - C[2]); at = 760
    half = np.where(v > at, half[at] * np.sqrt(np.clip(1 - ((v - at) / (low - at)) ** 2, 0, 1)), half); mid = np.where(v > at, mid[at], mid)
    return mid, half


def depth_front(y, q, tuck=True):
    """z of the front half at height y, q = -1..1 across. Below the ear tops the hair is tucked behind the ears."""
    c = np.clip((y - C[1]) / np.where(y > C[1], TOP, LOW), -1, 1); fat = np.clip(1 - c * c, 0, 1) ** .4
    return C[2] + ((TUCKED + (FRONT - TUCKED) * smooth(.105, .225, y)) if tuck else FRONT) * fat * np.sqrt(np.clip(1 - q * q, 0, 1))


def picture_depth(mid, half, tuck=True, w=1199, h=1312):
    v, u = np.mgrid[:h, :w]; q = np.clip((u - mid[:, None]) / np.maximum(half, 1)[:, None], -1, 1); z = np.full((h, w), .1)
    for _ in range(8): z = depth_front(-(v - V0) * (D - z) / F, q, tuck)
    return z


def place(theta, phi, mid, half):
    th, ph = np.radians(theta), np.radians(phi); c = np.cos(th); y = C[1] + np.where(c > 0, TOP, LOW) * c; q = np.sin(ph)
    fat = np.clip(1 - c * c, 0, 1) ** .4
    z = np.where(np.cos(ph) > 0, depth_front(y, q), C[2] + BACK * fat * np.cos(ph))
    zz = np.maximum(z, C[2]); v = V0 - F * y / (D - zz); rows = np.arange(len(mid))
    u = np.interp(v, rows, mid) + np.interp(v, rows, half) * .996 * q
    return np.stack([(u - U0) * (D - zz) / F, y, z], -1)


def angles(p):
    """Where on the unrolled head a point of a strand belongs."""
    d = p - C; c = np.clip(d[..., 1] / np.where(d[..., 1] > 0, .35, LOW), -1, 1)
    return np.degrees(np.arccos(c)), np.degrees(np.arctan2(d[..., 0] / .258, d[..., 2] / np.where(d[..., 2] > 0, .280, .285)))


def paint_strands(size, seed=5):
    """Every strand drawn on its own, darkest and widest first: returns light/dark detail, mean 0, spread 1."""
    g = np.random.default_rng(seed); n = 64; t = np.linspace(0, 1, n); half = size / 2
    def guide(phis):
        out = []
        for phi in phis:
            p = swept(phi, 1., np.random.default_rng(int(phi * 7) % 97 + 3), n); th, ph = angles(p)
            ph = np.degrees(np.unwrap(np.radians(ph))); r = np.clip(th, 0, END - 2) / END * half
            out.append(np.stack([half + r * np.sin(np.radians(ph)), half + r * np.cos(np.radians(ph))], -1))
        return nd.gaussian_filter1d(np.array(out), 1.5, axis=0, mode="nearest")
    groups = [guide(np.arange(-148, -29, 2.)), guide(np.arange(31, 213, 2.))]
    down = np.arange(-180, 181, 3.); r = np.linspace(8, END, n) / END * half           # straight down all round, under the swept ones
    fall = np.stack([np.stack([half + r * np.sin(np.radians(p)), half + r * np.cos(np.radians(p))], -1) for p in down])
    total = np.zeros((size, size), np.float32)
    # Wide soft locks, then thinner and thinner hairs: the mix that makes real hair look fine rather than striped.
    for count, wide, blur, weight in ((1500, (16, 34), 7., .15), (5000, (6, 13), 2.2, .27), (17000, (2, 5), .9, .62), (30000, (1, 2), .5, .72)):
        img = np.full((size, size), 128, np.uint8); clump = nd.gaussian_filter1d(g.normal(size=720), 3, mode="wrap"); clump /= clump.std()
        for G0, share in ((fall, .5), (None, 1.)):
            for _ in range(int(count * share)):
                k = int(g.random() > .42); G = groups[k] if G0 is None else G0; m = len(G); i0 = g.uniform(0, m - 1)
                i = np.clip(i0 + g.normal(0, .35) * np.sin(t * g.uniform(1.5, 4) + g.uniform(0, 6)), 0, m - 1); j = np.minimum(i.astype(int), m - 2); f = (i - j)[:, None]
                path = G[j, np.arange(n)] * (1 - f) + G[j + 1, np.arange(n)] * f
                lo = 0 if g.random() < .5 else int(g.uniform(0, 30)); hi = n if g.random() < .6 else int(g.uniform(lo + 24, n))
                tone = 128 + 40 * (.8 * g.normal() + .45 * clump[int(i0 * 7 + k * 300) % 720])
                cv2.polylines(img, [np.round(path[lo:hi] * 16).astype(np.int32).reshape(-1, 1, 2)], False, int(np.clip(tone, 5, 250)), max(1, round(int(g.integers(wide[0], wide[1] + 1)) * size / 3072)), cv2.LINE_AA, 4)
        d = cv2.GaussianBlur(img.astype(np.float32), (0, 0), max(blur * size / 3072, .35)); d -= cv2.GaussianBlur(d, (0, 0), 60 * size / 3072); total += weight * d / d.std()
    return total / total.std()


def flow(size, seed=5):
    """Fine hair that follows the way it is combed: noise smeared along the paths from the parting to the braid. Returns all of it, and only the finest part; mean 0, spread 1."""
    g = np.random.default_rng(seed); n = 160; half = size / 2; small = size // 8; way = np.zeros((small, small, 3), np.float32); hits = np.zeros((small, small), np.float32)
    for phis in (np.arange(-148, -29, .5), np.arange(31, 213, .5)):
        for phi in phis:
            p = swept(phi, 1., np.random.default_rng(3), n); th, ph = angles(p); ph = np.degrees(np.unwrap(np.radians(ph))); r = np.clip(th, 0, END - 1) / END * half; q = np.stack([half + r * np.sin(np.radians(ph)), half + r * np.cos(np.radians(ph))], -1); q = nd.gaussian_filter1d(q, 3, axis=0, mode="nearest"); t = np.gradient(q, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-6
            i, j = (q[:, 1] / 8).astype(int).clip(0, small - 1), (q[:, 0] / 8).astype(int).clip(0, small - 1); np.add.at(way, (i, j), np.c_[t, 0 * t[:, :1]].astype(np.float32)); np.add.at(hits, (i, j), 1)
    way = push_pull(way / np.maximum(hits, 1)[..., None], (hits > 0).astype(np.float32)); way = np.stack([nd.gaussian_filter(way[..., k], 2.) for k in range(2)], -1); way = cv2.resize(way.astype(np.float32), (size, size), interpolation=cv2.INTER_LINEAR); yy, xx = np.mgrid[:size, :size].astype(np.float32); ox, oy = xx - half, yy - half; far = np.hypot(ox, oy) + 1e-3; edge = (smooth(118, 96, np.abs(np.degrees(np.arctan2(ox, oy)))) * smooth(82, 104, far / half * END))[..., None].astype(np.float32); way /= np.linalg.norm(way, axis=-1, keepdims=True) + 1e-6; way = way * (1 - edge) + np.stack([ox, oy], -1) / far[..., None] * edge      # beside her face it hangs straight down
    way /= np.linalg.norm(way, axis=-1, keepdims=True) + 1e-6
    # noise size in pixels, how far it is smeared, how much it counts
    kinds = ((.55, 34, .60), (1.1, 44, .62), (3.0, 52, .42), (8.0, 60, .40)); grain = []
    for s, *_ in kinds: q = cv2.GaussianBlur(g.normal(size=(size, size)).astype(np.float32), (0, 0), s); grain.append(q / q.std())
    sums = [q.copy() for q in grain]; step = 3.2 * size / 3072
    for sign in (1, -1):
        x, y = xx.copy(), yy.copy()
        for m in range(1, 61):
            d = cv2.remap(way, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); x += sign * step * d[..., 0]; y += sign * step * d[..., 1]
            for q, a, (_, reach, _) in zip(grain, sums, kinds):
                if m <= reach: a += (.5 + .5 * np.cos(np.pi * m / reach)) * cv2.remap(q, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    sums = [a / a.std() for a in sums]; lit = lambda a: (np.exp(.45 * a) - np.exp(.101)) / .52            # a few bright single hairs, as in the picture
    total = sum(w * (lit(a) if s < 2 else a) for a, (s, _, w) in zip(sums, kinds)); fine = .75 * lit(sums[0]) + .70 * lit(sums[1]); 
    def comb(img, reach=46):                                # any picture, smeared the same way, so nothing in it runs across the hair
        out, all_ = img.astype(np.float32).copy(), 1.
        for sign in (1, -1):
            x, y = xx.copy(), yy.copy()
            for m in range(1, reach + 1):
                d = cv2.remap(way, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); x += sign * step * d[..., 0]; y += sign * step * d[..., 1]
                if m % 2 == 0: f = .5 + .5 * np.cos(np.pi * m / reach); out += f * cv2.remap(img.astype(np.float32), x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT); all_ += f
        return out / all_
    return (total / total.std()).astype(np.float32), (fine / fine.std()).astype(np.float32), comb


def shape(mid, half, keep_out=None):
    """The surface itself: points per angle, and where it had to move out of her head."""
    theta, phi = np.linspace(0, END, 177), np.linspace(-180, 180, 361); ph, th = np.meshgrid(phi, theta); P = place(th, ph, mid, half)
    P[..., :] = np.stack([nd.gaussian_filter(P[..., k], (1.2, 0), mode="nearest") for k in range(3)], -1)
    # The very top is one smooth, full rounding instead of a point.
    k = 18; rim = P[k]; mid_ = rim.mean(0); grow = (np.sin(np.radians(theta[:k])) / np.sin(np.radians(theta[k])))[:, None]
    for c in (0, 2): P[:k, :, c] = mid_[c] + (rim[None, :, c] - mid_[c]) * grow
    even = np.stack([nd.gaussian_filter1d(P[..., c], 3.0, axis=0, mode="nearest") for c in range(3)], -1); t_ = (smooth(4, 10, theta) * smooth(34, 24, theta))[:, None, None]; P = P * (1 - t_) + even * t_
    pushed = np.zeros(th.shape)
    if keep_out is not None: Q = np.stack([keep_out(P[:, k], .007) for k in range(P.shape[1])], 1); free = (smooth(.232, .250, P[..., 1]) * (P[..., 2] > C[2]))[..., None]; Q = P * free + Q * (1 - free); pushed = np.linalg.norm(Q - P, axis=-1); P = Q      # above the brows the skull is well inside already
    return th, ph, P, pushed


def slim(surface, k=.925):
    """The generated head counted the fringe as forehead. Brings the skull back inside the hair, from just above the brows up."""
    from clean_head import CENTRE, LAT, LON, dirs
    lo, la = np.meshgrid(LON, LAT); d = dirs(lo, la); lo_, hi = np.zeros(la.shape), np.full(la.shape, .6)
    for _ in range(30):
        r = (lo_ + hi) / 2; q = (CENTRE + d * r[..., None] - C) / k
        q = np.stack([q[..., 0] / .258, q[..., 1] / np.where(q[..., 1] > 0, TOP, LOW), q[..., 2] / np.where(q[..., 2] > 0, FRONT, BACK)], -1)
        out = q[..., 1] ** 2 + np.hypot(q[..., 0], q[..., 2]) ** 2.5 > 1; lo_, hi = np.where(out, lo_, r), np.where(out, r, hi)
    w = smooth(14, 28, la); new = surface * (1 - w) + np.minimum(surface, lo_) * w
    return nd.gaussian_filter(new, 3, mode=("nearest", "wrap")) * smooth(12, 18, la) + new * (1 - smooth(12, 18, la))


def seen_depth(P, base):
    """Depth of the finished surface for every picture pixel that looks at its front."""
    from scipy.interpolate import griddata
    q = P[:150, 88:273].reshape(-1, 3); q = q[q[:, 2] > C[2] - .002]; u, v = U0 + F * q[:, 0] / (D - q[:, 2]), V0 - F * q[:, 1] / (D - q[:, 2])
    vv, uu = np.mgrid[:base.shape[0]:4, :base.shape[1]:4]; z = griddata((v, u), q[:, 2], (vv, uu), method="linear")
    z = np.where(np.isfinite(z), z, base[::4, ::4]); z = nd.gaussian_filter(z, 1.0)
    return nd.zoom(z, 4, order=1, grid_mode=True, mode="nearest")[:base.shape[0], :base.shape[1]]


def wear_back(made, back, P, T, A, X, Y, Z, fine, comb):
    """The back of her hair as the back view shows it, laid over the head by height and by place between the outer edges."""
    from solid import back_pixel, look, redness
    hair = nd.binary_opening((redness(back) > .36) & (back.max(-1) > 60), np.ones((15, 15))); v = np.arange(len(back)); l, r = np.full(len(back), np.nan), np.full(len(back), np.nan)
    for y in range(16, 700):
        x = np.flatnonzero(hair[y])
        if len(x): l[y], r[y] = x[0], x[-1]
    vb, ub = np.mgrid[:len(back), :back.shape[1]]; plain = hair & ~((ub > 684) & (vb > 752)); plain = nd.binary_erosion(plain, iterations=5); back = push_pull(back.astype(np.float32), plain.astype(np.float32)); back = np.stack([nd.gaussian_filter(back[..., k], 1.4) for k in range(3)], -1)      # its light, clumps and dark gaps; the finest hairs come from flow()
    ok = np.isfinite(l); l, r = (nd.gaussian_filter1d(nd.median_filter(np.interp(v, v[ok], e[ok]), 61), 34) for e in (l, r))
    low = 700; w_ = 1 - .30 * smooth(low, 900, v); mid, half = (l + r) / 2, (r - l) / 2 * w_
    _, bv = back_pixel(np.stack([X, Y, Z], -1)); bv = np.clip(bv, 26, None); bv = np.where(bv > 800, 800 + 42 * np.tanh((bv - 800) / 42), bv)
    x = 180 - np.abs(A); q = -np.sign(A) * np.sin(np.radians(np.minimum(x, 84))) * .95                 # never folded back: past the edge the painted strands take over
    from hair import GATHER; ga = np.degrees(np.arctan2((GATHER - C)[0] / .258, (GATHER - C)[2] / .285)); gq = -np.sign(ga) * np.sin(np.radians(180 - abs(ga))) * .95; shift = 655 - (np.interp(755, v, mid) + gq * np.interp(755, v, half)); print('gather moved by %.0f px' % shift)      # its hair runs together where the braid starts
    img = look(back, np.interp(bv, v, mid) + q * np.interp(bv, v, half) + shift * smooth(330, 740, bv) * (1 - q ** 2), bv, 1)
    good = smooth(.30, .37, redness(img)); soft = comb(img); level = lambda a: np.stack([cv2.GaussianBlur(a[..., k].astype(np.float32), (0, 0), 70) for k in range(3)], -1); mean = level(soft); img = (mean + (soft - mean) * 1.5) * (1 + .125 * fine)[..., None]; w = smooth(76, 44, x + 22 * np.clip(made.mean(-1) / 105 - 1, -.5, .5)) * smooth(30, 52, T) * good
    zone = (w > .9) & (T > 30) & (T < 120); near = (x > 60) & (x < 95) & (T > 30) & (T < 110); gain = (made[near].mean(0) / img[zone].mean(0)); img = img * (1 + (gain - 1) * .6)
    img = img * (1 - .35 * smooth(128, 165, T))[..., None]; return made * (1 - w[..., None]) + img * w[..., None]


def build(photo, known, form, size=3072, back_view=None, cache=None):
    """known: picture pixels that show this hair and nothing in front of it. form: what shape() returned."""
    th, ph, P, pushed = form
    N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)); N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-12
    N *= np.sign(np.sum(N * (P - C), -1, keepdims=True).mean())
    to = np.array([0, 0, D]) - P; facing = np.sum(N * to / np.linalg.norm(to, axis=-1, keepdims=True), -1); facing[:3] = facing[3].mean()

    yy, xx = np.mgrid[:size, :size].astype(np.float32); dx, dy = (xx + .5) / size * 2 - 1, (yy + .5) / size * 2 - 1
    r = np.hypot(dx, dy); T, A = np.minimum(r, 1) * END, np.degrees(np.arctan2(dx, dy)); at = [T, A + 180]
    get = lambda a: nd.map_coordinates(a.astype(np.float32), at, order=1, mode="nearest")
    X, Y, Z, face = get(P[..., 0]), get(P[..., 1]), get(P[..., 2]), get(facing); climbed = get(pushed); u, v = U0 + F * X / (D - Z), V0 - F * Y / (D - Z)
    pic = lambda a, o=1: nd.map_coordinates(a.astype(np.float32), [v, u], order=o, mode="nearest")
    from solid import redness
    known = known & (np.minimum(redness(nd.gaussian_filter(photo.astype(np.float32), (.8, .8, 0))), redness(photo)) > .36) | known & (np.arange(len(photo))[:, None] < 600)      # low down, no backdrop that shines through between hairs
    fore = smooth(-.01, .02, Z - C[2]); soft = nd.gaussian_filter(nd.binary_erosion(known, iterations=4).astype(np.float32), 2.5)
    w = pic(soft) * smooth(.30, .52, face) * fore
    own = np.stack([pic(photo[..., k], 3) for k in range(3)], -1)
    calm = np.stack([nd.gaussian_filter(photo[..., k] * known, 13) for k in range(3)], -1) / np.maximum(nd.gaussian_filter(known.astype(np.float32), 13), 1e-3)[..., None]
    small = lambda a: a[::4, ::4]; tone = push_pull(np.stack([small(pic(calm[..., k])) for k in range(3)], -1), small(w) ** 2)
    tone = np.stack([nd.zoom(nd.gaussian_filter(tone[..., k], 14), 4, order=1)[:size, :size] for k in range(3)], -1)
    # Contrast and colour of real strands: how far the picture's hair strays from its own soft version.
    core = nd.binary_erosion(known, iterations=6) & (np.arange(len(photo))[:, None] > 120); rough = (photo - calm)[core]; lum = rough @ np.array([.3, .59, .11]); gain = (rough * lum[:, None]).mean(0) / lum.var() * lum.std()
    d, single, comb = flow(size); d, single = np.clip(d, -2.4, 3.0), np.clip(single, -2.0, 3.2)
    back = 1 - fore; rear = np.abs(A) / 180
    light = 1 + .10 * np.exp(-((T - 52) / 15) ** 2) * back - .20 * smooth(96, 150, T) * back - .10 * np.exp(-(r / .035) ** 2)
    average = photo[core].mean(0); tone = tone * (1 - .55 * smooth(.55, .85, rear))[..., None] + average * (.55 * smooth(.55, .85, rear))[..., None]
    made = tone * light[..., None] + d[..., None] * gain * .80
    if back_view is not None: made = wear_back(made, back_view, P, T, A, X, Y, Z, single, comb)
    # Next to the fringe, under it and under the tuck, hair lies in shadow.
    under = np.clip(1 - pic(nd.gaussian_filter(known.astype(np.float32), 9)), 0, 1) * fore * smooth(.45, .75, face); made *= (1 - .26 * under)[..., None]
    out = own * w[..., None] + made * (1 - w[..., None])
    # Open at the face: the fringe hangs over this edge.
    side = np.abs(X - .0138); hole = smooth(.158, .148, side + d * .0012) * smooth(.250, .238, Y + d * .0015) * (Z > C[2])
    hole = np.maximum(hole, smooth(.002, .005, climbed) * smooth(.130, .118, Y) * (Z > .0))          # no hair climbing over her cheek
    img = np.dstack([out, (1 - hole) * 255]).clip(0, 255).astype(np.uint8)
    print("hair cap: %.0f%% straight from the picture, strand contrast %s" % (100 * (w > .5).mean() / .785, gain.round(1)))
    n, m = th.shape; k = np.arange(n * m).reshape(n, m); a, b, c, e = k[:-1, :-1], k[:-1, 1:], k[1:, :-1], k[1:, 1:]
    f = np.concatenate([np.stack([a, c, b], -1).reshape(-1, 3), np.stack([b, c, e], -1).reshape(-1, 3)])
    R = th / END; uv = np.stack([.5 + .5 * R * np.sin(np.radians(ph)), .5 - .5 * R * np.cos(np.radians(ph))], -1)
    return P.reshape(-1, 3), f, uv.reshape(-1, 2), N.reshape(-1, 3), Image.fromarray(img, "RGBA")
