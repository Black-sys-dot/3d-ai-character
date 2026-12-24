// Her skeleton. An animation sets a few natural controls (where an upper arm points, how far an elbow bends, how much a finger curls ...);
// this file shares each of them over all the bones that take part, the way a body does it. Plain numbers in, one turn and one shift per bone out.
// Space: x to the viewer's right, y up, z towards the viewer. L = her left arm, the viewer's right.

export const q = {
  id: () => [0, 0, 0, 1],
  axis(a, t) { const n = Math.hypot(...a) || 1, s = Math.sin(t / 2) / n; return [a[0] * s, a[1] * s, a[2] * s, Math.cos(t / 2)]; },
  mul: (a, b) => [a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0], a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]],
  inv: a => [-a[0], -a[1], -a[2], a[3]], back: a => [-a[0], -a[1], -a[2], a[3]], dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], unit: a => { const n = Math.hypot(...a) || 1; return a.map(v => v / n); },
  turn(a, v) { const [x, y, z, w] = a, tx = 2 * (y * v[2] - z * v[1]), ty = 2 * (z * v[0] - x * v[2]), tz = 2 * (x * v[1] - y * v[0]); return [v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx]; },
  arc(a, b) { const d = dot(a, b); if (d < -.9999) return [0, 0, 1, 0]; const c = cross(a, b), w = 1 + d, n = Math.hypot(...c, w); return [c[0] / n, c[1] / n, c[2] / n, w / n]; },
  lerp: (a, b, t) => a.map((v, i) => v + (b[i] - v) * t),
  part(a, k) { const s = a[3] < 0 ? -1 : 1, t = 2 * Math.acos(Math.min(1, a[3] * s)); return t < 1e-6 ? [0, 0, 0, 1] : q.axis([a[0] * s, a[1] * s, a[2] * s], t * k); },
};
export const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], unit = a => { const n = Math.hypot(...a) || 1; return [a[0] / n, a[1] / n, a[2] / n]; };
const soft = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// Controls of one arm. out/fwd/up: where the upper arm points (out = away from her body); roll: turns the elbow around it; elbow: 0 straight .. 2.5 folded;
// twist: palm forwards (-) or backwards (+); wristUp, wristSide; curl per finger (thumb first) 0 flat .. 1 fist; spread. shrug lifts the shoulder.
export const ARM = { out: .36, fwd: .02, up: -.93, roll: 0, elbow: .30, twist: 0, wristUp: 0, wristSide: 0, thumb: .18, index: .16, middle: .22, ring: .27, pinky: .30, spread: 0, shrug: 0 };
export const TRUNK = { bend: 0, side: 0, twist: 0, hipX: 0, hipY: 0, hipZ: 0, hipTurn: 0, hipTilt: 0, chestUp: 0 };
export const relaxed = () => ({ ...TRUNK, L: { ...ARM }, R: { ...ARM } });
const FINGERS = ['thumb', 'index', 'middle', 'ring', 'pinky'];

export class Rig {
  constructor(names, joints) {                              // joints: name -> { at, end, parent }
    this.names = names; this.at = names.map(n => joints[n].at); this.up = names.map(n => names.indexOf(joints[n].parent)); this.i = Object.fromEntries(names.map((n, i) => [n, i]));
    this.order = []; const seen = new Set(), go = i => { if (i < 0 || seen.has(i)) return; go(this.up[i]); seen.add(i); this.order.push(i); }; names.forEach((_, i) => go(i));
    this.turns = names.map(q.id); this.shift = [0, 0, 0]; this.Q = names.map(q.id); this.T = names.map(() => [0, 0, 0]);
    this.arm = {}; const J = n => joints[n];
    for (const s of ['L', 'R']) {
      const sh = J('upperarm01.' + s).at, el = J('lowerarm01.' + s).at, wr = J('wrist.' + s).at, e0 = unit(sub(el, sh)), f0 = unit(sub(wr, el)), n0 = unit(cross(e0, f0)), k = f => J(`finger${f}-1.${s}`);
      const across = unit(sub(k(5).at, k(2).at)), along = unit(sub(k(3).at, wr)), palm = unit(s === 'L' ? cross(across, along) : cross(along, across));      // out of her palm
      const fingers = FINGERS.map((_, f) => [1, 2, 3].map(j => { const b = J(`finger${f + 1}-${j}.${s}`), d = unit(sub(b.end, b.at)); return f ? unit(cross(palm, d)) : null; }));
      const t = J('finger1-2.' + s), td = unit(sub(t.end, t.at)), tip = unit(cross(td, unit(sub(k(4).at, t.at))));              // the thumb closes towards the ring finger's root
      this.arm[s] = { sh, el, wr, e0, f0, n0, a0: Math.acos(dot(e0, f0)), upper: Math.hypot(...sub(el, sh)), lower: Math.hypot(...sub(wr, el)), palm, along, across, fingers, tip, side: s === 'L' ? 1 : -1 };
    }
  }
  set(name, turn) { this.turns[this.i[name]] = turn; }
  // Fills this.turns from controls c.
  pose(c) {
    const { set } = this, S = (n, t) => this.set(n, t), bend = [.10, .20, .25, .25, .20], names = ['spine05', 'spine04', 'spine03', 'spine02', 'spine01'];
    names.forEach((n, i) => S(n, q.mul(q.axis([0, 1, 0], c.twist * [.05, .15, .25, .30, .25][i]), q.mul(q.axis([0, 0, 1], -c.side * bend[i]), q.axis([1, 0, 0], c.bend * bend[i] - (c.chestUp ?? 0) * [0, 0, .2, .4, .4][i])))));
    S('root', q.mul(q.axis([0, 1, 0], c.hipTurn), q.axis([0, 0, 1], c.hipTilt))); this.shift = [c.hipX, c.hipY, c.hipZ];
    for (const s of ['L', 'R']) this.poseArm(s, c[s]);
    return this.solve();
  }
  poseArm(s, a) {
    const A = this.arm[s], m = A.side, S = (n, t) => this.set(n + '.' + s, t), E = unit([a.out * m, a.up, a.fwd]);
    // The shoulder girdle goes along: collarbone and shoulder blade lift as the arm rises, and swing forwards when it reaches forwards or across.
    const lift = .44 * soft(-.80, .95, E[1]) - .09 + a.shrug * .28, ahead = .30 * soft(.15, 1, E[2]) * soft(.9, .1, E[0] * m) - .22 * soft(-.1, -.9, E[2]), girdle = q.mul(q.axis([0, 1, 0], -m * ahead), q.axis([0, 0, 1], m * lift));
    const c1 = q.part(girdle, .55), c2 = q.mul(q.inv(c1), girdle); S('clavicle', c1); S('shoulder01', c2);
    const swing = q.arc(A.e0, E), upper = q.mul(q.inv(girdle), swing);
    S('upperarm01', q.mul(upper, q.axis(A.e0, a.roll * m * .35))); S('upperarm02', q.axis(A.e0, a.roll * m * .65));
    const tw = a.twist * m; S('lowerarm01', q.mul(q.axis(A.n0, a.elbow - A.a0), q.axis(A.f0, tw * .22))); S('lowerarm02', q.axis(A.f0, tw * .48));
    S('wrist', q.mul(q.axis(A.f0, tw * .30), q.mul(q.axis(A.palm, -a.wristSide * m), q.axis(A.across, -a.wristUp * m))));
    const cup = (a.ring + a.pinky) / 2 * .16; for (let k = 1; k < 5; k++) S('metacarpal' + k, q.axis(A.fingers[k][0], -m * cup * [0, 0, .1, .55, 1][k]));
    for (let f = 1; f < 5; f++) { const c = a[FINGERS[f]], fan = m * a.spread * [0, 1, .15, -.55, -1.2][f] * .22; S(`finger${f + 1}-1`, q.mul(q.axis(A.palm, fan), this.curl(A, f, 0, c * 1.35 - .10))); S(`finger${f + 1}-2`, this.curl(A, f, 1, c * 1.70 - .08)); S(`finger${f + 1}-3`, this.curl(A, f, 2, c * 1.05 - .05)); }
    const t = a.thumb; S('finger1-1', q.axis(A.tip, t * .55 - .08)); S('finger1-2', q.axis(A.tip, t * .65 - .05)); S('finger1-3', q.axis(A.tip, t * .95 - .05));
  }
  curl(A, f, j, t) { return q.axis(A.fingers[f][j], -A.side * t * A.side); }
  // Turns of single bones -> where every bone is: point p of the resting body goes to Q p + T.
  solve() {
    for (const i of this.order) {
      const u = this.up[i], h = this.at[i], P = u < 0 ? [0, 0, 0, 1] : this.Q[u], base = u < 0 ? add(h, this.shift) : add(q.turn(P, h), this.T[u]), Q = q.mul(P, this.turns[i]); this.Q[i] = Q; this.T[i] = sub(base, q.turn(Q, h));
    }
    return this;
  }
  spot(name, p) { const i = this.i[name]; return add(q.turn(this.Q[i], p), this.T[i]); }
}
