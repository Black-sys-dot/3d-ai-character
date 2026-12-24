"""The MakeHuman base body (CC0, assets/makehuman): points, faces, skeleton and joint weights in face space."""
import gzip, json
from functools import lru_cache
from pathlib import Path
import numpy as np
DATA = Path(__file__).resolve().parents[2] / "assets/makehuman"


@lru_cache
def mesh():
    v, uv, groups, cur = [], [], {}, None
    for line in open(DATA / "3dobjs/base.obj"):
        t = line.split()
        if not t: continue
        if t[0] == "v": v.append([float(x) for x in t[1:4]])
        elif t[0] == "vt": uv.append([float(x) for x in t[1:3]])
        elif t[0] == "g": cur = t[1]
        elif t[0] == "f": groups.setdefault(cur, []).append([[int(k) - 1 for k in c.split("/")[:2]] for c in t[1:]])
    return np.array(v), np.array(uv), groups


def target(path):
    d = np.zeros_like(mesh()[0])
    for line in gzip.open(DATA / "targets" / f"{path}.target.gz", "rt"):
        if line[0] != "#" and line.strip(): i, *x = line.split(); d[int(i)] = [float(k) for k in x]
    return d


def shaped(mix):
    """Base points with sliders applied: mix = {target: amount}."""
    v = mesh()[0].copy()
    for name, k in mix.items(): v += k * target(name)
    return v


@lru_cache
def rig():
    b = json.load(open(DATA / "rigs/standard/rig.default.json")); return b.get("bones", b)


def spot(v, how):
    s = how["strategy"]
    if s == "VERTEX": return v[how["vertex_index"]]
    if s == "MEAN": return v[how["vertex_indices"]].mean(0)
    if s == "CUBE": idx = np.unique([c[0] for f in mesh()[2][how["cube_name"]] for c in f]); return v[idx].mean(0)
    raise ValueError(s)


def joints(v): return {k: (spot(v, b["head"]), spot(v, b["tail"]), b["parent"]) for k, b in rig().items()}


@lru_cache
def weights():
    w = json.load(open(DATA / "rigs/standard/weights.default.json"))["weights"]; return {k: np.array(x, float).reshape(-1, 2) for k, x in w.items()}
