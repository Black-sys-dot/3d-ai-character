"""One-time measuring of the generated bust, kept in build/: every surface along the picture camera's rays
(cam.npz). Needs embreex."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.dont_write_bytecode = True
import clean_head as h

ROOT = Path(__file__).resolve().parent.parent; CACHE = ROOT / "build"; NAME = "head-42@20"
_s = (ROOT / "tools/refine_head.py").read_text(); _a = _s.index("def load(name)"); ns = {}; exec(_s[_a:_s.index("@app.function", _a)].replace("/vol/out/", str(ROOT / "models/raw") + "/"), ns)


def camera(m, uv, tex):
    vv, uu = np.mgrid[0:1400:2, -100:1300:2]; d = np.stack([(uu - h.U0) / h.F, -(vv - h.V0) / h.F, -np.ones(uu.shape)], -1).reshape(-1, 3); d /= np.linalg.norm(d, axis=1, keepdims=True)
    far = 3.6; o = np.array([0, 0, h.D]) + d * far; R, C, N = ns["shoot"](m, uv, tex, o, -d, 16, far=far); z = h.D + (far - R) * d[:, 2:3]
    np.savez_compressed(CACHE / "cam.npz", z=z.reshape(*vv.shape, -1).astype(np.float32), C=C.reshape(*vv.shape, -1, 3), N=N.reshape(*vv.shape, -1))


if __name__ == "__main__": camera(*ns["load"](NAME))
