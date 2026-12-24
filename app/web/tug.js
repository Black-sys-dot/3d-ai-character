// Holding on to her. Press for a second and the spot under the mouse is yours: her braid, a lock, a cheek, an arm, a sleeve, her top or her waist. It follows the hand,
// the rest of her leans the other way, tries to get free now and then and looks cross about it; let go and everything swings back.
//
// Smoothness: the hand goes through two soft filters before anything of her sees it, and all of her follows that one value, so a jerk of the mouse arrives as a heavy pull.
import { q } from './rig.js';

const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), smooth = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * x * (x * (x * 6 - 15) + 10); }, FAR = 7, EYE = [.015, -.45], NECK = [.0138, -.10, -.030];
const REACH = .42, KEYS = ['out', 'up', 'fwd', 'roll', 'elbow'], EASY = [.9, .9, .9, 1.3, 1.4], LOW = { out: -.6, up: -1, fwd: -1, roll: -1.6, elbow: .06 }, HIGH = { out: 1.1, up: .8, fwd: 1.1, roll: 1.6, elbow: 2.4 };
// how much of a pull each part of her takes: lean of her trunk, shift and turn of her hips and chest, and what her head does (- : it leans away, + : it is taken along)
const GIVES = {
  arm: { side: .42, hip: -.05, twist: .48, head: -.55 }, sleeve: { side: .48, hip: -.03, twist: .46, head: -.50 }, cloth: { side: .52, hip: .14, twist: .26, head: -.45 },
  braid: { side: .34, hip: -.04, twist: .14, head: .70 }, head: { side: .56, hip: .07, twist: .16, head: 1 }, lock: { side: .34, hip: -.03, twist: .14, head: .85 }, hip: { side: -.30, hip: .42, twist: .05, head: .30 }, body: { side: .50, hip: .04, twist: .25, head: -.40 },
};
const hanging = p => p[1] < -.03 && p[1] > -.42 && Math.abs(p[0] - .0138) > .085 && Math.abs(p[0] - .0138) < .25;      // one of the two locks beside her face, in her resting head
export const glide = (x, v, to, w, dt) => { const d = x - to, c = v + w * d, e = Math.exp(-w * dt); return [clamp(to + (d + c * dt) * e, 0, 1), (v - w * c * dt) * e]; };      // starts and ends softly
export const flat = (x, y, z) => { const k = FAR / (FAR - z); return [EYE[0] + (x - EYE[0]) * k, EYE[1] + (y - EYE[1]) * k]; };      // where a point of hers is seen in the window

export class Tug {
  constructor({ body, moves, motion, top }) {
    Object.assign(this, { body, moves, motion, top }); this.kind = null; this.held = false; this.want = [0, 0]; this.soft = [0, 0]; this.x = [0, 0]; this.v = [0, 0]; this.k = 0; this.since = 9; this.after = 9; this.peak = 0; this.beat = 0; this.effort = 0; this.t = 0;
    this.arms = Object.fromEntries(['L', 'R'].map(s => [s, { o: KEYS.map(() => 0), shown: KEYS.map(() => 0), keep: 0, keepV: 0 }])); this.kv = 0; this.zero = [0, 0]; this.at = [0, 0, 0]; this.dir = 1;
  }
  get busy() { return this.held || this.k > .01 || Math.hypot(...this.x) > .004; }
  // What of her is at this spot of the window (her units)?
  find(x, y) {
    const { body } = this, { rig, rope, cloth } = body, near = (p, r) => { const [a, b] = flat(p[0], p[1], p[2]); return Math.hypot(a - x, b - y) - r; };
    let best = { d: .012 }; const R = rope.now ?? rope.cloth.p; for (let i = 0; i < rope.n; i++) { const d = near([R[i * 3], R[i * 3 + 1], R[i * 3 + 2]], .068); if (rope.s[i] > .30 && d < best.d) best = { d, kind: 'braid', i, at: [R[i * 3], R[i * 3 + 1], R[i * 3 + 2]] }; }
    const { m } = this.head(); if (y > -.42 && best.kind !== 'braid') { const local = this.local([x, y, .10]); if (hanging(local)) return { kind: 'lock', at: [x, y, .10], local }; }
    if (y > -.13 && best.kind !== 'braid') { const local = this.local([x, y, .10]); if (Math.hypot((local[0] - .0138) / .27, (local[1] - .10) / .36) < 1.08) return { kind: 'head', at: [x, y, .10], local, m }; }
    for (const s of ['L', 'R']) {      // bare arms and hands lie in front of what is behind them
      const A = rig.arm[s], mid = rig.at[rig.i['finger3-1.' + s]], end = rig.at[rig.i['finger3-3.' + s]], P = [[A.el, 'lowerarm01.', .050], [A.wr, 'lowerarm02.', .034], [mid, 'wrist.', .046], [end, 'finger3-2.', .044]].map(([p, b, r]) => ({ p: rig.spot(b + s, p), b: b + s, r }));
      for (let i = 0; i < 3; i++) for (let t = 0; t <= 1; t += .125) { const a = P[i], b = P[i + 1], p = a.p.map((v, k) => v + (b.p[k] - v) * t), d = near(p, a.r + (b.r - a.r) * t); if (d < best.d - (best.kind === 'braid' ? .02 : 0)) best = { d, kind: 'arm', side: s, bone: i === 2 && t > .5 ? 'finger3-1.' + s : t < .5 && i < 2 ? 'lowerarm01.' + s : i === 0 ? 'lowerarm02.' + s : 'wrist.' + s, at: p }; }
    }
    if (best.kind) return best;
    let i = -1, close = .075, z = -9; const S = body.shown; for (let n = 0; n < body.controls; n++) { if (body.firm[n]) continue; const p = [S[n * 3], S[n * 3 + 1], S[n * 3 + 2]], d = near(p, 0); if (d < close && p[2] > z - .02 && (d < .05 || i < 0)) { i = n; z = p[2]; } }
    if (i >= 0) { const at = [S[i * 3], S[i * 3 + 1], S[i * 3 + 2]], on = body.sleeve[i] > .35 && body.side[i]; return on ? { kind: 'sleeve', i, at, side: body.side[i] > 0 ? 'L' : 'R', bone: 'upperarm02.' + (body.side[i] > 0 ? 'L' : 'R') } : { kind: 'cloth', i, at }; }
    return { kind: y < -.88 ? 'hip' : 'body', at: [x, y, .10] };
  }
  head() { const h = this.pose_ ?? { yaw: 0, pitch: 0, roll: 0 }; return { m: q.mul(q.mul(q.axis([0, 1, 0], h.yaw), q.axis([1, 0, 0], h.pitch)), q.axis([0, 0, 1], h.roll)) }; }
  // From the room into her resting head and back.
  local(p) { const { rig } = this.body, i = rig.i.spine01, a = q.turn(q.inv(rig.Q[i]), p.map((v, k) => v - rig.T[i][k])); return q.turn(q.inv(this.head().m), a.map((v, k) => v - NECK[k])).map((v, k) => v + NECK[k]); }
  world(p) { const { rig } = this.body, i = rig.i.spine01, a = q.turn(this.head().m, p.map((v, k) => v - NECK[k])).map((v, k) => v + NECK[k]); return q.turn(rig.Q[i], a).map((v, k) => v + rig.T[i][k]); }
  grab(x, y) {
    const f = this.find(x, y); Object.assign(this, { kind: f.kind, held: true, at: [...f.at], since: 0, after: 9, peak: 0, beat: .1, side: f.side, bone: f.bone, spot: null, home: f.local });
    // Taken again while she still swings: everything goes on from where it is, and the new pull counts from there.
    this.zero = [...this.x]; this.at[0] -= this.x[0]; this.at[1] -= this.x[1]; this.want = [...this.x]; this.soft = [...this.x];
    if (f.bone) { const { rig } = this.body, i = rig.i[f.bone]; this.spot = q.turn(q.inv(rig.Q[i]), f.at.map((v, k) => v - rig.T[i][k])); const k = this.share(); this.hold = [f.at[0] - this.x[0] * k, f.at[1] - this.x[1] * k, f.at[2]]; }
    this.moves.home(); this.motion.action = null; const B = this.body, w = this.grip = { cloth: null, rope: null };
    if (f.kind === 'cloth' || f.kind === 'sleeve') w.cloth = B.hold(f.i, f.kind === 'sleeve' ? .085 : .105); if (f.kind === 'braid') w.rope = B.rope.hold_(f.i, .07); return f.kind;
  }
  pull(dx, dy) { const n = Math.hypot(dx, dy), k = n > 1e-6 ? REACH * Math.tanh(n / REACH) / n : 0; const w = [this.zero[0] + dx * k, this.zero[1] + dy * k], m = Math.hypot(...w); this.want = m > REACH ? w.map(v => v * REACH / m) : w; }
  share() { return this.kind === 'sleeve' ? .45 : 1; }
  release() { if (!this.held) return; this.held = false; this.after = 0; this.peak = Math.max(this.peak, Math.hypot(...this.x) / .22); this.want = [0, 0]; }
  step(dt) {
    this.t += dt; this.since += dt; this.after += dt; const n = 4, h = dt / n, w = this.held ? 15 : 10.5, z = this.held ? 1 : .55; for (let s = 0; s < n; s++) for (let i = 0; i < 2; i++) { this.soft[i] += (this.want[i] - this.soft[i]) * (1 - Math.exp(-h * (this.held ? 20 : 15))); this.v[i] += (w * w * (this.soft[i] - this.x[i]) - 2 * z * w * this.v[i]) * h; this.x[i] += this.v[i] * h; }
    [this.k, this.kv] = glide(this.k, this.kv, this.held ? 1 : 0, this.held ? 15 : 11, dt); if (this.busy || this.after < 2) { this.moves.next = Math.max(this.moves.next, this.moves.t + 4); this.motion.nextIdle = Math.max(this.motion.nextIdle, this.motion.t + 5); }
    [this.far, this.farV] = glide(this.far ?? 0, this.farV ?? 0, clamp(Math.hypot(...this.x) / .26, 0, 1), 14, dt); const far = this.far; if (this.held) this.peak = Math.max(this.peak, far); this.beat = (this.beat + dt * (.36 + .22 * far)) % 1; [this.effort, this.effortV] = glide(this.effort, this.effortV ?? 0, far * this.k * (.5 - .5 * Math.cos(2 * Math.PI * this.beat)) ** 1.6, 16, dt);      // now and then she gathers herself and pulls the other way
    if (Math.abs(this.x[0]) > .02 && this.held) this.dir += (Math.sign(this.x[0]) - this.dir) * (1 - Math.exp(-dt * 5));
  }
  // Her face: startled, then cross; eyes squeezed shut while she strains; after a real tug a short "hmph" with her chin up.
  face(goal) {
    const to = (k, v, w) => { goal[k] += (v - goal[k]) * w; }, k = this.k * smooth(.22, .60, this.since), start = this.held ? smooth(0, .10, this.since) * smooth(.55, .28, this.since) : 0, e = this.effort, huff = this.huff();
    if (start > 0) for (const [n, v] of [['lids', .98], ['brow', .8], ['frown', 0], ['mouth', .22], ['smile', -.1]]) to(n, v, start);
    if (k > .001) { goal.mood = 1; for (const [n, v] of [['frown', .80], ['brow', .30 - .15 * e], ['smile', -.42], ['puff', 1.2], ['blush', 1], ['lower', .22 + .4 * e], ['lids', .90 - .84 * smooth(.55, .85, e)], ['mouth', .10 * e]]) to(n, v, k); }
    if (huff > .001) { goal.mood = 1; for (const [n, v] of [['frown', .55], ['brow', .40], ['smile', -.30], ['puff', 1.2], ['lids', .04], ['blush', 1], ['mouth', 0]]) to(n, v, huff); }
    if (this.held) { const p = flat(this.at[0] + this.x[0], this.at[1] + this.x[1], .1), you = this.beat > .62; this.motion.spot = you ? [0, 0] : [clamp(Math.atan((p[0] - .0138) / 2.45), -.5, .5), clamp(Math.atan((p[1] - .10) / 2.45), -.34, .30)]; this.motion.nextSpot = this.motion.t + .4; this.motion.led = this.motion.t + .05; }
  }
  huff() { return this.held || this.peak < .3 ? 0 : smooth(.30, .75, this.after) * smooth(1.95, 1.35, this.after) * Math.min(1, this.peak * 1.4); }
  // Her body, on top of whatever she is doing. Before touch.keep and body.pose.
  apply(c, dt) {
    if (!this.kind) return; const g = this.g ??= { ...GIVES[this.kind] }; for (const n in g) g[n] += (GIVES[this.kind][n] - g[n]) * (1 - Math.exp(-dt * 8)); const [X, Y] = this.x, e = this.effort, far = this.far, give = 1 - .85 * e, ux = X * give, uy = Y * give, shake = far * this.k * .030 * Math.sin(this.t * 8.5) * smooth(.2, 1, e), h = this.huff(), up = clamp((this.at[1] + 1.1) / .9, 0, 1);
    c.side += ux * g.side; c.hipX += ux * g.hip; c.twist += ux * g.twist + shake * .4; c.hipTilt -= ux * .06; c.hipTurn += ux * .10; c.chestUp += clamp(uy, -.3, .4) * .28 * up; c.bend += clamp(-uy, -.2, .4) * .32 * up + far * this.k * .02; c.hipY += clamp(uy, -.3, .3) * .05;
    const H = c.head; if (g.head > 0) { H.roll -= ux * .62 * g.head; H.yaw += ux * .55 * g.head; H.pitch -= uy * .55 * g.head; } else { H.roll -= ux * .55 * g.head; H.yaw += ux * .25 * -g.head; } H.yaw += shake * 1.6 - h * this.dir * .20; H.pitch -= h * .085; H.roll += h * this.dir * .035;
    for (const s of ['L', 'R']) { const a = c[s], w = far * this.k * (1 - .8 * (a.rests ?? 0)) * (1 - this.arms[s].keep); a.shrug += w * .22 + e * .12 * (1 - this.arms[s].keep); a.elbow += w * .30; a.out += w * .07; a.index += w * .12; a.middle += w * .14; a.ring += w * .16; a.pinky += w * .16; }      // the free arm tenses up
    for (const s of ['L', 'R']) this.arm(c, s, dt);
  }
  // The arm that is held: the smallest change of its joints that brings the held spot to the hand.
  arm(c, side, dt) {
    const A = this.arms[side], mine = this.spot && this.side === side, held = this.held && mine; [A.keep, A.keepV] = glide(A.keep, A.keepV, held ? 1 : 0, held ? 16 : 8, dt); if (A.keep < .002 && !held) { A.o.fill(0); A.shown.fill(0); return; }
    const { rig } = this.body, a = c[side], base = KEYS.map(k => a[k]), k = this.share(), give = 1 - .30 * this.effort, o = A.o, set = v => KEYS.forEach((n, i) => { a[n] = clamp(base[i] + v[i], Math.min(LOW[n], base[i]), Math.max(HIGH[n], base[i])); }), goal = mine ? [this.hold[0] + this.x[0] * k * give, this.hold[1] + this.x[1] * k * give] : null, see = v => { set(v); rig.pose(c); const p = rig.spot(this.bone, this.spot); return [p[0] - goal[0], p[1] - goal[1], (p[2] - this.hold[2]) * .35]; };
    if (mine) for (let it = 0; it < 2; it++) {
      const r = see(o), J = KEYS.map((_, i) => { const v = [...o]; v[i] += .02; const s = see(v); return s.map((x, m) => (x - r[m]) / .02); }), L = .010, n = KEYS.length, M = Array.from({ length: n }, (_, i) => [...KEYS.map((_, j) => J[i][0] * J[j][0] + J[i][1] * J[j][1] + J[i][2] * J[j][2] + (i === j ? L * EASY[i] : 0)), -(J[i][0] * r[0] + J[i][1] * r[1] + J[i][2] * r[2]) - L * EASY[i] * o[i]]);
      for (let i = 0; i < n; i++) { let b = i; for (let j = i + 1; j < n; j++) if (Math.abs(M[j][i]) > Math.abs(M[b][i])) b = j; [M[i], M[b]] = [M[b], M[i]]; for (let j = 0; j < n; j++) if (j !== i) { const f = M[j][i] / M[i][i]; for (let m = i; m <= n; m++) M[j][m] -= f * M[i][m]; } }
      for (let i = 0; i < n; i++) o[i] = clamp(o[i] + clamp(M[i][n] / M[i][i], -.12, .12), -1.6, 1.6);
    }
    const s = 1 - Math.exp(-dt * 16); for (let i = 0; i < o.length; i++) A.shown[i] += (o[i] - A.shown[i]) * s; set(A.shown.map(v => v * A.keep));
    a.rests = (a.rests ?? 0) * (1 - A.keep); a.wristUp *= 1 - .7 * A.keep; a.wristSide *= 1 - .6 * A.keep; const f = A.keep * (.10 + .30 * this.far); for (const n of ['index', 'middle', 'ring', 'pinky']) a[n] = a[n] + (Math.max(a[n], .30) - a[n]) * A.keep + f * .5; a.shrug += A.keep * this.far * .18;
  }
  // What the live cloth, the braid and her head need to know: where the held spot should be now.
  hand(chestTurn) { return { on: this.kind, by: this.grip, k: this.held ? this.k : this.k ** 1.5, x: this.x[0] - this.zero[0], y: this.x[1] - this.zero[1], z: .42 * Math.hypot(this.x[0] - this.zero[0], this.x[1] - this.zero[1]) }; }
  // The held lock or cheek itself stretches a little further than her head turns.
  stretch() {
    if (this.kind !== 'lock' || !this.home) return null; const now = this.world(this.home), d = [this.at[0] + this.x[0] - now[0], this.at[1] + this.x[1] - now[1], 0], n = Math.hypot(...d), most = .11, k = n > 1e-6 ? most * Math.tanh(n / most) / n : 0, { rig } = this.body; const v = q.turn(q.inv(this.head().m), q.turn(q.inv(rig.Q[rig.i.spine01]), d.map(a => a * k))), on = this.held ? this.k : Math.min(1, Math.hypot(...this.x) / .05) * this.k;
    return { at: this.home, by: v.map(a => a * on) };
  }
}

// Her head mode: no arms, cloth or live braid here, so her head goes along and everything on it, and the held spot gives a little. Units as in the half-body mode.
export class HeadTug {
  constructor(motion) { this.motion = motion; Object.assign(this, { held: false, want: [0, 0], soft: [0, 0], x: [0, 0], v: [0, 0], zero: [0, 0], at: [0, .1], k: 0, kv: 0, far: 0, farV: 0, effort: 0, effortV: 0, beat: 0, t: 0, since: 9, after: 9, peak: 0, dir: 1 }); }
  get busy() { return this.held || this.k > .01 || Math.hypot(...this.x) > .004; }
  grab(x, y) { Object.assign(this, { held: true, since: 0, after: 9, peak: 0, beat: .1, zero: [...this.x], at: [x, y] }); this.want = [...this.x]; this.soft = [...this.x]; this.motion.action = null; return 'head'; }
  pull(dx, dy) { Tug.prototype.pull.call(this, dx, dy); }
  release() { Tug.prototype.release.call(this); }
  huff() { return Tug.prototype.huff.call(this); }
  step(dt) { this.moves ??= { next: 0, t: 0 }; Tug.prototype.step.call(this, dt); }
  face(goal) { this.at[2] = 0; Tug.prototype.face.call(this, goal); }
  apply(f) {      // f: what motion.js wants this frame; gives back the same with the pull on top
    const [X, Y] = this.x, e = this.effort, give = 1 - .6 * e, low = this.at[1] < -.12 ? .8 : 1, shake = this.far * this.k * .045 * Math.sin(this.t * 8.5) * smooth(.2, 1, e), h = this.huff(), lim = (v, m) => m * Math.tanh(v / m);
    return { ...f, headYaw: lim(f.headYaw + X * 1.9 * low * give + shake - h * this.dir * .18, .34), headPitch: lim(f.headPitch - Y * 1.3 * low * give - h * .08, .20), headRoll: lim(f.headRoll - X * 1.5 * give + h * this.dir * .03, .18) };
  }
  stretch() { if (!hanging(this.at)) return null; const n = Math.hypot(...this.x), most = .075, k = n > 1e-6 ? most * Math.tanh(n / .14) / n : 0; return { at: this.at, by: [this.x[0] * k, this.x[1] * k, 0] }; }
}
