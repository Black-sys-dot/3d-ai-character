"""Her white top as a pattern: a body tube and two puffed sleeves, each gathered into a snug cuff above the elbow (so a bent forearm never meets it), in one piece of quads, ready to be draped (drape.py).

Columns run around her, rows run down. Above the armpit the front, back and sleeves hang side by side; below it the body and each sleeve close to tubes of their own."""
import json, pickle, sys
import numpy as np
from scipy.ndimage import gaussian_filter1d
import pose
from shape import MID, smooth
NF, NB, NS, NO = 56, 56, 12, 46                       # columns: front, back, under each armpit, outside of each sleeve
RA, RT, RS = 12, 44, 30                               # rows: neckline to armpit, armpit to waist, armpit to sleeve hem
WIDE, DEEP = [[0.080, 0.100, 0.132, 0.148, 0.124], [0.100, 0.125, 0.155, 0.160, 0.128]]      # half sizes of the sleeve from the neckline to the cuff
SIDE = .270                                           # where the armhole seams run


def line(ps, n):                                      # n points along a smooth curve through ps
    ps = np.asarray(ps, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ps, axis=0), axis=1))]; from scipy.interpolate import PchipInterpolator; return PchipInterpolator(s, ps)(np.linspace(0, s[-1], n))


def ring(theta, a, front, back, power=2.25):          # one height of the body tube: a soft rounded box; theta 0 = front middle, runs to her left
    s, c = np.sin(theta), np.cos(theta); r = lambda x: np.sign(x) * np.abs(x) ** (2 / power); return MID + a * r(s), np.where(c > 0, front, back) * r(c)


def outside(P, quads, skin, skin_quads, band, gap=.010):
    """Lifts the cloth off her skin where it cuts into it, and pulls the neckline tight around her like elastic."""
    from scipy.spatial import cKDTree; from shape import adjacency, normals
    n = normals(skin, skin_quads); tree = cKDTree(skin); A = adjacency(len(P), quads); D = np.asarray(A.sum(1)).ravel()
    def push(p, gap):
        d, i = tree.query(p, k=4); depth = np.einsum("ikj,ikj->ik", p[:, None] - skin[i], n[i]); w = 1 / (d + 1e-4); w /= w.sum(1, keepdims=True); deep = (depth * w).sum(1); m = np.einsum("ik,ikj->ij", w, n[i]); m /= np.linalg.norm(m, axis=1, keepdims=True); return m * np.where((deep < gap) & (d[:, 0] < .16), gap - deep, 0)[:, None]
    loop = P[band].copy(); y = loop[:, 1].copy()
    for _ in range(400): loop = .5 * loop + .25 * (np.roll(loop, 1, 0) + np.roll(loop, -1, 0)); loop[:, 1] = y; m = push(loop, .009); m[:, 1] = 0; loop += m
    for _ in range(60):
        P = P + .35 * (A @ P / D[:, None] - P) * .4; m = push(P, gap); P = P + m; P[band] = loop
    return P


from scipy.interpolate import PchipInterpolator
def pattern(v, joints, skin_quads, own):
    """v = her skin in the pose the top is draped in; joints = shoulder, elbow, wrist per side in that pose."""
    P, quads, tag, cuffs = [], [], [], []; add = lambda p, t: (P.append(np.asarray(p, float)), tag.append(t), len(P) - 1)[2]
    # body tube, row by row: half width, front depth, back depth
    y = np.r_[np.linspace(0, 1, RA + 1)[:-1], 1 + np.linspace(0, 1, RT + 1)]; Y = np.interp(y, [0, 1, 2], [-.388, -.560, -.918]); n = len(Y)
    a = np.interp(Y, [-.918, -.89, -.84, -.70, -.56, -.395], [.236, .282, .286, .276, .278, .276]); f = np.interp(Y, [-.918, -.89, -.84, -.75, -.62, -.50, -.395], [.206, .284, .298, .304, .302, .262, .190]); k = np.interp(Y, [-.918, -.89, -.84, -.7, -.5, -.395], [.108, .158, .170, .170, .178, .185])
    a, f, k = (gaussian_filter1d(x, 1.5) for x in (a, f, k)); body = np.zeros((n, 2 * NF * 0 + NF + 2 * NS + NB), int) - 1; cols = NF + 2 * NS + NB
    edge = np.arcsin(np.clip((SIDE - .02) / .276, 0, 1) ** (2.25 / 2)); th = np.r_[np.linspace(-edge, edge, NF), edge + np.linspace(0, 1, NS + 2)[1:-1] * (np.pi - 2 * edge), np.linspace(np.pi - edge, np.pi + edge, NB), np.pi + edge + np.linspace(0, 1, NS + 2)[1:-1] * (np.pi - 2 * edge)]
    side = np.r_[np.zeros(NF), np.ones(NS), np.zeros(NB), np.ones(NS)].astype(bool); seams = (NF - 1, NF + NS, NF + NS + NB - 1, 0)
    for r in range(n):
        x, z = ring(th, a[r], f[r], k[r]); dip = np.where(z > 0, -.022 * smooth(.12, .30, np.abs(x - MID)), -.045) * (1 - smooth(0, RA, r))         # the neckline sinks a little towards the arms and at the back
        for c in range(cols):
            if r < RA and side[c]: continue
            body[r, c] = add((x[c], Y[r] + dip[c], z[c]), ("body", r, c))
    for r in range(n - 1):
        for c in range(cols):
            q = (body[r, c], body[r + 1, c], body[r + 1, (c + 1) % cols], body[r, (c + 1) % cols])
            if min(q) >= 0: quads.append(q)
    sleeves = {}
    for s, (front, back) in {"L": (NF - 1, NF + NS), "R": (0, NF + NS + NB - 1)}.items():
        m = 1 if s == "L" else -1; sh, el, wr = joints[s]; ax = (el - sh) / np.linalg.norm(el - sh); under = [NF + i for i in range(NS)] if m > 0 else [NF + 2 * NS + NB - 1 - i for i in range(NS)]          # under the arm, from the front seam to the back seam
        rows = RA + RS + 1; grid = np.zeros((rows, NO + 2 + NS), int) - 1          # columns: front seam, outside (front to back), back seam, underarm (back to front)
        HEM = L_ = np.linalg.norm(el - sh) - .175; cut = v[(np.abs((v - sh) @ ax - HEM) < .014) & own[s]]; d_ = cut - sh - ((cut - sh) @ ax)[:, None] * ax; mid_ = np.zeros(3)
        for _ in range(6): near_ = np.linalg.norm(d_ - mid_, axis=1) < .11; mid_ = (d_[near_].max(0) + d_[near_].min(0)) / 2      # only her arm, not the side of her chest next to it
        d_ = d_[near_]; mid_ -= ax * (mid_ @ ax); outward = np.array([m * abs(ax[1]), abs(ax[0]) , 0.]); outward /= np.linalg.norm(outward); fw = np.array([0, 0, 1.]); L = np.linalg.norm(el - sh); thick = np.abs((d_ - mid_) @ outward).max() + .006; round_ = np.abs((d_ - mid_) @ fw).max() + .006; print("cuff", s, "at", round(HEM, 3), "of", round(L, 3), "half sizes", round(thick, 3), round(round_, 3))
        for r in range(rows):
            if r <= RA: grid[r, 0], grid[r, NO + 1] = body[r, front], body[r, back]
            t = r / RA if r <= RA else 1 + (r - RA) / RS                         # 0 neckline, 1 armpit, 2 hem
            along = np.interp(t, [0, 1, 1.75, 2], [.115, .265, HEM - .012, HEM]) ; c0 = sh + ax * along + mid_ * smooth(1.2, 2, t); wide = float(PchipInterpolator([0, .35, 1, 1.45, 1.8, 2], WIDE + [thick])(t)); deep = float(PchipInterpolator([0, .35, 1, 1.45, 1.8, 2], DEEP + [round_])(t))
            if r == RA: grid[r, NO + 2:] = [body[RA, c] for c in under[::-1]]
            a0, a1 = -np.pi / 2, np.pi / 2; F, K = (np.array(P[grid[r, 0]]), np.array(P[grid[r, NO + 1]])) if r <= RA else (None, None)
            for i in range(1, NO + 1):
                u = i / (NO + 1); g = np.pi * (u - .5); p = c0 + outward * wide * np.cos(g) + fw * deep * -np.sin(g)
                if F is not None: near = np.minimum(u, 1 - u) * 2; w = (1 - smooth(0, .75, near)); p = p * (1 - w) + (F * (1 - u) + K * u) * w + outward * wide * .30 * w * smooth(0, .4, near)
                grid[r, i] = add(p, ("sleeve" + s, r, i))
            if r > RA:
                q = smooth(0, 5, r - RA)
                for i, u in [(0, 0.), (NO + 1, 1.)] + [(NO + 2 + j, 1 + (j + 1) / (NS + 1)) for j in range(NS)]:
                    g = np.pi * (u - .5); p = c0 + outward * wide * np.cos(g) + fw * deep * -np.sin(g); top = np.array(P[grid[RA, i]]); p = p * q + (top + ax * (along - .265) * .9 + outward * .02) * (1 - q); grid[r, i] = add(p, ("sleeve" + s, r, i))
        for r in range(rows - 1):
            for i in range(NO + 2 + NS):
                if r < RA and i > NO: continue
                j = (i + 1) % (NO + 2 + NS); q = (grid[r, i], grid[r + 1, i], grid[r + 1, j], grid[r, j]); quads.append(q if m > 0 else q[::-1])
        sleeves[s] = grid; u_ = np.r_[np.arange(NO + 2) / (NO + 1), 1 + (np.arange(NS) + 1) / (NS + 1)]; g_ = np.pi * (u_ - .5); m_ = sh + ax * HEM + mid_; cuffs.append((grid, np.array([m_ + outward * thick * np.cos(x) - fw * round_ * np.sin(x) for x in g_])))
    P = np.array(P); neck = [body[0, c] for c in range(NF)][::-1] ; ringL = list(sleeves["L"][0, 1:NO + 1]); ringR = list(sleeves["R"][0, 1:NO + 1]); band = [body[0, c] for c in range(NF)] + ringL + [body[0, NF + NS + c] for c in range(NB)] + ringR[::-1]
    P = outside(P, np.array(quads), v, skin_quads, band)
    for grid, last in cuffs:                               # the cuff itself: close around her arm; the rows above it follow gradually
        off = last - P[grid[-1]]
        for k in range(8): P[grid[-1 - k]] += off * (1 - k / 8) ** 2
    return dict(v=P, quads=np.array(quads), tag=tag, band=np.array(band), waist=body[-1], body=body, sleeves=sleeves)


if __name__ == "__main__":
    b = pickle.load(open("build/skin-body.pickle", "rb")); pp = json.load(open(sys.argv[1]))[sys.argv[2]]; Q, T = np.array(pp["Q"]), np.array(pp["T"]); v, _ = pose.bend(b["v"], b["W"], b["C"], Q, T); at = {n: i for i, n in enumerate(b["names"])}
    spot = lambda n: pose.turn(Q[at[n]], b["joints"][n][0]) + T[at[n]]; J = {s: [spot(n + "." + s) for n in ("upperarm01", "lowerarm01", "wrist")] for s in "LR"}
    own = {s: b['W'][:, [i for i, n in enumerate(b['names']) if 'arm0' in n and n.endswith('.' + s)]].sum(1) > .7 for s in 'LR'}; g = pattern(v, J, b['quads'], own); print(len(g["v"]), "points", len(g["quads"]), "quads", {s: [p.round(2).tolist() for p in J[s]] for s in J}); np.savez(sys.argv[3], v0=v, f0=b["quads"], c0=(.85, .72, .68), v1=g["v"], f1=g["quads"], c1=(.85, .85, .92)); pickle.dump(dict(g, skin=v, Q=Q, T=T), open("build/top-pattern.pickle", "wb"))
