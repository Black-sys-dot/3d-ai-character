"""From the shaped body to the skin that is drawn: finer mesh, soft joint weights, a turning point for every point (so joints keep their volume), pictures' coordinates."""
import numpy as np
from scipy import sparse
from shape import MID, adjacency, body, normals, smooth


def finer(n, quads):
    """One Catmull-Clark step as a matrix: new points = S @ old points. Works for places, weights and turning points alike."""
    e = np.sort(np.concatenate([quads[:, [i, (i + 1) % 4]] for i in range(4)]), 1); edges, which, count = np.unique(e, axis=0, return_inverse=True, return_counts=True); which = which.reshape(4, -1).T; m, ne = len(quads), len(edges)
    F = sparse.coo_matrix((np.full(4 * m, .25), (np.repeat(np.arange(m), 4), quads.ravel())), (m, n)).tocsr(); Em = sparse.coo_matrix((np.full(2 * ne, .5), (np.repeat(np.arange(ne), 2), edges.ravel())), (ne, n)).tocsr()
    rim = count == 1; EF = sparse.coo_matrix((np.full(4 * m, .5), (which.ravel(), np.repeat(np.arange(m), 4))), (ne, m)).tocsr(); inner = sparse.diags((~rim).astype(float)); E = sparse.diags(rim.astype(float)) @ Em + inner @ (.5 * Em + .5 * EF @ F)
    VF = sparse.coo_matrix((np.ones(4 * m), (quads.ravel(), np.repeat(np.arange(m), 4))), (n, m)).tocsr(); VE = sparse.coo_matrix((np.ones(2 * ne), (edges.ravel(), np.repeat(np.arange(ne), 2))), (n, ne)).tocsr(); val = np.asarray(VF.sum(1)).ravel(); d = lambda x: sparse.diags(x)
    on = np.zeros(n, bool); on[edges[rim]] = True; k = np.maximum(val, 1); V = d((k - 3) / k) + d(1 / k ** 2) @ VF @ F + d(2 / k ** 2) @ VE @ Em
    R = d(np.full(n, .5)) + .25 * VE @ d(rim * 1.) @ Em; V = d((~on) * 1.) @ V + d(on * 1.) @ R
    S = sparse.vstack([V, E, F]).tocsr(); q = [np.c_[quads[:, i], n + which[:, i], n + ne + np.arange(m), n + which[:, i - 1]] for i in range(4)]
    return S, np.concatenate(q)


def finer_uv(uv, tq):
    c = uv if tq is None else uv[tq]; mid = [(c[:, i] + c[:, (i + 1) % 4]) / 2 for i in range(4)]; m = c.mean(1); return np.concatenate([np.stack([c[:, i], mid[i], m, mid[i - 1]], 1) for i in range(4)])


def shared(work, parts, hands=6):
    """Runs work on all parts, six at a time."""
    import multiprocessing as mp, os; os.environ["OPENBLAS_NUM_THREADS"] = "1"; ctx = mp.get_context("fork"); global _work; _work = work
    with ctx.Pool(hands) as pool: return pool.map(_do, parts)


def _do(part): return _work(part)


def turning_points(v, quads, W, spread=.1):
    """Le & Hodgins 2016: each point turns around the middle of all skin that shares its mix of bones."""
    tri = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]); area = .5 * np.linalg.norm(np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]), axis=1); mid = v[tri].mean(1); T = W[tri].mean(1)
    small = np.isin(T.argmax(1), np.nonzero(np.bincount(T.argmax(1), minlength=W.shape[1]) < 500)[0]); pick = small | (np.arange(len(tri)) % 4 == 0); area = np.where(small, area, area * 4)[pick]; mid, T = mid[pick], T[pick]      # a quarter of the large areas is plenty
    out = v.copy(); n, b = W.shape
    held = [np.nonzero(T[:, j] > .01)[0] for j in range(b)]
    def some(rows):
        got = []
        for i in rows:
            js = np.nonzero(W[i] > .01)[0]
            if len(js) < 2: continue
            near = np.unique(np.concatenate([held[j] for j in js])); t = T[near][:, js]; w = W[i, js]; s = np.zeros(len(near))
            for a in range(len(js)):
                for c in range(a + 1, len(js)): s += 2 * w[a] * w[c] * t[:, a] * t[:, c] * np.exp(-(w[a] * t[:, c] - w[c] * t[:, a]) ** 2 / spread ** 2)
            s = s * area[near]
            if s.sum() > 1e-12: got.append((i, s @ mid[near] / s.sum()))
        return got
    for got in shared(some, np.array_split(np.arange(n), 48)):
        for i, p in got: out[i] = p
    return out


def soften(W, A, steps, amount=1.):
    D = sparse.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A; k = np.broadcast_to(amount, len(W))[:, None]
    for _ in range(steps): W = W + .5 * k * (D @ W - W)
    return W / W.sum(1, keepdims=True)


def few(W, k=8):
    """The strongest k bones per point, as numbers and shares."""
    idx = np.argsort(-W, 1)[:, :k]; w = np.take_along_axis(W, idx, 1); w[w < .004] = 0; return idx.astype(np.uint8), (w / w.sum(1, keepdims=True)).astype(np.float32)


def seam(z): return -.192 + (.078 - z) * (.034 / .204)               # the ring under her choker where this skin meets the neck of her head


def build():
    b = body(); v, quads, W, tq = b["v"], b["quads"], b["W"], b["tq"]
    head = [i for i, n in enumerate(b["names"]) if n in ("head", "neck03", "neck02", "neck01")]; W[:, b["names"].index("spine01")] += W[:, head].sum(1); W[:, head] = 0      # the neck turns by her.js's own rule, on top of the chest
    hand = W[:, [i for i, n in enumerate(b["names"]) if any(s in n for s in ("finger", "meta", "wrist"))]].sum(1); W = soften(W, b["A"], 6, 1 - .75 * smooth(.3, .9, hand))
    k = (smooth(.120, .035, seam(v[:, 2]) - v[:, 1]) * smooth(.20, .15, np.hypot(v[:, 0] - MID, v[:, 2] + .03)))[:, None]; rigid = np.zeros(W.shape[1]); rigid[b["names"].index("spine01")] = 1; W = W * (1 - k) + rigid * k      # the ring of skin under the choker never moves against it, whatever the shoulders do
    low = v[quads][..., 1]; keep = (low.max(1) < seam(v[quads][..., 2].mean(1)) + .03) & (low.min(1) > -1.80); keep &= ~((v[quads][..., 2].mean(1) > .10) & (low.mean(1) > -.24)); quads, tq = quads[keep], tq[keep]
    used = np.unique(quads); at = np.full(len(v), -1); at[used] = range(len(used)); v, W, quads = v[used], W[used], at[quads]
    C = turning_points(v, quads, W); C = soften_points(C, adjacency(len(v), quads), W)
    S, q2 = finer(len(v), quads); uv = finer_uv(b["uv"], tq); v2, W2, C2 = S @ v, S @ W, S @ C; W2 = np.maximum(W2, 0); W2 /= W2.sum(1, keepdims=True)
    return dict(v=v2, quads=q2, uv=uv, W=W2, C=C2, names=b["names"], joints=b["joints"])


def soften_points(C, A, W):
    D = sparse.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    for _ in range(3): C = .5 * C + .5 * (D @ C)
    return C


if __name__ == "__main__":
    import pickle, sys, time; t = time.time(); b = build(); print(len(b["v"]), "points", len(b["quads"]), "quads", round(time.time() - t, 1), "s"); pickle.dump(b, open(sys.argv[1], "wb"))
