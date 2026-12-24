"""Real surfaces for her body, made from CC0 scans (assets/materials) into app/web: bodyskin.webp, crease.webp, weave.webp, denim.webp.   materials.py [skin|crease|weave|denim ...]
skin: photographed arms and hands as differences from their own average (red: lightness, green: redness, blue: height), so her own skin colour stays.
crease: how a thin sheet of cotton really creases when it is squeezed (Foeppl - von Karman plate on a soft base). red, green: slope; blue: height. weave: poplin threads."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import fft, ndimage as nd
ROOT = Path(__file__).resolve().parents[2]; SRC, OUT = ROOT / "assets/materials", ROOT / "app/web"
save = lambda name, a, q=90: Image.fromarray(np.clip(np.stack(a, -1) * 255 + .5, 0, 255).astype(np.uint8)).save(OUT / name, quality=min(q, 100), lossless=q > 100, method=6)
load = lambda name: np.asarray(Image.open(SRC / name).convert("RGB"), float) / 255


def skin():
    c = load("arms-skin.png"); m = np.asarray(Image.open(SRC / "arms-mask.png"), float) / 255 > .5
    for _ in range(2): m = nd.binary_erosion(m)                                                       # the outermost pixels are half background
    i = nd.distance_transform_edt(~m, return_distances=False, return_indices=True); c = c[i[0], i[1]]; hand = np.zeros(m.shape); hand[1500:] = 1
    def mean(x, s): w = nd.gaussian_filter(m * 1., s); return nd.gaussian_filter(x * m, s) / np.maximum(w, 1e-4)
    light = np.log(np.maximum(c @ [.3, .59, .11], .05)); red = np.log(np.maximum(c[..., 0], .05) / np.maximum(c[..., 1:].mean(-1), .05)); out = []
    for x, k in ((light, .62), (red, .75)):
        d = np.where(hand > 0, x - mean(x, 60) * .75 - x[1500:][m[1500:]].mean() * .25, x - mean(x, 45)); out.append(np.tanh(d * k / .22) * .22)      # nothing very dark or bright: young, even skin
    fine = nd.gaussian_filter(light, .7) - nd.gaussian_filter(light, 7); fine = np.tanh(fine / .10) * .10
    save("bodyskin.webp", [.5 + out[0] * 2, .5 + out[1] * 2, .5 + fine * 4.5], 93); print("skin", [round(float(x[m].std()), 4) for x in (*out, fine)])


def sheet(n=256, B=1.1e-6, wave=.17, squeeze=(.034, .016), steps=2600, seed=3):
    """A periodic thin sheet, squeezed by these shares in x and y, slides downhill in energy until it rests in folds."""
    k = 2 * np.pi * np.fft.fftfreq(n, 1 / n); kx, ky = np.meshgrid(2 * np.pi * np.fft.rfftfreq(n, 1 / n), k); k2 = kx ** 2 + ky ** 2; K = B * (2 * np.pi / wave) ** 4; hold = B * k2 ** 2 + K; ik4 = 1 / np.where(k2 > 0, k2 ** 2, 1); ik4[0, 0] = 0; keep = (np.abs(kx) < k.max() * .66) & (np.abs(ky) < k.max() * .66)
    f, g = lambda a: fft.rfft2(a, workers=4), lambda a: fft.irfft2(a, s=(n, n), workers=4); rng = np.random.default_rng(seed); W = f(nd.gaussian_filter(rng.normal(size=(n, n)), 4, mode="wrap") * .01); dt = .6
    for s in range(steps):
        a, b, c = g(-kx ** 2 * W), g(-ky ** 2 * W), g(-kx * ky * W); wx, wy = g(1j * kx * W), g(1j * ky * W); P = -ik4 * f(a * b - c * c); grow = min(1, s / (steps * .6)); ex, ey = (-squeeze[0] * grow + (wx ** 2).mean() / 2, -squeeze[1] * grow + (wy ** 2).mean() / 2); nx, ny = ex + .3 * ey, ey + .3 * ex
        F = f((g(-ky ** 2 * P) + nx) * a + (g(-kx ** 2 * P) + ny) * b - 2 * g(-kx * ky * P) * c); stab = .035 * k2; W = (W + dt * (F * keep + stab * W)) / (1 + dt * (hold + stab))
        if not np.isfinite(W[1, 1]): raise SystemExit("the sheet blew up")
    w = g(W); return w - w.mean(), W


def crease():
    size = 512; hs = []
    for seed, wave, sq in ((3, .23, (.040, .014)), (8, .085, (.020, .014))):
        w, W = sheet(wave=wave, squeeze=sq, seed=seed, B=1.1e-6 if wave > .1 else 1.2e-7); big = np.zeros((size, size // 2 + 1), complex); n = 256; big[:n // 2, :n // 2] = W[:n // 2, :n // 2]; big[-n // 2 + 1:, :n // 2] = W[-n // 2 + 1:, :n // 2]; h = np.fft.irfft2(big, s=(size, size)); hs.append(h / h.std()); print("sheet", wave, "height", round(float(w.std()), 4))
    out = hs[0] * .0125 + hs[1] * .0022; gx, gy = np.roll(out, -1, 1) - np.roll(out, 1, 1), np.roll(out, -1, 0) - np.roll(out, 1, 0); gx, gy = gx * size / 2, gy * size / 2; print("slopes", gx.std(), gy.std()); deep = out - nd.gaussian_filter(out, 40, mode="wrap")
    save("crease.webp", [.5 + np.tanh(gx * .9) * .5, .5 + np.tanh(gy * .9) * .5, .5 + np.tanh(deep / deep.std() * .5) * .5], 101)


def weave():
    n = load("stretch_poplin_nor_gl_2k.jpg")[:1024, :1024]; d = load("stretch_poplin_diff_2k.jpg")[:1024, :1024] @ [.3, .59, .11]; d = d / nd.gaussian_filter(d, 40)
    ramp = np.clip(np.minimum(np.arange(1024), np.arange(1024)[::-1]) / 60, 0, 1); a = np.minimum.outer(ramp, ramp)[..., None]; x = np.concatenate([n[..., :2] - n[..., :2].mean((0, 1)), (d - 1)[..., None]], -1); x = x * a + np.roll(x, (512, 512), (0, 1)) * (1 - a); x /= np.sqrt(a ** 2 + (1 - a) ** 2)
    save("weave.webp", [.5 + x[..., 0] * 1.6, .5 + x[..., 1] * 1.6, .5 + x[..., 2] * 2.2], 90)


def denim():
    """Her jeans: seams, buttons and rips from the painted charts, the cloth itself from photographed denim, coloured the way real denim fades: worn threads turn white, not light blue."""
    import shorts; h = 1024; charts = shorts.paint(h); photo = nd.zoom(load("denim_fabric_04_diff_2k.jpg") @ [.3, .59, .11], (1590 / 2021, 1400 / 2048), order=1); photo = photo / nd.gaussian_filter(photo, 70); lin = lambda x: (x / 255) ** 2.2
    stops = np.array([0, .30, .62, 1., 1.35, 1.8, 2.6]); ramp = np.array([[22, 31, 50], [44, 62, 95], [78, 106, 146], [118, 148, 184], [160, 183, 208], [203, 215, 226], [236, 238, 238]], float); crease_ = np.asarray(Image.open(OUT / "crease.webp").convert("RGB").resize((1024, 1024), Image.BICUBIC), float)[..., 2] / 255 - .5; out = []
    for n, c in enumerate(charts):
        c = np.asarray(c, float); r, g, b = np.moveaxis(c, -1, 0); Y = np.arange(h) / h
        if n == 0: k = np.clip((.40 - (np.arange(h) + .5) / h) / .03, 0, 1)[None, :, None] * np.clip((.55 - Y) / .05, 0, 1)[:, None, None]; c = c * (1 - k) + c[:, ::-1] * k; r, g, b = np.moveaxis(c, -1, 0)      # on this side lay her braid
        l = c @ [.3, .59, .11]; warm = nd.gaussian_filter(((r - b) > 6) * 1., 1.0); hair = nd.binary_dilation(nd.binary_opening((r - g > 45) & (r - b > 12), iterations=2), iterations=14) if n else np.zeros(l.shape, bool); lace = np.arange(h)[:, None] < (62 if n == 0 else 70); bad = hair | lace
        i = nd.distance_transform_edt(~(~bad), return_distances=False, return_indices=True); w = nd.gaussian_filter((~bad) * 1., 14); fill = nd.gaussian_filter(np.where(bad, 0, l), 14) / np.maximum(w, 1e-3); l = np.where(nd.gaussian_filter(bad * 1., 3) > .02, np.where(w > .02, fill, l[i[0], i[1]]), l); warm = np.where(nd.binary_dilation(bad, iterations=4), 0, warm)
        plain = np.median(l[int(h * .3):int(h * .6), int(h * .55):int(h * .72)]); v = lin(l) / lin(plain); low = nd.gaussian_filter(v, 30); edge = v / low; v = low ** .55 * np.where(edge > 1, edge ** .85, edge ** 1.05); tile = np.tile(photo, (1, 1))[(37 * n):(37 * n) + h, (180 * n):(180 * n) + h] ** 1.55; rough = nd.gaussian_filter(np.random.default_rng(n).normal(size=(h, h)), (60, 9)); rough /= rough.std()
        rip = (warm > .5) & (l > 175); v = v * np.where(rip, 1, tile * (1 + .035 * rough)) * (1 + .16 * np.roll(crease_, 300 * n, 1) * np.clip(1.2 - Y, .4, 1)[:, None]); v = v / np.median(v[int(h * .3):int(h * .6)]) * .92; blue = np.stack([np.interp(v, stops, lin(ramp[:, k])) for k in range(3)], -1); thread = lin(c * [.90, .90, .92]) * np.where(rip, 1, tile ** .5)[..., None]
        m = np.clip(warm * 1.5 - .2, 0, 1)[..., None]; out.append(np.clip(blue * (1 - m) + thread * m, 0, 1) ** (1 / 2.2))
    save("denim.webp", list(np.moveaxis(np.concatenate(out, 1), -1, 0)), 93)


if __name__ == "__main__":
    for k in sys.argv[1:] or ("skin", "crease", "weave", "denim"): globals()[k]()
