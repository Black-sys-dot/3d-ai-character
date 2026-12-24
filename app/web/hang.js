// Upside down: carried up to the top edge of the screen she holds on there with her hips and hangs head down. The picture rolls round, and everything loose follows the real "down":
// her braid, sleeves and bows (body.js), the two locks beside her face (her.js), and her arms, which dangle past her head.
import { VIEW } from './half.js';
const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), smooth = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
export const SHIFT = .25;                                    // hanging, she sits this much further into the edge, so that her hands have room
// Limp arms, in the joints of poses.js.
const LIMP = { L: { out: .40, up: .90, fwd: .16, roll: -1.35, elbow: .40, twist: .10, wristUp: .10, wristSide: 0, thumb: .30, index: .20, middle: .24, ring: .28, pinky: .32, spread: -1.2, shrug: .10 } };
LIMP.R = { ...LIMP.L, elbow: .50, fwd: .22, out: .38 };
const FALL = [[4.7, .52], [4.3, .56]];              // left and right arm: how fast each falls, how much it swings out
export class Hang {
  on = false; a = 0; v = 0; t = 0; arm = { L: [0, 0], R: [0, 0] }; low = { L: 0, R: 0 }; lock = [0, 0]; lockV = [0, 0]; since = 9; was = 0; wave = 9;
  get busy() { return this.on || Math.abs(this.a) > .002 || Math.abs(this.v) > .01; }
  get much() { return clamp(this.a / Math.PI, 0, 1); }       // 0 upright, 1 upside down
  get down() { return [-Math.sin(this.a), -Math.cos(this.a), 0]; }      // where "down" is for her
  set(on, now = false) { if (on === this.on) return; this.on = on; this.since = now ? 5 : 0; if (now) { this.a = on ? Math.PI : 0; this.v = 0; for (const s of ['L', 'R']) this.arm[s] = [on ? 1 : 0, 0]; this.lock = on ? [2.7, 2.7] : [0, 0]; } }
  step(dt) {
    this.t += dt; this.since += dt; this.wave += dt; const n = 6, h = Math.min(dt, 1 / 20) / n, goal = this.on ? Math.PI : 0;
    for (let i = 0; i < n; i++) {
      const w = 5.2, z = .62; this.v += (w * w * (goal - this.a) * Math.min(1, .15 + this.since * 2.2) - 2 * z * w * this.v) * h; this.a += this.v * h;      // she tips over, swings a little past it and comes to rest
      const m = this.much; ['L', 'R'].forEach((s, k) => { const A = this.arm[s], [q, c] = FALL[k]; A[1] += (q * q * (smooth(.12, .92, m) - A[0]) - 2 * c * q * A[1]) * h; A[0] += A[1] * h; this.low[s] += (A[1] - this.low[s]) * (1 - Math.exp(-h * 9)); });
      // each lock is a pendulum on her temple: out and round, never through her face
      for (let k = 0; k < 2; k++) { const side = k ? 1 : -1, want = side * Math.sin(this.lock[k] * side + this.a), out = this.on ? .35 : 0; this.lockV[k] += (-46 * want * 1 + 46 * out * m - 6.5 * this.lockV[k]) * h; this.lock[k] += this.lockV[k] * h; if (this.lock[k] < 0) { this.lock[k] = 0; this.lockV[k] = Math.max(0, this.lockV[k]); } if (this.lock[k] > 2.75) { this.lock[k] = 2.75; this.lockV[k] = Math.min(0, this.lockV[k]) - this.lockV[k] * .15; } }
    }
    if (!this.on && Math.abs(this.a) < .002 && Math.abs(this.v) < .01) { this.a = this.v = 0; }
  }
  // Her arms and body, on top of the pose moves.js made.
  apply(c) {
    if (!this.busy && Math.abs(this.arm.L[0]) < .002 && Math.abs(this.arm.R[0]) < .002) return; const m = this.much, t = this.t;
    for (const [s, o] of [['L', 0], ['R', 1.9]]) {
      const A = this.arm[s], w = clamp(A[0], 0, 1.12), L = LIMP[s], j = c[s], lag = clamp(this.low[s], -3, 3), hi = s === 'L' ? smooth(0, .35, this.wave) * smooth(2.6, 2.0, this.wave) * m : 0;
      for (const k in L) j[k] += (L[k] - j[k]) * Math.min(w, 1); j.out += 1.1 * Math.min(w, 1) * Math.max(0, 1 - w);      // they swing out and round, not straight through
      const far = w - Math.min(w, 1); j.out -= far * .9; j.elbow += clamp(lag * .10, -.25, .45) * m; j.wristUp -= lag * .07 * m; for (const k of ['index', 'middle', 'ring', 'pinky']) j[k] += clamp(lag * .03, -.1, .12) * m;
      j.out += (.030 * Math.sin(t * 1.15 + o) + .015 * Math.sin(t * .63 + o * 2)) * m - this.v * .035 * m; j.fwd += .035 * Math.sin(t * .92 + o + 1) * m; j.elbow += .05 * Math.sin(t * 1.15 + o - .6) * m; j.wristSide += .06 * Math.sin(t * 1.15 + o - 1.1) * m;
      j.out += hi * .78; j.up -= hi * .42; j.elbow += hi * (.10 + .16 * Math.sin(this.wave * 11)); j.wristSide += hi * .34 * Math.sin(this.wave * 11 - .6);      // she waves to the side: the bent arm would go behind her head
      if (hi) for (const k of ['index', 'middle', 'ring', 'pinky']) j[k] *= 1 - .8 * hi; if (j.rests) j.rests *= 1 - Math.min(1, w);
    }
    c.side += (.028 * Math.sin(t * .80) - clamp(this.v, -6, 6) * .020) * m; c.twist += .022 * Math.sin(t * .47 + 1) * m; c.hipX *= 1 - m; c.hipTilt *= 1 - m; c.bend += (-c.bend * .6 - .02) * m; c.head.roll += .03 * Math.sin(t * .80 - .7) * m;
  }
  // First a fright, then the sulk again, with the blood in her cheeks.
  face(g) {
    const k = smooth(0, .12, this.since) * smooth(1.35, .75, this.since); if (k > .001) for (const [n, v] of [['lids', 1.08], ['brow', 1], ['frown', 0], ['mouth', .42], ['smile', -.05], ['puff', .3]]) g[n] += (v - g[n]) * k;
    const m = this.much * (1 - k); g.blush += (1 - g.blush) * m; const hi = smooth(0, .3, this.wave) * smooth(2.8, 2.1, this.wave); if (hi > .001) { for (const [n, v] of [['smile', .5], ['frown', 0], ['brow', .5], ['puff', .9], ['lids', .9]]) g[n] += (v - g[n]) * hi; }
  }
  // The picture: turned around the middle of the window. P: the projection of an upright her; aspect: width over height.
  picture(P, aspect) {
    const c = Math.cos(this.a), s = Math.sin(this.a), up = SHIFT * 2 / (VIEW.top - VIEW.bottom) * smooth(0, 1, this.much), e = P.elements, o = P.clone(), x = o.elements;
    for (let i = 0; i < 16; i += 4) { const a = e[i], b = e[i + 1], w = e[i + 3]; x[i] = a * c - b * s / aspect; x[i + 1] = a * s * aspect + b * c + up * w; } return o;
  }
  // A spot in the window (0..1 from the left and the top) as if she stood upright, and back; and a movement the same way.
  spot(x, y, aspect) { const up = SHIFT / (VIEW.top - VIEW.bottom) * smooth(0, 1, this.much), c = Math.cos(this.a), s = Math.sin(this.a), a = (x - .5) * aspect, b = .5 - y - up; return [(a * c + b * s) / aspect + .5, .5 - (b * c - a * s)]; }
  back(x, y, aspect) { const up = SHIFT / (VIEW.top - VIEW.bottom) * (this.on ? 1 : 0), k = this.on ? -1 : 1; return [(x - .5) * k + .5, .5 - ((.5 - y) * k + up)]; }
  way(dx, dy) { const c = Math.cos(this.a), s = Math.sin(this.a); return [dx * c - dy * s, dy * c + dx * s]; }      // y counts downwards
}
