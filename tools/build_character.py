"""Builds the character's meshes from code and writes one GLB.

Units: she is about 4.3 tall, y up, facing +z. Her right side is -x (screen left).
Mesh names are material names, which web/character.js looks up.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from meshkit import V, ball, cap, catmull, drape, ell, merge, mesh, mirror, occlusion, smax, smin, sweep, write_glb

ARM = [(.325, 2.52, -.03), (.50, 2.06, -.05), (.58, 1.63, .05)]
LEG = [(.15, 1.62, -.01), (.165, .98, .01), (.165, .16, -.03)]
SKULL_C, SKULL_R = V(0, 3.56, -.03), V(.49, .53, .49)
WAIST = 1.95


# ---------- body ----------
def f_head(p):
    ears = p
    p = p.copy()
    p[:, 0] *= 1.05 + .40 * np.clip((3.52 - p[:, 1]) / .46, 0, 1.1) ** 1.35 * (p[:, 1] > 2.9)
    m = mirror(p)
    d = ell(p, (0, 3.56, -.03), (.49, .53, .49))
    d = smin(d, ell(m, (.11, 3.30, .11), (.265, .27, .30)), .16)
    d = smin(d, ell(p, (0, 3.045, .285), (.080, .070, .090)), .15)
    d = smin(d, ell(p, (0, 3.292, .462), (.019, .018, .030)), .035)
    d = smin(d, cap(p, (0, 3.42, .428), (0, 3.31, .452), .010), .05)
    m = mirror(ears)
    ear = smax(ell(m, (.470, 3.40, -.04), (.045, .115, .075)),
               -ell(m, (.535, 3.41, -.02), (.03, .07, .045)), .03)
    return smin(d, ear, .03)


def f_torso(p):
    m = mirror(p)
    d = ell(p, (0, 2.30, -.02), (.29, .33, .19))
    d = smin(d, ell(m, (.11, 2.27, .075), (.13, .14, .115)), .12)
    d = smin(d, cap(m, (0, 2.56, -.04), (.30, 2.52, -.04), .10, .092), .10)
    d = smin(d, cap(p, (0, 2.05, -.02), (0, 1.90, -.02), .180, .185), .16)
    return smin(d, ell(p, (0, 1.68, -.03), (.28, .20, .21)), .14)


def f_arms(p):
    m = mirror(p)
    return smin(cap(m, ARM[0], ARM[1], .090, .070), cap(m, ARM[1], ARM[2], .070, .050), .03)


def f_skin(p):
    d = smin(f_torso(p), cap(p, (0, 2.55, -.05), (0, 3.15, -.03), .118, .112), .14)
    return smin(d, f_head(p), .05)


def f_hand(p):
    m = mirror(p) + V(.020, 0, 0)
    d = ell(m, (.625, 1.515, .075), (.038, .075, .060))
    for i, z in enumerate((.030, .062, .094, .122)):
        ln = (.105, .125, .120, .095)[i]
        a, k, b = (.630, 1.465, z), (.634, 1.465 - ln * .55, z + .010), (.615, 1.465 - ln, z + .022)
        d = smin(d, smin(cap(m, a, k, .0175, .016), cap(m, k, b, .016, .013), .008), .014)
    d = smin(d, smin(cap(m, (.61, 1.55, .115), (.598, 1.49, .160), .021, .018),
                     cap(m, (.598, 1.49, .160), (.592, 1.445, .172), .018, .014), .01), .025)
    return smin(d, cap(m, (.60, 1.63, .05), (.622, 1.54, .07), .045, .038), .03)


# ---------- clothes ----------
def f_shirt(p):
    m, x, y, z = mirror(p), p[:, 0], p[:, 1], p[:, 2]
    # Oversized: looser sleeves, and fabric that blouses over the waistband.
    sleeve = smin(cap(m, ARM[0], ARM[1], .128, .118), cap(m, ARM[1], ARM[2], .118, .088), .05)
    d = smin(f_torso(p) - .040, sleeve, .07)
    d = smin(d, ell(p, (0, 2.03, -.015), (.275, .085, .232)), .10)
    folds = .0085 * np.sin(y * 38 + m[:, 0] * 17 + z * 9) * np.exp(-((m[:, 0] - .50) / .12) ** 2 - ((y - 2.03) / .17) ** 2)
    folds += .0080 * np.sin(np.arctan2(x, z + .02) * 13) * np.exp(-((y - 2.03) / .10) ** 2) * (m[:, 0] < .34)
    folds += .0055 * np.sin(y * 30 - m[:, 0] * 34) * np.exp(-((m[:, 0] - .27) / .09) ** 2 - ((y - 2.42) / .12) ** 2)
    d = d + folds
    axis = (V(*ARM[2]) - V(*ARM[1])) / np.linalg.norm(V(*ARM[2]) - V(*ARM[1]))
    along = (m - V(*ARM[2])) @ axis
    cuff = np.maximum(cap(m, ARM[1], ARM[2], .102, .092), np.maximum(-.115 - along, along - .012))
    d = np.maximum(d, np.where(m[:, 0] > .40, along + .060, WAIST - .01 - y))
    d = np.minimum(d, np.where(m[:, 0] > .40, cuff, 1))
    # Small V at the throat, so the choker is always in view.
    r = np.hypot(x, z + .045)
    v = np.maximum(np.abs(x) - .75 * (y - 2.555), -z)
    return smax(smax(d, .150 - r - 3 * np.clip(2.60 - y, 0, 1), .02), -v, .012)


def f_collar(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r, front = np.hypot(x, z + .045), np.clip(z / .2, 0, 1)
    top = 2.790 - .045 * front
    gap = np.abs(x) - (.030 + .42 * np.clip(y - 2.56, 0, 1))        # opens upward at the front
    stand = np.maximum(np.abs(r - .168) - .010, np.maximum(2.58 - y, y - top))
    # The fold leans outward and drops to two points at the front.
    lean = .172 + .62 * np.clip(top + .006 - y, 0, 1)
    low = 2.665 - .125 * front * np.exp(-((np.abs(x) - .135) / .055) ** 2)
    fold = np.maximum((np.abs(r - lean) - .012) * .85, np.maximum(low - y, y - top - .008))
    d = smin(stand, fold, .012)
    return smax(d, np.where(z > 0, -gap, -1), .016)


def f_pants(p):
    m, y = mirror(p), p[:, 1]
    legs = smin(cap(m, LEG[0], LEG[1], .160, .108), cap(m, LEG[1], LEG[2], .108, .104), .03)
    d = smin(ell(p, (0, 1.68, -.03), (.292, .21, .222)), legs, .06)
    d = smin(d, cap(p, (0, 1.72, -.02), (0, 1.99, -.02), .235, .208), .08)
    d += .006 * np.sin(y * 46) * np.exp(-((y - .20) / .08) ** 2) + .004 * np.sin(y * 44) * np.exp(-((y - .98) / .09) ** 2)
    crease = np.exp(-((m[:, 0] - .165) / .012) ** 2) * (p[:, 2] > 0) * (y < 1.5)
    return np.maximum(d - .007 * crease, np.maximum(y - WAIST - .03, .105 - y))


def f_belt(p):
    d = np.abs(f_pants(p * V(1, 0, 1) + V(0, WAIST - .005, 0)) - .006) - .010
    return smax(d, np.abs(p[:, 1] - WAIST) - .026, .008)


def f_shoes(p):
    m, y = mirror(p), p[:, 1]
    d = smin(ell(m, (.168, .085, -.03), (.088, .110, .115)), ell(m, (.172, .070, .13), (.088, .075, .175)), .09)
    return smax(d, .040 - y, .015)


def f_sole(p):
    m, y = mirror(p), p[:, 1]
    q = m - V(.170, 0, .075)
    outline = (np.linalg.norm(q[:, [0, 2]] / V(.098, .240), axis=1) - 1) * .098
    heel = np.where(m[:, 2] < .0, np.abs(y - .022) - .026, np.abs(y - .036) - .012)
    return smax(outline, heel, .01)


NECK = V(0, 0, -.036)


def f_choker(p):
    r = np.hypot(p[:, 0], p[:, 2] - NECK[2])
    return smax(np.abs(r - .126) - .009, np.abs(p[:, 1] - 2.868) - .027, .008)


# ---------- hair ----------
def f_scalp(p):
    d = ell(p, SKULL_C, SKULL_R + .040)
    face = np.maximum(ell(p, (0, 3.30, .45), (.455, .52, .52)), -.02 - p[:, 2])
    d = smax(d, -face, .04)
    d = smax(d, -ell(mirror(p), (.53, 3.38, .03), (.10, .17, .13)), .03)
    return smax(d, 3.12 + .35 * np.clip(p[:, 2], 0, 1) - p[:, 1], .05)


def on_head(az, el, off):
    a, e = np.radians(az), np.radians(el)
    return SKULL_C + V(np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)) * (SKULL_R + off)


NAPE = V(-.17, 2.985, -.215)
BRAID = [NAPE, (-.285, 2.835, -.165), (-.345, 2.755, -.02), (-.345, 2.62, .145), (-.315, 2.42, .235),
         (-.295, 2.18, .265), (-.285, 1.94, .270), (-.280, 1.74, .262)]


def hair():
    rng = np.random.default_rng(11)
    jit = lambda s: rng.normal(0, s)
    locks, tones, sides, widths = [], [], [], []

    def add(pts, w, th, tone=(0, 1), **k):
        """tone: where this lock starts and ends on the root-to-tip colour ramp."""
        locks.append(sweep(pts, w, th, **k))
        tones.append(tone)
        sides.append(k.get('m', 10))
        widths.append(w)

    crown = lambda az: on_head(az, 80, .045)

    # Smooth sheets from the crown, round the back, gathered at the nape.
    for layer, (step, width) in enumerate(((9, .085), (12, .050))):
        for az in np.arange(62, 299, step):
            az = az + jit(1.5)
            lift = .042 + layer * .014
            over_ear = np.exp(-((min(az, 360 - az) - 78) / 22) ** 2)
            behind = az + (222 - az) * .55
            pts = [crown(az), on_head(az, 55, lift + .012 + jit(.004)), on_head(az, 28 + 6 * over_ear, lift + .014 + jit(.004)),
                   on_head(az + (222 - az) * .16, 2 + 12 * over_ear, lift + .010 + jit(.004)),
                   on_head(behind, -26, lift + jit(.004)), NAPE + V(jit(.025), .05, jit(.015)), NAPE + V(jit(.02), -.03, .01)]
            add(pts, width * rng.uniform(.9, 1.12), .026, (0, .55), taper=(.35, .45), n=36)

    # Hair behind the ears and along the neck, drawn back into the braid.
    for row, el0 in enumerate((14, 2, -10)):
        for az0 in (*range(92, 200, 13), *range(248, 272, 12)):
            az = az0 + jit(2)
            to = lambda k: az + (222 - az) * k
            pts = [on_head(az, el0 + 14, .044), on_head(to(.12), el0 + 2, .054), on_head(to(.38), el0 - 12, .052),
                   on_head(to(.72), min(el0 - 24, -30), .046), NAPE + V(jit(.02), .03, 0), NAPE + V(0, -.04, .01)]
            add(pts, .062, .020, (.10, .55), taper=(.15, .5), n=30)

    # See-through fringe: many narrow locks, slightly uneven, down to the brows.
    for layer in range(2):
        for az in np.linspace(-60, 60, 23 if layer == 0 else 17):
            az = az + jit(1.3)
            el = -4.5 - 7 * (abs(az) / 60) ** 2 + jit(2.4) + layer * 3
            off = .046 + layer * .013
            pts = [crown(az * 1.2), on_head(az * 1.08, 60, off + .020), on_head(az, 38, off + .026),
                   on_head(az * .99, 18, off + .016), on_head(az * .97 + jit(1), el, off - .004)]
            add(pts, rng.uniform(.028, .044), .010, (.05, .85), taper=(.5, 0), power=2.6, n=32, m=8)

    # Long straight strands in front of the ears.
    for s in (-1, 1):
        for i in range(6):
            back = i * .032
            end = V(s * (.355 + .018 * i + jit(.008)), 2.42 + .05 * i + abs(jit(.05)), .315 - back * .7)
            pts = [crown(s * 55), on_head(s * (56 + 3 * i), 48, .060), on_head(s * (58 + 4 * i), 20, .062),
                   V(s * (.500 + .006 * i), 3.36, .245 - back), V(s * (.462 + .012 * i), 3.02, .285 - back),
                   V(s * (.405 + .016 * i), 2.70, .315 - back * .8), end]
            add(pts, .044 - .003 * i, .017, (.10, 1), taper=(.4, 0), power=2.0, n=44)

    # The braid: three strands crossing around one path, thinning towards the end.
    path = catmull(BRAID, 150)
    t = np.gradient(path, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
    out = path - V(-.10, 2.35, -.05)
    out -= np.sum(out * t, 1, keepdims=True) * t; out /= np.linalg.norm(out, axis=1, keepdims=True)
    side = np.cross(t, out)
    u = np.linspace(0, 1, 150)[:, None]
    size = 1.0 - .38 * u
    for k in range(3):
        th = u * 2 * np.pi * 3.3 + k * 2 * np.pi / 3
        c = path + side * np.sin(th) * .048 * size + out * np.sin(2 * th) * .027 * size
        for j, (du, wide) in enumerate(((0, .050), (.016, .026), (-.018, .024))):
            shift = side * du + out * (.010 if j else 0)
            add((c + shift * size)[::5], wide, .036 if j == 0 else .022, (.35, .95), taper=(.8, .62), centre=V(-.10, 2.35, -.05), n=110)
    end = path[-1]
    for i in range(9):
        a = rng.uniform(0, 6.28)
        d = V(np.cos(a) * .035, 0, np.sin(a) * .025)
        add([end + V(0, .05, 0) + d * .3, end + V(0, -.06, 0) + d * 1.1, end + V(0, -.17, 0) + d * 1.0,
             end + V(jit(.012), -.25 - abs(jit(.04)), 0) + d * .5], .024, .015, (.75, 1), centre=V(-.28, 1.6, 0), n=20, m=8)

    # Loose hairs over the crown and along the braid.
    for i in range(16):
        az = rng.uniform(-160, 160)
        add([on_head(az, 74, .055), on_head(az + jit(5), 52, .088), on_head(az + jit(8), 34, .075)], .0045, .0045, (.2, .7), m=5, n=14)
    for i in range(16):
        p = path[rng.integers(25, 140)]
        d = V(jit(1), jit(.5), abs(jit(1))); d /= np.linalg.norm(d)
        add([p + d * .035, p + d * .075 + V(0, -.02, 0), p + d * .085 + V(jit(.01), -.08, 0)], .0045, .0045, (.6, 1), m=5, n=12)

    v, n, f, along = merge(locks)
    ramp = V(0, .45, 1)
    colours = np.array([(.085, .013, .022), (.300, .052, .062), (.560, .135, .110)])
    counts = [len(l[0]) for l in locks]
    lo = np.repeat([a for a, _ in tones], counts); hi = np.repeat([b for _, b in tones], counts)
    k = lo + (hi - lo) * along
    shade = np.repeat(rng.uniform(.82, 1.16, len(locks)), counts)[:, None]
    # Texture coordinates run across each lock (mirrored underneath) and along it.
    across = np.concatenate([np.tile(1 - np.abs(np.arange(m) / m * 2 - 1), c // m) for c, m in zip(counts, sides)])
    width = np.repeat(widths, counts)
    uv = np.stack([across * width * 9 + np.repeat(rng.uniform(0, 1, len(locks)), counts), along], 1)
    return v, n, f, np.stack([np.interp(k, ramp, colours[:, i]) for i in range(3)], 1) * shade, uv


# ---------- small parts ----------
def block(c, half, round_=.003):
    c, half = V(*c), V(*half)
    f = lambda p: np.linalg.norm(np.clip(np.abs(p - c) - half + round_, 0, None), axis=1) \
        + np.minimum(np.max(np.abs(p - c) - half + round_, axis=1), 0) - round_
    return mesh(f, c - half - .01, c + half + .01, .0035)


def f_front(p):
    return np.minimum(f_shirt(p), f_collar(p))


def tie():
    back = V(0, 2.2, -2)
    ys = np.linspace(2.560, 1.985, 14)
    line = drape(f_shirt, np.zeros(14), ys, .016)
    line[:, 2] = np.maximum(line[:, 2], np.interp(ys, [1.98, 2.27, 2.56], [line[-1, 2], line[:, 2].max(), line[0, 2]]))
    knot = line[0] + V(0, .012, .016)
    blade = sweep(line, .060, .011, taper=(.42, 1), centre=back, n=40, m=12)
    v = blade[0]
    v[:, 0] *= np.interp(v[:, 1], [1.985, 2.02, 2.56], [.55, 1.05, .62])
    f_knot = lambda p: smax(ell(p, knot, (.046, .050, .030)), (np.abs(p[:, 0]) - .030 - .35 * (p[:, 1] - knot[1])), .012)
    parts = [blade[:3], mesh(f_knot, knot - .07, knot + .07, .006)]
    for s in (-1, 1):       # band disappearing under the collar
        parts.append(sweep([knot + V(s * .015, .012, -.004), knot + V(s * .075, .060, -.035), knot + V(s * .125, .110, -.10)],
                           .018, .007, taper=(1, 1), centre=back, n=12)[:3])
    return merge(parts)[:3]


def details():
    zf = NECK[2] + .135
    stone = block((0, 2.868, zf + .006), (.0245, .0245, .008))
    frame = [block((0, 2.868 + s * .0285, zf + .005), (.033, .0045, .011)) for s in (-1, 1)]
    frame += [block((s * .0285, 2.868, zf + .005), (.0045, .033, .011)) for s in (-1, 1)]
    waist = drape(f_belt, [0], [WAIST], .004)[0]
    buckle = [block(waist + V(0, s * .026, .004), (.036, .0045, .006)) for s in (-1, 1)]
    buckle += [block(waist + V(s * .034, 0, .004), (.0045, .028, .006)) for s in (-1, 1)]
    cuffs = [ball((s * .598, 1.675, .125), (.010, .010, .006)) for s in (-1, 1)]
    return stone, merge(frame + buckle)[:3], merge(cuffs)[:3]


# ---------- assembly ----------
def f_scene(p):
    d = f_skin(p)
    for f in (f_shirt, f_collar, f_pants, f_shoes, f_scalp):
        d = np.minimum(d, f(p))
    # Rough stand-ins, so the hair and braid cast soft contact shade.
    for a, b in zip(BRAID[1:-1], BRAID[2:]):
        d = np.minimum(d, cap(p, a, b, .070))
    m = mirror(p)
    return np.minimum(d, cap(m, (.50, 3.40, .23), (.40, 2.65, .28), .035))


FIELDS = {
    "skin": (f_skin, (-.62, 2.30, -.58), (.62, 4.12, .56), .0100),
    "hands": (f_hand, (-.68, 1.30, -.03), (.68, 1.70, .22), .0065),
    "shirt": (f_shirt, (-.76, 1.50, -.36), (.76, 2.80, .34), .0095),
    "collar": (f_collar, (-.36, 2.48, -.42), (.36, 2.83, .34), .0060),
    "pants": (f_pants, (-.38, .08, -.32), (.38, 2.02, .28), .0120),
    "belt": (f_belt, (-.30, 1.90, -.30), (.30, 2.00, .28), .0060),
    "shoes": (f_shoes, (-.30, .02, -.18), (.30, .24, .34), .0080),
    "sole": (f_sole, (-.30, -.02, -.20), (.30, .07, .34), .0070),
    "choker": (f_choker, (-.16, 2.82, -.19), (.16, 2.92, .12), .0050),
    "scalp": (f_scalp, (-.60, 3.0, -.64), (.60, 4.18, .58), .0150),
}


def make(name):
    if name in FIELDS:
        v, n, f = mesh(*FIELDS[name])
        c = np.repeat(occlusion(f_scene, v, n)[:, None], 3, 1) if name != "scalp" else np.tile(V(.080, .012, .020), (len(v), 1))
        out = {name: dict(v=v, n=n, f=f, c=c)}
        if name == "skin":
            c += (1 - c) * .65 * np.clip((v[:, 2:] - .1) / .2, 0, 1) * (v[:, 1:2] > 3.0)   # keep the face clean
            # The face is drawn on a canvas covering x -0.5..0.5, y 2.95..3.95 of the front.
            uv = np.stack([v[:, 0] + .5, 1 - (v[:, 1] - 2.95)], 1)
            uv[v[:, 2] < .05] = (.5, .985)
            out[name]["uv"] = np.clip(uv, .004, .996)
        return out
    if name == "hair":
        v, n, f, c, uv = hair()
        return {"hair": dict(v=v, n=n, f=f, c=np.clip(c, 0, 1), uv=uv)}
    parts = {"tie": tie()} if name == "tie" else dict(zip(("stone", "metal", "button"), details()))
    return {k: dict(v=v, n=n, f=f, c=np.ones((len(v), 3))) for k, (v, n, f) in parts.items()}


if __name__ == "__main__":
    meshes = {}
    with ProcessPoolExecutor(8) as pool:
        for part in pool.map(make, [*FIELDS, "hair", "tie", "details"]):
            meshes.update(part)
    write_glb(sys.argv[1], meshes)
    print({k: len(m["f"]) for k, m in meshes.items()}, "total", sum(len(m["f"]) for m in meshes.values()))
