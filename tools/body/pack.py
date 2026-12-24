"""Packs skin, clothes, skeleton and cloth controls into app/web/body.bin + body.json for app/web/body.js.   pack.py DRAPED.f32"""
import json, pickle, sys
from pathlib import Path
import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree
import pose
from shape import MID, adjacency, normals, smooth
from skin import few, finer, finer_uv, soften
from shade import dense, open_sky
import time; began = time.time()
from top import NF, NB, NS, NO, RA
GATHER = .0052                                            # how deep the fine gathers at band and cuff are
ROOT = Path(__file__).resolve().parents[2]; blob, head = bytearray(), {"meshes": {}, "controls": {}}


def put(a, kind):
    a = np.ascontiguousarray(a, kind); blob.extend(b"\0" * (-len(blob) % 4)); at = len(blob); blob.extend(a.tobytes()); return [at, a.size, a.dtype.str[1:], a.shape[1] if a.ndim > 1 else 1]


def mesh(name, v, quads, W, C, n=None, tris=None, **more):
    idx, w = few(W); tri = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]) if tris is None else tris; n = normals(v, quads) if n is None else n
    a = dict(position=put(v, "f4"), normal=put(n, "f4"), boneA=put(idx[:, :4], "u1"), boneB=put(idx[:, 4:], "u1"), shareA=put(w[:, :4], "f4"), shareB=put(w[:, 4:], "f4"), pivot=put(C, "f4"), index=put(tri, "u4"))
    for k, x in more.items(): a[k] = put(x, "u2" if k.startswith("ctrl") else "f4")
    head["meshes"][name] = a; print(name, len(v), "points", len(tri), "triangles")


posed = {}                                                # where each mesh lies in the draped pose: (points, quads, normals); at the end their soft shading is worked out together


def drop(quads, gone):                                    # throws away faces nobody can see, then points without faces
    q = quads[~gone[quads].all(1)]; used = np.unique(q); at = np.full(len(gone), 0); at[used] = range(len(used)); return used, at[q]


def unpose(p, W, C, Q, T):                                # where a spot of the posed body lies in the resting one
    main = Q[W.argmax(1)]; s = np.where(main @ Q.T < 0, -1, 1); q = (W * s) @ Q; q /= np.linalg.norm(q, axis=1, keepdims=True); c = np.zeros_like(C)
    for j in np.nonzero(W.max(0) > 0)[0]: c += W[:, j:j + 1] * (pose.turn(np.broadcast_to(Q[j], (len(C), 4)), C) + T[j])
    return pose.turn(q * [-1, -1, -1, 1], p - c) + C


b = pickle.load(open("build/skin-body.pickle", "rb")); names = b["names"]; g = pickle.load(open("build/top-pattern.pickle", "rb")); drape = np.fromfile(sys.argv[1], "<f4").reshape(-1, 3).astype(float)
head["bones"] = {k: dict(at=h.round(5).tolist(), end=t.round(5).tolist(), parent=p) for k, (h, t, p) in b["joints"].items()}; bone = {k: i for i, k in enumerate(names)}
arms = [i for i, k in enumerate(names) if any(s in k for s in ("arm", "wrist", "finger", "meta"))]

# ---- skin; under the clothes nothing is drawn
v, W, C, y = b["v"], b["W"], b["C"], b["v"][:, 1]
A_ = adjacency(len(v), b["quads"]); D_ = sparse.diags(1 / np.asarray(A_.sum(1)).ravel()) @ A_; el_ = np.min([np.linalg.norm(v - b["joints"]["lowerarm01." + s][0], axis=1) for s in "LR"], 0); round_ = smooth(.17, .07, el_)[:, None]      # her elbows bend in a rounder curve
for _ in range(30): W = W + round_ * .6 * (D_ @ W - W); C = C + round_ * .6 * (D_ @ C - C)
for s in "LR": j_ = b["joints"]["lowerarm01." + s][0]; k_ = smooth(.21, .11, np.linalg.norm(v - j_, axis=1))[:, None]; C = C * (1 - k_) + j_ * k_      # and every point of it turns around the joint itself: neighbours with different centres tore the skin apart there
W /= W.sum(1, keepdims=True); b["W"], b["C"] = W, C
arm = W[:, arms].sum(1); used, q = drop(b["quads"], (arm < .25) & (y < -.50) & (y > -1.36)); n = normals(v, b["quads"])
nail = np.zeros((len(v), 3), "f4") + [9, 0, 0]      # off the fingertips; along and facing are 0 there, so nothing of a nail shows where the two meet at the last joint
for s, m in (("L", 1), ("R", -1)):                        # where on its nail a point of a fingertip lies: across, along, facing
    k = lambda f, j=1, e=0: b["joints"][f"finger{f}-{j}.{s}"][e]; back = np.cross(k(3) - b["joints"]["wrist." + s][0], k(5) - k(2)) * m; back /= np.linalg.norm(back)
    for f in range(1, 6):
        h, t = k(f, 3), k(f, 3, 1); d = (t - h) / np.linalg.norm(t - h); near = np.nonzero((W[:, bone[f"finger{f}-3.{s}"]] > .5))[0]; tip = ((v[near] - h) @ d).max(); up = back if f > 1 else None
        if f == 1: side = n[near][(v[near] - h) @ d > .55 * tip]; cand = np.cross(d, np.cross(k(5) - k(2), d)); up = np.cross(k(3) - b["joints"]["wrist." + s][0], back); up = up * np.sign(up @ (k(2) - k(5))) * .55 + back * .85
        up = up - d * (up @ d); up /= np.linalg.norm(up); across = np.cross(d, up); r = v[near] - h; w = np.ptp(r @ across) / 2; nail[near] = np.c_[(r @ across - np.mean([(r @ across).max(), (r @ across).min()])) / w, (r @ d) / tip, n[near] @ up]
skin_uv = b["uv"][~((arm < .25) & (y < -.50) & (y > -1.36))[b["quads"]].all(1)]; skin_parts = (v[used], q, W[used], C[used], n[used], nail[used], used)      # packed once the top is known: covered skin has to know that it is covered

# ---- the top: finer cloth, bones taken from the skin below it
Q, T, skin = g["Q"], g["T"], g["skin"]; tag = g["tag"]; part = np.array([t[0] for t in tag]); row = np.array([t[1] for t in tag]); A = adjacency(len(drape), g["quads"])
fold = W.copy()
for s in "LR":
    for k in range(len(names)):
        if names[k].endswith("." + s) and any(x in names[k] for x in ("lowerarm", "wrist", "finger", "meta")): fold[:, bone["upperarm02." + s]] += fold[:, k]; fold[:, k] = 0
near = cKDTree(skin); d, i = near.query(drape, k=8); w = 1 / (d + .01) ** 2; w /= w.sum(1, keepdims=True); Wt = np.einsum("ik,ikj->ij", w, fold[i]); Ct = np.einsum("ik,ikj->ij", w, C[i]); d, i = near.query(drape, k=4); w = 1 / (d + .002) ** 2; w /= w.sum(1, keepdims=True); Wskin, Cskin = np.einsum("ik,ikj->ij", w, W[i]), np.einsum("ik,ikj->ij", w, C[i])
on = {s: np.array([bone[f"{k}.{s}"] for k in ("upperarm01", "upperarm02")]) for s in "LR"}
for s in "LR":                                            # sleeves belong to their arm, the body tube to the trunk; in between the smoothing decides
    m = (part == "sleeve" + s) & (row > 3); share = smooth(3, 14, row[m]); Wt[m] *= 1 - share[:, None]; Wt[np.ix_(m, on[s])] += share[:, None] * np.stack([1 - smooth(10, 30, row[m]) * .8, smooth(10, 30, row[m]) * .8], 1)
m = (part == "body") & (row > 14); Wt[np.ix_(m, arms)] *= (1 - smooth(14, 20, row[m]))[:, None]; Wt /= Wt.sum(1, keepdims=True); Wt = soften(Wt, A, 14); D = sparse.diags(1 / np.asarray(A.sum(1)).ravel()) @ A
for _ in range(6): Ct = .5 * Ct + .5 * (D @ Ct)
from scipy.ndimage import gaussian_filter1d
bw, bc = (gaussian_filter1d(x[g["band"]], 1.6, axis=0, mode="wrap") for x in (Wskin, Cskin)); Wskin[g["band"]], Cskin[g["band"]] = bw / bw.sum(1, keepdims=True), bc
t = smooth(0, 9, row)[:, None]; Wt, Ct = Wskin * (1 - t) + Wt * t, Cskin * (1 - t) + Ct * t      # the band moves exactly like the skin it lies on; further down the cloth has a softer mind of its own
for s in "LR":                                            # the cuff rides on her arm as one piece, with the skin inside it; the sleeve above it joins in gradually
    G = g["sleeves"][s]; c_ = drape[G[-1]].mean(0); a_ = c_ - drape[G[-7]].mean(0); a_ /= np.linalg.norm(a_); r_ = skin - c_; in_ = (np.abs(r_ @ a_) < .02) & (np.linalg.norm(r_, axis=1) < .11) & (W[:, [i for i, n in enumerate(b["names"]) if "arm0" in n and n.endswith("." + s)]].sum(1) > .7); up_ = np.array(["upperarm" in n and n.endswith("." + s) for n in b["names"]]); w_, p_ = W[in_].mean(0), C[in_].mean(0); print("cuff", s, {b["names"][i]: round(float(w_[i]), 2) for i in np.argsort(-w_)[:4]}); w_ = np.where(up_, w_, 0); w_ /= w_.sum()      # the elbow must not tilt it
    for k, r in enumerate(G[::-1][:12]): h = 1 - smooth(1, 11, k); Wt[r] = Wt[r] * (1 - h) + w_ * h; Ct[r] = Ct[r] * (1 - h) + p_ * h
rest = unpose(drape, Wt, Ct, Q, T)
# controls: every fourth row and column of the pattern
ctrl, seen = [], {}; sheets = {"body": g["body"], "sleeveL": g["sleeves"]["L"], "sleeveR": g["sleeves"]["R"]}; near_c = []
def pick(i): i = int(i); seen.setdefault(i, len(ctrl)); (ctrl.append(i) if len(ctrl) == seen[i] else None); return seen[i]
threads = {}
def thread(a, c, soft):
    if a != c: threads[(min(a, c), max(a, c))] = soft
from top import NF, NB, NS, NO, RA
for name, grid in sheets.items():
    R, K = grid.shape; rows = sorted(set(list(range(0, RA + 1, 4)) + list(range(RA, R, 4)) + [R - 1])); marks = [0, NF - 1, NF + NS, NF + NS + NB - 1] if name == "body" else [0, NO + 1]; edges = marks + [K]; cols = sorted({int(round(x)) for a, c in zip(edges, edges[1:]) for x in np.linspace(a, c, max(2, int(round((c - a) / 4.4)) + 1))} - {K})
    cell = np.array([[pick(grid[r, c]) if grid[r, c] >= 0 else -1 for c in cols] for r in rows]); wrap = lambda ri, c: (c + 1) % len(cols) if rows[ri] >= RA else (c + 1 if c + 1 < len(cols) else None)
    for ri in range(len(rows)):
        for c in range(len(cols)):
            a = cell[ri, c]; e = wrap(ri, c)
            if a < 0: continue
            right = cell[ri, e] if e is not None else -1; gap = e is not None and rows[ri] < RA and ((grid[rows[ri], cols[c]:(cols[e] if cols[e] > cols[c] else K)] < 0).any() or (name != "body" and cols[c] >= NO + 1))
            if right >= 0 and not gap: thread(a, right, 0.)
            if ri + 1 < len(rows):
                thread(a, cell[ri + 1, c], 0.)
                if right >= 0 and not gap: thread(a, cell[ri + 1, e], 1.); thread(right, cell[ri + 1, c], 1.)
            if ri + 2 < len(rows): thread(a, cell[ri + 2, c], 2.)
            if right >= 0 and not gap: f = wrap(ri, e); far = cell[ri, f] if f is not None else -1; thread(a, far, 2.) if far >= 0 and not (rows[ri] < RA and (cols[f] < cols[e] or (grid[rows[ri], cols[e]:cols[f]] < 0).any())) else 0
ctrl = np.array(ctrl); nc = len(ctrl); pairs = np.array(list(threads)); kind = np.array(list(threads.values()))
# every fine point follows the controls around it, softly: a harmonic spread from the controls over the cloth
L = (sparse.identity(len(drape)) - D).tocsr(); from scipy.sparse.linalg import splu
stiff = (L.T @ L + sparse.coo_matrix((np.full(nc, 5.), (ctrl, ctrl)), (len(drape),) * 2)).tocsc(); S = splu(stiff).solve(np.asarray(sparse.coo_matrix((np.full(nc, 5.), (ctrl, np.arange(nc))), (len(drape), nc)).todense())); S = np.maximum(S, 0); S /= S.sum(1, keepdims=True)
F, q2 = finer(len(drape), g["quads"]); F2 = F; vt, W2, C2, S2 = F @ rest, F @ Wt, F @ Ct, F @ S; W2 = np.maximum(W2, 0); W2 /= W2.sum(1, keepdims=True); ci = np.argsort(-S2, 1)[:, :8]; cw = np.take_along_axis(S2, ci, 1); cw /= cw.sum(1, keepdims=True)
hem = np.zeros(len(drape)) + 1.; long = np.zeros(len(drape))                 # hem: how far from the sleeve's lower edge; long: around the garment, both in her units
for s in "LR":
    G = g["sleeves"][s]; dist = np.zeros(G.shape)
    for r in range(G.shape[0] - 2, RA - 1, -1): dist[r] = dist[r + 1] + np.linalg.norm(drape[G[r]] - drape[G[r + 1]], axis=1); hem[G[r]] = dist[r]
    hem[G[-1]] = 0
neck = np.zeros(len(drape)) + 1.; ok = np.zeros(len(drape), bool)
for G in sheets.values():
    dist = np.zeros(G.shape[1])
    for r in range(0, RA + 4):
        m = G[r] >= 0
        if r: both = m & (G[r - 1] >= 0); dist[both] += np.linalg.norm(drape[G[r][both]] - drape[G[r - 1][both]], axis=1); m = both
        neck[G[r][m]] = dist[m]
# where around her a thread runs: measured along the neckline from the middle of her front, the same on both sides, so blouse and sleeves agree at every seam
around = np.zeros(len(drape)); loop_ = drape[g["band"]]; at_ = np.r_[0, np.cumsum(np.linalg.norm(np.roll(loop_, -1, 0) - loop_, axis=1))]; whole = at_[-1]; at_ = np.abs(at_[:-1] - at_[NF // 2]); at_ = np.minimum(at_, whole - at_); of_ = dict(zip(g["band"].tolist(), at_))
for G in sheets.values():
    top_ = np.array([of_.get(int(i), np.nan) if i >= 0 else np.nan for i in G[0]]); k_ = np.arange(len(top_)); ok_ = ~np.isnan(top_); top_ = np.interp(k_, k_[ok_], top_[ok_])
    for r in range(G.shape[0]): m = G[r] >= 0; around[G[r][m]] = top_[m]
neck += smooth(RA - 5, RA - 1, row)                      # under her arm there are no gathers
flip = np.sign(np.einsum("ij,ij->i", normals(drape, g["quads"]), drape - np.array([MID, 0, .04])).mean()); q2 = q2 if flip > 0 else q2[:, ::-1]
fine = F @ drape; nf = normals(fine, q2)
# gathers in the cloth itself: many soft folds of uneven width start under the band, calm down over the puff and gather again at the cuff
pleat, amount = np.zeros(len(drape)), np.zeros(len(drape)); rng = np.random.default_rng(5)
for s in "LR":
    G = g["sleeves"][s]; R_ = G.shape[0]; t_ = np.arange(R_) / (R_ - 1); u_ = np.r_[np.arange(NO + 2) / (NO + 1), 1 + (np.arange(NS) + 1) / (NS + 1) * .25]
    for r in range(R_): ok = G[r] >= 0; pleat[G[r][ok]] = u_[ok]; amount[G[r][ok]] = ((.10 + .90 * smooth(.38, .06, t_[r]) + .80 * smooth(.74, .95, t_[r])) * smooth(0, .10, np.minimum(u_, 1 - u_).clip(0)))[ok]
pu, am = F @ pleat, F @ amount; ks = np.sort(rng.uniform(0, 1, 5)); wob = pu + .012 * np.sin(pu * 23 + 1) + .008 * np.sin(pu * 41 + 2); wave = np.sin(2 * np.pi * 13 * wob); wave = 1 - np.abs(np.sin(np.pi * 13 * wob)) ** 1.3 * 2; wave *= .75 + .25 * np.sin(pu * 31 + 4)
push_ = nf * (wave * am * GATHER * smooth(.010, .055, F @ neck) * np.clip((F @ hem - .006) / .045, 0, 1))[:, None] * (1 if flip > 0 else -1); vt = vt + unpose(fine + push_, W2, C2, Q, T) - unpose(fine, W2, C2, Q, T); fine = fine + push_
nf = normals(fine, q2); Af = adjacency(len(fine), q2); Df = sparse.diags(1 / np.asarray(Af.sum(1)).ravel()) @ Af; cave, soft_ = np.zeros(len(fine)), fine.copy()
for k in range(1, 61):                                    # folds gather shade: how deep a point lies below the cloth around it, at three sizes
    soft_ = .5 * soft_ + .5 * (Df @ soft_)
    if k in (6, 20, 60): cave += np.einsum("ij,ij->i", fine - soft_, nf) * {6: 26, 20: 12, 60: 5}[k]
cave = Df @ (Df @ cave)
# ---- the ruffle: it lies on this cloth; the braid and the bows press the ruffle down where they lie on it
import ruffle; plait = np.load("build/braid.npz")["line"][:, :3]; plait_tree = cKDTree(plait); face_ = nf @ np.diag([1, .3, 1]); face_ = np.array([face_[cKDTree(fine).query(x, k=12)[1]].mean(0) for x in drape[g["band"]]]); face_ = np.stack([np.convolve(np.r_[c[-6:], c, c[:6]], np.ones(13) / 13, "valid") for c in face_.T], -1)
fin = ruffle.Finery(fine, nf, [W2, C2, S2]); tie = []
for s, m in (("L", 1), ("R", -1)): r_ = drape[g["sleeves"][s][0, 1:NO + 1]]; tie.append(r_[np.argmax(m * r_[:, 0] + .30 * r_[:, 2])])
fin.ruffle(drape[g["band"]], face_, [Wt[g["band"]], Ct[g["band"]], S[g["band"]]], .172, lambda p: np.maximum(smooth(.105, .060, plait_tree.query(p)[0]), .75 * np.exp(-(cKDTree(np.array(tie)).query(p)[0] / .10) ** 2)), lambda p: 1 - smooth(.165, .262, np.abs(p[:, 0] - MID)))      # it ends at the armholes: over a sleeve it would fold into the cloth below it whenever the arm is lifted
fv, fl, fq, (fW, fC, fS), fs = fin.joined(); fW = np.maximum(fW, 0); fW /= fW.sum(1, keepdims=True); foot_ = unpose(fv, fW, fC, Q, T); lift_ = unpose(fv + fl, fW, fC, Q, T) - foot_; fn = normals(foot_ + lift_, fq); turn_ = np.sign(np.einsum("ij,ij->i", normals(fv + fl, fq), np.einsum("ik,ikj->ij", np.ones((len(fv), 1)), nf[cKDTree(fine).query(fv)[1]][:, None])).mean()); fq = fq if turn_ > 0 else fq[:, ::-1]; fi = np.argsort(-fS, 1)[:, :8]; fw = np.take_along_axis(fS, fi, 1); fw /= fw.sum(1, keepdims=True)
posed["ruffle"] = (fv + fl, fq, normals(fv + fl, fq) * turn_)
mesh("ruffle", foot_, fq, fW, fC, n=fn * turn_, lift=lift_, strip=fs, ctrlA=fi[:, :4], ctrlB=fi[:, 4:], pullA=fw[:, :4], pullB=fw[:, 4:])
path_, t_ = fin.edge; d_, i_ = cKDTree(path_.reshape(-1, 3)).query(fine); down_ = np.repeat(t_, path_.shape[1])[i_]; part_ = np.tile(fin.part, path_.shape[0])[i_]; veil = smooth(.10, .35, part_) * np.where((d_ < .05) | ((d_ < .12) & (down_ < 1)), np.where(down_ < 1, 2 - np.clip((down_ - .92) / .06, 0, 1) * 1., np.exp(-(down_ - 1) / .16)), 0.);      # above 1: hidden under the ruffle; below: in the ruffle's soft shade
posed["top"] = (fine, q2, nf)
mesh("top", vt, q2, W2, C2, n=normals(vt, q2), cave=cave, ctrlA=ci[:, :4], ctrlB=ci[:, 4:], pullA=cw[:, :4], pullB=cw[:, 4:], edge=np.c_[F @ hem, F @ neck, F @ around], veil=veil)
fine_hem, fine_neck, fine_tree = F @ hem, F @ neck, cKDTree(fine)
def covered(p):                                          # 1 where the top lies over this spot, 0 beyond its edges
    d, i = fine_tree.query(p); return smooth(-.004, .012, fine_neck[i]) * smooth(.0, .030, fine_hem[i]) * smooth(.24, .16, d)
snug = np.ones(len(skin))                                   # in the cuffs her arm keeps its full width: they lie close around it
for s in "LR":
    G = g["sleeves"][s]; c_ = drape[G[-1]].mean(0); a_ = c_ - drape[G[-7]].mean(0); a_ /= np.linalg.norm(a_); r_ = skin - c_; own_ = W[:, [i for i, n in enumerate(b["names"]) if n.endswith("." + s) and any(x in n for x in ("arm0", "wrist", "finger", "meta"))]].sum(1); snug *= np.where(own_ > .6, smooth(.015, .065, -(r_ @ a_)), 1)      # past the cuff nothing is covered, however near the blouse is
sv, sq, sW, sC, sn_, snail, sused = skin_parts; cover_ = (snug * covered(skin))[sused] * smooth(-.36, -.42, sv[:, 1]); Fs, sq = finer(len(sv), sq); sv, sW, sC, snail, cover_ = Fs @ sv, np.maximum(Fs @ sW, 0), Fs @ sC, Fs @ snail, Fs @ cover_; sW /= sW.sum(1, keepdims=True); sn_ = normals(sv, sq); sp = Fs @ skin[sused]; pn_ = normals(sp, sq)
key_ = np.c_[sq.ravel(), np.round(finer_uv(skin_uv, None).reshape(-1, 2) * 16384).astype(int)]; key_, at_ = np.unique(key_, axis=0, return_inverse=True); sq = at_.reshape(-1, 4); k_ = key_[:, 0]; sv, sW, sC, sn_, snail, cover_, sp, pn_ = (x[k_] for x in (sv, sW, sC, sn_, snail, cover_, sp, pn_))      # where the skin picture is cut, a point belongs to both sides
twice = np.bincount(k_)[k_] > 1; calm_ = np.exp(-(cKDTree(sp[twice]).query(sp)[0] / .011) ** 2)      # near a cut of the skin picture (round her wrist, round every finger joint) the picture fades out, so both sides meet in the same colour; kept as a negative "under"
cover_ = np.where(cover_ > .001, cover_, -calm_)
posed["skin"] = (sp, sq, pn_); mesh("skin", sv, sq, sW, sC, n=sn_, nail=snail, under=cover_, chart=key_[:, 1:] / 16384.)
_, ns = near.query(drape[ctrl]); nsk = normals(skin, b["quads"])[ns]; held = np.zeros(len(drape)); held[g["band"]] = 1; held[g["waist"]] = 1; held[[i for G in g["sleeves"].values() for i in G[-1]]] = 1; idx, w = few(Wt[ctrl], 4)
which = np.where(np.char.startswith(part[ctrl], "sleeve"), smooth(4, 40, row[ctrl]), 0.); lengths = np.linalg.norm(drape[ctrl][pairs[:, 0]] - drape[ctrl][pairs[:, 1]], axis=1)
right = np.zeros(nc, int); down = np.zeros(nc, int); adj = [[] for _ in range(nc)]
for (a, c), k in zip(pairs, kind):
    if k == 0: adj[a].append(c); adj[c].append(a)
for a in range(nc):                                      # two neighbours that span the cloth here: they tell how it has turned
    e = drape[ctrl][adj[a]] - drape[ctrl][a]; le = np.linalg.norm(e, axis=1); u = e / le[:, None]; good = np.clip(le / .030, 0, 1); best = max(((abs(np.linalg.norm(np.cross(u[x], u[z]))) * good[x] * good[z], x, z) for x in range(len(u)) for z in range(x + 1, len(u)))); right[a], down[a] = adj[a][best[1]], adj[a][best[2]]
head["controls"] = dict(count=nc, position=put(rest[ctrl], "f4"), pivot=put(Ct[ctrl], "f4"), bone=put(idx, "u1"), share=put(w, "f4"), held=put(held[ctrl], "f4"), leash=put(np.where(row[ctrl] < 18, .004 + .0035 * np.maximum(row[ctrl] - 2, 0) + .012 * np.maximum(row[ctrl] - 10, 0), 9.), "f4"), sleeve=put(which, "f4"), side=put(np.where(part[ctrl] == "sleeveL", 1, np.where(part[ctrl] == "sleeveR", -1, 0)), "f4"), skin=put(unpose(skin[ns], W[ns], C[ns], Q, T), "f4"), skinNormal=put(nsk, "f4"), pairs=put(pairs, "u2"), length=put(lengths, "f4"), kind=put(kind, "f4"), right=put(right, "u2"), down=put(down, "u2"))
# ---- shorts
import shorts
p, q, Ws, Cs, chart = shorts.shell(b, arm); F3, q3 = finer(len(p), q); f = lambda x: F3 @ x; posed["shorts"] = (f(p), q3, normals(f(p), q3)); mesh("shorts", f(p), q3, f(Ws), f(Cs), chart=f(chart), under=smooth(-.945, -.915, f(p)[:, 1]))
# ---- band, straps, bows: made in the draped pose, then carried back to the resting one; they hang on the same cloth controls as the top
import ribbons as R
sn = normals(skin, b["quads"]); skin_tree = cKDTree(skin); cloth_tree = cKDTree(drape); band = drape[g["band"]]; parts = []
bn = np.array([sn[near.query(x)[1]] for x in band]); from scipy.ndimage import gaussian_filter1d
bn[:, 1] *= .3; bn = gaussian_filter1d(bn, 3, axis=0, mode="wrap"); bn /= np.linalg.norm(bn, axis=1, keepdims=True); loop = band + bn * .0015 + [0, -.0045, 0]; parts.append((*R.ribbon(loop, bn, .0105, .0026, closed=True), 0))
for m in (1, -1):
    z = band[:, 2]; hit = lambda front: band[(z > .03) == front][np.argmin(np.abs(band[(z > .03) == front][:, 0] - (MID + m * .205)))]; parts.append((*R.strap(m, skin, sn, skin_tree, hit(True), hit(False)), 1))
knots = {}; cuffs = {}
for k_, s in ((.8, "L"), (.9, "R")): r_ = g["sleeves"][s][-1]; c_ = drape[r_]; o_ = c_ - c_.mean(0); a_ = drape[g["sleeves"][s][-1]].mean(0) - drape[g["sleeves"][s][-6]].mean(0); a_ /= np.linalg.norm(a_); o_ -= (o_ @ a_)[:, None] * a_; o_ /= np.linalg.norm(o_, axis=1, keepdims=True); cuffs[k_] = r_; parts.append((*R.ribbon(c_ + o_ * .0015, o_, .0135, .0030, closed=True), k_))
for s, m in (("L", 1), ("R", -1)):
    ring_ = g["sleeves"][s][0, 1:NO + 1]; side_ = drape[ring_]; k = np.argmax(m * side_[:, 0] + .30 * side_[:, 2]); knot = side_[k]; out = bn[list(g["band"]).index(ring_[k])]; up = np.array([-m * .38, .92, 0.]); up -= out * (up @ out); up /= np.linalg.norm(up); fw = np.cross(up, out); fw *= np.sign(fw[2]) or 1; made, ends = R.bow(knot + out * .013 + up * -.004, out, up, fw); parts += [(*x, 2 if m > 0 else 3) for x in made]; knots[s] = [knot.tolist(), out.tolist(), up.tolist(), fw.tolist()]; c_ = int(np.argmin(np.linalg.norm(drape[ctrl] - knot, axis=1))); head.setdefault("bows", []).append(dict(control=c_, offset=(knot - drape[ctrl][c_]).tolist(), out=out.tolist(), down=(-up).tolist()))
v_, q_, u_ = R.join([x[:3] for x in parts]); kind_ = np.concatenate([np.full(len(x[0]), x[3]) for x in parts]); Wr, Cr, Sr = np.zeros((len(v_), len(names))), np.zeros((len(v_), 3)), np.zeros((len(v_), nc))
for k in (0, .8, .9, 1, 2, 3):
    at = np.nonzero(kind_ == k)[0]
    if k < 2:                                             # band and straps: every cross-section moves as one piece, with the skin under its middle
        rings = v_[at].reshape(-1, 12, 3).mean(1); piece = np.zeros(len(rings), int) if k < 1 else np.arange(len(rings)) // 70; d, i = skin_tree.query(rings, k=8); w = 1 / (d + .012) ** 2; w /= w.sum(1, keepdims=True); a_, c_ = np.einsum("ik,ikj->ij", w, W[i]), np.einsum("ik,ikj->ij", w, C[i])
        for part_ in np.unique(piece): m_ = piece == part_; mode = "wrap" if k < 1 else "nearest"; a_[m_] = gaussian_filter1d(a_[m_], 1.6, axis=0, mode=mode); c_[m_] = gaussian_filter1d(c_[m_], 1.6, axis=0, mode=mode)
        if k in cuffs: a_, c_ = Wt[cuffs[k]], Ct[cuffs[k]]
        if k == 0: a_, c_ = Wt[g["band"]], Ct[g["band"]]      # sewn onto the edge of the cloth
        Wr[at], Cr[at] = np.repeat(a_ / a_.sum(1, keepdims=True), 12, 0), np.repeat(c_, 12, 0); Sr[at, 0] = 1; continue
    d, i = cloth_tree.query(np.repeat(np.array(knots["L" if k == 2 else "R"][0])[None], len(at), 0), k=5)
    w = 1 / (d + .003) ** 2; w /= w.sum(1, keepdims=True); Wr[at], Cr[at], Sr[at] = np.einsum("ik,ikj->ij", w, Wt[i]), np.einsum("ik,ikj->ij", w, Ct[i]), np.einsum("ik,ikj->ij", w, S[i])
ci, cw = np.argsort(-Sr, 1)[:, :8], None; cw = np.take_along_axis(Sr, ci, 1); cw /= cw.sum(1, keepdims=True); rv = unpose(v_, Wr, Cr, Q, T)
posed["trim"] = (v_, q_, normals(v_, q_)); mesh("trim", rv, q_, Wr, Cr, n=normals(rv, q_), ctrlA=ci[:, :4], ctrlB=ci[:, 4:], pullA=cw[:, :4], pullB=cw[:, 4:], ribbon=np.c_[u_, kind_])
from tracker import tracker; tp, tq, tw, tc, tu = tracker(v, W, C, names, b["joints"]); mesh("tracker", tp, tq, tw, tc, chart=tu)      # her fitness band
# ---- her long braid: hangs on a rope of a few points; every hair knows how far along the rope it lies
import io; made = np.load("build/braid.npz"); info = json.loads(Path("build/braid-line.json").read_text()); L1 = made["line"]; from ribbons import curve, ribbon
line = np.concatenate([L1[:, :3], curve([t[:3] for t in info["tail"]], 140)[4:]]); line = curve(line[::6], 1200); at_s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]; line_tree = cKDTree(line); total = at_s[-1]; STEP = .040; count = int(np.ceil(total / STEP)) + 3
def along(p):
    _, i = line_tree.query(p); i = np.clip(i, 1, len(line) - 2); d = line[i + 1] - line[i - 1]; return at_s[i] + np.einsum("ij,ij->i", p - line[i], d) / np.linalg.norm(d, axis=1)
def strand(name, v, f, uv, keep=None):
    if keep is not None:                                  # ribbons made of many short pieces: every so many points are enough
        n, step = keep; N = len(v) // (n * 2); rows = np.unique(np.r_[np.arange(0, n, step), n - 1]); m = len(rows); v = v.reshape(N, n, 2, 3)[:, rows].reshape(-1, 3); uv = uv.reshape(N, n, 2, 2)[:, rows].reshape(-1, 2); i = np.arange(N * m * 2).reshape(N, m, 2); a, c, d, e = i[:, :-1, 0], i[:, :-1, 1], i[:, 1:, 0], i[:, 1:, 1]; f = np.concatenate([np.stack([a, d, c], -1).reshape(-1, 3), np.stack([c, d, e], -1).reshape(-1, 3)])
    n_ = np.zeros_like(v, dtype=float); fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for c in range(3): np.add.at(n_, f[:, c], fn)
    n_ /= np.linalg.norm(n_, axis=1, keepdims=True) + 1e-12; d_, i_ = line_tree.query(v); out = v - line[i_]; n_ *= np.sign(np.einsum("ij,ij->i", n_, out))[:, None] if keep is not None else np.sign(np.einsum("ij,ij->i", n_, out).mean()); s_ = along(v); head["meshes"][name] = dict(position=put(v, "f4"), normal=put(np.round(n_ * 127).clip(-127, 127), "i1"), uv=put(uv, "f4"), along=put(s_, "f4"), index=put(f, "u4")); print(name, len(v), "points", len(f), "triangles")
pv, pf, puv = made["plait_v"], made["plait_f"], made["plait_uv"]; n0, ar = 420, 15; N = len(pv) // (n0 * ar); rows = np.arange(0, n0, 2); rows = np.r_[rows, n0 - 1]; pv = pv.reshape(N, n0, ar, 3)[:, rows].reshape(-1, 3); puv = puv.reshape(N, n0, ar, 2)[:, rows].reshape(-1, 2); i = np.arange(len(pv)).reshape(N, len(rows), ar); pf = np.concatenate([np.stack([i[:, :-1, :-1], i[:, 1:, :-1], i[:, :-1, 1:]], -1).reshape(-1, 3), np.stack([i[:, :-1, 1:], i[:, 1:, :-1], i[:, 1:, 1:]], -1).reshape(-1, 3)])
strand("braid", pv, pf, puv); strand("braidhairs", made["hairs_v"], None, made["hairs_uv"], (420, 4)); strand("braidtail", made["tail_v"], None, made["tail_uv"], (90, 3))
for k, name in (("plait", "braid"), ("hairs", "braidhairs"), ("tail", "braidtail")): (ROOT / f"app/web/{name}.webp").write_bytes(made[k + "_img"].tobytes())
c0 = np.array(info["ring"][:3]); d0 = line[np.argmin(np.abs(line[:, 1] - c0[1])) + 6] - line[np.argmin(np.abs(line[:, 1] - c0[1])) - 6]; d0 /= np.linalg.norm(d0); e1 = np.cross(d0, [0, 0, 1.]); e1 /= np.linalg.norm(e1); e2 = np.cross(e1, d0); th = np.linspace(0, 2 * np.pi, 49)[:-1]; radial = np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2 * .86; vr, qr, ur = ribbon(c0 + radial * .0265, radial, .0135, .0030, closed=True, ring=16, power=5)
head["meshes"]["braidring"] = dict(position=put(vr, "f4"), normal=put(np.round(normals(vr, qr) * 127), "i1"), uv=put(ur, "f4"), along=put(along(vr), "f4"), index=put(np.concatenate([qr[:, [0, 1, 2]], qr[:, [0, 2, 3]]]), "u4"))
s_n = (np.arange(count) - 1) * STEP; node = np.stack([np.interp(s_n, at_s, line[:, c]) for c in range(3)], -1); node[0] = line[0] - (line[8] - line[0]) / at_s[8] * STEP; over = s_n > total; node[over] = line[-1] + (line[-1] - line[-9]) / (total - at_s[-9]) * (s_n[over] - total)[:, None]
thick = np.interp(s_n, np.r_[L1[:, 4], L1[-1, 4] + .05, total], np.r_[L1[:, 3], .040, .012]) * .62; every = np.concatenate([fine, skin[skin[:, 1] > -.50]]); every_n = np.concatenate([nf, sn[skin[:, 1] > -.50]]); d, i = cKDTree(every).query(node); sk_p, sk_n = every[i], every_n[i]
d, i = skin_tree.query(node, k=24); w = 1 / (d + .02) ** 2; w /= w.sum(1, keepdims=True); trunk_only = W.copy(); trunk_only[:, [k for k in arms]] = 0; trunk_only /= np.maximum(trunk_only.sum(1, keepdims=True), 1e-9); bad = trunk_only.sum(1) < .5; Wn = np.einsum("ik,ikj->ij", w * ~bad[i], trunk_only[i]); Wn /= Wn.sum(1, keepdims=True); back = smooth(.26, .10, s_n)[:, None]; spine = np.zeros(len(names)); spine[bone["spine01"]] = 1; Wn = Wn * (1 - back) + spine * back; Wn = gaussian_filter1d(Wn, 1.5, axis=0, mode="nearest"); Wn /= Wn.sum(1, keepdims=True); Cn = gaussian_filter1d(np.einsum("ik,ikj->ij", w, C[i]), 2, axis=0, mode="nearest"); idx, w4 = few(Wn, 4); Wk = np.zeros_like(Wn); np.put_along_axis(Wk, idx.astype(int), w4, 1)
head["rope"] = dict(count=count, step=STEP, position=put(unpose(node + sk_n * (.011 * smooth(-.34, -.42, node[:, 1]) * smooth(-.66, -.57, node[:, 1]))[:, None], Wk, Cn, Q, T), "f4"), rest=put(node, "f4"), pivot=put(Cn, "f4"), bone=put(idx, "u1"), share=put(w4, "f4"), skin=put(unpose(sk_p, Wk, Cn, Q, T), "f4"), skinNormal=put(sk_n, "f4"), thick=put((.011 * smooth(-.34, -.42, node[:, 1]) * smooth(-.66, -.57, node[:, 1])) + np.minimum(thick, np.einsum("ij,ij->i", node - sk_p, sk_n) - .002), "f4"), s=put(s_n, "f4")); print("rope", count, "points", round(total, 3), "long; lies", np.round(np.einsum("ij,ij->i", node - sk_p, sk_n), 3).tolist())
bare = np.concatenate([dense(*posed[k][:2]) for k in ("top", "ruffle", "skin", "shorts")]); solid = np.concatenate([bare] + [line + r * .034 * np.array([np.cos(a), 0, np.sin(a)]) for r in (.5, 1) for a in np.arange(0, 6.28, .4)])      # the braid as a rough tube
print("solid", len(solid), round(time.time() - began, 1), "s")
def shade_of(p_, q_o, n_o, things): ao_ = open_sky(p_, n_o, things); A_o = adjacency(len(p_), q_o); D_o = sparse.diags(1 / np.maximum(np.asarray(A_o.sum(1)).ravel(), 1)) @ A_o; return (.5 * ao_ + .5 * (D_o @ ao_)).clip(0, 1)
for k, posed_ in posed.items():      # two shades in one number: without the braid (whole steps of 2) and with it (the rest). body.js mixes them by where the braid is now
    p_, q_o, n_o = posed_; with_, without = shade_of(p_, q_o, n_o, solid), shade_of(p_, q_o, n_o, bare); head["meshes"][k]["ao"] = put(np.floor(np.maximum(without, with_) * 1023) * 2 + with_, "f4"); print("open sky", k, len(p_), np.quantile(with_, [.02, .25, .5, .9]).round(2), "braid covers", int((without - with_ > .05).sum()), round(time.time() - began, 1), "s")
print(nc, "controls", len(pairs), "threads"); drape_pose = dict(Q=Q.tolist(), T=T.tolist()); head["drape"] = drape_pose
(ROOT / "app/web/body.bin").write_bytes(blob); (ROOT / "app/web/body.json").write_text(json.dumps(head)); print(round(len(blob) / 1e6, 1), "MB")
import subprocess, sys; subprocess.run([sys.executable, str(ROOT / "tools/body/outline.py")], check=True)
