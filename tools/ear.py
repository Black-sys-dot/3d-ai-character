"""Her ears: sculpted from the side picture, where one ear shows whole, and placed as wide as the close-up shows them."""
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline

from clean_head import CENTRE, TEX_LAT, TEX_LON, at, sheet, smooth

BOX, ZOOM = (392, 132, 484, 228), 12                         # the ear in side.webp
# Its outline there, in tenths of a picture pixel from (400, 140): from the top front round the back, down to the lobe, up along the cheek.
OUTLINE = np.array([(352, 134), (300, 116), (238, 116), (178, 146), (132, 200), (106, 268), (114, 340), (152, 412), (214, 478), (292, 532), (384, 566), (472, 581), (532, 576), (570, 548), (584, 500), (572, 440), (548, 380), (512, 315), (464, 245), (410, 180)], float) / 10.5
MIDDLE = np.array([330, 345.]) / 10.5
TURN, SIZE = np.radians(24), .113 / 53.0                     # her head is tipped back in that picture; metres per picture pixel
OUTER = {-1: -.1945, 1: .2150}                               # how far out the close-up shows them


def picture(side_view):
    """The ear's own colours, enlarged, with the hair in front of it taken out."""
    x0, y0, x1, y1 = BOX; img = np.asarray(Image.fromarray(side_view[y0:y1, x0:x1].clip(0, 255).astype(np.uint8)).resize(((x1 - x0) * ZOOM, (y1 - y0) * ZOOM), Image.BICUBIC), np.float32)
    img = np.stack([nd.gaussian_filter(img[..., k], 4) for k in range(3)], -1); soft = np.stack([nd.gaussian_filter(img[..., k], 9) for k in range(3)], -1); return (img + (img - soft) * .8).clip(0, 255)


def mesh(side, surface, side_view, skin):
    img = picture(side_view); n, w = 40, 144; t = np.linspace(0, 1, w); ring = np.concatenate([OUTLINE, OUTLINE[:1]]); far = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))]; line = CubicSpline(far / far[-1], ring, bc_type="periodic")(t); line[-1] = line[0]
    r = np.linspace(0, 1, n)[:, None] ** .85; P = MIDDLE + (line - MIDDLE)[None] * r[..., None]                             # picture positions, from the bowl to the rim
    px = lambda q: ((q[..., 0] + 400 - BOX[0] + .5) * ZOOM - .5, (q[..., 1] + 140 - BOX[1] + .5) * ZOOM - .5); u, v = px(P)
    # Shape: what is dark in the picture lies deep, the rim rolls over, the front runs flat into her cheek.
    lum = nd.gaussian_filter(img @ np.array([.3, .59, .11], np.float32), 13); lum = nd.map_coordinates(lum, [v, u], order=1, mode="nearest"); edge = np.linalg.norm(P - line[None], axis=-1); ang = np.interp(t, far / far[-1], np.arange(len(ring)))
    back = np.interp(ang, (0, 1.5, 3, 11.5, 13, 14, 20), (0, .7, 1, 1, .4, 0, 0))[None]                                   # 1 along the free rim, 0 along the cheek
    top = np.percentile(lum, 85); high = .0150 * ((lum - top) / top / .45).clip(-1, .15) * smooth(0, 7, edge); high = high + back * (.0052 * np.exp(-((edge - 3.4) / 2.6) ** 2) - .0050 * smooth(2.0, 0, edge)); high = nd.gaussian_filter(high, (.7, 1.0), mode=("nearest", "wrap"))
    # Upright, forward = towards her face.
    c, s = np.cos(TURN), np.sin(TURN); d = (P - MIDDLE) * SIZE; f, up = d[..., 0] * c - d[..., 1] * s, -(d[..., 0] * s + d[..., 1] * c); L = up[-1]; up = up - (L.max() + L.min()) / 2 + .0605
    front = f[-1].max(); zf = .086; ym = .055; q = np.array([side * .15, ym, zf]) - CENTRE
    for _ in range(12):                                      # where her cheek is at that depth
        rr = float(at(surface, np.degrees(np.arctan2(q[:1], q[2:])), np.degrees(np.arcsin(q[1:2] / np.linalg.norm(q))))[0]); q[0] = side * np.sqrt(max(rr ** 2 - q[1] ** 2 - q[2] ** 2, .01))
    x0 = abs(q[0]) + (.002 if side < 0 else .001); reach = abs(OUTER[side]) - x0 - .004; flare = np.arcsin(np.clip(reach / (front - f.min()), .35, .76)); print("ear %+d: cheek at %.3f, stands out %.0f degrees" % (side, x0, np.degrees(flare)))
    back_ = front - f; x = x0 + back_ * np.sin(flare) * smooth(-.006, .012, back_) ** .3 + high * np.cos(flare); z = zf - back_ * np.cos(flare) + high * np.sin(flare)
    face = np.stack([side * x, up, z], -1); d_ = face[-1] - CENTRE; d_ /= np.linalg.norm(d_, axis=1, keepdims=True); ground = CENTRE + d_ * (at(surface, np.degrees(np.arctan2(d_[:, 0], d_[:, 2])), np.degrees(np.arcsin(d_[:, 1]))) + .0004)[:, None]
    face = face + ((ground - face[-1]) * (1 - back[0])[:, None])[None] * smooth(13, 0, edge)[..., None]                      # along the cheek it lies down on her skin
    # Behind the rim: a rounded edge, a hollow back, then down onto her head.
    rim = face[-1]; m = 16; k = np.linspace(0, 1, m)[:, None, None]; mid = np.array([side * x0, .062, .062]); root = mid + (rim - mid) * np.array([0, .74, .52]); root[:, 2] = np.where(back[0] > .3, root[:, 2], rim[:, 2] + .010); root[:, 1] = np.where(back[0] > .3, root[:, 1], rim[:, 1])
    root = np.stack([nd.gaussian_filter1d(root[:, i], 4, mode="wrap") for i in range(3)], -1); e = root - CENTRE; e /= np.linalg.norm(e, axis=1, keepdims=True); root = CENTRE + e * (at(surface, np.degrees(np.arctan2(e[:, 0], e[:, 2])), np.degrees(np.arcsin(e[:, 1]))) - .003)[:, None]
    bend = root + np.array([side * .016, 0, 0]) * back[0][:, None] + (rim - root) * .22; skirt = (1 - k) ** 2 * rim + 2 * k * (1 - k) * bend + k ** 2 * root
    pts = np.concatenate([face, skirt]); f1, f2 = sheet(face, False), sheet(skirt, False) + n * w; tri = np.concatenate([f1, f2]); a, b, c_ = (pts.reshape(-1, 3)[tri[:, i]] for i in range(3))
    # Colours: the picture's ear in the tone her close-up gives it; the back in shade; the front melts into the cheek's own colour.
    H, W = img.shape[:2]; S = 256; tone = np.array([.925, .845, .825]) if side < 0 else np.array([.945, .870, .850]); img = img * tone
    lip = np.stack([nd.map_coordinates(img[..., i], [v[-3], u[-3]], order=1, mode="nearest") for i in range(3)], -1); lip = np.stack([nd.gaussian_filter1d(lip[:, i], 3, mode="wrap") for i in range(3)], -1); sk = np.asarray(skin.convert("RGB"), np.float32); lon, lat = np.degrees(np.arctan2(e[:, 0], e[:, 2])), np.degrees(np.arcsin(e[:, 1]))
    own = np.stack([nd.map_coordinates(nd.gaussian_filter(sk[::4, ::4, i], 6), [(lat - TEX_LAT[0]) / (TEX_LAT[1] - TEX_LAT[0]) * (sk.shape[0] / 4 - 1), (lon - TEX_LON[0]) / (TEX_LON[1] - TEX_LON[0]) * (sk.shape[1] / 4 - 1)], order=1, mode="nearest") for i in range(3)], -1)
    lip = lip * back[0][:, None] + own * (1 - back[0])[:, None]; kk = np.linspace(0, 1, 96)[:, None, None]; b_ = back[0][None, :, None]; strip = lip[None] * (1 - smooth(.0, .9, kk)) + (own[None] * (1 - b_ * np.array([.30, .44, .43]))) * smooth(0, .9, kk); strip = strip * (1 - b_ * np.array([.10, .16, .16]) * smooth(0, .25, kk)); strip = np.stack([nd.zoom(strip[..., i], (1, S / w), order=1, grid_mode=True, mode="nearest") for i in range(3)], -1)
    # On the picture itself, the edge along her cheek takes the cheek's colour too.
    near = np.stack([nd.zoom(own[None, :, i], (1, 1), order=1) for i in range(3)], -1)[0]; yy, xx = np.mgrid[:H, :W]; lu, lv = px(line); cheek = back[0] < .3; dist = np.full((H, W), 1e9, np.float32); val = np.zeros((H, W, 3), np.float32)
    for i in np.flatnonzero(cheek)[::2]: d2 = (xx - lu[i]) ** 2 + (yy - lv[i]) ** 2; hit = d2 < dist; dist = np.where(hit, d2, dist); val[hit] = near[i]
    m_ = (smooth(8.5, .5, np.sqrt(dist) / ZOOM) * .95)[..., None]; img = img * (1 - m_) + np.stack([nd.gaussian_filter(val[..., i], 12) for i in range(3)], -1) * m_
    atlas = np.zeros((H + 104, max(W, S), 3), np.float32); atlas[:H, :W] = img; atlas[H:H + 104, :S] = np.concatenate([strip[:1].repeat(4, 0), strip, strip[-1:].repeat(4, 0)]); ah, aw = atlas.shape[:2]
    uv1 = np.stack([(u + .5) / aw, 1 - (v + .5) / ah], -1); gx = np.broadcast_to((np.arange(w) + .5) / w * S / aw, (m, w)); gy = np.broadcast_to((H + 4.5 + k[..., 0] * 95) / ah, (m, w)); uv2 = np.stack([gx, 1 - gy], -1)
    if side > 0: tri = tri[:, ::-1]
    return pts.reshape(-1, 3), tri, np.concatenate([uv1.reshape(-1, 2), uv2.reshape(-1, 2)]), Image.fromarray(atlas.clip(0, 255).astype(np.uint8))
