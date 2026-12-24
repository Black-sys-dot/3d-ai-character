"""Splits the reference close-up into layers and gives each one real depth.

Every layer (back hair, torso, ears, braid, front hair) is a smooth 3D sheet carrying the picture's own
pixels with soft edges. Seen from the picture's camera they add up to the picture; hidden parts are filled in,
so she can turn her head. Units and camera are those of clean_head.py.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd

from cap import outline, picture_depth, seen_depth, shape
from solid import redness, rounded, spans, strands_only
from clean_head import D, F, U0, V0, fill, push_pull, smooth

W, H = 1199, 1312
BACKDROP = np.array([210.5, 209.5, 216.])
FRINGE = [(600, 78), (520, 104), (440, 185), (388, 290), (360, 380), (352, 480), (418, 480), (435, 459), (560, 463), (585, 474), (662, 474),
          (690, 461), (800, 456), (822, 480), (886, 480), (873, 400), (846, 290), (782, 178), (690, 104)]
LOCKS = [[(352, 470), (349, 700), (351, 850), (370, 960), (392, 1040), (430, 1092), (500, 1165), (560, 1222), (578, 1206), (520, 1120), (484, 1040),
          (456, 950), (438, 880), (424, 800), (414, 720), (411, 640), (415, 470)],
         [(886, 470), (890, 700), (890, 950), (880, 1050), (835, 1135), (785, 1215), (722, 1262), (712, 1250), (742, 1170), (770, 1080), (786, 960),
          (808, 850), (824, 760), (828, 640), (822, 470)]]
EARS = [[(420, 485), (352, 489), (335, 493), (324, 518), (326, 560), (339, 600), (354, 620), (420, 640)],
        [(815, 485), (880, 489), (897, 493), (907, 518), (904, 560), (891, 603), (878, 620), (815, 640)]]
TORSO = [(486, 740), (484, 860), (473, 880), (470, 955), (478, 985), (462, 1012), (400, 1045), (300, 1066), (200, 1074), (110, 1092), (62, 1130), (22, 1210),
         (0, 1300), (0, 1312), (1199, 1312), (1186, 1240), (1152, 1152), (1092, 1096), (1000, 1076), (930, 1061), (868, 1040), (822, 1014), (794, 986), (776, 955), (775, 900),
         (766, 870), (759, 860), (760, 740)]
WHITE = [[(480, 872), (490, 890), (540, 905), (600, 914), (665, 914), (730, 903), (757, 890), (763, 870), (776, 885), (777, 940), (740, 962), (664, 978),
          (598, 979), (520, 970), (470, 953), (472, 885)], [(221, 1066), (249, 1068), (262, 1272), (238, 1274)], [(958, 1071), (987, 1072), (965, 1272), (935, 1270)],
         [(85, 1312), (180, 1289), (260, 1270), (420, 1274), (640, 1281), (850, 1275), (960, 1266), (1040, 1284), (1115, 1312)]]


def poly(points, feather=0., grow=0):
    im = Image.new("L", (W * 2, H * 2), 0); ImageDraw.Draw(im).polygon([(2 * x, 2 * y) for x, y in points], fill=255)
    a = np.asarray(im.resize((W, H), Image.BOX), np.float32) / 255
    if grow: a = nd.grey_dilation(a, size=(2 * grow + 1,) * 2)
    return nd.gaussian_filter(a, feather) if feather else a


def unproject(z):
    v, u = np.mgrid[:z.shape[0], :z.shape[1]]
    return np.stack([(u - U0) * (D - z) / F, -(v - V0) * (D - z) / F, z], -1)


def inpaint(c, w):
    return push_pull(c.astype(np.float32), np.clip(w, 0, 1).astype(np.float32))


def depth(raw, trust, base, stiff=2.0, step=8, soft=1.0):
    """Smooth depth for a layer, from the generated model where the layer is visible."""
    t = (nd.binary_erosion(trust, iterations=2) & np.isfinite(raw))
    z = nd.median_filter(np.where(np.isfinite(raw), raw, base)[::2, ::2], 9); t = t[::2, ::2]
    k = step // 2; h, w = z.shape[0] // k, z.shape[1] // k
    cut = lambda a: a[: h * k, : w * k].reshape(h, k, w, k).transpose(0, 2, 1, 3).reshape(h, w, -1)
    n = cut(t).sum(-1); m = np.where(n > 0, (cut(np.where(t, z, 0)).sum(-1)) / np.maximum(n, 1), 0)
    b = np.asarray(base); b = np.full((h, w), float(b)) if b.ndim == 0 else nd.zoom(b, (h / b.shape[0], w / b.shape[1]), order=1)
    s = fill(m, np.minimum(n / (k * k), 1) + 1e-3 * (n == 0), b, stiff, False)
    s = nd.gaussian_filter(s, soft)
    yy, xx = np.mgrid[:H, :W]
    return nd.map_coordinates(s, [(yy - step / 2 + .5) / step, (xx - step / 2 + .5) / step], order=1, mode="nearest")


def blend(on, a, b):
    m = nd.gaussian_filter(nd.binary_erosion(on, iterations=16).astype(np.float32), 5); return a * m + b * (1 - m)


def split(photo, raw, face_rgb, face_z, neck_z=None, keep_out=None):
    """photo: picture; raw: generated depth; face_rgb/face_z: my clean face seen by the picture's camera (nan = not there)."""
    red = (photo[..., 0] - (photo[..., 1] + photo[..., 2]) / 2) / np.maximum(photo[..., 0], 1)
    vv, uu = np.mgrid[:H, :W]
    face = np.isfinite(face_z)
    fringe, locks, ears = poly(FRINGE, 4), [poly(p, 2.0) for p in LOCKS], [poly(p) for p in EARS]
    front_zone = np.maximum(fringe, np.maximum(*locks))
    white = np.max([poly(p) for p in WHITE], 0); torso_zone = poly(TORSO)

    # How red the thing behind the hair is, so blushing skin doesn't count as hair.
    skin_seen = (red > .06) & (red < .30) & (photo.max(-1) > 150)
    behind_red = inpaint(np.repeat(red[..., None], 3, -1), nd.binary_erosion(skin_seen, iterations=5))[..., 0]
    skin_there = np.maximum(face * 1., torso_zone) > .5
    lo = np.where(skin_there, np.clip(behind_red, .12, .30) + .045, .03); hi = np.where(skin_there, np.clip(behind_red, .12, .30) + .13, .27)
    brow = smooth(418, 430, vv) * (1 - smooth(462, 470, vv)) * np.maximum(poly([(425, 425), (585, 432), (585, 468), (425, 462)], 4), poly([(665, 432), (815, 422), (815, 460), (665, 468)], 4))
    hair = smooth(0, 1, (red - lo - .07 * brow) / (hi - lo))
    hair[(white > .5) & (red < .16)] = 0
    lips = ((uu - 631) / 80) ** 2 + ((vv - 722) / 50) ** 2 < 1
    middle = (uu > 424) & (uu < 816) & (vv > 474) & (vv < 850) & face
    hair[lips | middle] = 0
    hair[(uu > 588) & (uu < 676) & (vv > 895) & (vv < 992)] = 0          # the choker's stone
    hair *= 1 - np.maximum(*ears) * (1 - np.maximum(*locks))

    bright = np.maximum(smooth(88, 132, nd.gaussian_filter(photo.max(-1), 1.0)), 1 - smooth(600, 660, vv))   # deep shadow beside a lock is back hair
    front_zone = front_zone * bright
    hair[(uu > 488) & (uu < 758) & (vv > 740) & (front_zone < .02)] = 0      # shade on the neck is as red as hair, but isn't hair
    layers = {}
    def layer(name, alpha, rgb, z): layers[name] = (np.clip(alpha, 0, 1), np.clip(rgb, 0, 255), z)
    def unmix(alpha, back):                                   # the strand's own colour, without what shines through
        own = (photo - (1 - alpha[..., None]) * back) / np.maximum(alpha, .05)[..., None]
        solid = inpaint(photo, (alpha > .93) * 1.)
        t = smooth(.25, .75, alpha)[..., None]
        own = own.clip(0, 255); pure = smooth(.26, .40, (own[..., 0] - own[..., 1:].mean(-1)) / np.maximum(own[..., 0], 1))[..., None]      # no backdrop grey left in a strand
        level = (own.mean(-1) / np.maximum(solid.mean(-1), 1))[..., None].clip(.75, 1.0)
        own = own * pure + solid * level * (1 - pure)
        return own * t + solid * (1 - t)

    # Shoulders, straps, top. Neck and choker are real 3D pieces (refine_head.py), so nothing here has to be cut around them.
    calm = np.abs(red - nd.median_filter(red[::3, ::3], 21).repeat(3, 0).repeat(3, 1)[:H, :W]) < .035
    lum = photo @ np.array([.3, .59, .11], np.float32); thin = lum - nd.median_filter(lum[::2, ::2], 15).repeat(2, 0).repeat(2, 1)[:H, :W] < -5      # stray hairs and their shadows
    cloth = nd.binary_dilation(white > .02, iterations=5)
    solid = nd.binary_fill_holes(nd.binary_closing((((red > .05) & (photo.max(-1) > 120)) | (white > .5) | (torso_zone > .98)) & (poly(TORSO, 0, 14) > .5) & (vv > 740), iterations=4) | (torso_zone > .98))
    solid = nd.gaussian_filter(np.pad(solid, ((0, 40), (40, 40)), mode="edge").astype(np.float32), 13)[:H, 40:-40]                        # one calm outline
    body_outline = solid.copy()
    inside = nd.distance_transform_edt(np.pad(solid > .5, ((0, 9), (9, 9)), mode="edge"))[:H, 9:-9]
    seen = (nd.maximum_filter(hair, 15) < .10) & (calm | cloth) & (~thin | cloth) & (inside > 5) & ~nd.binary_dilation(face, iterations=8) & (vv > 740)
    seen &= ~((nd.maximum_filter(hair, 45) > .3) & (vv < 1130)); seen &= ~(cloth & (vv < 1255) & (nd.maximum_filter(hair, 41) > .15))
    seen &= ~(nd.binary_dilation(poly(WHITE[1]) > .02, iterations=9) & (vv < 1258))                              # the strap beside the braid is drawn whole
    soft_lum = nd.gaussian_filter(lum, 3); dark = np.where(vv > 985, 190., np.where(uu < 560, 172., 150.)); seen &= (soft_lum > dark) | cloth      # the braid's shadow is not her skin tone
    skin = nd.binary_opening(seen & ~cloth, iterations=3); woven = seen & (white > .98)
    base = inpaint(photo, nd.binary_erosion(skin, iterations=3) * 1.); base = np.stack([nd.gaussian_filter(base[..., k], 12) for k in range(3)], -1); wh = inpaint(photo, nd.binary_erosion(woven, iterations=1) * 1.)
    straps = np.max([poly(p) for p in WHITE[1:]], 0)[..., None]; bare = np.stack([nd.gaussian_filter(base[..., k], (12, 26)) for k in range(3)], -1)          # bare = skin only, without choker and clothes
    keep = nd.gaussian_filter(nd.binary_erosion(skin | (seen & cloth & (vv > 1040)), iterations=3).astype(np.float32), 2.2)[..., None]
    wide = nd.gaussian_filter(nd.binary_erosion(skin, iterations=12).astype(np.float32), 9)[..., None]; near_neck = smooth(1170, 1110, vv)[..., None]; keep = keep * (1 - near_neck) + np.minimum(keep, wide) * near_neck      # long soft change-over beside hair
    torso = photo * keep + (base * (1 - straps) + wh * straps) * (1 - keep)
    zt = depth(raw, seen & (raw < .24), .02, 2.0)
    if neck_z is not None: t_ = smooth(1040, 985, vv); zt = np.where(np.isfinite(neck_z), np.maximum(zt, neck_z + .0015) * t_ + zt * (1 - t_), zt)
    bottom = 1 - smooth(1296, 1311, vv)
    layer("torso", smooth(.42, .62, solid) * blend(np.isfinite(neck_z), smooth(992, 1022, vv), smooth(950, 966, vv)) * bottom, torso, zt)

    # Hair behind everything: solid between its outer edges, dark where it was hidden.
    mid, half = outline(hair); form = shape(mid, half, keep_out); round_z = seen_depth(form[2], picture_depth(mid, half))
    behind = hair * (1 - front_zone); braid_zone = poly([(200, 820), (330, 800), (356, 815), (420, 830), (482, 860), (490, 1000), (490, 1312), (200, 1312)], 5)
    back_seen = behind * (1 - braid_zone) * (1 - torso_zone * smooth(868, 880, vv))
    own = unmix(hair, BACKDROP)
    # The cap (cap.py) is the head of hair itself; this sheet only adds the loose strands around its outline.
    q = np.abs(uu - mid[:, None]) / np.maximum(half, 1)[:, None]; loose = smooth(.985, 1.0, q) * smooth(960, 930, vv)
    deep_ = inpaint(photo, (nd.binary_erosion(hair > .95, iterations=5) & (red > .36)) * 1.); layer("backhair", back_seen * loose * smooth(20, 26, vv + 6) * (1 - ((uu > 660) & (uu < 800) & (vv > 845))), own * .25 + np.minimum(own, deep_) * .75, np.full((H, W), -.046))
    behind_cap = nd.binary_erosion((back_seen > .9) | ((hair > .95) & (vv < 230)) | ((hair > .95) & (vv < 470) & nd.binary_dilation(back_seen > .9, iterations=16)), iterations=1) & ~((uu > 395) & (uu < 845) & (vv > 440))

    for name, e in ():
        ok = (e > .95) & (np.maximum(*locks) < .02) & (hair < .3)
        rgb = inpaint(photo, nd.binary_erosion(ok, iterations=1) * 1.); t = nd.gaussian_filter(ok.astype(np.float32), .7)[..., None]
        ze = depth(raw, ok, float(np.nanmedian(raw[ok])), 1.0)
        layer(name, nd.gaussian_filter(e, .6), photo * t + rgb * (1 - t), ze)

    # Braid, filled in under the front lock.
    body = hair * braid_zone * (1 - locks[0]); solid = nd.binary_closing((hair * (braid_zone > .5)) > .6, iterations=6) & (braid_zone > .5) & (uu < 474 + 0 * vv)
    under = solid & (locks[0] > .02)
    a = np.where(under, 1, hair) * braid_zone; a = np.where((uu > 420) & ~under, a * smooth(.27, .38, red), a)          # shade on her neck is not hair
    rgb = inpaint(photo, (nd.binary_erosion(body > .9, iterations=4)) * 1.)
    comp = layers["torso"]; back = BACKDROP * (1 - comp[0][..., None]) + comp[1] * comp[0][..., None]
    for shift in ((-190, 0), (-190, 40), (-260, 0), (0, 62), (0, 95), (0, 130)):                 # weave hidden by the lock: borrowed from the visible weave below and beside it
        near, ok = np.roll(photo, shift, (0, 1)), np.roll(body, shift, (0, 1)); t = nd.gaussian_filter(nd.binary_erosion(ok > .9, iterations=6).astype(np.float32), 2)[..., None] * (body < .5)[..., None]
        rgb = rgb * (1 - t) + near * t * .92
    own = unmix(np.where(locks[0] > .02, 0, a), back); t = nd.gaussian_filter((body > .3).astype(np.float32), 1.)[..., None]
    zr = depth(raw, (body > .9) & (raw > zt + .004), .10, .25, soft=.6); zr = np.maximum(zr, zt + .012)
    done = own * t + rgb * (1 - t); deep = inpaint(photo, nd.binary_erosion(body > .95, iterations=5) * 1.)          # no pale rim: edge strands take the braid's own colour
    pale = (smooth(.40, .28, (done[..., 0] - done[..., 1:].mean(-1)) / np.maximum(done[..., 0], 1)) * smooth(.98, .80, nd.gaussian_filter(a, 1.5)))[..., None]; done = done * (1 - pale) + deep * .92 * pale
    # The braid is round: its crest follows the generated one, its sides fall away to a solid behind the picture.
    l, r = spans(np.where((uu < 470), a, 0), (838, H - 6), 3., 6); l, r = l[np.clip(np.arange(H), 838, H - 6)], r[np.clip(np.arange(H), 838, H - 6)]; line = np.array([np.percentile(zr[y, int(l[y]):int(r[y]) + 1], 80) for y in range(H)]); line = nd.gaussian_filter1d(line, 22)
    deep = np.clip((r - l) / 2 * D / F * .80, .02, .048); floor = np.array([np.max(np.where(torso_zone[y, int(l[y]):int(r[y]) + 1] > .5, zt[y, int(l[y]):int(r[y]) + 1], -1)) for y in range(H)]); line = np.maximum(line, nd.gaussian_filter1d(np.maximum(floor + 1.1 * deep, -.02), 20)); zr = rounded(l, r, line, deep)
    braid_tube = (l, r, line, deep, (838, H - 2)); braid_rgb = strands_only(done, nd.binary_erosion(a > .9, iterations=2), .36)
    layer("braid", a * bottom, done, zr)

    # What the picture's camera sees behind the front hair.
    back = np.broadcast_to(BACKDROP, photo.shape).astype(np.float32)
    for n in ("backhair", "torso"):
        al, c, _ = layers[n]; back = back * (1 - al[..., None]) + c * al[..., None]
    in_cap = (smooth(1.0, .97, q) * smooth(780, 760, vv) * smooth(12, 24, vv))[..., None]; back = back * (1 - in_cap) + inpaint(photo, behind_cap * 1.) * .8 * in_cap
    fa = nd.gaussian_filter(face.astype(np.float32), .7)[..., None]; back = back * (1 - fa) + np.nan_to_num(face_rgb) * fa
    al, c, _ = layers["braid"]; back = back * (1 - al[..., None]) + c * al[..., None]
    a = hair * front_zone
    by_ear = nd.gaussian_filter(nd.binary_dilation(np.maximum(*ears) > .5, iterations=7).astype(np.float32), 2); keep_ = np.maximum(smooth(.25, .33, nd.gaussian_filter(red, .8)), nd.gaussian_filter(nd.binary_erosion(np.maximum(*locks) > .5, iterations=7).astype(np.float32), 2))      # the picture's own ear must not hang on the lock
    a = a * (1 - by_ear * (1 - keep_))
    # Loose crumbs along the edges are not hair: only pieces that hang together stay.
    part_, count = nd.label(a > .25); size = np.bincount(part_.ravel()); size[0] = 0; big = nd.binary_dilation((size > 700)[part_], iterations=3); a = a * nd.gaussian_filter(big.astype(np.float32), .8)
    matte = a.copy(); core = nd.binary_closing(a > .5, iterations=5) & (vv > 470) & (np.maximum(*locks) > .6); a = np.maximum(a, nd.gaussian_filter(nd.binary_erosion(core, iterations=1).astype(np.float32), 1.0))
    # The fringe is one calm curve from the crown to the brows; both locks hang from it as round, solid strands.
    ball = picture_depth(mid, half, False) + .004; need = np.where(face & (vv > 236) & (vv < 520) & (fringe > .15), face_z + .007 - ball, -1).max(); ball = ball + max(need, 0) * smooth(120, 400, vv); print("fringe moved out by", round(float(max(need, 0)), 4))
    crown = smooth(190, 110, vv); ball = ball * (1 - crown) + np.maximum(ball, round_z + .004) * crown
    rows = np.arange(H); tubes = []; zf = ball
    for side, zone in enumerate(locks):
        a0, a1 = (300, 1218) if side == 0 else (300, 1256); edge = a * (zone > .5) * ((uu < 470 + 110 * smooth(1040, 1180, vv)) if side == 0 else (uu > 770 - 60 * smooth(1000, 1200, vv)))
        l, r = spans(edge, (486, a1)); up = np.clip(rows, 486, None); l, r = l[up], r[up]
        t_ = smooth(860, 980, rows); l, r = (e * (1 - t_) + nd.gaussian_filter1d(e, 42, mode="nearest") * t_ for e in (l, r)); shrink = 1 - .80 * smooth(a1 - 330, a1 - 20, rows) ** 1.3; c_ = (l + r) / 2; full_ = np.interp(rows, (0, 940), (0, 1)) * 0 + (r - l)[940]; w_ = np.where(rows > 940, np.minimum(np.maximum(r - l, full_ * shrink * .8), full_ * shrink), r - l); l, r = c_ - w_ / 2, c_ + w_ / 2      # it thins out evenly towards the tip
        if side == 0: l = np.where(rows < 486, l + 26 * smooth(480, 300, rows), l)
        else: r = np.where(rows < 486, r - 26 * smooth(480, 300, rows), r)
        m_ = ((l + r) / 2).round().astype(int).clip(0, W - 1); crest = ball[rows, m_]
        deep = np.interp(rows, (300, 480, 640, 800, 1000, 1150, a1), (.022, .030, .027, .020, .013, .008, .003)); behind_ = np.array([np.max(np.where(torso_zone[y, int(l[y]):int(r[y]) + 1] > .5, zt[y, int(l[y]):int(r[y]) + 1], -1)) for y in rows])
        if side == 0: behind_ = np.maximum(behind_, np.array([np.max(np.where(layers["braid"][0][y, int(l[y]):int(r[y]) + 1] > .3, layers["braid"][2][y, int(l[y]):int(r[y]) + 1], -1)) for y in rows]))
        rest = np.interp(rows, (0, 480, 700, 1000, H), (0, crest[480], crest[480] - .004, crest[480] - .012, crest[480] - .012)); want = np.where(rows < 480, crest, np.maximum(rest, behind_ + .005 + 2 * deep)); env = nd.maximum_filter1d(want, 81); T = nd.gaussian_filter1d(env, 34); s_ = smooth(430, 560, rows); T = crest * (1 - s_) + T * s_
        q_ = np.clip((uu - ((l + r) / 2)[:, None]) / np.maximum((r - l) / 2, 1)[:, None], -1.5, 1.5); front_ = (T - .35 * deep * 0)[:, None] - .30 * deep[:, None] * q_ ** 2; on = smooth(400, 520, vv) * smooth(46, 4, np.maximum(l[:, None] - uu, uu - r[:, None]) * (1 - .9 * (((uu < 610) == (side == 0)) & ((uu < l[:, None]) if side == 0 else (uu > r[:, None]))))); zf = zf * (1 - on) + front_ * on; tubes.append((l, r, T, deep, (a0, a1)))
    low_ = smooth(500, 560, vv); stray = np.minimum(*[np.maximum(t[0][:, None] - uu, uu - t[1][:, None]) for t in tubes]); a = matte * low_ * smooth(16, 7, stray) + a * (1 - low_); layer("fronthair", a * smooth(110, 200, vv), unmix(a, back), zf); fr_ = layers["fronthair"]; pure_ = strands_only(fr_[1], nd.binary_erosion(a > .95, iterations=3)); k_ = (np.maximum(smooth(.36, .27, redness(fr_[1])), smooth(.97, .75, a)) * smooth(470, 540, vv))[..., None]; layers["fronthair"] = (fr_[0], fr_[1] * (1 - k_) + pure_ * k_, fr_[2]); locks_rgb = strands_only(layers["fronthair"][1], nd.binary_erosion(a > .95, iterations=3))

    comp = back * (1 - a[..., None]) + layers["fronthair"][1] * a[..., None]
    print("layers add up to the picture within %.1f / 255 on average" % np.abs(comp - photo)[: H - 20].mean())
    return layers, comp, {"hair": hair, "known": behind_cap, "bare": bare, "form": form, "outline": body_outline, "tubes": tubes, "braid_tube": braid_tube, "braid_rgb": braid_rgb, "locks": locks_rgb, "torso_z": zt}


def side_hair(photo, part):
    """The hair at both sides of her head, in three sheets: the curtain that hangs behind her ears and jaw, the side hair that lies on the hair cap,
    and the loose hairs around the outline, cut out against the backdrop one by one."""
    from solid import redness, strands_only
    hair = part["hair"]; vv, uu = np.mgrid[:H, :W]; mid, half = outline(hair); round_ = seen_depth(part["form"][2], picture_depth(mid, half)); locks = np.maximum(poly(LOCKS[0]), poly(LOCKS[1])); ears = np.maximum(*[poly(p) for p in EARS])
    # How much hair covers the backdrop at every spot, down to single hairs.
    empty = nd.binary_erosion(hair < .004, iterations=6) & (vv < 960) & ((uu < 420) | (uu > 800) | (vv < 60)); behind = inpaint(photo, empty * 1.); solid = inpaint(photo, nd.binary_erosion(hair > .97, iterations=3) * 1.)
    d = behind - solid; fine = smooth(.04, .74, ((behind - photo) * d).sum(-1) / np.maximum((d * d).sum(-1), 400)) * nd.binary_dilation(hair > .02, iterations=14); body = nd.binary_opening(np.pad(hair > .9, 12, mode="edge"), iterations=9)[12:-12, 12:-12]
    lab, _ = nd.label(fine > .10); size = np.bincount(lab.ravel()); size[0] = 0; fine = fine * nd.binary_dilation((size > 40)[lab], iterations=1)
    low = np.where(uu < 600, smooth(846, 800, vv), smooth(965, 925, vv)); near_ear = nd.binary_dilation(ears > .5, iterations=4); core_ = nd.gaussian_filter((nd.binary_erosion(nd.binary_fill_holes(body | near_ear), iterations=3) & (nd.distance_transform_edt(ears > .5) < 14)).astype(np.float32), 1.5); core = nd.gaussian_filter(nd.binary_erosion(body, iterations=3).astype(np.float32), 1.5)
    outside = nd.gaussian_filter(((nd.distance_transform_edt(body) < 16) & ((uu < 372) | (uu > 858) | (vv < 300))).astype(np.float32), 1.2); flat = np.full((H, W), -.046, np.float32)
    loose = (fine * outside * (1 - nd.gaussian_filter((nd.maximum_filter(locks, 9) * (vv > 470) > .02).astype(np.float32), 1.5)) * low * smooth(20, 40, vv), solid * .96 + photo * .04, flat)
    inner = np.maximum(poly(FRINGE, 0), locks); inner = nd.gaussian_filter(nd.binary_erosion(inner > .5, iterations=7).astype(np.float32), 3)
    a = np.maximum(hair, ears) * core_ * (1 - inner) * np.where(uu < 600, low, smooth(850, 800, vv)) * np.where(uu < 600, smooth(372, 356, uu - 400 * smooth(470, 380, vv)), smooth(868, 884, uu + 400 * smooth(470, 380, vv)))
    # The curtain: real picture where it shows, carried on behind ear, lock and neck; darker the deeper it lies, thinning into wisps at its hem.
    shown = (hair > .93) & (nd.maximum_filter(ears, 7) < .02) & (nd.maximum_filter(locks, 9) < .02) & (vv > 430) & ((uu < 486) | (uu > 744)) & ~((uu < 430) & (vv > 838)) & (vv < 905 + 60 * (uu > 600)) & body
    cloth = strands_only(np.where(shown[..., None], photo, 0), shown, .30); g = np.random.default_rng(5); grain = nd.gaussian_filter(g.normal(size=(H, W)), (60, .9)); grain /= grain.std(); cloth = cloth * (1 + .13 * grain.clip(-2, 2.4))[..., None]
    real = nd.gaussian_filter(nd.binary_erosion(shown, iterations=2).astype(np.float32), 2)[..., None]; shade = (.66 + .34 * smooth(150, 320, np.abs(uu - 618)))[..., None]; cloth = cloth * shade * (1 - real) + photo * real
    hem = nd.gaussian_filter1d(g.normal(size=W), 2.2); x_ = np.arange(W); hem = np.where(x_ < 600, np.interp(x_, (395, 425, 450), (790, 870, 925)), np.interp(x_, (744, 759, 812, 870, 912), (868, 860, 808, 775, 720))) + 13 * hem / hem.std()
    wispy = fine * smooth(752, 760, uu) * smooth(822, 812, uu) * smooth(945, 915, vv) * (1 - nd.gaussian_filter((locks > .02).astype(np.float32), 1)); wispy_ = (wispy * smooth(hem - 26, hem + 10, vv))[..., None]
    curtain = (nd.gaussian_filter(smooth(326, 344, uu) * smooth(912, 894, uu) * smooth(440, 470, vv), 2) * np.maximum(smooth(hem + 34, hem - 26, vv), wispy), cloth * (1 - wispy_) + solid * wispy_, (-.118 + .062 * smooth(60, 250, np.abs(uu - 618))).astype(np.float32))
    own = ((photo - (1 - hair[..., None]) * BACKDROP) / np.maximum(hair, .05)[..., None]).clip(0, 255); w = smooth(.40, .85, hair)[..., None]
    side = own * w + solid * (1 - w); grey = (smooth(.40, .30, redness(side)) * (np.abs(uu - 618) > 200))[..., None]; side = side * (1 - grey) + strands_only(side, hair > .93, .40) * (1 + .10 * grain.clip(-2, 2.4))[..., None] * grey; beside_ = nd.gaussian_filter(((nd.maximum_filter(ears, 13) > .02) | ((nd.maximum_filter(locks, 7) > .02) & (vv > 470))).astype(np.float32), 4)[..., None]; side = side * (1 - beside_) + strands_only(np.where(shown[..., None], photo, 0), shown, .30) * (1 + .13 * grain.clip(-2, 2.4))[..., None] * .80 * beside_        # shade behind the ear
    return curtain, (a, side, nd.gaussian_filter(round_, 3) + .0045), loose


def lock_edges(alpha, rgb, part):
    """The front locks keep the picture's hairs; only dark crumbs of what lay behind them go, and places that were filled in get hairs again."""
    vv, uu = np.mgrid[:H, :W]; low = smooth(480, 540, vv); lum = np.array([.3, .59, .11], np.float32); pure = part["locks"]; edge = nd.gaussian_filter((nd.distance_transform_edt((alpha > .5) & (np.maximum(*[poly(p) for p in LOCKS]) > .5)) < 15).astype(np.float32), 2)
    dark = smooth(.86, .66, nd.gaussian_filter(rgb @ lum, .6) / np.maximum(pure @ lum, 1)) * edge * low
    g = np.random.default_rng(8); grain = nd.gaussian_filter(g.normal(size=(H, W)), (46, .8)); grain /= grain.std(); fine = rgb @ lum; fine = fine - nd.gaussian_filter(fine, (0, 2.5)); calm = smooth(6.5, 3., np.sqrt(nd.gaussian_filter(fine ** 2, (12, 4)))) * low
    return alpha * (1 - dark), (rgb * (1 - dark[..., None]) + pure * dark[..., None]) * (1 + .085 * (grain.clip(-2, 2.4) * calm))[..., None]


def clean_fringe(alpha, rgb, part):
    """Of the fringe only hairs stay, which hang down; the picture's eyebrows and the haze between the hairs lie on her skin already. Its corners by the temples end in tips."""
    from solid import redness
    vv, uu = np.mgrid[:H, :W]; box = np.s_[330:540, 380:860]; a = alpha[box].astype(np.float32); hang = np.zeros_like(a)
    for lean in (-.26, -.13, 0, .13, .26):
        n = 31; f = np.zeros((n, 2 * int(abs(lean) * n / 2 + 1) + 1), bool); y = np.arange(n); f[y, np.round((y - n // 2) * lean).astype(int) + f.shape[1] // 2] = True; o_ = nd.grey_opening(a, footprint=f); hang = np.maximum(hang, o_)
    whole = np.zeros_like(alpha, dtype=np.float32); whole[box] = smooth(.34, .88, hang); lock = nd.gaussian_filter((np.maximum(*[poly(p) for p in LOCKS]) > .5).astype(np.float32), 3)
    on = smooth(392, 416, vv) * smooth(538, 525, vv) * (1 - lock) * ((uu > 384) & (uu < 856)); g = np.random.default_rng(14); tip = nd.gaussian_filter1d(g.normal(size=W), 1.3); tip = tip / tip.std() * 7 + nd.gaussian_filter1d(g.normal(size=W), 7) * 14
    end = np.where(uu < 618, np.interp(uu[0], (408, 418, 442, 452), (500, 476, 442, 560)), np.interp(uu[0], (786, 796, 820, 830), (560, 442, 474, 500))) + tip[None] - 4
    a = alpha * (1 - on) + whole * on * smooth(end + 5, end - 12, vv); pale = (smooth(.37, .28, redness(rgb)) * on)[..., None]; rgb = rgb * (1 - .85 * pale) + part["locks"] * .85 * pale
    # Where the picture's eyebrow shines through the tips, they get the tone of the same lock just above it; their own fine light and dark stays. A lock never gets wider on its way down.
    brow = 420; past = np.maximum(vv - brow, 0); top_ = a[brow - 3:brow + 1].mean(0); room = np.zeros((H, W), np.float32); soft_ = nd.gaussian_filter1d(top_, 2.6); fray = nd.gaussian_filter1d(g.normal(size=W), 1.1); fray = (fray / fray.std()).clip(-1.6, 1.6)
    for v in range(brow, 545): near_ = nd.maximum_filter1d(top_, 2 * int(1 + .035 * (v - brow)) + 1); far_ = nd.maximum_filter1d(top_, 2 * int(1.5 + .16 * (v - brow)) + 1); taper = smooth(th_ := .16 + .0125 * (v - brow) + .10 * fray, th_ + .26, soft_) * near_; room[v] = nd.gaussian_filter1d(np.where(np.abs(np.arange(W) - 618) > 192, far_, taper), .6)
    low_ = smooth(brow, brow + 8, vv) * on; a = a * (1 - low_) + np.minimum(a, room) * low_
    sure = ((redness(rgb) > .33) & (a > .5) & (vv < brow + 4) & (vv > 360)).astype(np.float32); r_ = (9, 5); w_ = nd.gaussian_filter(sure, r_); high = np.stack([nd.gaussian_filter(rgb[..., i] * sure, r_) for i in range(3)], -1) / np.maximum(w_, .02)[..., None]; high = np.where(w_[..., None] > .04, high, part["locks"])
    goal = np.where((vv > brow - 8)[..., None], high[brow - 8][None], high); hair_ = (a > .3).astype(np.float32); r_ = (4, 2.5); w_ = np.maximum(nd.gaussian_filter(hair_, r_), .02); own = np.stack([nd.gaussian_filter(rgb[..., i] * hair_, r_) / w_ for i in range(3)], -1)
    L = np.array([.3, .59, .11], np.float32); detail = ((rgb @ L) / np.maximum(own @ L, 20)).clip(.6, 1.45); detail = nd.gaussian_filter1d(detail * hair_, 7, axis=0) / np.maximum(nd.gaussian_filter1d(hair_, 7, axis=0), .05); above = detail[brow - 26:brow - 8].mean(0)[None]; mix_ = .40 * smooth(brow, brow + 26, vv); detail = detail * (1 - mix_) + above * mix_; detail = np.clip(1 + (detail - 1) * (1.25 + .3 * smooth(brow, brow + 20, vv)), .68, 1.35)[..., None]; k = (smooth(brow - 6, brow + 6, vv) * on)[..., None]; return a, rgb * (1 - k) + (goal * detail).clip(0, 255) * k


def body_of(alpha, inset=2):
    """The one big piece of a layer with a clean, soft outline: no crumbs beside it, no pale rim of backdrop on it."""
    on = nd.binary_opening(nd.binary_erosion(alpha > .9, iterations=inset), iterations=6); parts, n = nd.label(on); size = np.bincount(parts.ravel()); size[0] = 0
    return nd.gaussian_filter(nd.binary_closing(parts == size.argmax(), iterations=3).astype(np.float32), 1.5)


def sheet_mesh(alpha, rgb, z, step=5, fine=1):
    """Grid of triangles over the visible part of a layer, plus its cropped picture."""
    ys, xs = np.nonzero(alpha > .004); pad = 3
    x0, x1, y0, y1 = max(xs.min() - pad, 0), min(xs.max() + pad, W - 1), max(ys.min() - pad, 0), min(ys.max() + pad, H - 1)
    gx, gy = np.linspace(x0, x1, (x1 - x0) // step + 2), np.linspace(y0, y1, (y1 - y0) // step + 2)
    u, v = np.meshgrid(gx, gy)
    zz = nd.map_coordinates(z, [v, u], order=1, mode="nearest")
    p = np.stack([(u - U0) * (D - zz) / F, -(v - V0) * (D - zz) / F, zz], -1)
    m = nd.maximum_filter(alpha, 2 * step + 1); on = nd.map_coordinates(m, [v, u], order=0) > .004
    n, w = u.shape; idx = np.arange(n * w).reshape(n, w)
    a, b, c, d = idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]
    cell = (on[:-1, :-1] | on[:-1, 1:] | on[1:, :-1] | on[1:, 1:])
    f = np.concatenate([np.stack([a[cell], c[cell], b[cell]], 1), np.stack([b[cell], c[cell], d[cell]], 1)])
    uv = np.stack([(u - x0 + .5) / (x1 - x0 + 1), 1 - (v - y0 + .5) / (y1 - y0 + 1)], -1)
    rgb = inpaint(rgb, (alpha > .02) * 1.) * (alpha[..., None] <= .02) + rgb * (alpha[..., None] > .02)      # no pale fringe when scaled down
    img = np.dstack([rgb, alpha * 255])[y0: y1 + 1, x0: x1 + 1].clip(0, 255).astype(np.float32)
    if fine > 1:                                              # stored larger and a touch crisper, so single hairs survive being drawn at an angle
        size = (img.shape[1] * fine, img.shape[0] * fine); img = np.stack([np.asarray(Image.fromarray(img[..., k]).resize(size, Image.LANCZOS)) for k in range(4)], -1); soft = np.stack([nd.gaussian_filter(img[..., k], .8 * fine) for k in range(3)], -1); img[..., :3] += .55 * (img[..., :3] - soft).clip(-26, 26)
    img = img.round().clip(0, 255).astype(np.uint8)
    return p.reshape(-1, 3), f, uv.reshape(-1, 2), Image.fromarray(img, "RGBA")
