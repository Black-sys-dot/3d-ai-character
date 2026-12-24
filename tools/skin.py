"""Paints the skin of her face as one clean piece -> app/web/skin.webp: the close-up's own pixels wherever they show skin, without its compression blocks,
carried on softly behind the hair, with crisp lips, nostrils and lashes and finely drawn eyebrows.
    python3 tools/check_live.py models/NAME.glb OUT 2624 '^(?!skin$|eye)' still ; python3 tools/skin.py OUT-0.png app/web/skin.webp [LOOK.png]
The render must be made without skin.webp's own layer (that is what 'still' does). Positions are pixels of the reference picture, from the middle of the lens, as in lids.py."""
import sys, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
from paint import blur, fill, size, smooth
A0, A1, B0, B1, K = -232, 236, -264, 208, 3; W, H = (A1 - A0) * K, (B1 - B0) * K
crop = lambda x, y: (np.asarray(x, float) / 2 - 226, np.asarray(y, float) / 2 - 242.7)                    # from the double-size print the outline was traced on
px = lambda a_, b_: [((q - A0) * K, (r - B0) * K) for q, r in zip(a_, b_)]
photo = Image.open(Path(__file__).resolve().parent.parent / "references/face.webp").convert("RGB"); render = Image.open(sys.argv[1]).convert("RGBA"); z = render.width / 1312
C = np.asarray(photo.transform((W, H), Image.EXTENT, (A0 + 599.5, B0 + 660.5, A1 + 599.5, B1 + 660.5), Image.BICUBIC), np.float32)
R = np.asarray(render.transform((W, H), Image.EXTENT, [(q + o) * z for q, o in ((A0, 656), (B0, 692.736), (A1, 656), (B1, 692.736))], Image.BICUBIC), np.float32); solid = R[..., 3] > 250; R = R[..., :3]
a, b = np.meshgrid(A0 + (np.arange(W) + .5) / K, B0 + (np.arange(H) + .5) / K); L = np.array([.3, .59, .11], np.float32); g = np.random.default_rng(8)


def inside(points, inset=0, soft=0):
    m = Image.new("L", (W, H)); ImageDraw.Draw(m).polygon(px(*crop(*np.array(points, float).T)), fill=255)
    if inset: m = m.filter(ImageFilter.MinFilter(2 * (inset * K // 2) + 1)).filter(ImageFilter.MinFilter(2 * (inset * K - inset * K // 2) + 1))
    m = np.asarray(m, np.float32) / 255; return blur(m, soft * K) if soft else m


def calm(img, r, eps):
    """Smooths what is almost even (compression blocks, blotches) and leaves every real edge alone."""
    q = img @ L; m, s = blur(q, r), blur(q * q, r); var = np.maximum(s - m * m, 0); k = var / (var + eps ** 2); mean = blur(img, r); return mean + (img - mean) * blur(k, r)[..., None]


# Where the close-up shows her bare face: between the locks, below the fringe, down to the edge of her jaw.
FACE = [(92, 60), (94, 300), (102, 440), (128, 545), (165, 630), (215, 692), (300, 768), (395, 832), (440, 850), (490, 857), (545, 850), (600, 833), (700, 768), (775, 700), (836, 600), (870, 520), (884, 440), (881, 60)]
sharp = calm(C, 3.2 * K, 3.4); edge = smooth(3, 13, np.sqrt(np.maximum(blur((C @ L) ** 2, 1.6 * K) - blur(C @ L, 1.6 * K) ** 2, 0)))[..., None]; sharp = sharp + (.85 * (C - blur(C, .9 * K)) + .35 * (C - blur(C, 2.2 * K))) * edge
R = np.where(blur(solid.astype(np.float32), 2 * K)[..., None] > .995, R, blur(fill(R, (blur(solid.astype(np.float32), 2 * K) > .995).astype(np.float32), 1), 2 * K))     # past the edge of the render
# Faint square marks under the brows, and the ends of the fringe the picture left above her lashes: calm skin instead. Real lashes stay.
shown = lambda X, Y: ((920 + np.asarray(X, float) / 2) / 2 - 656, (880 + np.asarray(Y, float) / 2) / 2 - 692.736); feather = np.zeros((H, W))
MARKS = [(shown(x, t)[0], shown(x, t)[1], shown(x, l)[1]) for x, t, l in (((140, 200, 320, 460, 480), (156, 153, 152, 168, 176), (236, 238, 212, 218, 225)), ((1310, 1330, 1450, 1600, 1625), (156, 150, 138, 140, 143), (215, 212, 203, 222, 232)), ((690, 720, 900, 1080, 1140), (205, 112, 112, 112, 200), (252, 262, 264, 262, 252)), ((590, 640, 700), (200, 200, 205), (285, 285, 262)), ((1130, 1170, 1210), (204, 190, 184), (262, 258, 235)))]
MARKS += [((-84, -70, -57.5, -42), (-203, -202, -201, -196), (-190, -185, -176, -163)), ((100, 114, 127, 139), (-207, -207, -207, -206), (-186.5, -191, -194.5, -196)), ((80, 86, 94), (-202, -203, -200), (-184, -183, -186)), ((181, 190, 228, 236), (-250, -250, -250, -250), (-198, -195, -192, -192)), ((-232, -224, -186, -177), (-250, -250, -250, -250), (-192, -192, -195, -198))]
for x_, t_, l_ in MARKS: feather = np.maximum(feather, np.minimum(np.minimum(b - np.interp(a, x_, t_), np.interp(a, x_, l_) - b), np.minimum(a - x_[0], x_[-1] - a)))
even = blur(fill(R, (feather <= 0).astype(np.float32), 1), 2 * K); lash = smooth(34, 60, even @ L - R @ L) * (1 - np.exp(-(((a - 30.6) / 4) ** 2 + ((b + 194.6) / 5) ** 2) ** 2)); m = (smooth(0, 5, feather) * (1 - lash))[..., None]; R = R * (1 - m) + even * m
wide = blur(R, 6 * K); line = blur(smooth(6, 13, np.abs(R @ L - blur(R, 2.5 * K) @ L)), 1.6 * K); soft_ = smooth(-252, -242, b) * smooth(-178, -188, b) * (1 - smooth(.05, .30, line)); calm_ = smooth(-250, -240, b) * smooth(-176, -186, b); R = R * (1 - soft_[..., None]) + wide * soft_[..., None]; R = R * (1 - calm_[..., None]) + np.minimum(R, wide * 1.01) * calm_[..., None]      # no patch keeps an edge; lashes and the fold of the lid stay
base = calm(R, 3.2 * K, 3.0)
clean = inside(FACE, 9) * (b > -186); beyond = fill(base * 0 + sharp, clean.astype(np.float32), 1); beyond = blur(beyond, 5 * K)               # skin carried on behind the hair
low = smooth(-187, -178, b); near = inside(FACE, 9, 3.2); eye_side = smooth(-150, -166, b) * smooth(-206, -196, b) * smooth(180, 189, np.abs(a - 3))                                    # beside the outer lashes nothing is painted over
out = base * (1 - low[..., None]) + (sharp * near[..., None] + beyond * (1 - near[..., None])) * low[..., None]
# Eyebrows: calm skin first, then a soft shade and single hairs over it.
BROWS = [([(412, 62, 7), (375, 52, 12), (320, 43, 13), (250, 36, 12), (175, 38, 8), (112, 54, 2.5)], -1), ([(592, 62, 7), (628, 52, 12), (685, 42, 13), (755, 33, 12), (830, 35, 8), (892, 50, 2.5)], 1)]
hole = np.zeros((H, W), np.float32); shade = np.zeros((H, W), np.float32); canvas = Image.new("L", (W * 2, H * 2)); pen = ImageDraw.Draw(canvas)
for way, out_ in BROWS:
    way = np.array(way, float); t = np.linspace(0, 1, len(way)); tt = np.linspace(0, 1, 160); X, Y = crop(*[np.interp(tt, t, way[:, i]) for i in (0, 1)]); X, Y = (np.convolve(np.pad(q, 12, mode="reflect", reflect_type="odd"), np.ones(25) / 25, "valid") for q in (X, Y)); half = np.interp(tt, t, way[:, 2]) / 2
    o = np.argsort(X); mid, wide = np.interp(a, X[o], Y[o]), np.interp(a, X[o], half[o]); ends = smooth(X.min() - 9, X.min() + 4, a) * smooth(X.max() + 9, X.max() - 4, a); d = np.abs(b - mid); far = smooth(X.min() - 44, X.min() - 34, a) * smooth(X.max() + 44, X.max() + 34, a)
    hole = np.maximum(hole, ((d < wide + 13) & (far > 0) & (b < -201)).astype(np.float32)); shade = np.maximum(shade, smooth(1.25, .15, (d / np.maximum(wide, .5))) * ends * np.interp(a, X[o], np.interp(tt, (0, .16, .5, 1), (.35, .8, 1, .7))[o]))
    for i in range(520):
        s = g.uniform(0, 1); j = int(s * 159); h_ = half[j]; side = g.uniform(-1, 1) * (1 - .25 * s); x0, y0 = X[j] + g.normal(0, .5), Y[j] + side * h_; long = g.uniform(5, 9.5) * np.interp(s, (0, .3, 1), (.75, 1, .75)); up = np.interp(s, (0, .12, .35, .7, 1), (1.25, .85, .42, .12, -.10)) + (side > .2) * .22 - (side < -.3) * .30 + g.normal(0, .10)
        k = np.linspace(0, 1, 7); ang = up * (1 - .45 * k); x_ = x0 + out_ * np.r_[0, np.cumsum(np.cos(ang[:-1]))] * long / 6; y_ = y0 - np.r_[0, np.cumsum(np.sin(ang[:-1]))] * long / 6; fat = g.uniform(.20, .38) * (1 - k ** 2) + .04
        pen.polygon([((q - A0) * K * 2, (r - B0) * K * 2) for q, r in list(zip(x_, y_ - fat)) + list(zip(x_, y_ + fat))[::-1]], fill=int(g.uniform(95, 190)))
hairs = blur(np.asarray(canvas.resize((W, H), Image.LANCZOS), np.float32) / 255, .5)
bare = np.where(hole > 0, 0, 1).astype(np.float32); bare = np.where(blur(bare, 2) > .98, 1, 0).astype(np.float32); under = blur(fill(out, bare, 1), 3 * K); m = blur(1 - bare, 1.5 * K)[..., None]; m = np.clip(m * 1.15, 0, 1); out = out * (1 - m) + under * m
ink = np.array([112, 66, 64], np.float32); k = (.42 * blur(shade, 1.6 * K))[..., None]; out = out * (1 - k) + ink * k; k = (hairs * .90)[..., None]; out = out * (1 - k) + ink * .88 * k
# Skin is never perfectly even: fine pores, most on nose and cheeks, none on lips and lids.
noise = sum(q * (lambda f: f / f.std())(blur(g.normal(size=(H, W)).astype(np.float32), r)) for r, q in ((.7, .55), (1.6, .45), (4.5, .30))); red = (out[..., 0] - out[..., 1:].mean(-1)) / np.maximum(out[..., 0], 1); skin_ = smooth(.32, .24, red) * (1 - edge[..., 0])
out = out * (1 + .0075 * noise * skin_)[..., None]
alpha = smooth(A0, A0 + 12, a) * smooth(A1, A1 - 12, a) * smooth(B0, B0 + 16, b) * smooth(B1, B1 - 6, b) * (1 - eye_side)
Image.fromarray(np.dstack([out, alpha * 255]).clip(0, 255).round().astype(np.uint8), "RGBA").save(sys.argv[2], quality=93, method=6, exact=True)
if len(sys.argv) > 3: Image.fromarray(np.concatenate([C, out], 1).clip(0, 255).astype(np.uint8)).save(sys.argv[3])
