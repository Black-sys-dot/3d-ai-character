"""Her body: the base body shaped to her pictures, its neck and shoulders laid onto the bust she already has.

shape() -> dict(v, quads, uv corners, joints, weights) in face space. One continuous skin from the choker to the thighs, arms and hands whole."""
from pathlib import Path
import numpy as np, trimesh
from scipy import sparse
from scipy.spatial import cKDTree
import base as M
ROOT = Path(__file__).resolve().parents[2]
SCALE, MID = .2233, .0138
m = "macrodetails/"
MIX = {m + "caucasian-female-young": .5, m + "asian-female-young": .5, m + "universal-female-young-averagemuscle-averageweight": .45, m + "universal-female-young-averagemuscle-minweight": .55,
       m + "proportions/female-young-averagemuscle-averageweight-idealproportions": .45, m + "proportions/female-young-averagemuscle-minweight-idealproportions": .55}
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
NO_BONE = ("toe", "tongue", "oris", "levator", "oculi", "risorius", "temporalis", "orbic", "special", "eye", "jaw", "foot", "lowerleg")


def adjacency(n, quads):
    e = np.concatenate([quads[:, [i, (i + 1) % 4]] for i in range(4)]); e = np.unique(np.sort(e, 1), axis=0)
    a = sparse.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)); return (a + a.T).tocsr()


def bust():
    """The shoulders she has now (models/hair-r.glb), as points in face space."""
    s = trimesh.load(ROOT / "app/web/her.glb", process=False); return [trimesh.Trimesh(s.geometry[n].vertices * (-1, 1, -1), s.geometry[n].faces, process=False) for n in ("bodyneck", "body")]


def raw(extra={}):
    v = M.shaped({**MIX, **extra}); sh = M.joints(v)["upperarm01.L"][0]; v = v * SCALE; sh = sh * SCALE
    return v + [MID, -.36 - sh[1], .004 - sh[2]]


def shape(extra={}):
    v = raw(extra); _, uv, groups = M.mesh(); q = np.array(groups["body"]); quads, tq = q[..., 0], q[..., 1]; J = M.joints(v)
    keep = np.unique(quads); near = np.full(len(v), -1); near[keep] = range(len(keep)); W = {k: w for k, w in M.weights().items()}
    # weights as a table, bones below the knee and in the face folded into their parents
    names = [k for k in M.rig() if not any(s in k for s in NO_BONE)]; at = {k: i for i, k in enumerate(names)}; T = np.zeros((len(v), len(names)))
    for k, w in W.items():
        b = k
        while b not in at: b = M.rig()[b]["parent"]
        T[w[:, 0].astype(int), at[b]] += w[:, 1]
    T = T[keep]; T /= np.maximum(T.sum(1, keepdims=True), 1e-9)
    return dict(v=v[keep], quads=near[quads], tq=tq, uv=uv, joints={k: J[k] for k in names}, names=names, W=T, full=v)


def relax(v, A, amount, steps):
    """Smooths points towards their neighbours; amount 0..1 per point."""
    D = sparse.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A; k = np.asarray(amount)[:, None]
    for _ in range(steps): v = v + .5 * k * (D @ v - v)
    return v


def fair(v, A, region):
    """New positions for the points of a region: the smoothest surface that runs on evenly from its surroundings (thin plate)."""
    from scipy.sparse.linalg import spsolve
    n = len(v); L = sparse.identity(n) - sparse.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A; K = (L.T @ L).tocsr(); a, b = np.nonzero(region)[0], np.nonzero(~region)[0]
    out = v.copy(); out[a] = spsolve(K[a][:, a].tocsc(), -(K[a][:, b] @ v[b])); return out


def plain(v, A, arm):
    """Everything her clothes cover becomes one plain rounded form, like a tailor's dummy."""
    x, y, z = (v - [MID, 0, 0]).T; ax = np.abs(x); region = np.zeros(len(v), bool)
    for s in (-1, 1):
        side = (x * s > .05) & (x * s < .30) & (y < -.45) & (y > -.72); tip = np.nonzero(side)[0][np.argmax(z[side])]; region |= (np.linalg.norm(v - v[tip], axis=1) < .105) & (z > 0)
    v = fair(v, A, region)
    x, y, z = (v - [MID, 0, 0]).T; wide = np.clip(np.abs(x) / .305, 0, .985); front = .286 * (1 - wide ** 2.25) ** (1 / 2.25) * np.interp(y, [-.95, -.80, -.62, -.50, -.42], [.86, .93, .98, .84, .66])      # one calm front under the cloth
    w = smooth(-.40, -.52, y) * smooth(-.93, -.80, y) * smooth(-.02, .06, z) * smooth(.34, .31, np.abs(x)) * smooth(.45, .10, arm) * .92; v = v.copy(); v[:, 2] += w * (front - .012 - z); v = relax(v, A, w, 14); x, y, z = (v - [MID, 0, 0]).T; ax = np.abs(x)
    v = fair(v, A, (y < -1.22) & (y > -1.60) & (ax < .10)); return fair(v, A, (y < -.94) & (y > -1.08) & (ax < .07) & (z > .05))


def normals(v, quads):
    n = np.zeros_like(v); c = np.cross(v[quads[:, 2]] - v[quads[:, 0]], v[quads[:, 3]] - v[quads[:, 1]])
    for i in range(4): np.add.at(n, quads[:, i], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def onto_bust(v, A, quads):
    """Neck, collarbones and tops of the shoulders follow the bust she already has, so the head and its neck sit on this body without a step.
    Each point moves along its own normal, so the mesh keeps its layout."""
    s = trimesh.load(ROOT / "app/web/her.glb", process=False); target = trimesh.util.concatenate([trimesh.Trimesh(s.geometry[n].vertices * (-1, 1, -1), s.geometry[n].faces, process=False) for n in ("neck", "bodyneck", "body")])
    y = v[:, 1]; ax = np.abs(v[:, 0] - MID); w = smooth(-.42, -.31, y) * smooth(.31, .12, ax) * smooth(.05, -.02, y); near = np.nonzero(w > 0)[0]; D = sparse.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A; start = v.copy()
    for turn in range(3):
        n = normals(v, quads); shift, hit = np.zeros(len(v)), np.zeros(len(v)); best = np.full(len(near), np.inf)
        for sign in (1, -1):
            at, ray, _ = target.ray.intersects_location(v[near] - 1e-4 * sign * n[near], sign * n[near], multiple_hits=True); d = np.linalg.norm(at - v[near][ray], axis=1); o = np.argsort(d)[::-1]; one = np.full(len(near), np.inf); one[ray[o]] = d[o]
            better = one < np.minimum(best, .09); shift[near[better]] = sign * one[better]; hit[near[better]] = 1; best[better] = one[better]
        for _ in range((14, 8, 5)[turn]): shift, hit = .5 * shift + .5 * (D @ shift), .5 * hit + .5 * (D @ hit)
        v = v + n * (shift / np.maximum(hit, .25) * w)[:, None]
    return v


def in_choker(v, A):
    """Her neck stays inside the choker all the way round; below it the skin widens softly."""
    c = trimesh.load(ROOT / "app/web/her.glb", process=False).geometry["choker"].vertices * (-1, 1, -1); polar = lambda p: (np.arctan2(p[:, 0] - MID, p[:, 2] + .03), np.hypot(p[:, 0] - MID, p[:, 2] + .03)); a, r = polar(c); at = np.linspace(-np.pi, np.pi, 73); near = [np.abs((a - t + np.pi) % (2 * np.pi) - np.pi) < .10 for t in at]; inner = np.array([r[m].min() for m in near]); low = np.array([c[m, 1].min() for m in near])
    a, r = polar(v); inner, low = np.interp(a, at, inner), np.interp(a, at, low); below = low - v[:, 1]; limit = inner - .005 + .55 * np.maximum(below + .004, 0) + 9 * np.maximum(below - .02, 0) ** 1.6; here = (v[:, 1] > -.34) & (v[:, 1] < .02) & (r < .2); pull = np.where(here, np.maximum(r - limit, 0), 0); D = sparse.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A; soft = pull.copy()
    for _ in range(6): soft = np.maximum(pull, .5 * soft + .5 * (D @ soft))
    print("neck into the choker: up to", pull.max().round(4)); k = (1 - soft / np.maximum(r, .02))[:, None]; mid = np.array([MID, 0, -.03]); out = v.copy(); out[:, [0, 2]] = mid[[0, 2]] + (v[:, [0, 2]] - mid[[0, 2]]) * k; return out


SLIM = {"torso/measure-shoulder-dist-decr": 1., "torso/torso-vshape-decr": .3} | {f"hands/{s}-hand-fingers-{k}": a for s in "lr" for k, a in (("diameter-decr", .55), ("length-incr", .45))} | {"hands/measure-wrist-circ-decr": .35}


def body():
    import hashlib, pickle; key = hashlib.md5(Path(__file__).read_bytes()).hexdigest()[:10]; kept = ROOT / "build" / "shape.pickle"
    if kept.exists() and (got := pickle.loads(kept.read_bytes()))["key"] == key: return got
    b = shape(SLIM); A = adjacency(len(b["v"]), b["quads"]); arm = b["W"][:, [i for i, n in enumerate(b["names"]) if any(k in n for k in ("arm", "wrist", "finger", "meta"))]].sum(1)
    for s in "LR":                                         # slimmer upper arms, the roundness of the shoulder stays
        h, t, _ = b["joints"]["upperarm01." + s]; e = b["joints"]["lowerarm01." + s][0]; d = (e - h) / np.linalg.norm(e - h); r = b["v"] - h; along = r @ d; axis = h + np.outer(along, d); w = arm * smooth(-.02, .10, along) * smooth(.62, .48, along) * (np.linalg.norm(b["v"] - axis, axis=1) < .16) * (np.sign(b["v"][:, 0] - MID) == np.sign(h[0] - MID)); b["v"] = b["v"] + (axis - b["v"]) * (.10 * w)[:, None]
    b["v"] = in_choker(onto_bust(plain(b["v"], A, arm), A, b["quads"]), A); b["A"] = A; b["key"] = key; kept.write_bytes(pickle.dumps(b)); return b
