"""Paints her shut eyes over a picture of her bare face -> app/web/lids.webp. Her shut lids with their lashes; made after skin.webp.
    python3 tools/check_live.py models/NAME.glb OUT 2624 '^(?!skin$|eye)' bare ; python3 tools/lids.py OUT-0.png app/web/lids.webp
Numbers are in pixels of the reference picture, counted from the middle of the lens (right, down), the same space her.js uses."""
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFilter
A0, A1, B0, B1, K = -200, 248, -252, -92, 4                                   # the part of her face that is painted, and how finely
F, D = 4057.8, 2.8356
LOW = np.array([.1005, .0968, .0947, .0934, .0929, .0923, .0925, .0927, .0930, .0935, .0940, .0945, .0949, .0969, .0962, .0956, .0953, .0949, .0945, .0944, .0949, .0952, .0959, .0972, .0988, .1033]).reshape(2, 13) - .0012
EYES = ((-.0943, -.0288, -.0625, .1085), (.0579, .1227, .0900, .1095))
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
W, H = (A1 - A0) * K, (B1 - B0) * K
shown = lambda X, Y: ((920 + np.asarray(X, float) / 2) / 2 - 656, (880 + np.asarray(Y, float) / 2) / 2 - 692.736)      # from a close-up print of the bare face, where the brows were traced


def soft(x, r):
    n = max(1, int(r * 3)); w = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2); w /= w.sum()
    y = np.pad(x, n, mode="edge"); f = lambda v, ax: np.apply_along_axis(lambda q: np.convolve(q, w, "valid"), ax, v)
    return f(f(y, 0), 1)


def fill(img, hole, rounds=5000):
    """Skin grown into the hole from all around it, smoothly."""
    out = img.copy(); known = ~hole; m = hole[..., None]
    out[hole] = img[known].mean(0)
    for _ in range(rounds):
        p = np.pad(out, ((1, 1), (1, 1), (0, 0)), mode="edge"); out = np.where(m, (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4, img)
    return out


def big(x):
    return np.stack([np.asarray(Image.fromarray(x[..., i].astype(np.float32)).resize((W, H), Image.BICUBIC)) for i in range(x.shape[-1])], -1)


face = Image.open(sys.argv[1]).convert("RGBA"); n = face.width; z = n / 1312; px = np.asarray(face).copy()
for row in range(int((B0 + 680) * z), int((B1 + 705) * z)):                  # beside her face: carry the skin's edge on outwards, so no backdrop seeps in
    ok = np.flatnonzero(px[row, :, 3] > 250); px[row, :ok[0] + 14] = px[row, ok[0] + 14]; px[row, ok[-1] - 13:] = px[row, ok[-1] - 14]
face = Image.fromarray(px).convert("RGB")
box = [(A0 + 656) * z, (B0 + 692.736) * z, (A1 + 656) * z, (B1 + 692.736) * z]
base = np.asarray(face.transform((W, H), Image.EXTENT, box, Image.BICUBIC), float)
small = np.asarray(face.transform((W // K, H // K), Image.EXTENT, box, Image.BICUBIC).filter(ImageFilter.GaussianBlur(1)), float)
a, b = np.meshgrid(A0 + (np.arange(W) + .5) / K, B0 + (np.arange(H) + .5) / K); a_, b_ = a[K // 2::K, K // 2::K], b[K // 2::K, K // 2::K]
g = np.random.default_rng(3)
grain = sum(w * (lambda f: f / f.std())(soft(g.normal(size=(H, W)), r)) for r, w in ((1.2, .55), (3.2, .45)))

brow = [shown((-20, 80, 300, 500, 690), (166, 161, 152, 172, 196)), shown((1130, 1190, 1300, 1450, 1800), (192, 180, 158, 139, 146))]       # just under each brow
col = np.zeros((H, W, 3)); alpha = np.zeros((H, W)); canvas = Image.new("L", (W * 2, H * 2)); pen = ImageDraw.Draw(canvas); shade = np.zeros((H, W))
for e, (x0, x1, ex, ey) in enumerate(EYES):
    out = -1 if e == 0 else 1; x = np.linspace(x0, x1, 13); y = LOW[e]
    zz = .1535 + np.sqrt(np.clip(.0484 ** 2 - (x - ex) ** 2 - (y - ey) ** 2, 0, None)); u, v = x * F / (D - zz), -y * F / (D - zz)
    v = np.convolve(np.pad(v, 2, mode="edge"), [.1, .2, .4, .2, .1], "valid")
    if out < 0: v[0] = v[1] - 2.4; v[-1] = v[-2]
    else: v[-1] = v[-2] - 2.4
    lo, hi = u[0], u[-1]; fine = np.linspace(lo, hi, 200); curve = np.polyval(np.polyfit(u, v, 5), fine)
    end, start = (fine[0], fine[-1]) if out < 0 else (fine[-1], fine[0])
    seam = lambda q: np.interp(q, fine, curve) - np.clip((q - end) * out, 0, None) * .22                # the lid line, going on a little past the outer corner
    s = lambda q: (q - start) / (end - start)                                                          # 0 inner corner .. 1 outer corner
    top = lambda q: np.interp(q, *brow[e])
    # New lid skin: from under the brow down to the lid line, and past the corner where the open eye's lashes reached.
    def region(q, r, m):
        k = s(q); side = np.minimum((k + .10) * 100, (1.42 - k) * 100)
        under = seam(q) + 9 * smooth(1.0, 1.10, k)
        return np.minimum(np.minimum(r - top(q), under - r), side) + m
    hole = region(a_, b_, 1.5) > 0; k_, h_ = s(a_), seam(a_) - b_                                      # h: height above the lid line
    seed = small.copy(); lid = np.array([206., 141, 147]); mid = (np.abs(h_ - 9) < 5) & (k_ > .12) & (k_ < .90)
    seed[mid] = lid; keep = hole & ~mid
    rim = hole & (h_ < 1.5) & (k_ > -.02) & (k_ < 1.02); seed[rim] = np.array([176., 100, 108]); keep &= ~rim
    skin = big(fill(seed, keep)); skin = np.stack([soft(skin[..., i], 7) for i in range(3)], -1)
    k, h = s(a), seam(a) - b; arch = np.clip(1 - (2 * k - 1) ** 2, 0, 1)
    fold = 11.5 + 11 * arch ** .8 - 3 * k                                                              # where the lid folds when it opens
    light = 1 + .055 * np.exp(-((h - 10) / 7) ** 2 - ((k - .46) / .30) ** 2)                            # the round of the eye underneath
    light -= .085 * np.exp(-((h - fold) / (1.3 + .5 * k)) ** 2) * smooth(-.02, .16, k) * smooth(1.10, .80, k) + .055 * np.exp(-((h - fold - 2.5) / 5) ** 2) * smooth(0, .25, k) * smooth(1.15, .8, k)
    light += .030 * np.exp(-((h - fold + 3.4) / 1.8) ** 2) * smooth(.05, .3, k) * smooth(1, .75, k)
    light -= .17 * np.exp(-np.clip(h, 0, None) / 2.6) * smooth(-.04, .10, k) * smooth(1.2, .95, k)      # darker towards the lashes
    light += grain * .0085
    skin = skin * light[..., None] ** np.array([1, 1.35, 1.25])
    m = smooth(0, 7, region(a, b, 0) + 7 * smooth(8, 1, h) * smooth(1.16, 1.0, k) * smooth(-.08, .02, k)) * np.maximum(smooth(-1.2, .2, h), smooth(1.0, 1.16, k)); col = np.where((m > 0)[..., None], skin, col); alpha = np.maximum(alpha, m)
    # The lash line, thicker outwards, and the lashes lying on her cheek.
    t = np.linspace(-.01, 1.075, 160); q = start + t * (end - start); r = seam(q); thick = (.45 + 1.25 * smooth(.05, .75, t)) * smooth(-.02, .10, t) * smooth(1.085, .98, t)
    P = lambda i, j: ((np.asarray(i) - A0) * K * 2, (np.asarray(j) - B0) * K * 2)
    edge_ = np.concatenate([np.stack(P(q, r - thick), -1), np.stack(P(q, r + thick * .8), -1)[::-1]]); pen.polygon([tuple(c) for c in edge_], fill=235)
    for layer, count, long_ in ((0, 46, .72), (1, 60, 1.)):
        t = np.linspace(.07, 1.03, count) + g.normal(0, .005, count)
        for i, c in enumerate(t):
            size = (6.0 + 13.5 * smooth(.05, .85, c)) * long_ * g.uniform(.82, 1.12) * (1 - .22 * smooth(.95, 1.03, c))
            lean = np.interp(c, (0, .25, .55, .8, 1.03), (-.10, .12, .48, .80, 1.18)) + g.normal(0, .055) + .10 * np.sin(i * 2.1)      # 0 straight down, more: outwards
            bend_ = np.interp(c, (0, .5, 1), (.25, .50, .62)) * g.uniform(.8, 1.2); w = np.linspace(0, 1, 14); ang = lean + bend_ * w ** 1.3
            step = size / 13; px = start + c * (end - start) + out * np.r_[0, np.cumsum(np.sin(ang[:-1]) * step)]; py = seam(px[:1])[0] + np.r_[0, np.cumsum(np.cos(ang[:-1]) * step)]
            fat = (.52 + .26 * smooth(.2, .8, c)) * (1 - w ** 1.5) * g.uniform(.8, 1.1) + .05; dx, dy = np.gradient(px), np.gradient(py); l = np.hypot(dx, dy); nx, ny = -dy / l * fat, dx / l * fat
            pen.polygon([tuple(c_) for c_ in np.concatenate([np.stack(P(px + nx, py + ny), -1), np.stack(P(px - nx, py - ny), -1)[::-1]])], fill=int(g.uniform(205, 240)))
    shade = np.maximum(shade, .30 * np.exp(-((h + 5) / 5.5) ** 2) * smooth(.05, .5, k) * smooth(1.2, .95, k))
lash = np.asarray(canvas.resize((W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(.7)), float) / 255


def over(col, alpha, c, a2):
    a3 = a2 + alpha * (1 - a2); return np.where(a3[..., None] > 1e-4, (np.asarray(c, float) * a2[..., None] + col * (alpha * (1 - a2))[..., None]) / np.maximum(a3, 1e-4)[..., None], col), a3


col = np.where(alpha[..., None] > 0, col, np.array([60., 26, 34])); below = shade * (1 - alpha)
col, alpha = over(col, alpha, [128, 62, 72], below); col, alpha = over(col, alpha, [44, 18, 25], np.clip(lash, 0, 1) * .96)

sheet = np.dstack([col, alpha * 255]).clip(0, 255); fade = np.minimum(np.minimum(a - A0, A1 - a), np.minimum(b - B0, B1 - b)); sheet[..., 3] *= smooth(0, 4, fade)
Image.fromarray(sheet.round().astype(np.uint8), "RGBA").save(sys.argv[2], quality=93, method=6, exact=True)
if len(sys.argv) > 3: half = sheet[..., 3:] / 255; Image.fromarray((base * (1 - half) + sheet[..., :3] * half).clip(0, 255).astype(np.uint8)).save(sys.argv[3])      # a flat look
