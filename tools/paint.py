"""Small painting helpers shared by neck.py and skin.py (numpy and Pillow only, so they run on the laptop)."""
import numpy as np
from PIL import Image, ImageFilter
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
f32 = lambda a: Image.fromarray(np.asarray(a, np.float32))
grow = lambda m, n: np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * n + 1))) > 127


def blur(a, r):
    a = np.asarray(a, np.float32); n = max(1, int(r * 3 + .5)); w = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2); w /= w.sum()
    for ax in (0, 1):
        p = np.pad(a, [(n, n) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge"); m = a.shape[ax]; a = sum(np.take(p, range(i, i + m), ax) * np.float32(q) for i, q in enumerate(w))
    return a


def size(a, w, h, how=Image.BILINEAR): return np.stack([np.asarray(f32(a[..., i]).resize((w, h), how)) for i in range(a.shape[2])], -1)


def fill(c, w, flat=3):
    """Skin carried on under what hides it; sideways first, because collarbones and shoulders run sideways."""
    H_, W_ = w.shape; c, w = size(c * w[..., None], W_ // flat, H_), size(w[..., None], W_ // flat, H_)[..., 0]; stack = [(c, w)]
    while min(w.shape) > 3: h_, w_ = (w.shape[0] + 1) // 2, (w.shape[1] + 1) // 2; c, w = size(c, w_, h_, Image.BOX), size(w[..., None], w_, h_, Image.BOX)[..., 0]; stack.append((c, w))
    out = stack[-1][0] / np.maximum(stack[-1][1], 1e-6)[..., None]
    for c, w in stack[-2::-1]: up = size(out, w.shape[1], w.shape[0]); k = np.clip(w * 4, 0, 1)[..., None]; out = c / np.maximum(w, 1e-6)[..., None] * k + up * (1 - k)
    return size(out, W_, H_)
