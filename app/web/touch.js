// Her sense of her own body: where her arms, hands and trunk are, and how to keep them from passing through each other. Poses and moves don't have to care:
// whatever they ask for, Touch.keep() nudges the arms just far enough apart, softly. tools/body/reach.mjs uses the same measure to find poses.
import { q } from './rig.js';

const CLOTH = .016, NUDGE = ['out', 'up', 'fwd', 'elbow'], clamp = (v, a, b) => v < a ? a : v > b ? b : v;

export class Touch {
  constructor(rig, head) {
    this.rig = rig; this.o = head.outline; this.trunk = rig.i.spine03; this.cones = { L: [], R: [] }; const J = head.bones;
    for (const s of ['L', 'R']) {
      const a = rig.arm[s], put = (b0, p0, r0, b1, p1, r1, kind) => this.cones[s].push({ i: rig.i[b0 + '.' + s], p: p0, r0, k: rig.i[b1 + '.' + s], e: p1, r1, kind, a: [0, 0, 0], b: [0, 0, 0] });
      put('upperarm02', a.sh.map((v, k) => v + (a.el[k] - v) * .35), .066 + CLOTH, 'upperarm02', a.el, .056 + CLOTH, 'upper'); put('lowerarm01', a.el, .054, 'lowerarm02', a.wr, .034, 'fore');
      for (const f of [2, 3, 4, 5]) { const k = J[`finger${f}-1.${s}`].at, t = J[`finger${f}-3.${s}`]; put('wrist', a.wr.map((v, n) => v + (k[n] - v) * .22), .030, `finger${f}-1`, k, .028, 'hand'); put(`finger${f}-1`, k, .024, `finger${f}-2`, J[`finger${f}-3.${s}`].at, .020, 'hand'); put(`finger${f}-3`, t.at, .020, `finger${f}-3`, t.end, .017, 'hand'); }
      put('finger1-2', J['finger1-2.' + s].at, .026, 'finger1-3', J['finger1-3.' + s].end, .020, 'hand');
    }
    this.give = { L: NUDGE.map(() => 0), R: NUDGE.map(() => 0) }; this.speed = { L: NUDGE.map(() => 0), R: NUDGE.map(() => 0) }; this.want = { L: NUDGE.map(() => 0), R: NUDGE.map(() => 0) };
  }
  place() { const { Q, T } = this.rig; for (const s of ['L', 'R']) for (const c of this.cones[s]) { const x = q.turn(Q[c.i], c.p), y = q.turn(Q[c.k], c.e); for (let n = 0; n < 3; n++) { c.a[n] = x[n] + T[c.i][n]; c.b[n] = y[n] + T[c.k][n]; } } }
  // How deep a ball lies in her trunk (negative: how far away it is).
  inTrunk(p, r) {
    const { rig, o } = this, Q = rig.Q[this.trunk], T = rig.T[this.trunk], v = q.turn(q.inv(Q), [p[0] - T[0], p[1] - T[1], p[2] - T[2]]), x = v[0] - o.middle[0], z = v[2] - o.middle[1], d = Math.hypot(x, z), y = (v[1] - o.low) / (o.high - o.low) * (o.rows - 1); if (y < 0 || y > o.rows - 1) return -1;
    const a = ((Math.atan2(x, z) / (2 * Math.PI)) * o.round + o.round) % o.round, i = Math.min(o.rows - 2, y | 0), k = (a | 0) % o.round, m = (k + 1) % o.round, f = y - i, g = a - (a | 0), R = (n, w) => o.reach[n * o.round + w]; return ((R(i, k) * (1 - g) + R(i, m) * g) * (1 - f) + (R(i + 1, k) * (1 - g) + R(i + 1, m) * g) * f - d) * .92 + r;
  }
  // Nearest distance of two cones, minus their thickness.
  apart(A, B) {
    const p = A.a, r = B.a; let ux = A.b[0] - p[0], uy = A.b[1] - p[1], uz = A.b[2] - p[2], vx = B.b[0] - r[0], vy = B.b[1] - r[1], vz = B.b[2] - r[2], wx = p[0] - r[0], wy = p[1] - r[1], wz = p[2] - r[2];
    const a = ux * ux + uy * uy + uz * uz, b = ux * vx + uy * vy + uz * vz, c = vx * vx + vy * vy + vz * vz, d = ux * wx + uy * wy + uz * wz, e = vx * wx + vy * wy + vz * wz, D = a * c - b * b; let s = D > 1e-9 ? clamp((b * e - c * d) / D, 0, 1) : 0, t = (b * s + e) / c; if (t < 0) { t = 0; s = clamp(-d / a, 0, 1); } else if (t > 1) { t = 1; s = clamp((b - d) / a, 0, 1); }
    return Math.hypot(wx + ux * s - vx * t, wy + uy * s - vy * t, wz + uz * s - vz * t) - (A.r0 + (A.r1 - A.r0) * s) - (B.r0 + (B.r1 - B.r0) * t);
  }
  // How much she passes through herself in the rig's present pose: sum of squared depths; worst: the deepest place. air: distance she keeps.
  clash(air = .004) {
    this.place(); let sum = 0, worst = 0, where = ''; const add = (d, n) => { if (d > 0) { sum += d * d; if (d > worst) { worst = d; where = n; } } };
    for (const s of ['L', 'R']) for (const c of this.cones[s]) { if (c.kind === 'upper') continue; for (const t of c.kind === 'fore' ? [.45, .7, 1] : [.2, 1]) add(this.inTrunk([0, 1, 2].map(n => c.a[n] + (c.b[n] - c.a[n]) * t), c.r0 + (c.r1 - c.r0) * t) + air - .050 * (this.rests?.[s] ?? 0), `${s} ${c.kind} in trunk`); }
    for (const x of this.cones.L) for (const y of this.cones.R) { if (x.kind === 'upper' && y.kind === 'upper') continue; add(air - this.apart(x, y), `L ${x.kind} in R ${y.kind}`); }
    return { sum, worst, where };
  }
  // Moves the arms of pose c apart where they would meet. Works out the smallest change that helps and lets it in and out like a soft spring, so nobody sees it happen.
  keep(c, dt) {
    if (this.off) return c; this.rests = { L: c.L.rests ?? 0, R: c.R.rests ?? 0 };      // a hand that rests on her hip may touch it
    const { rig, want, give, speed } = this, base = { L: NUDGE.map(k => c.L[k]), R: NUDGE.map(k => c.R[k]) }, set = w => { for (const s of ['L', 'R']) NUDGE.forEach((k, i) => c[s][k] = base[s][i] + w[s][i]); }, cost = () => { set(want); rig.pose(c); let e = this.clash(.006).sum * 60; for (const s of ['L', 'R']) for (const v of want[s]) e += v * v * .010; return e; };
    for (let turn = 0; turn < 3; turn++) {                   // one look is enough most of the time; more only while something is really in the way
      const e0 = cost(); if (e0 < 1e-5 || (turn && e0 < .02)) break;
      const grad = [], h = .012; for (const s of ['L', 'R']) for (let i = 0; i < NUDGE.length; i++) { const v = want[s][i]; want[s][i] = v + h; const e = cost(); want[s][i] = v; grad.push([s, i, (e - e0) / h]); }
      const g2 = grad.reduce((a, g) => a + g[2] ** 2, 0); if (g2 < 1e-10) break;
      let step = Math.min(e0 / g2, .12 / Math.sqrt(g2)), n = 0; const old = { L: [...want.L], R: [...want.R] }; for (; n < 4; n++) { for (const [s, i, g] of grad) want[s][i] = clamp(old[s][i] - g * step, -.8, .8); if (cost() < e0) break; step *= .4; } if (n === 4) { want.L = old.L; want.R = old.R; break; }
    }
    const w = 16, n = 3, k = Math.min(dt, 1 / 20) / n; for (const s of ['L', 'R']) for (let i = 0; i < NUDGE.length; i++) for (let m = 0; m < n; m++) { speed[s][i] += (w * w * (want[s][i] - give[s][i]) - 2 * w * speed[s][i]) * k; give[s][i] += speed[s][i] * k; }
    set(give); return c;
  }
}
