"""Mesh tools: distance fields to meshes, swept tubes, occlusion, GLB output."""
import json
import struct

import numpy as np
from skimage.measure import marching_cubes

V = lambda *a: np.array(a, float)


# ---------- distance fields ----------
def smin(a, b, k):
    h = np.clip(k - np.abs(a - b), 0, None) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def ell(p, c, r):
    q = (p - V(*c)) / V(*r)
    n = np.linalg.norm(q, axis=1)
    g = np.linalg.norm(q / V(*r), axis=1)
    return n * (n - 1) / np.maximum(g, 1e-6)


def cap(p, a, b, ra, rb=None):
    a, b = V(*a), V(*b)
    rb = ra if rb is None else rb
    ab = b - a
    t = np.clip((p - a) @ ab / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)


def mirror(p):
    q = p.copy()
    q[:, 0] = np.abs(q[:, 0])
    return q


# ---------- meshing ----------
def grad(f, p, e=.004):
    g = np.stack([f(p + np.eye(3)[i] * e) - f(p - np.eye(3)[i] * e) for i in range(3)], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def occlusion(scene, p, n):
    """How open the surface is, from the scene's distance field: 1 open, 0 buried."""
    dark = np.zeros(len(p))
    for h, w in ((.03, 1.0), (.07, .8), (.14, .55), (.24, .35)):
        dark += w * np.clip(h - scene(p + n * h), 0, h) / h
    return np.clip(1 - dark / 2.1, .25, 1)


def mesh(f, lo, hi, step):
    axes = [np.arange(a, b + step, step) for a, b in zip(lo, hi)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
    vol = np.concatenate([f(c) for c in np.array_split(grid, max(1, len(grid) // 400000))])
    v, faces, _, _ = marching_cubes(vol.reshape([len(a) for a in axes]), 0, spacing=(step,) * 3)
    v = v + V(*lo)
    n = grad(f, v)
    v = v - n * np.clip(f(v), -step, step)[:, None] * .8
    n = grad(f, v)
    a, b, c = v[faces[:, 0]], v[faces[:, 1]], v[faces[:, 2]]
    if np.sum(np.cross(b - a, c - a) * n[faces[:, 0]]) < 0:
        faces = faces[:, ::-1]
    return v, n, faces


def catmull(points, n):
    p = np.array(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    u = np.linspace(0, len(p) - 3 - 1e-6, n)
    i = u.astype(int)
    t = (u - i)[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)


def sweep(points, width, thick, n=28, m=10, taper=(.45, 0.0), centre=(0, 3.56, -.03), power=2.4):
    """Flat tapered tube whose thin side faces away from `centre`."""
    c = catmull(points, n)
    t = np.gradient(c, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    o = c - V(*centre)
    o -= np.sum(o * t, 1, keepdims=True) * t
    o /= np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-6)
    s = np.cross(t, o)
    u = np.linspace(0, 1, n)
    grow = taper[0] + (1 - taper[0]) * np.clip(u / .25, 0, 1)
    prof = grow * (taper[1] + (1 - taper[1]) * (1 - u ** power))
    a = np.linspace(0, 2 * np.pi, m, endpoint=False)
    ca, sa = np.cos(a), np.sin(a)
    w, h = (width * prof)[:, None, None], (thick * np.maximum(prof, .15 * (prof > 0)))[:, None, None]
    v = c[:, None] + s[:, None] * ca[None, :, None] * w + o[:, None] * sa[None, :, None] * h
    nor = s[:, None] * ca[None, :, None] / np.maximum(w, 1e-4) + o[:, None] * sa[None, :, None] / np.maximum(h, 1e-4)
    nor /= np.maximum(np.linalg.norm(nor, axis=2, keepdims=True), 1e-9)
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m), indexing="ij")
    k = (j + 1) % m
    q = lambda r, s_: (r * m + s_).ravel()
    faces = np.concatenate([np.stack([q(i, j), q(i, k), q(i + 1, j)], 1),
                            np.stack([q(i, k), q(i + 1, k), q(i + 1, j)], 1)])
    v, nor = v.reshape(-1, 3), nor.reshape(-1, 3)
    A, B, C = v[faces[:, 0]], v[faces[:, 1]], v[faces[:, 2]]
    if np.sum(np.cross(B - A, C - A) * nor[faces[:, 0]]) < 0:
        faces = faces[:, ::-1]
    return v, nor, faces, np.repeat(u, m)


def merge(parts):
    out, off = [[], [], [], []], 0
    for part in parts:
        for k in (0, 1, 3):
            if len(part) > k:
                out[k].append(part[k])
        out[2].append(part[2] + off)
        off += len(part[0])
    return [np.concatenate(x) if x else None for x in out]


def ball(c, r):
    c, r = V(*c), np.broadcast_to(r, 3).astype(float)
    return mesh(lambda p: ell(p, c, r), c - r * 1.25, c + r * 1.25, r.min() / 4)


def drape(f, xs, ys, lift):
    """Drops (x, y) points onto the front of surface f."""
    zs = np.linspace(.6, -.3, 900)
    out = []
    for x, y in zip(xs, ys):
        d = f(np.stack([np.full(900, x), np.full(900, y), zs], 1))
        hit = np.argmax(d < 0) if (d < 0).any() else 450
        out.append(V(x, y, zs[hit] + lift))
    return np.array(out)


# ---------- output ----------
def write_glb(path, meshes):
    blob, views, accs, out, nodes = b"", [], [], [], []

    def put(a, target, kind):
        nonlocal blob
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        acc = {"bufferView": len(views) - 1, "count": len(a), "type": kind,
               "componentType": 5125 if a.dtype == np.uint32 else 5126}
        if kind == "VEC3":
            acc["min"], acc["max"] = a.min(0).tolist(), a.max(0).tolist()
        accs.append(acc)
        blob += a.tobytes() + b"\0" * (-a.nbytes % 4)
        return len(accs) - 1

    for name, m in meshes.items():
        at = {"POSITION": put(m["v"].astype(np.float32), 34962, "VEC3"),
              "NORMAL": put(m["n"].astype(np.float32), 34962, "VEC3"),
              "COLOR_0": put(m["c"].astype(np.float32), 34962, "VEC3")}
        if "uv" in m:
            at["TEXCOORD_0"] = put(m["uv"].astype(np.float32), 34962, "VEC2")
        idx = put(m["f"].astype(np.uint32).ravel(), 34963, "SCALAR")
        out.append({"name": name, "primitives": [{"attributes": at, "indices": idx}]})
        nodes.append({"name": name, "mesh": len(out) - 1})
    doc = {"asset": {"version": "2.0", "generator": "build_character.py"}, "scene": 0,
           "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": out,
           "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    j = json.dumps(doc).encode()
    j += b" " * (-len(j) % 4)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(blob)))
        fh.write(struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(blob), 0x004E4942) + blob)
