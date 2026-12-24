"""Her four full-length pictures as outlines in face space (x to the viewer's right, y up, one unit = 41 cm), measured from the eyes."""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as nd
REF = Path(__file__).resolve().parents[2] / "references"
EYE_Y, EYES_APART, MID = .1090, .1525, .0138


def load(name):
    rgb = np.asarray(Image.open(REF / name).convert("RGB"), np.float32); h, w = rgb.shape[:2]
    edge = np.concatenate([rgb[: h // 8, :12].reshape(-1, 3), rgb[: h // 8, -12:].reshape(-1, 3)]); bg = np.median(edge, 0)
    return rgb, bg


def iris(rgb, box):
    """Middle of a yellow iris inside a box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box; c = rgb[y0:y1, x0:x1]; m = (c[..., 0] - c[..., 2] > 70) & (c[..., 1] - c[..., 2] > 35)
    y, x = np.nonzero(m); return x.mean() + x0, y.mean() + y0


def frame(name):
    """(picture, function pixel -> unit x, y, pixels per unit). Front pictures only."""
    rgb, _ = load(name); w = rgb.shape[1]
    a, b = {"front.webp": ((405, 105, 465, 150), (480, 105, 540, 150)), "half-body.webp": ((440, 255, 560, 320), (580, 255, 700, 320))}[name]
    (ax, ay), (bx, by) = iris(rgb, a), iris(rgb, b); s = np.hypot(bx - ax, by - ay) / EYES_APART
    return rgb, (lambda x, y: ((np.asarray(x) - (ax + bx) / 2) / s + MID, EYE_Y - (np.asarray(y) - (ay + by) / 2) / s)), s


def outline(rgb, bg, limit=14):
    """Everything that isn't the plain grey backdrop. The backdrop has a soft gradient, so it is compared with its own row."""
    d = np.abs(rgb - nd.uniform_filter1d(np.median(np.concatenate([rgb[:, :10], rgb[:, -10:]], 1), 1), 41, axis=0)[:, None]).max(2)
    m = nd.binary_fill_holes(nd.binary_opening(d > limit, iterations=1)); lab, n = nd.label(m); return lab == 1 + np.argmax(nd.sum(m, lab, range(1, n + 1)))
