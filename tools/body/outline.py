"""How far her clothed trunk reaches in every direction at every height, for touch.js: hands and arms are kept outside of it. Adds "outline" to body.json; run after pack.py."""
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter

WEB = Path(__file__).resolve().parents[2] / "app/web"; ROWS, ROUND, LOW, HIGH = 56, 48, -1.42, -.30; MID, BACK = .0138, .02


def main():
    head = json.loads((WEB / "body.json").read_text()); blob = (WEB / "body.bin").read_bytes(); kinds = dict(f4="<f4", u4="<u4", u1="u1", i1="i1", u2="<u2")
    def get(a): return np.frombuffer(blob, kinds[a[2]], a[1], a[0])
    names = list(head["bones"]); arm = np.array([n.startswith(("upperarm", "lowerarm", "wrist", "metacarpal", "finger", "shoulder", "clavicle")) for n in names]); pts = []
    for name in ("skin", "shorts", "top"):
        m = head["meshes"][name]; p = get(m["position"]).reshape(-1, 3); on = 0
        for k in "AB": on = on + (arm[get(m["bone" + k]).reshape(len(p), -1).astype(int)] * get(m["share" + k]).reshape(len(p), -1) / (255 if m["share" + k][2] == "u1" else 1)).sum(1)
        pts.append(p[on < .35])
    p = np.concatenate(pts); a = np.arctan2(p[:, 0] - MID, p[:, 2] - BACK) / (2 * np.pi) * ROUND; r = np.hypot(p[:, 0] - MID, p[:, 2] - BACK); y = (p[:, 1] - LOW) / (HIGH - LOW) * (ROWS - 1); ok = (y > -.5) & (y < ROWS - .5); R = np.zeros((ROWS, ROUND))
    np.maximum.at(R, (np.round(y[ok]).astype(int), np.round(a[ok]).astype(int) % ROUND), r[ok])
    for _ in range(12): R = np.where(R > 0, R, maximum_filter(R, 3, mode=("nearest", "wrap")))
    R = gaussian_filter1d(gaussian_filter1d(R, .8, axis=1, mode="wrap"), .8, axis=0); head["outline"] = dict(rows=ROWS, round=ROUND, low=LOW, high=HIGH, middle=[MID, BACK], reach=R.round(4).ravel().tolist())
    (WEB / "body.json").write_text(json.dumps(head)); i = lambda y: int((y - LOW) / (HIGH - LOW) * (ROWS - 1)); print("front, side at chest, waist, hips:", *[(R[i(y), 0].round(3), R[i(y), ROUND // 4].round(3)) for y in (-.6, -.9, -1.1)])


main()
