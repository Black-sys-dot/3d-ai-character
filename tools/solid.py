"""Real volume behind the picture: a closed body, the underside of the jaw, and thick locks.

The front of every solid is what the picture's camera sees; its back comes from the generated bust and from the
back view (references/face-back.png), which is on the same scale as the close-up.
"""
import numpy as np
from PIL import Image
from scipy import ndimage as nd

import clean_head as h
from clean_head import D, F, U0, V0, X0, push_pull, smooth

H, W = 1312, 1199
BACK_D, BACK_U = D + .09, 631.                               # the back view's camera stands behind her, mirrored


def back_pixel(p):
    """Where a point lands in the back view."""
    s = F / (BACK_D + p[..., 2]); x0 = (BACK_U - U0) * (D + .045) / F
    return BACK_U - (p[..., 0] - x0) * s, V0 - p[..., 1] * s


def look(img, u, v, order=1):
    a = img.astype(np.float32)
    if a.ndim == 2: return nd.map_coordinates(a, [v, u], order=order, mode="nearest")
    return np.stack([nd.map_coordinates(a[..., k], [v, u], order=order, mode="nearest") for k in range(a.shape[-1])], -1)


def redness(c): return (c[..., 0] - c[..., 1:].mean(-1)) / np.maximum(c[..., 0], 1)


def full(a):
    """The half-size camera slices (columns -100.., step 2) on the picture's own pixels."""
    v, u = np.mgrid[:H, :W]; return nd.map_coordinates(a.astype(np.float32), [v / 2, (u + 100) / 2], order=1, mode="nearest")


def smooth_fill(value, ok, sigma=5.):
    w = nd.binary_erosion(ok, iterations=2).astype(np.float32); out = push_pull(np.repeat(np.where(ok, value, 0)[..., None], 3, -1).astype(np.float32), w)[..., 0]
    return nd.gaussian_filter(out, sigma)


def bust_back(cam):
    """Depth of her back for every pixel of the picture's camera, without hair."""
    z, C = cam["z"][:H // 2 + 1], cam["C"][:H // 2 + 1].astype(np.float32); hi = C.max(-1)
    skin = np.isfinite(z) & (hi > 105) & (redness(C) < .36) & (C[..., 1] >= C[..., 2] - 22)
    k = skin.shape[-1] - 1 - skin[..., ::-1].argmax(-1); zb = np.take_along_axis(z, k[..., None], -1)[..., 0]; ok = skin.any(-1) & (zb < .02)
    v = np.mgrid[:zb.shape[0], :zb.shape[1]][0] * 2; ok &= v > 985
    med = nd.median_filter(np.where(ok, zb, -.12), 15); ok &= np.abs(zb - med) < .012
    return zb, ok


def back_skin(back):
    """The back view with hair, braid and choker taken off: skin and straps only."""
    v, u = np.mgrid[:H, :W]; r = redness(back); light = back.max(-1); grey = (light - back.min(-1)) < 16
    strap = grey & (light > 175) & (((u > 190) & (u < 262)) | ((u > 875) & (u < 945))) & (v > 1075)
    skin = (r > .07) & (r < .27) & (light > 178) & (v > 985) & ~nd.binary_dilation(strap, iterations=14)      # nor the lines beside the painted straps
    skin = nd.binary_erosion(nd.binary_opening(skin, iterations=3), iterations=7)
    tone = push_pull(back.astype(np.float32), skin.astype(np.float32)); tone = np.stack([nd.gaussian_filter(nd.zoom(nd.median_filter(tone[::8, ::8, k], 13), 8, order=1, grid_mode=True, mode='nearest')[:H, :W], 9) for k in range(3)], -1)
    keep = nd.gaussian_filter(skin.astype(np.float32), 3)[..., None] * .25                     # calm: shadows of the braid and straps don't belong to her skin
    return back * keep + tone * (1 - keep), tone, strap


def body(torso_rgb, torso_z, solid, tube, cam, back, neck_rgb, step=5, cloth=None):
    """Shoulders, chest and back as one closed shape. solid = her outline in the picture (0..1)."""
    top = 952; rows = np.r_[np.arange(top, 1060, 3.), np.arange(1060, H - 1, step), H - 1]
    # Outline per row: her neck where it leaves the choker, then the shoulders.
    l, r = np.full(H, np.nan), np.full(H, np.nan)
    for v in range(top - 20, H):
        x = np.flatnonzero(solid[v] > .5)
        if len(x): l[v], r[v] = x[0], x[-1]
    ok = np.isfinite(l); idx = np.arange(H); l, r = (np.interp(idx, idx[ok], a[ok]) for a in (l, r))
    a_ = np.arange(tube.shape[1]); tu, tv = h.project(tube); nl = np.interp(idx, tv[:, 270], tu[:, 270]); nr = np.interp(idx, tv[:, 90], tu[:, 90])
    w = smooth(1030, 985, idx); l, r = l * (1 - w) + (nl + 1.) * w, r * (1 - w) + (nr - 1.) * w
    l, r = nd.gaussian_filter1d(l, 2.5), nd.gaussian_filter1d(r, 2.5)
    q = np.sin(np.linspace(-np.pi / 2, np.pi / 2, 181)); q = q * .55 + np.linspace(-1, 1, 181) * .45
    U = (np.interp(rows, idx, l)[:, None] * (1 - q) + np.interp(rows, idx, r)[:, None] * (1 + q)) / 2; Vv = np.repeat(rows[:, None], len(q), 1)
    zb, okb = bust_back(cam); zb = smooth_fill(full(np.where(okb, zb, 0)) / np.maximum(full(okb * 1.), 1e-3), full(okb * 1.) > .98, 5)
    # Back of the neck where it goes under the choker.
    ba = np.arange(95, 266); from scipy.interpolate import griddata
    g = tube[:, ba]; gu, gv = h.project(g); vv, uu = np.mgrid[900:1080:3, 430:820:3]; nb = griddata((gv.ravel(), gu.ravel()), g[..., 2].ravel(), (vv, uu), method="linear")
    nbf = np.full((H, W), np.nan); nbf[900:1080, 430:820] = np.repeat(np.repeat(nb, 3, 0), 3, 1)[:180, :390]
    nbf = np.where(np.isfinite(nbf), nbf, zb); m = smooth(1045, 985, np.mgrid[:H, :W][0]); zb = zb * (1 - m) + nbf * m; zb = nd.gaussian_filter(zb, 3); tuck = .005 * smooth(972, 956, np.mgrid[:H, :W][0]); zb = zb + tuck; nf = h.front_depth(tube); torso_z = np.where(np.isfinite(nf), nf * m + torso_z * (1 - m), torso_z) - tuck
    # Rounded rim: front and back run into each other around the outline.
    mask = np.zeros((H + 60, W + 200), bool)
    for v in range(top, H): mask[v, int(round(l[v])) + 100: int(round(r[v])) + 101] = True
    mask[H:] = mask[H - 1]; mask[top - 60:top] = mask[top]; e = nd.gaussian_filter(nd.distance_transform_edt(mask), 1.0)
    dist = nd.map_coordinates(e, [Vv, U + 100], order=1); edge = np.minimum(np.abs(q[None] - -1), np.abs(q[None] - 1)); dist = np.where(edge < 1e-6, 0, dist)
    zf_, zb_ = look(torso_z, U, Vv), look(zb, U, Vv); R = 34 + 0 * U; k = np.sqrt(np.clip(1 - (1 - np.clip(dist / R, 0, 1)) ** 2, 0, 1))
    mid = (zf_ + zb_) / 2; near = smooth(1.0, .6, np.clip(dist / 90, 0, 1)); zm = mid
    zf2 = zm + (zf_ - zm) * k; zb2 = zm + (zb_ - zm) * k
    P = lambda z: np.stack([(U - U0) * (D - z) / F, -(Vv - V0) * (D - z) / F, z], -1)
    front, rear = P(zf2), P(zb2)
    # One picture for both sides, laid out by the same rows and columns.
    n, c = U.shape; th, tw = 1400, 2048; ty, tx = np.linspace(0, n - 1, th), np.linspace(0, c - 1, tw); gy, gx = np.meshgrid(ty, tx, indexing="ij")
    get = lambda a: nd.map_coordinates(a, [gy, gx], order=1); tu_, tv_ = get(U), get(Vv); fr = look(torso_rgb, tu_, tv_)
    bands, lines = straps(front[rows > 1036], rear[rows > 1036], torso_rgb); from scipy.spatial import cKDTree
    skin, tone, strap = back_skin(back); bp = np.stack([get(rear[..., i]) for i in range(3)], -1); bu, bv = back_pixel(bp); br = look(skin, bu, np.minimum(bv, H - 2))
    d_ = get(dist); rim_f = push_pull(torso_rgb.astype(np.float32), ((solid > .9) & (redness(torso_rgb) > .07) & ~cloth) * 1.); rim_f = np.stack([nd.gaussian_filter(rim_f[..., i], 16) for i in range(3)], -1)
    edge_f = push_pull(torso_rgb.astype(np.float32), ((nd.binary_erosion(solid > .9, iterations=4)) & (redness(torso_rgb) > .07) & ~cloth) * 1.); edge_f = np.stack([nd.gaussian_filter(edge_f[..., i], 4) for i in range(3)], -1); ref = look(rim_f, tu_, tv_); e_ = smooth(45, 0, d_)[..., None]; ref = ref * (1 - e_) + look(edge_f, tu_, tv_) * e_; e_ = smooth(9, 3, d_)[..., None]; fr = fr * (1 - e_) + ref * e_; gain = (ref[(d_ < 90) & (d_ > 20)].mean(0) / br[(d_ < 90) & (d_ > 20)].mean(0)); br = br * (1 + (gain - 1) * .85)
    t = smooth(8, 80, d_)[..., None]; near = smooth(.265, .215, np.abs(bp[..., 0]))[..., None]; br = (ref * (1 - near) + np.maximum(ref, br * .97) * near) * (1 - t) + br * t      # the braid's shade in front must not come through to her back
    fold = np.exp(-((bu - BACK_U) / 26) ** 2) * smooth(1040, 1130, bv); br = br * (1 - .035 * fold)[..., None]          # line of the spine
    hue = np.asarray(neck_rgb, np.float32); low_ = hue[int(hue.shape[0] * .985)]; ring = low_[(np.arange(hue.shape[1]) > hue.shape[1] * .3) & (np.arange(hue.shape[1]) < hue.shape[1] * .7)].mean(0); k_ = smooth(985, 955, bv)[..., None]; br = br * (1 - k_) + ring * k_
    img = np.concatenate([fr, br], 1).clip(0, 255); bare = img.copy(); at = np.concatenate([np.stack([get(front[..., i]) for i in range(3)], -1), bp], 1)
    for line, w in lines:                                       # the soft shade her straps cast; bare = her skin without it
        d, i = cKDTree(line).query(at, distance_upper_bound=.03); i = np.minimum(i, len(line) - 1); img = img * (1 - .15 * np.exp(-(np.clip(d - w[i], 0, 1) / .0042) ** 2) * smooth(.06, .25, i / len(line)))[..., None]
    img = img.astype(np.uint8)
    gy, gx = np.mgrid[:n, :c]; vv_ = 1 - gy / (n - 1); inset = .5 / tw
    uvf = np.stack([(gx / (c - 1) * (1 - 2 * inset) + inset) / 2, vv_], -1); uvb = uvf + (.5, 0)
    whole, spots = bare.astype(np.float32), np.concatenate([uvf[rows > 1036].reshape(-1, 2), uvb[rows > 1036].reshape(-1, 2)]); tree = cKDTree(np.concatenate([front[rows > 1036].reshape(-1, 3), rear[rows > 1036].reshape(-1, 3)]))
    def colour_at(p): _, i = tree.query(p, k=4); q = spots[i]; return look(whole, q[..., 0] * whole.shape[1] - .5, (1 - q[..., 1]) * (whole.shape[0] - 1)).mean(1)
    sweep, reach = shoulder_line(tube, (front[rows > 1036], rear[rows > 1036]), colour_at, torso_rgb, neck_rgb)
    def keep(f, p, row): q = p.reshape(-1, 3) - h.AXIS; a = np.degrees(np.arctan2(q[:, 0], q[:, 2])) % 360; gone = (np.hypot(q[:, 0], q[:, 2]) < np.interp(a, np.arange(361), reach) * .985) | (np.repeat(row, p.shape[1]) < 1030); return f[~gone[f].all(1)]
    fa, fb = keep(h.sheet(front, False), front, rows), keep(h.sheet(rear, False), rear, rows)[:, ::-1] + n * c
    lid = np.stack([front[-1], rear[-1]]); fl = h.sheet(lid, False) + 2 * n * c; uvl = np.stack([uvf[-1], uvb[-1]]); return (np.concatenate([front.reshape(-1, 3), rear.reshape(-1, 3), lid.reshape(-1, 3)]), np.concatenate([fa, fb, fl]),
            np.concatenate([uvf.reshape(-1, 2), uvb.reshape(-1, 2), uvl.reshape(-1, 2)]), Image.fromarray(img)), sweep, bands


def hermite(a, ta, b, tb, k):
    """Smooth bridge from a (leaving along ta) to b (arriving along tb); k = 0..1 rows."""
    k = k[:, None, None]; return a * (2 * k ** 3 - 3 * k ** 2 + 1) + ta * (k ** 3 - 2 * k ** 2 + k) + b * (-2 * k ** 3 + 3 * k ** 2) + tb * (k ** 3 - k ** 2)


# The lower edge of her face (angle from the middle, latitude): one line from the chin back along the jaw, round its corner below the ear, up behind it. In front it lies on the picture's jaw line.
# Following an edge that was cut out of a picture, or solving for the picture's line at every angle, both leave waves that show as soon as she turns.
JAW_LINE = np.array([(0, -50), (15, -49), (30, -47.2), (45, -45), (60, -42.6), (72, -39), (82, -31), (90, -19), (96, -7), (100, -4)], float)


def calm_sides(surface):
    """Takes the corners out of the sides of the jaw, which show in its outline as soon as she turns."""
    lo, la = np.meshgrid(np.arange(surface.shape[1]) * h.STEP - 180, h.LAT[0] - np.arange(surface.shape[0]) * h.STEP); far = np.abs(lo); w = np.maximum(smooth(30, 44, far), smooth(14, 26, far) * smooth(-40, -46, la)) * smooth(115, 100, far) * smooth(-2, -14, la) * smooth(-66, -60, la); return surface * (1 - w) + nd.gaussian_filter(surface, (7, 6), mode=("nearest", "wrap")) * w


def skull_edge(skin):
    """Where the picture skin of her head ends: along the jaw in front; behind the ears it stops above the bend of her skull, and the neck's surface carries on from there. Closes any hole behind."""
    img = np.asarray(skin.convert("RGBA")).copy(); H, W = img.shape[:2]; lo = np.linspace(*h.TEX_LON, W); la = np.linspace(*h.TEX_LAT, H); far = np.abs(lo); solid = img[..., 3] > 128; solid |= ((la[:, None] > -16) & (far[None] < 72)); last = H - 1 - solid[::-1].argmax(0); own = nd.gaussian_filter1d(la[last], 12); row = np.clip(np.interp(-(own + 1.2), -la, np.arange(H)).astype(int), 0, H - 1); below = smooth(1.2, .4, la[:, None] - own[None])[..., None] * (la[:, None, None] < -30) * (far < 50)[None, :, None]; rim = np.stack([nd.gaussian_filter1d(img[row, np.arange(W), i].astype(np.float32), 20) for i in range(3)], -1); img[..., :3] = (img[..., :3] * (1 - below) + rim[None] * below).astype(np.uint8)      # her skin's colour down to the new edge
    scalp = (smooth(-.010, .016, h.CENTRE[1] + .205 * np.sin(np.radians(la))[:, None] - np.interp(far, (76, 82, 90, 96), (.085, .066, .030, -.080))[None]) * smooth(76, 84, far)[None])[..., None]; img[..., :3] = (img[..., :3] * (1 - scalp) + np.array([114., 54, 61]) * scalp).astype(np.uint8)
    edge = nd.gaussian_filter1d(np.interp(far, *JAW_LINE.T), 3 / abs(lo[1] - lo[0])); back = (far[None] > 70) | (la[:, None] < -30); a = smooth(edge[None] - .12, edge[None] + .12, la[:, None]) * 255; img[..., 3] = np.where(back, a, img[..., 3]).astype(np.uint8); return Image.fromarray(img, "RGBA"), lambda lon: np.interp(np.abs(lon) * np.where(lon < 0, -1, 1), lo, edge)


def nape_and_neck(surface, skin, edge_at, tube, split=.3):
    """From the edge of her jaw and the back of her skull down to under the shoulders: one surface that leaves her head in the skin's own direction and runs into the neck without a seam. The part above split (in the picture's height) turns with her head."""
    lon = np.linspace(-180, 180, 361); s = np.asarray(skin.convert("RGBA"), np.float32); th, tw = s.shape[:2]; X = lambda lo: np.clip((lo - h.TEX_LON[0]) / (h.TEX_LON[1] - h.TEX_LON[0]), .002, .998) * (tw - 1); Y = lambda a: np.clip((a - h.TEX_LAT[0]) / (h.TEX_LAT[1] - h.TEX_LAT[0]), .001, .999) * (th - 1)
    edge = nd.gaussian_filter1d(edge_at(np.clip(lon, -99.9, 99.9)) + 1.25, 1.2, mode="wrap"); edge[-1] = edge[0]; place = lambda a: h.CENTRE + h.dirs(lon, a) * h.at(surface, lon, a)[:, None]
    E = place(edge); T = E - place(edge + 5); T = np.stack([nd.gaussian_filter1d(T[:, i], 4, mode="wrap") for i in range(3)], -1); T /= np.linalg.norm(T, axis=1, keepdims=True)
    d = E - h.AXIS; ang = np.degrees(np.unwrap(np.arctan2(d[:, 0], d[:, 2]))); ang = lon + nd.gaussian_filter1d((ang - lon + 180) % 360 - 180, 2, mode="wrap"); ang[-1] = ang[0] + 360; tone = np.interp(np.abs((ang + 180) % 360 - 180), *h.LAND); tone = np.minimum(tone, E[:, 1] - .012)
    # Under her jaw the skin goes in and up to the throat, then turns down onto the neck. A flat or falling underside hangs out as a second chin as soon as she turns.
    far = np.abs(lon); q = smooth(88, 60, far)[:, None]; land = np.interp(np.abs((ang + 180) % 360 - 180), (0, 15, 30, 42, 55, 72), (-.100, -.097, -.084, -.066, -.047, -.034)); land = tone + (np.maximum(np.minimum(land, E[:, 1] + .013), tone) - tone) * smooth(88, 62, far); land = nd.gaussian_filter1d(land, 2, mode="wrap")
    r0 = np.interp(-land, -tube[:, 0, 1], np.arange(len(tube))); down = np.linspace(0, 1, 60)[:, None]; rows = r0[None] * (1 - down) + (len(tube) - 1) * down; low = np.stack([nd.map_coordinates(tube[..., i], [rows, np.broadcast_to(ang % 360, rows.shape)], order=1) for i in range(3)], -1)
    N = low[0]; TN = low[2] - low[0]; TN /= np.linalg.norm(TN, axis=1, keepdims=True); L = np.linalg.norm(N - E, axis=1, keepdims=True); inn = (N - E) * (1, 0, 1); inn /= np.linalg.norm(inn, axis=1, keepdims=True) + 1e-9; inn[:, 1] = .30; inn /= np.linalg.norm(inn, axis=1, keepdims=True); T = T * (1 - q) + inn * q; T /= np.linalg.norm(T, axis=1, keepdims=True)
    k = np.linspace(0, 1, 46); g = hermite(E[None], (T * L * (np.interp(far, (80, 110), (.55, .85))[:, None] * (1 - q) + .95 * q))[None], N[None], (TN * L * (.8 * (1 - q) + .9 * q))[None], k); g[0] = E + (h.CENTRE - E) * .006
    J = h.JAW; u_, v_ = h.project(g); line = np.interp(u_, np.r_[J[:, 1], J[::-1, 2]], np.r_[J[:, 0], J[::-1, 0]]) - 2.5; least = -(line - V0) * (D - g[..., 2]) / F; lift = np.where(np.abs(lon)[None] < 72, np.maximum(least - g[..., 1], 0), 0) * smooth(1, .75, k)[:, None]      # seen from the front nothing of it may show below her chin
    lift = np.maximum(lift, nd.gaussian_filter(nd.maximum_filter(lift, (3, 5)), (1.5, 3), mode=("nearest", "wrap")) * (k[:, None] > 0)); g[..., 1] += lift; whole = np.concatenate([g, low[1:]]); v = np.r_[split * k, split + (1 - split) * down[1:, 0]]
    # Its picture: the skin of her jaw at the edge, then her neck's own tone; at the back the hairline.
    a = np.stack([nd.gaussian_filter1d(look(s[..., :3], X(lon), Y(edge + 1.6))[:, i], 3, mode="wrap") for i in range(3)], -1); far = np.abs(lon); a = np.stack([np.interp(np.clip(lon, -76, 76), lon, a[:, i]) for i in range(3)], -1); a = np.stack([nd.gaussian_filter1d(a[:, i], 3, mode="wrap") for i in range(3)], -1)      # exactly the skin it grows out of
    th, tw = 1200, 1536; tv = (np.arange(th) + .5) / th; tx = np.linspace(0, 360, tw); at = [np.interp(tv, v, np.arange(len(v)))[:, None] + 0 * tx[None], tx[None] + 0 * tv[:, None]]; P = np.stack([nd.map_coordinates(whole[..., i], at, order=1) for i in range(3)], -1); f = lambda m: np.interp(tx, np.arange(361), m)[None] + 0 * tv[:, None]
    way = (f(ang) + 180) % 360 - 180; base = h.neck_tone(way, P[..., 1], f(tone)); t = np.clip((tv / split)[:, None] / (.50 - .40 * smooth(95, 60, f(far))), 0, 1); t = (t * t * (3 - 2 * t))[..., None]; a_ = np.stack([f(a[:, i]) for i in range(3)], -1); gap = np.abs(P[..., 1] - h.CHOKER(np.radians(way))) - .0215; base = base * (1 - .14 * np.exp(-np.maximum(gap, 0) / .0045) * (tv[:, None] > split))[..., None]; img = a_ * (1 - t) + base * t
    rng = np.random.default_rng(8); fine = [nd.gaussian_filter1d(rng.normal(size=tw), w, mode="wrap") for w in (1.2, 7)]; fine = sum(f_ / f_.std() * w for f_, w in zip(fine, (.6, .5)))[None]; line = np.interp(np.abs(tx - 180), (68, 80, 95, 112, 135, 180), (.094, .080, .045, .012, -.030, -.044))[None] + fine * .006; on = (smooth(-.016, .022, P[..., 1] - line) * smooth(76, 90, np.abs(tx - 180))[None])[..., None]; img = img * (1 - on) + np.array([114., 54, 61]) * (1 + .10 * fine[..., None]) * on + nd.gaussian_filter(rng.normal(size=img.shape[:2]), .7)[..., None] * 1.8
    n, w = whole.shape[:2]; return whole.reshape(-1, 3), h.sheet(whole, False), np.stack([np.broadcast_to(np.linspace(0, 1, w)[None], (n, w)), np.broadcast_to(1 - v[:, None], (n, w))], -1).reshape(-1, 2), Image.fromarray(img.clip(0, 255).astype(np.uint8))


def shoulder_line(tube, sheets, colour_at, torso_rgb, neck_rgb):
    """One smooth sweep from the neck, just under the choker, out onto the shoulders. Returns it and how far out it reaches per degree."""
    from scipy.interpolate import griddata
    a = np.arange(361); t = np.radians(a); out = np.stack([np.sin(t), 0 * t, np.cos(t)], -1); vis = tube[tube[:, 0, 1] > -.222]; top = vis[-1]; r0 = np.hypot(top[:, 0] - X0, top[:, 2] - h.AXIS[2]); far = np.abs((a + 180) % 360 - 180)
    reach = r0 + np.interp(far, (0, 40, 88, 122, 180), (.040, .052, .086, .054, .044)) + .030 * np.exp(-((a - 88) / 26) ** 2);      # further out on her left: the skin has a small step there that would stick out of the line of her shoulder
    pts = np.concatenate([q.reshape(-1, 3) for q in sheets]); near = np.hypot(pts[:, 0] - X0, pts[:, 2] - h.AXIS[2]) < .30; pts = pts[near]
    def height(rad): q = h.AXIS + out * rad[:, None]; y = griddata(pts[:, [0, 2]], pts[:, 1], q[:, [0, 2]], method="linear"); ok = np.isfinite(y); y = np.interp(a, a[ok], y[ok]); return np.stack([q[:, 0], nd.gaussian_filter1d(y, 3, mode="wrap"), q[:, 2]], -1)
    B, B2 = height(reach), height(reach + .012); TB = B2 - B; TB /= np.linalg.norm(TB, axis=1, keepdims=True); TA = top - vis[-6]; TA /= np.linalg.norm(TA, axis=1, keepdims=True); L = np.linalg.norm(B - top, axis=1, keepdims=True); k = np.linspace(0, 1, 40)
    g = hermite(top[None], (TA * L * .9)[None], B[None], (TB * L * 1.0)[None], k); g[-1] -= (0, .0008, 0)
    fine = np.stack([nd.zoom(g[..., i], (200 / 40, 1082 / 361), order=1, grid_mode=True, mode="nearest") for i in range(3)], -1); kk = np.linspace(0, 1, 200)[:, None, None]; fa = np.linspace(0, 360, 1082); nr = np.asarray(neck_rgb, np.float32)
    low = look(nr, fa / 360 * (nr.shape[1] - 1), np.full(fa.shape, nr.shape[0] * .992 - 1)); rim = colour_at(fine[-1]); own = nd.binary_erosion((redness(rim) > .10) & (rim.max(-1) > 170), iterations=9, border_value=1); at_ = np.arange(len(rim)); rim = np.stack([np.interp(at_, at_[own], rim[own, i]) for i in range(3)], -1); rim = nd.median_filter(rim, (91, 1), mode="wrap"); calm = np.stack([nd.gaussian_filter1d(rim[:, i], 60, mode="wrap") for i in range(3)], -1); rim = np.stack([nd.gaussian_filter1d(rim[:, i], 14, mode="wrap") for i in range(3)], -1); near = smooth(.55, 1, kk); rim = calm[None] * (1 - near) + rim[None] * near; low = np.stack([nd.gaussian_filter1d(low[:, i], 24, mode="wrap") for i in range(3)], -1); w = smooth(0, 1, kk); img = low[None] * (1 - w) + rim * w; side_ = smooth(80, 102, np.abs((fa + 180) % 360 - 180))[None, :, None]; body_ = nd.gaussian_filter(colour_at(fine[60:].reshape(-1, 3)).reshape(fine[60:].shape), (3, 9, 0), mode=("nearest", "wrap", "nearest")); t_ = smooth(.32, .74, kk[60:]) * side_; img[60:] = img[60:] * (1 - t_) + body_ * t_
    u, v = h.project(fine); f_ = np.abs((fa + 180) % 360 - 180)[None]; s_ = (smooth(66, 46, f_) * smooth(0, .22, kk[..., 0]))[..., None]; img = img * (1 - s_) + look(torso_rgb, u, v) * s_; n, m = g.shape[:2]; gy, gx = np.mgrid[:n, :m]
    return (g.reshape(-1, 3), h.sheet(g, False), np.stack([gx / (m - 1), 1 - gy / (n - 1)], -1).reshape(-1, 2), Image.fromarray(img.clip(0, 255).astype(np.uint8))), reach


# ---------- locks and braid ----------
def spans(alpha, rows, inset=2., even=5):
    """Left and right edge of a lock for each picture row."""
    l, r = np.full(H, np.nan), np.full(H, np.nan)
    for v in range(int(rows[0]), int(rows[1]) + 1):
        x = np.flatnonzero(alpha[v] > .5)
        if len(x) > 3: l[v], r[v] = np.percentile(x, 1), np.percentile(x, 99)
    ok = np.isfinite(l); i = np.arange(H); l, r = np.interp(i, i[ok], l[ok]), np.interp(i, i[ok], r[ok])
    l, r = nd.gaussian_filter1d(nd.median_filter(l, 9), even) + inset, nd.gaussian_filter1d(nd.median_filter(r, 9), even) - inset; m = (l + r) / 2
    return np.minimum(l, m - .6), np.maximum(r, m + .6)


def rounded(l, r, top, deep):
    """Front depth of a round lock for every pixel: `top` is its crest per row, `deep` half its thickness."""
    u = np.arange(W)[None]; q = (u - ((l + r) / 2)[:, None]) / np.maximum((r - l) / 2, .6)[:, None]
    return (top - deep)[:, None] + deep[:, None] * np.sqrt(np.clip(1 - np.clip(q, -1, 1) ** 2, 0, 1)) - .012 * np.clip(np.abs(q) - 1, 0, 1)


def lock(rgb, l, r, top, deep, rows, step=4, around=48, fold=64, dark=.80, behind=None, push=None, fine=None):
    """Closed round lock. Its strands go on round the sides: the picture's columns are folded over, never stretched."""
    vs = np.arange(rows[0], rows[1] + .1, step); idx = np.arange(H); L, R, T, Dp = (np.interp(vs, idx, a)[:, None] for a in (l, r, top, deep)); ph = np.linspace(0, 2 * np.pi, around + 1)[None]
    ends_ = np.sqrt(np.clip(smooth(rows[1], rows[1] - 170, vs), .0004, 1))[:, None] if fine is not None else 1; w = (R - L) / 2 * ends_; Dp = Dp * ends_; Bk = Dp if behind is None else np.interp(vs, idx, behind)[:, None] * ends_; z = T - Dp + np.where(np.cos(ph) > 0, Dp, Bk) * np.cos(ph) - .0022; u = (L + R) / 2 + w * np.sin(ph); p = np.stack([(u - U0) * (D - z) / F, -(vs[:, None] - V0) * (D - z) / F, z], -1)
    if push is not None: p = push(p, vs)
    n, m = z.shape
    th, tw = max(256, int(rows[1] - rows[0]) * 2), 768; gy, gx = np.meshgrid(np.linspace(0, n - 1, th), np.linspace(0, m - 1, tw), indexing="ij"); get = lambda a: nd.map_coordinates(np.broadcast_to(a, (n, m)).astype(float), [gy, gx], order=1)
    ww, mid, V, a = get(w), get((L + R) / 2), get(vs[:, None]), get(ph); a = (a + np.pi) % (2 * np.pi) - np.pi; turn = np.cos(a)
    # Its front is the picture itself, pixel for pixel; before the edge would smear, the pattern turns back on itself.
    A, lim = np.abs(a), np.radians(fold); img = look(rgb, mid + np.sign(a) * ww * np.sin(np.where(A < lim, A, 2 * lim - A)), V)
    if fine is not None:                                        # loose locks: fine strands of their own round the sides
        own = np.stack([nd.gaussian_filter1d(nd.gaussian_filter1d(img[..., k], 60, axis=0), 90, axis=1, mode="wrap") for k in range(3)], -1); k_ = smooth(.62, .30, turn)[..., None]; img = img * (1 - k_) + combed(th, tw, own, fine, int(rows[0] + np.nanmean(l))) * k_
    img = img * (dark + (1 - dark) * smooth(-.9, .35, turn))[..., None]; uv = np.stack([np.broadcast_to(np.linspace(0, 1, m), (n, m)), np.broadcast_to(1 - np.linspace(0, 1, n)[:, None], (n, m))], -1)
    ends = np.stack([p[0].mean(0), p[-1].mean(0)]); f = h.sheet(p, False); k = n * m; ring = np.arange(m - 1); caps = np.concatenate([np.stack([np.full(m - 1, k), ring, ring + 1], 1), np.stack([np.full(m - 1, k + 1), (n - 1) * m + ring + 1, (n - 1) * m + ring], 1)])
    return np.concatenate([p.reshape(-1, 3), ends]), np.concatenate([f, caps]), np.concatenate([uv.reshape(-1, 2), uv[[0, -1], m // 2]]), Image.fromarray(img.clip(0, 255).astype(np.uint8))


def strands_only(rgb, ok, least=.33):
    """Hair colour everywhere: skin, cloth and glare are replaced along the strands, not across them."""
    c = rgb.astype(np.float32); ok = ok & (redness(c) > least); ok = nd.binary_erosion(ok, iterations=1); w = ok.astype(np.float32); out = c * w[..., None]; have = w.copy()
    for sy, sx in ((9, 1.0), (26, 1.6), (60, 5), (120, 30)):
        n = nd.gaussian_filter(w, (sy, sx)); g = np.stack([nd.gaussian_filter(c[..., k] * w, (sy, sx)) for k in range(3)], -1) / np.maximum(n, 1e-6)[..., None]; use = (1 - have) * smooth(.01, .10, n); out += g * use[..., None]; have += use
    out = out / np.maximum(have, 1e-3)[..., None]; return np.where(have[..., None] > .5, out, push_pull(out.astype(np.float32), (have > .5).astype(np.float32)))


# The start of the braid: its middle line and half width in the back view's pixels, and how far back it lies there.
NAPE = np.array([(676, 812, 58, -.236), (712, 852, 84, -.240), (752, 893, 86, -.226), (797, 930, 80, -.196), (845, 985, 72, -.150), (893, 1030, 66, -.098), (938, 1066, 58, -.046), (962, 1096, 50, .004)], float)


def nape_braid(back, join, n=190, around=72):
    """From the gathered hair at her nape over the shoulder. It wears the back view, unrolled along the braid's own line."""
    from scipy.interpolate import CubicSpline
    k = np.r_[0, np.cumsum(np.hypot(*np.diff(NAPE[:, :2], axis=0).T))]; t = np.linspace(0, k[-1], n); u, v, half, z = CubicSpline(k, NAPE)(t).T
    x0 = (BACK_U - U0) * (D + .045) / F; way = np.concatenate([[(-.006, -.098, -.232), (-.034, -.130, -.240), (-.078, -.160, -.222), (-.122, -.182, -.166), (-.148, -.190, -.090)], join]); g_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(way, axis=0), axis=1))]; p = CubicSpline(g_, way)(np.linspace(0, g_[-1], n)); size = half * BACK_D / F * .97; size = size * (.35 + .65 * smooth(0, .12, t / k[-1])) * (1 - .25 * smooth(.85, 1, t / k[-1]))
    tan = np.gradient(p, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True); eye = np.array([x0, 0, -BACK_D]) - p; eye /= np.linalg.norm(eye, axis=1, keepdims=True)
    turn = smooth(.55, 1, t / k[-1])[:, None]; out = eye * (1 - .6 * turn) + np.array([-.7, .5, 0]) * turn; out -= tan * np.sum(out * tan, 1, keepdims=True); out /= np.linalg.norm(out, axis=1, keepdims=True); side = np.cross(out, tan)
    ph = np.linspace(-np.pi, np.pi, around + 1); du, dv = np.gradient(u), np.gradient(v); L = np.hypot(du, dv); nu, nv = -dv / L, du / L
    sgn = np.sign(np.sum(side * np.stack([-nu, -nv, 0 * nu], -1)))              # which side of the picture's line the +side of the solid is
    def pixels(row, a):
        f = np.sin(a) * np.where(np.abs(a) > np.pi / 2, .92, .92); g = lambda q: np.interp(row, np.arange(n), q); h_ = g(half) * f * sgn; return g(u) + g(nu) * h_, g(v) + g(nv) * h_
    # Relief from the picture itself: its dark lines are the grooves between the strands.
    lum = nd.gaussian_filter(back.mean(-1), 5); lum = lum - nd.gaussian_filter(lum, 34); rr, aa = np.meshgrid(np.arange(n), ph, indexing="ij"); pu, pv = pixels(rr, aa); bump = np.clip(look(lum, pu, pv) / 22, -1, 1); bump = nd.gaussian_filter(bump, (1, 1.2), mode=("nearest", "wrap")) * smooth(.05, .5, np.abs(np.cos(aa)))
    q = p[:, None] + (side[:, None] * np.sin(ph)[None, :, None] + out[:, None] * np.cos(ph)[None, :, None] * .80) * (size[:, None] * (1 + .10 * bump))[..., None]
    th, tw = 900, 768; gy, gx = np.meshgrid(np.linspace(0, n - 1, th), np.linspace(-np.pi, np.pi, tw), indexing="ij"); pu, pv = pixels(gy, gx)
    hair = nd.binary_erosion((redness(back) > .34) & (back.max(-1) > 50), iterations=2); clean = strands_only(back, hair, .34); img = look(clean, pu, pv, 1); img = img * (.72 + .28 * smooth(-1, .3, np.cos(gx)))[..., None]
    uv = np.stack(np.broadcast_arrays(np.linspace(0, 1, around + 1)[None], 1 - np.linspace(0, 1, n)[:, None]), -1); ends = p[[0, -1]]; f = h.sheet(q, False); m = around + 1; ring = np.arange(around); a = n * m
    caps = np.concatenate([np.stack([np.full(around, a), ring, ring + 1], 1), np.stack([np.full(around, a + 1), (n - 1) * m + ring + 1, (n - 1) * m + ring], 1)])
    return np.concatenate([q.reshape(-1, 3), ends]), np.concatenate([f, caps]), np.concatenate([uv.reshape(-1, 2), uv[[0, -1], m // 2]]), Image.fromarray(img.clip(0, 255).astype(np.uint8))


def relight(photo, mine, ok, soft=3., low=.55, high=1.08, under=1.):
    """How much darker or redder the picture is than my cleaned skin, carried on under whatever hides it. Per pixel and colour."""
    w = nd.gaussian_filter(ok.astype(np.float32), soft); r = np.stack([nd.gaussian_filter(photo[..., k] * ok, soft) / np.maximum(nd.gaussian_filter(np.maximum(mine[..., k], 1) * ok, soft), 1e-3) for k in range(3)], -1)
    known = np.clip((w - .15) / .6, 0, 1); full_ = h.push_pull(np.where(known[..., None] > 0, r, 1).astype(np.float32), known.astype(np.float32)); full_ = np.stack([nd.gaussian_filter(full_[..., k], 5) for k in range(3)], -1)
    return np.clip(r * known[..., None] + full_ * under * (1 - known[..., None]), low, high)


# The sides of her head, where the picture's cheek stops at the dark line of a front lock: last good angle by height (her right, her left), and the skin's colour at the ear.
CHEEK_END = np.array([(-60, 27, 31), (-24, 27, 31), (-3, 39, 42), (4, 41, 44), (14, 44, 46), (75, 44, 46)], float)
AT_EAR = {-1: np.array([198., 152, 149]), 1: np.array([215., 170, 167])}


def cheeks_round(img):
    """Carries the colour of her cheek round to the ear in one slow change, instead of a flat fill that shows as a strip beside the picture's own edge."""
    th, tw = img.shape[:2]; k = 8; lo = np.linspace(*h.TEX_LON, tw // k); la = np.linspace(*h.TEX_LAT, th // k); small = img[::k, ::k][:th // k, :tw // k]; solid = ((small[..., 3] > 200) & ~nd.binary_dilation(small[..., 0] < 150, iterations=5)).astype(np.float32); fill = np.zeros(small.shape[:2] + (3,), np.float32); step = abs(la[1] - la[0])
    full_lo = np.linspace(*h.TEX_LON, tw)[None]; full_la = np.linspace(*h.TEX_LAT, th)[:, None]; w = np.zeros((th, tw), np.float32)
    for n, side in enumerate((-1, 1)):
        end = np.interp(la, CHEEK_END[:, 0], CHEEK_END[:, 1 + n])[:, None]; far = side * lo[None]; near = np.exp(-((far - end + 2.5) / 2.) ** 2) * solid * (la[:, None] < 40)
        top, low = nd.gaussian_filter1d((small[..., :3] * near[..., None]).sum(1), 2.5 / step, axis=0), nd.gaussian_filter1d(near.sum(1), 2.5 / step)[:, None]; start = top / np.maximum(low, 1e-4)
        good = np.flatnonzero(low[:, 0] > .02); start = np.stack([np.interp(np.arange(len(la)), good, start[good, i]) for i in range(3)], -1); goal = AT_EAR[side][None] * np.interp(la, (-60, -35, -10, 14, 40), (.92, .98, 1, .87, .84))[:, None]
        t = smooth(0, 38, far - end)[..., None]; f = start[:, None] * (1 - t) + goal[:, None] * t; f = f * (1 - np.array([.07, .10, .10]) * np.exp(-((far - end - 9) / 7) ** 2)[..., None]); fill = np.where((far > 0)[..., None], f, fill)      # a soft shade where the lock hangs
        e = np.interp(full_la, CHEEK_END[:, 0], CHEEK_END[:, 1 + n]); w = np.maximum(w, smooth(-1, 5, side * full_lo - e))
    big = np.stack([nd.zoom(fill[..., i], (th / fill.shape[0], tw / fill.shape[1]), order=1, grid_mode=True, mode="nearest") for i in range(3)], -1); w = (w * smooth(40, 25, full_la))[..., None]; out = img.copy(); out[..., :3] = img[..., :3] * (1 - w) + (big + nd.gaussian_filter(np.random.default_rng(3).normal(size=(th, tw)), 1.)[..., None] * 3.) * w; return out


def shade_skin(skin, surface, photo, face, hair):
    """The hair's shadow and warm glow on her forehead, temples and cheeks."""
    img = np.asarray(skin.convert("RGBA"), np.float32).copy(); th, tw = img.shape[:2]; k = 2; lo, la = np.meshgrid(np.linspace(*h.TEX_LON, tw // k), np.linspace(*h.TEX_LAT, th // k)); P = h.CENTRE + h.dirs(lo, la) * h.at(surface, lo, la)[..., None]; u, v = h.project(P)
    from scipy.interpolate import griddata
    on = (np.abs(lo) < 72) & (la > -60) & (la < 62) & (u > 330) & (u < 900); s = on & (np.arange(th // k)[:, None] % 5 == 0) & (np.arange(tw // k)[None] % 5 == 0); vv, uu = np.mgrid[300:900:2, 330:900:2]; small = img[::k, ::k][:th // k, :tw // k]
    mine = np.stack([griddata((v[s], u[s]), small[..., c][s], (vv, uu), method="linear", fill_value=0) for c in range(4)], -1); eyes = nd.binary_dilation(mine[..., 3] < 250, iterations=9)
    f = nd.binary_erosion(face, iterations=5)[300:900:2, 330:900:2]; hide = nd.maximum_filter(hair, 5)[300:900:2, 330:900:2]; ok = f & (hide < .08) & ~eyes & (mine[..., 0] > 60) & ~((vv > 416) & (vv < 470) & (np.abs(uu - 618) < 200) & (hide > .02))
    r = relight(photo[300:900:2, 330:900:2], mine[..., :3], ok, 2., .70, 1.05, .97); r = np.where((vv > 520)[..., None], np.maximum(r, .84), r); w = smooth(476, 440, vv)[..., None] + smooth(110, 165, np.abs(uu - 620))[..., None] * smooth(560, 640, vv)[..., None] + smooth(760, 800, vv)[..., None] + smooth(178, 192, np.abs(uu - 620))[..., None]; r = 1 + (r - 1) * np.clip(w, 0, 1)
    out = np.stack([nd.map_coordinates(r[..., c], [(v - 300) / 2, (u - 330) / 2], order=1, mode="nearest") for c in range(3)], -1); gate = (smooth(70, 56, np.abs(lo)) * smooth(68, 50, la))[..., None]; out = 1 + (out - 1) * gate
    small_ = img[::8, ::8, :3]; lo8, la8 = lo[::4, ::4][:small_.shape[0], :small_.shape[1]], la[::4, ::4][:small_.shape[0], :small_.shape[1]]; small_ = small_[:lo8.shape[0], :lo8.shape[1]]; cheek = small_[(np.abs(lo8) > 18) & (np.abs(lo8) < 34) & (la8 > -30) & (la8 < -14)]; cheek = np.percentile(cheek, 78, axis=0) * np.array([.975, .955, .945])
    big = np.stack([nd.zoom(out[..., c], (th / out.shape[0], tw / out.shape[1]), order=1, grid_mode=True, mode="nearest") for c in range(3)], -1); img[..., :3] *= big; return Image.fromarray(cheeks_round(img).clip(0, 255).astype(np.uint8), "RGBA")


def neck_light(photo, bare, face, hair, white):
    """Her neck as the picture lights it: deep under the jaw and beside the braid, bright on the other side."""
    vv, uu = np.mgrid[:photo.shape[0], :photo.shape[1]]; ok = (uu > 494) & (uu < 757) & (vv > 760) & (vv < 1000) & ~nd.binary_dilation(face, iterations=4) & (nd.maximum_filter(hair, 7) < .06) & ~nd.binary_dilation(white > .02, iterations=9)
    r = relight(photo, bare, ok, 2.5, .50, 1.05); r[740:1020, 470:780] = nd.median_filter(r[740:1020, 470:780], (15, 5, 1)); return bare * np.stack([nd.gaussian_filter(r[..., k], 2) for k in range(3)], -1), ok


def temples(skin):
    """Fine baby hair at the temples instead of a straight painted line."""
    img = np.asarray(skin, np.float32).copy(); th, tw = img.shape[:2]; lo = np.linspace(*h.TEX_LON, tw)[None]; la = np.linspace(*h.TEX_LAT, th)[:, None]; g = np.random.default_rng(8)
    y = h.CENTRE[1] + .165 * np.sin(np.radians(la)); side = np.abs(lo)                      # good enough for a hairline
    pass
    fine = nd.gaussian_filter1d(g.normal(size=tw), 1.6); fine /= fine.std(); wide = nd.gaussian_filter1d(g.normal(size=tw), 9); wide /= wide.std(); streak = (.6 * fine + .5 * wide)[None]
    line = np.interp(side, (40, 50, 58, 68, 80, 89, 96), (.150, .130, .108, .094, .072, .030, -.080)) + streak * .007; on = smooth(-.006, .016, y - line) * smooth(40, 52, side)
    col = np.array([122, 58, 66.]) * (1 + .20 * streak[..., None]); img[..., :3] = img[..., :3] * (1 - on[..., None]) + col * on[..., None]; return Image.fromarray(img.clip(0, 255).astype(np.uint8), "RGBA")


def drape(surface):
    """Lays the back half of a lock over the temple, just off the skin, instead of through it."""
    def push(p, rows=None, lift=.005):
        c = p - h.CENTRE; r = np.linalg.norm(c, axis=-1); lon, lat = np.degrees(np.arctan2(c[..., 0], c[..., 2])), np.degrees(np.arcsin(c[..., 1] / r))
        k = np.where(lat > -58, np.maximum(h.at(surface, lon, np.clip(lat, -60, 87)) + lift - r, 0), 0); k = nd.gaussian_filter(nd.maximum_filter(k, (7, 3)), (7, 1.8), mode="nearest"); return p + c / r[..., None] * k[..., None]
    return push


BEHIND = ((0, 400, 470, 530, 600, 680, 800, 2000), (.075, .085, .085, .070, .045, .027, .020, .004))        # how far the locks reach back, per picture row


def combed(high, wide, tone, contrast, seed=1):
    """Fine strands that run along a lock by construction. tone: colour per row and column; contrast: how much real strands stray from it."""
    g = np.random.default_rng(seed); y, x = np.mgrid[:high, :wide].astype(np.float32); total = np.zeros((high, wide), np.float32)
    for scale, weight, wander in ((40, .16, 9), (14, .26, 5), (6, .50, 3), (2.8, .66, 1.6), (1.5, .60, 1.)):
        drift = nd.gaussian_filter1d(g.normal(size=high), 130); drift = drift / drift.std() * wander; line = nd.gaussian_filter1d(g.normal(size=wide), scale / 2.2, mode="wrap"); line /= line.std()
        other = nd.gaussian_filter1d(g.normal(size=wide), scale / 2.2, mode="wrap"); other /= other.std(); mix = nd.gaussian_filter1d(g.normal(size=high), 170); mix = np.sin(mix / mix.std() * 1.2)[:, None]
        at = x + drift[:, None]; total += weight * (nd.map_coordinates(line, [at], order=1, mode="grid-wrap") * np.sqrt(1 - mix ** 2 * .5) + nd.map_coordinates(other, [at], order=1, mode="grid-wrap") * mix * .7)
    return tone + (total / total.std())[..., None] * contrast


def outside(alpha, l, r, first, over=4.):
    """Takes a picture layer away where the solid under it already shows the same picture; only the loose wisps stay."""
    v, u = np.mgrid[:H, :W]; inside = smooth(1., over, np.minimum(u - l[:, None], r[:, None] - u)); return alpha * (1 - inside * smooth(first, first + 40, v))


def lining(surface):
    """The inside of her face, a little behind the skin: what shows past the eyeball from the side, never the background."""
    lo, la = np.meshgrid(np.linspace(-72, 72, 97), np.linspace(24, -26, 41)); r = nd.gaussian_filter(h.at(surface, lo, la), 2) - .021; p = h.CENTRE + h.dirs(lo, la) * r[..., None]; return p.reshape(-1, 3), h.sheet(p, False)


STRAPS = ((238.4, 27., -.250, -.243), (966.8, 25., .250, .243))      # middle and width of each front strap in the picture (row 1116); where it crosses the top of the shoulder and where it leaves the picture behind her


def straps(front, rear, torso_rgb):
    """Her two straps as bands of cloth, each in one piece from the top of the painted front one, over the shoulder and down her back.

    The body is cut into slices across x; in each slice the skin is a distance from a point inside the shoulder, per angle
    (0 = forward, 90 = up, 180 = back). The band rides on that, so it can neither tear nor sink in. Also returns its middle line."""
    y0, z0, n = -.45, 0., 180; out, faces, uvs, tiles, lines, base = [], [], [], [], [], 0; across = np.array([-1.04, -1., -.86, 0, .86, 1., 1.04]); rise = np.array([-.0006, .0021, .0031, .0036, .0031, .0021, -.0006])
    def slice_(x, angles):
        q = []
        for g in (front, rear):
            for r in g:
                if r[0, 0] < x < r[-1, 0]: q.append([np.interp(x, r[:, 0], r[:, i]) for i in (1, 2)])
        rim = np.concatenate([front[:, 0], front[:, -1]]); rim = rim[np.sign(rim[:, 0]) == np.sign(x)]; rim = rim[np.argsort(np.abs(rim[:, 0]))]; q.append([np.interp(abs(x), np.abs(rim[:, 0]), rim[:, i]) for i in (1, 2)])
        q = np.array(q); a = np.degrees(np.arctan2(q[:, 0] - y0, q[:, 1] - z0)) % 360; a = np.where(a > 300, a - 360, a); k = np.argsort(a); return np.interp(angles, a[k], np.hypot(q[:, 0] - y0, q[:, 1] - z0)[k])
    turn = lambda a, b: a[0] * b[1] - a[1] * b[0]
    def tight(r, a):                                            # a string pulled over the slice: its outer hull
        t = np.radians(a); q = np.stack([r * np.cos(t), r * np.sin(t)], 1); hull = [0]
        for i in range(1, len(q)):
            while len(hull) > 1 and turn(q[hull[-1]] - q[hull[-2]], q[i] - q[hull[-2]]) <= 0: hull.pop()
            hull.append(i)
        k = np.clip(np.searchsorted(hull, np.arange(len(q)), side="right") - 1, 0, len(hull) - 2); p0, p1 = q[np.array(hull)[k]], q[np.array(hull)[k + 1]]; d = p1 - p0; ray = np.stack([np.cos(t), np.sin(t)], 1)
        return np.maximum((p0[:, 0] * d[:, 1] - p0[:, 1] * d[:, 0]) / (ray[:, 0] * d[:, 1] - ray[:, 1] * d[:, 0]), r)
    for side, (uf, wf, xt, xb) in enumerate(STRAPS):
        g = front.reshape(-1, 3); a, b = h.project(g); A = g[np.argmin((a - uf) ** 2 + (b - 1116) ** 2)]; xf = (uf - U0) * (D - A[2]) / F; wf = wf * (D - A[2]) / F
        end = rear[-1][np.argmin(np.abs(rear[-1][:, 0] - xb))]; first = np.degrees(np.arctan2(A[1] - y0, A[2] - z0)); last = np.degrees(np.arctan2(end[1] - y0, end[2] - z0)) % 360; ang = np.linspace(first, last, n); k = np.linspace(0, 1, n)
        xs = np.linspace(-.036, .036, 19) + xt; table = np.stack([slice_(x, ang) for x in xs]); s_ = np.sign(xt)
        mid = xf + (xb - xf) * k ** 2 * (3 - 2 * k) + s_ * .068 * (k ** 3 - 2 * k ** 2 + k) + s_ * .026 * (k ** 2 - k ** 3); w = (wf + (.0185 - wf) * smooth(0, .4, k)) / 2          # leaves in the front strap's own direction, a slight bow outwards
        def skin(e): x = (mid + w * e - xs[0]) / (xs[1] - xs[0]); i = np.clip(x.astype(int), 0, len(xs) - 2); t = np.clip(x - i, 0, 1); c = np.arange(n); return table[i, c] * (1 - t) + table[i + 1, c] * t
        edges = []
        for e in (-1, 0, 1):                                    # pulled tight: bridges hollows, never cuts into her
            own = skin(e); r = nd.gaussian_filter1d(tight(own, ang), 6, mode="nearest"); r = r + nd.gaussian_filter1d(nd.maximum_filter1d(np.maximum(own - r, 0), 15, mode="nearest"), 5, mode="nearest"); edges.append(r)
        flat = (edges[0] + edges[2]) / 2; bow = np.maximum(edges[1] - flat, 0); R = np.stack([flat + (edges[2] - edges[0]) / 2 * np.clip(e, -1, 1) + bow * (1 - min(abs(e), 1) ** 2) + up for e, up in zip(across, rise)], 1) - .0048 * (1 - smooth(0, .07, k))[:, None]      # its end slips under the painted strap
        t = np.radians(ang)[:, None]; P = np.stack([mid[:, None] + w[:, None] * across, y0 + R * np.sin(t), z0 + R * np.cos(t)], -1); m = len(across)
        gy, gx = np.mgrid[:n, :m]; out.append(P.reshape(-1, 3)); faces.append(h.sheet(P, False) + base); uvs.append(np.stack([((across[gx] / 1.04 * .485 + .5) + side) / 2, 1 - (gy + .5) / n], -1).reshape(-1, 2)); base += n * m; lines.append((P[:, 3], w))
        v, u = 1118, int(uf); start = torso_rgb[v - 3:v + 4, u - 6:u + 7].reshape(-1, 3).mean(0); x = np.abs(np.linspace(-1.04, 1.04, 64))[None, :, None]; y = np.linspace(0, 1, 512)[:, None, None]; k_ = smooth(0, .20, y)
        tiles.append((start * (1 - k_) + np.array([226, 221, 229.]) * k_) * (1 - (.10 * np.clip(x, 0, 1) ** 6 + .10 * smooth(.985, 1.02, x) + .035 * np.exp(-((x - .74) / .05) ** 2)) * smooth(0, .12, y)))      # a fine seam along both edges
    return (np.concatenate(out), np.concatenate(faces), np.concatenate(uvs), Image.fromarray(np.concatenate(tiles, 1).clip(0, 255).astype(np.uint8))), lines
