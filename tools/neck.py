"""Paints the skin of her neck and chest as one piece -> app/web/neck.webp: the close-up's own skin wherever it shows, carried on softly under the choker and the hair.
    python3 tools/neck.py app/web/neck.webp [LOOK.png]          her.js lays it on from the front, in the picture's own pixels."""
import sys, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
U, V, K = (320, 1000), (730, 1250), 2
from paint import blur, f32, fill, grow, size, smooth


photo = np.asarray(Image.open(Path(__file__).resolve().parent.parent / "references/face.webp").convert("RGB"), np.float32); H, W = photo.shape[:2]; vv, uu = np.mgrid[:H, :W]
lum = photo @ np.array([.3, .59, .11], np.float32); red = (photo[..., 0] - photo[..., 1:].mean(-1)) / np.maximum(photo[..., 0], 1)
pen = Image.new("L", (W, H)); ImageDraw.Draw(pen).polygon([(466, 862), (480, 872), (490, 890), (540, 905), (594, 911), (596, 908), (668, 908), (670, 911), (730, 903), (757, 890), (763, 864), (780, 872), (781, 948), (740, 968), (670, 982), (668, 986), (596, 986), (594, 982), (520, 975), (462, 956)], fill=255)
strap = grow(np.asarray(pen) > 127, 2)
jaw = np.interp(uu[0], (470, 479, 515, 566, 603, 630, 660, 701, 735, 758, 770), (760, 768, 802, 833, 844, 847, 844, 826, 799, 768, 758))[None]                 # the edge of her face over the neck
skin = (red > .05) & (red < .30) & (lum > np.where((uu > 480) & (uu < 757) & (vv < 1000), 88, 122)) & (vv > jaw + 5) & ~strap & (vv < 1262)
side = lambda a, n: (np.cumsum(np.pad(a, ((0, 0), (n + 1, n)), mode='edge'), 1)[:, 2 * n + 1:] - np.cumsum(np.pad(a, ((0, 0), (n + 1, n)), mode='edge'), 1)[:, :-2 * n - 1]) / (2 * n + 1)
thin = ((lum - side(lum, 6) < -1.7) | (red - side(red, 6) > .010)) & ((uu < 590) | (uu > 700)) & (vv > 985);      # hairs run down, collarbones run sideways
hair = (red > .33) & (lum < 200) & (vv > jaw + 5)
ok = skin & ~grow(hair, 3) & ~grow(thin & ~grow(strap, 7), 2); ok = grow(~grow(~ok, 3), 3) & ok
ok &= ~((uu < 474) & (vv < 1130)); ok &= ~((vv < 930) & ((uu < 490) | (uu > 746) | (red < .11) | (vv < jaw + 9))); ok &= ~((uu > 757) & (vv < 905)); ok &= ~((uu > 785) & (vv < 1045 + .42 * (uu - 880)))
ok &= ~((vv > 975) & (red < .105) & (lum < 192))
ok &= ~((uu < 512) & (vv > 955) & (vv < 1066)) & ~((uu < 492) & (vv > 1125)); _w = blur(ok.astype(np.float32), 24); _l = blur(ok * lum, 24) / np.maximum(_w, 1e-3); ok &= ~((vv > 985) & ((uu < 600) | (uu > 700)) & (lum < .945 * _l)); ok = grow(~grow(~ok, 2), 2) & ok       # greyish and dark spots: shade of the hair, not her skin
box = np.s_[V[0] - 20:V[1] + 40, U[0] - 60:U[1] + 60]; c, w = photo[box], ok[box].astype(np.float32); soft = blur(w, 1.2) * w
dark = c @ np.array([.3, .59, .11], np.float32); tone = np.array([232., 204, 197]); under = fill(c, w * smooth(150, 185, dark))                  # deep shade beside the braid is not carried on under it
near = fill(c, w); reach = np.maximum(smooth(.0, .22, blur(w, 34)), smooth(930, 890, vv[box]))[..., None]; filled = near * reach + under * (1 - reach); filled = blur(filled, 3.)
# Between chin and choker: one calm tone taken from the middle of her throat, a little deeper towards the jaw and the sides.
va, ua = vv[box].astype(float), uu[box].astype(float); good = (w > 0) & (ua > 505) & (ua < 735) & (va < 905) & (va > np.interp(ua, uu[0], jaw[0]) + 12); basis = lambda u_, v_: np.stack([np.ones_like(u_), u_, u_ ** 2, v_], -1); du, dv = ((ua - 620) / 130).clip(-1.05, 1.05), ((va - 880) / 40).clip(-1.6, .8)
B = basis(du[good], dv[good]); model = basis(du, dv) @ np.linalg.solve(B.T @ B + np.diag([0, 40., 120, 60]) * len(B) / 2000, B.T @ c[good]); mean = c[good].mean(0); model = np.clip(model, mean * .80, mean * 1.17); k_ = ((model[..., :1] - 157) / 65).clip(-.2, 1.1); model = model[..., :1] * np.concatenate([1 + 0 * k_, .72 + .10 * k_, .675 + .113 * k_], -1);      # shade on skin turns warmer, never grey
gw = blur(good.astype(np.float32), 20)[..., None]; model = model + blur((c - model) * good[..., None], 20) / (gw + .30)
print("throat", mean.round(), good.sum()); throat = smooth(958, 915, va)[..., None]; filled = filled * (1 - throat) + blur(model.astype(np.float32), 4.) * throat; w = np.where((va < 940) & ~good, 0, w)
keep = (np.where(vv[box] < 940, 0, smooth(.55, 1., blur(w, 3.))) * w)[..., None]; out = c * keep + filled * (1 - keep)
v_, u_ = vv[box].astype(float), uu[box].astype(float)
below = v_ - np.interp(u_, uu[0], jaw[0]); out = out * (1 - (.08 * smooth(60, 0, below) * (1 - .8 * smooth(95, 150, np.abs(u_ - 618))))[..., None] * np.array([.85, 1.08, 1.08]))          # her chin and jaw throw a soft shade
a = smooth(U[0], U[0] + 70, u_) * smooth(900, 845, u_) * smooth(V[1], V[1] - 40, v_) * smooth(V[0], V[0] + 48, v_)
cut = np.s_[20:-40, 60:-60]; w_, h_ = (U[1] - U[0]) * K, (V[1] - V[0]) * K; big = size(out[cut], w_, h_, Image.BICUBIC); al = size(a[cut][..., None], w_, h_)[..., 0]
g = np.random.default_rng(5); grain = sum(q * (lambda f: f / f.std())(blur(g.normal(size=(h_, w_)).astype(np.float32), r)) for r, q in ((.9, .6), (2.4, .4))); big = big * (1 + .0045 * grain)[..., None]
Image.fromarray(np.dstack([big, al * 255]).clip(0, 255).round().astype(np.uint8), "RGBA").save(sys.argv[1], quality=94, method=6, exact=True)
if len(sys.argv) > 2: Image.fromarray(np.concatenate([size(c[cut], w_, h_), big, size((c * w[..., None])[cut], w_, h_)], 1).clip(0, 255).astype(np.uint8)).save(sys.argv[2])
