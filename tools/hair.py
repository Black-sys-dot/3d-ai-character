"""Her hair as clean, separate locks: back hair swept into the braid, fringe, long front locks, flyaways.

Every lock is a slightly domed ribbon along a smooth curve, so each one can swing on its own later.
Same space as clean_head.py: x to the right of the picture, y up, z towards the viewer.
"""
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline

X0 = .0138
C = np.array([X0, .10, -.04])                                # middle of the hair volume
SIDE, TOP, LOW, FRONT, BACK = .258, .350, .275, .280, .285
ROUND = .80                                                  # below 1 = fuller, rounder outline
GATHER = np.array([-.084, -.098, -.200])                     # where the braid starts, behind her right side
VARIANTS = 6


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def shell(theta, phi, k=1.0):
    """Outer shape of the hair: theta 0 = top, phi 0 = front, + = right of the picture."""
    th, ph = np.radians(theta), np.radians(phi)
    c, s = np.cos(th), np.sin(th)
    s = np.sign(s) * np.abs(s) ** ROUND
    y = np.where(c > 0, TOP * k, LOW * k) * c
    z = np.where(np.cos(ph) > 0, FRONT, BACK) * k * s * np.cos(ph)
    return C + np.stack([SIDE * k * s * np.sin(ph), y, z], -1)


def onto(p, k):
    """Moves points straight out or in until they lie on the shell."""
    q = (p - C) / k; q = np.stack([q[..., 0] / SIDE, q[..., 1] / np.where(q[..., 1] > 0, TOP, LOW), q[..., 2] / np.where(q[..., 2] > 0, FRONT, BACK)], -1)
    h, c = np.hypot(q[..., 0], q[..., 2]), np.abs(q[..., 1]); lo, hi = np.zeros(h.shape), np.full(h.shape, 60.)
    for _ in range(40):
        m = (lo + hi) / 2; big = (m * c) ** 2 + (m * h) ** (2 / ROUND) > 1
        lo, hi = np.where(big, lo, m), np.where(big, m, hi)
    return C + (p - C) * lo[..., None]


def parting(z, k, dip=.007):
    p = onto(np.array([[X0 - .003, C[1] + .3, z]]), k)[0]
    return onto(np.array([[X0 - .003, C[1] + .3, C[2] + (z - C[2]) * .3 / max(p[1] - C[1], .05)]]), k)[0] - (0, dip, 0)


def from_part(p, z, k, t, reach):
    """Starts a lock at the parting and lets it run over the shell to where it belongs."""
    a = parting(z, k); m = smooth(0, reach, t)[:, None]
    q = onto(a + (p - a) * m, k)
    return q - np.array([0, .007, 0]) * (1 - smooth(0, .12, t))[:, None]


class Locks:
    def __init__(self, keep_out=None):
        self.V, self.N, self.UV, self.F, self.n, self.keep_out = [], [], [], [], 0, keep_out

    def add(self, path, width, variant, dome=.25, out=None, across=5, centre=C, tip=.25, root=.55, soft=.55, lift=.012):
        """Ribbon along path (n x 3). out = direction the flat side faces at each point."""
        n = len(path)
        if self.keep_out is not None:
            path = self.keep_out(path, lift)
        tan = np.gradient(path, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True) + 1e-12
        if out is None:
            out = path - centre; out = out * (1, .55, 1)
        out = out - tan * np.sum(out * tan, 1, keepdims=True); out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-12
        side = np.cross(tan, out)
        t = np.linspace(0, 1, n)
        w = width * (root + (1 - root) * smooth(0, .25, t)) * (1 - (1 - tip) * smooth(.6, 1, t) ** 1.3)
        s = np.linspace(-1, 1, across)
        p = path[:, None] + side[:, None] * (s[:, None] * w[:, None, None] / 2) + out[:, None] * (dome * w[:, None, None] * (.5 - s[:, None] ** 2 * .5))
        nrm = out[:, None] + side[:, None] * (s[:, None] * soft)
        nrm = nrm / np.linalg.norm(nrm, axis=-1, keepdims=True)
        uv = np.stack(np.broadcast_arrays((variant + .5 + s * .485) / VARIANTS, (.996 - .992 * t)[:, None]), -1)
        idx = self.n + np.arange(n * across).reshape(n, across)
        a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
        self.V.append(p.reshape(-1, 3)); self.N.append(nrm.reshape(-1, 3)); self.UV.append(uv.reshape(-1, 2))
        self.F.append(np.concatenate([np.stack([a, b, c], 1), np.stack([b, d, c], 1)])); self.n += n * across

    def mesh(self):
        return np.concatenate(self.V), np.concatenate(self.F), np.concatenate(self.UV), np.concatenate(self.N)


def spline(points, n):
    p = np.asarray(points, float)
    k = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .7)]
    return CubicSpline(k, p, bc_type="natural")(np.linspace(0, k[-1], n))


def swept(phi, k, g, n=26):
    """From the parting, over the head, then round to where the braid starts."""
    t = np.linspace(0, 1, n)
    goal = -150.0 if phi <= 30 else 210.0                    # her left side goes round the back
    end = 150 + g.normal(0, 4)
    theta = 9 + (end - 9) * t ** .92
    turn = smooth(.56, 1.04, t) ** 1.25
    back = 84 + g.normal(0, 3)                               # locks from the temple tuck back over the ear
    tuck = np.sign(phi) * np.maximum(back - abs(phi), 0) * smooth(.32, .56, t) if abs(phi) < 90 else 0
    p = shell(theta, phi + tuck + (goal - phi - tuck) * turn, k)
    p = from_part(p, .112 - .19 * smooth(50, 160, abs(phi)), k, t, .42)
    knot = GATHER + g.normal(0, .010, 3)
    return p + (knot - p) * (smooth(.66, 1, t) ** 1.2)[:, None]


def hair(keep_out, seed=4):
    g = np.random.default_rng(seed)
    layers = [Locks(keep_out) for _ in range(3)]; front, under, fly = Locks(keep_out), Locks(keep_out), Locks(keep_out)
    pick = lambda: int(g.integers(VARIANTS))
    # Back and sides, three layers from the scalp outwards.
    for main, (k, count, width) in zip(layers, ((.915, 60, .085), (.955, 74, .066), (.990, 96, .044))):
        for phi in np.linspace(36, 324, count) + g.normal(0, 1.2, count):
            phi = phi - 360 if phi > 212 else phi
            kk = k + g.uniform(-.014, .014)
            main.add(swept(phi, kk, g), width * g.uniform(.8, 1.2), pick(), dome=.07, tip=.45, lift=.006 + (kk - .90) * .22)
    # Fringe: straight, ending around the brows, thin at the tips.
    for k, count, width, drop in ((.962, 34, .034, .050), (.988, 23, .021, .006), (1.012, 24, .0105, -.004)):
        for phi in np.linspace(-46, 46, count) + g.normal(0, 1.5, count):
            k0, k = k, k + g.normal(0, .005)
            low = .100 + drop - .022 * (abs(phi) / 46) ** 2 + g.normal(0, .013); low = max(low, .094)
            t = np.linspace(0, 1, 24)
            stop = np.degrees(np.arccos(np.clip((low - C[1]) / (TOP * k), -1, 1)))
            p = shell(31 + (stop - 31) * t ** .95, phi * (.86 + .14 * t), k)
            p = from_part(p, .116, k, t, .40)
            (under if k0 < .97 else front).add(p, width * g.uniform(.75, 1.2), pick(), dome=.14, tip=.20, root=.62, lift=.006 + (k - .95) * .36)
    # The two long front locks.
    for s in (-1, 1):
        for i in range(26):
            q = g.uniform(0, 1); k = g.uniform(.965, 1.005); phi = s * (47 + 13 * q)
            a = shell(np.array([38., 52, 70]), phi, k)
            part = parting(.108, k); a[0] = onto(((part * .45 + a[0] * .55))[None], k)[0]
            end = np.array([-.046 - .080 * q, -.415 + .14 * q, .178]) if s < 0 else np.array([.092 + .085 * q, -.430 + .15 * q, .173])
            end += g.normal(0, .009, 3) * (1, 1.6, .6)
            x = s * (.163 + .040 * q) + X0 * .5; z = .172 - .060 * q
            pts = [part, *a, (x, .075, z), (x * .985, -.065, z + .006), ((x * 1.2 + end[0]) / 2.2, (end[1] - .10) / 2 - .03, z + .012), end]
            front.add(spline(pts, 34), g.uniform(.014, .027), pick(), dome=.16, tip=.10, root=.4, lift=.012 + (k - .965) * .40)
    # Fine loose hairs around the outline and by the face.
    for i in range(46):
        phi = g.choice([g.uniform(75, 130), g.uniform(230, 285)]); phi = phi - 360 if phi > 212 else phi
        p = swept(phi, g.uniform(1.0, 1.012), g, 30)[9:]; cut = int(g.uniform(12, 19))
        fly.add(p[:cut] + (smooth(0, 1, np.linspace(0, 1, cut)) * .012 - .003)[:, None] * ((p[:cut] - C) / np.linalg.norm(p[:cut] - C, axis=1)[:, None]) + smooth(.4, 1, np.linspace(0, 1, cut))[:, None] * g.normal(0, .006, 3), g.uniform(.0008, .0014), 0, dome=0, across=2, tip=.1)
    for i in range(0):
        s = g.choice([-1, 1]); q = g.uniform(-.1, 1.3); x = s * (.168 + .062 * q) + X0 * .5; z = .16 - .085 * q
        a = shell(np.array([32., 50, 68]), s * (48 + 22 * q), 1.015); low = g.uniform(-.40, -.16)
        pts = [parting(.10, 1.01), *a, (x, .07, z), (x + g.normal(0, .010), -.08, z), (x * g.uniform(.6, .95), low, z + .02)]
        fly.add(spline(pts, 34), g.uniform(.0012, .0021), 0, dome=0, across=2, tip=.1)
    return {"hair1": layers[0].mesh(), "hair2": layers[1].mesh(), "hair3": layers[2].mesh(), "fringe1": under.mesh(), "front": front.mesh(), "flyaways": fly.mesh()}


BRAID = [GATHER + (0, .015, .010), (-.138, -.150, -.165), (-.176, -.215, -.085), (-.186, -.262, .020), (-.182, -.330, .112), (-.186, -.430, .160),
         (-.190, -.560, .178), (-.186, -.700, .180), (-.180, -.840, .172), (-.176, -.930, .165)]


def braid(seed=9):
    """Three thick strands woven round each other, each made of ribbons laid along a tube."""
    g = np.random.default_rng(seed); n = 260
    c = spline(BRAID, n); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    tan = np.gradient(c, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    # Flat face of the braid turns from outwards at the shoulder to forwards on the chest.
    out = np.array([-1, .25, -.3]) * (1 - smooth(.12, .36, s))[:, None] + np.array([-.25, 0, 1.0]) * smooth(.12, .36, s)[:, None]
    out -= tan * np.sum(out * tan, 1, keepdims=True); out /= np.linalg.norm(out, axis=1, keepdims=True)
    side = np.cross(tan, out)
    size = (.72 + .28 * smooth(0, .10, s)) * (1 - .42 * smooth(.35, s[-1], s))
    w = 2 * np.pi * s / .235
    locks = Locks()
    for j in range(3):
        a = w + j * 2 * np.pi / 3
        mid = c + side * (np.sin(a) * .0355 * size)[:, None] + out * (np.sin(2 * a) * .0185 * size)[:, None]
        t = np.gradient(mid, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
        u = out - t * np.sum(out * t, 1, keepdims=True); u /= np.linalg.norm(u, axis=1, keepdims=True); v = np.cross(t, u)
        for i in range(13):
            b = 2 * np.pi * i / 13 + g.normal(0, .08) + .5 * np.sin(s * 9 + i)
            r = (.0300 + g.normal(0, .0009)) * size
            rad = u * (np.cos(b) * .80)[:, None] + v * np.sin(b)[:, None]
            locks.add(mid + rad * r[:, None], .0215, int(g.integers(VARIANTS)), dome=.20, out=rad, tip=.8, root=1, across=4, soft=.7)
    tail = Locks()
    for i in range(26):
        d = np.array([g.normal(0, .016), -g.uniform(.07, .12), g.normal(0, .014)]); p0 = c[-1] + g.normal(0, .006, 3)
        tail.add(spline([p0, p0 + d * (.45, .5, .45) + g.normal(0, .003, 3), p0 + d], 12), g.uniform(.010, .018), int(g.integers(VARIANTS)), out=np.tile([g.normal(0, .5), 0, 1.0], (12, 1)), tip=.15)
    # Hair tie.
    a = np.linspace(0, 2 * np.pi, 33); y = np.linspace(-.011, .011, 9)
    tie = c[-1] + np.stack([np.cos(a)[None] * (.024 + .004 * np.cos(y / .011 * 1.5))[:, None], np.broadcast_to(y[:, None], (9, 33)), np.sin(a)[None] * (.021 + .004 * np.cos(y / .011 * 1.5))[:, None]], -1)
    return {"braid": locks.mesh(), "braidtail": tail.mesh()}, tie


def picture_colours(photo):
    """Dark-to-light hair colours taken from the fringe and side hair of the close-up."""
    px = np.concatenate([photo[120:400, 420:820].reshape(-1, 3), photo[300:700, 270:330].reshape(-1, 3)]).astype(np.float32)
    hi, lo = px.max(1), px.min(1); px = px[(hi - lo) / hi > .38]
    o = px[np.argsort(px @ (.3, .59, .11))]
    return np.array([o[int(len(o) * a): int(len(o) * b)].mean(0) for a, b in ((.01, .06), (.15, .25), (.40, .60), (.75, .85), (.95, .99))])


def strands(photo, cell=160, h=1600, seed=6, ragged=True):
    """The same sheet of locks, but made of real strands taken from the straight side locks of the close-up."""
    g = np.random.default_rng(seed); alpha = np.asarray(picture(np.zeros((5, 3)), (cell * VARIANTS, h), seed, ragged))[..., 3]
    left, right, mid = photo[486:890, 357:409], photo[486:770, 834:876], photo[210:330, 598:650]
    out = np.zeros((h, cell * VARIANTS, 3), np.float32)
    for i, (src, flip, light) in enumerate(((left, 0, 1.0), (right, 0, .96), (left, 1, .90), (right, 1, 1.02), (mid, 0, 1.0), (left[60:, 6:46], 0, .84))):
        s = src[:, ::-1] if flip else src
        flat = nd.gaussian_filter1d(nd.gaussian_filter1d(s, 60, axis=0), 14, axis=1); s = s - flat + flat.mean((0, 1)) * .7 + flat * .3
        n = len(s); y = np.linspace(0, 850, h) + g.uniform(0, n); y = np.abs((y % (2 * n - 2)) - (n - 1))       # there and back, so it never jumps
        yy, xx = np.meshgrid(y, np.linspace(0, s.shape[1] - 1, cell), indexing="ij")
        c = np.stack([nd.map_coordinates(s[..., k], [yy, xx], order=3, mode="nearest") for k in range(3)], -1)
        v = np.linspace(0, 1, h)[:, None, None]
        out[:, i * cell:(i + 1) * cell] = c * light * (.80 + .20 * smooth(0, .22, v)) * (1 + .07 * np.exp(-((v - .36) / .13) ** 2)) * (1 - .16 * smooth(.62, 1, v))
    return Image.fromarray(np.dstack([out, alpha]).clip(0, 255).astype(np.uint8), "RGBA")


def picture(ramp, size=(2304, 2048), seed=2, ragged=True):
    """Texture sheet: VARIANTS locks side by side made of fine hairs; the tips end at different heights."""
    g = np.random.default_rng(seed); w, h = size; cell = w // VARIANTS
    v = np.linspace(0, 1, h)[:, None]
    tone = np.zeros((h, w), np.float32)
    x = np.arange(w)[None] + 5 * np.sin(v * 5 + np.arange(w)[None] / 90)
    for sigma, amp in ((1.0, .12), (2.6, .19), (8, .20), (26, .13)):
        n = nd.gaussian_filter1d(g.normal(size=(6, w)), sigma, axis=1, mode="wrap"); n /= n.std()
        n = nd.zoom(n, (h / 6, 1), order=1)[:h]
        tone += amp * nd.map_coordinates(n, [np.broadcast_to(np.arange(h)[:, None], (h, w)), x % w], order=1, mode="wrap")
    tone += .46 - .26 * (1 - smooth(0, .20, v)) + .20 * np.exp(-((v - .38) / .12) ** 2) + .07 * smooth(.6, 1, v)
    across = (np.arange(w) % cell) / cell * 2 - 1
    tone -= .16 * smooth(.72, 1, np.abs(across))[None]
    t = np.clip(tone, 0, 1) * (len(ramp) - 1); i = np.minimum(t.astype(int), len(ramp) - 2); f = (t - i)[..., None]
    img = ramp[i] * (1 - f) + ramp[i + 1] * f
    end = nd.gaussian_filter1d(g.uniform(0, 1, w), 5.0, mode="wrap"); end = (end - end.min()) / np.ptp(end)
    broad = nd.gaussian_filter1d(g.uniform(0, 1, w), 14, mode="wrap"); broad = (broad - broad.min()) / np.ptp(broad)
    stop = 1.0 - (.10 * end + .05 * broad) - .13 * np.abs(across) ** 2.5 if ragged else np.full(w, 2.)
    alpha = 1 - smooth(-.012, .012, v - stop[None])
    edge = nd.gaussian_filter1d(g.uniform(0, 1, (12, w)), 1.6, axis=1); edge = nd.zoom((edge - edge.min()) / np.ptp(edge), (h / 12, 1), order=1)[:h]
    alpha = np.minimum(alpha, 1 - smooth(-.02, .02, np.abs(across)[None] - (.80 + .20 * edge)))
    return Image.fromarray(np.dstack([img, alpha * 255]).clip(0, 255).astype(np.uint8), "RGBA")
