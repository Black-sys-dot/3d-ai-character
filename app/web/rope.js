// Her long braid as a soft rope: a few points joined by threads. Each one knows where the braid would lie if it only followed her body;
// from there it swings freely, never sinks into her, and settles back slowly. The knot behind her head turns with her head.
import * as THREE from 'three';
import { Cloth } from './cloth.js';
import { q } from './rig.js';

const NECK = [.0138, -.10, -.030], DROP = 13;
export class Rope {
  constructor(data, get, flat0) {
    const n = this.n = data.count; this.step = data.step; for (const k of ['position', 'rest', 'pivot', 'bone', 'share', 'skin', 'skinNormal', 'thick', 's']) this[k] = get(data[k]);
    this.hold = Float32Array.from({ length: n }, (_, i) => { const y = this.rest[i * 3 + 1], z = this.rest[i * 3 + 2], x = Math.min(1, Math.max(0, ((y + .09) * -.64 + (z + .12) * .77) / .30)); return 1 - x * x * (3 - 2 * x); });      // as in her.js
    // Down to the shoulder it is carried along; further down it gets freer and freer.
    const free = Array.from({ length: n }, (_, i) => this.s[i] < .27 ? 0 : 1), smooth = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); };
    this.ease = Float32Array.from(this.s, s => 26 * (1 - smooth(.27, .50, s)) + 1.7 * (1 - .55 * smooth(.6, 1.1, s)));
    const threads = [], far = (a, b) => Math.hypot(...[0, 1, 2].map(k => this.rest[a * 3 + k] - this.rest[b * 3 + k])); for (let i = 0; i < n; i++) { if (i + 1 < n) threads.push(i, i + 1, far(i, i + 1), 0); if (i + 2 < n) threads.push(i, i + 2, far(i, i + 2), this.s[i] > .82 ? 4e-4 : 6e-5); if (i + 4 < n) threads.push(i, i + 4, far(i, i + 4), this.s[i] > .74 ? 3e-3 : 5e-4); }
    this.cloth = new Cloth(this.rest, threads, free, { steps: 8, gravity: 0, drag: 1.5, calm: 30, dead: 1, even: true }); this.goal = new Float64Array(n * 3); this.was = new Float64Array(n * 3); this.at = new Float64Array(n * 3); this.dir = new Float64Array(n * 3); this.spin = Array.from({ length: n }, () => [0, 0, 0, 1]); this.fresh = true; this.flat0 = flat0; this.most = this.usual = .0025;      // how far one small step may push it: softly, or it hops where two things press on it
    this.sheet = new THREE.DataTexture(new Float32Array(n * 12), n, 3, THREE.RGBAFormat, THREE.FloatType); this.sheet.image.data.set(Array.from({ length: n }, (_, i) => [...this.rest.slice(i * 3, i * 3 + 3), 1]).flat(), n * 8);
  }
  // Somebody holds the braid at point i.
  hold_(i, wide) { const now = this.now ?? this.cloth.p; return { w: Float64Array.from({ length: this.n }, (_, j) => this.cloth.free[j] ? Math.exp(-(((j - i) * this.step / wide) ** 2)) : 0), from: Float64Array.from(now), i }; }
  // Q, T: turn and shift of every bone; head: { pitch, yaw, roll }; push(p, j, thickness): keeps a point out of her arms; travel(k): puts her arms where they are at part k of the frame.
  // Upside down (hang.js): d is where down is for her, much how far she has turned over. The whole braid gets free, falls past her head and swings there.
  low = [0, -1, 0]; over = 0; hang(d, much) { this.low = [...d]; const was_ = this.over; this.over = much; if ((much > 0) !== (was_ > 0)) for (let i = 0; i < this.n; i++) if (this.s[i] < .27) this.cloth.free[i] = much > 0 && this.s[i] > .09 ? 1 : 0; }
  // Her head with all its hair as one round shape: the hanging braid lies against it, never in it.
  round(p, j, w) {      // out at her own side, never across her face
    const a = .315 + w, b = .42 + w, c = .29 + w, X = -.90, Z = .43, v = (p[j + 1] - .12) / b, m = 1 - v * v; if (m <= 0) return; const u = (p[j] - NECK[0]) / a, z = (p[j + 2] + .03) / c, x = X / a, y = Z / c, A = x * x + y * y, B = u * x + z * y, C = u * u + z * z - m; if (C >= 0 && B >= 0) return; const D = B * B - A * C; if (D <= 0) return;
    const far = (-B + Math.sqrt(D)) / A, k = Math.min(Math.max(0, far), .006) * this.over; p[j] += X * k; p[j + 2] += Z * k;
  }
  wind = [0, 0];      // pushes her braid while her whole window is dragged along (half.js)
  frame(dt, Q, T, head, push, travel, tug = null) {
    const { n, bone, share, goal, was, at, dir, cloth } = this, add = (o, v, s) => { o[0] += v[0] * s; o[1] += v[1] * s; o[2] += v[2] * s; }, v3 = (a, j) => [a[j], a[j + 1], a[j + 2]], down = new Float64Array(n * 3), turnHead = q.mul(q.mul(q.axis([0, 1, 0], head.yaw ?? 0), q.axis([1, 0, 0], head.pitch ?? 0)), q.axis([0, 0, 1], head.roll ?? 0)); was.set(goal);
    for (let i = 0; i < n; i++) {
      const j = i * 3, pv = v3(this.pivot, j), c = [0, 0, 0], r = [0, 0, 0, 0], r0 = [0, 0, 0, 0], f = Q[bone[i * 4]], f0 = this.flat0[bone[i * 4]];
      for (let k = 0; k < 4; k++) { const s = share[i * 4 + k]; if (!s) continue; const b = bone[i * 4 + k], a = Q[b], a0 = this.flat0[b], sg = q.dot(a, f) < 0 ? -s : s, s0 = q.dot(a0, f0) < 0 ? -s : s; for (let m = 0; m < 4; m++) { r[m] += sg * a[m]; r0[m] += s0 * a0[m]; } add(c, q.turn(a, pv), s); add(c, T[b], s); }
      const turn = q.unit(r), first = q.unit(r0), move = (p, h) => { let x = p; if (h > 0) { const t = q.turn(turnHead, [p[0] - NECK[0], p[1] - NECK[1], p[2] - NECK[2]]); x = p.map((a, m) => a + (t[m] + NECK[m] - a) * h); } const y = q.turn(turn, [x[0] - pv[0], x[1] - pv[1], x[2] - pv[2]]); return [y[0] + c[0], y[1] + c[1], y[2] + c[2]]; };
      goal.set(move(v3(this.position, j), this.hold[i]), j); at.set(move(v3(this.skin, j), 0), j); const back = q.mul(turn, q.back(first)); dir.set(q.turn(back, v3(this.skinNormal, j)), j); const d = q.turn(back, [0, -1, 0]); down[j] = (this.low[0] - d[0] * (1 - this.over)) * DROP; down[j + 1] = (this.low[1] - d[1] * (1 - this.over)) * DROP; down[j + 2] = (this.low[2] - d[2] * (1 - this.over)) * DROP;
      this.spin[i] = q.mul(back, q.part(turnHead, this.hold[i]));
    }
    if (this.fresh) { was.set(goal); cloth.p.set(goal); cloth.v.fill(0); cloth.late = 0; this.fresh = false; }
    const live = cloth.p, p = live; let part = 0;
    cloth.frame(Math.min(dt, 1 / 18), {
      before: (k, h) => { part = k; travel?.(k); for (let i = 0, j = 0; i < n; i++, j += 3) if (!cloth.free[i]) for (let m = 0; m < 3; m++) p[j + m] = was[j + m] + (goal[j + m] - was[j + m]) * k; else for (let m = 0; m < 3; m++) p[j + m] += (down[j + m] + (m < 2 ? this.wind[m] : 0)) * h * h; },
      pull: h => { for (let i = 0, j = 0; i < n; i++, j += 3) if (cloth.free[i]) { const k = Cloth.spring(this.ease[i] * (1 - this.over) ** 2, h); for (let m = 0; m < 3; m++) p[j + m] += (was[j + m] + (goal[j + m] - was[j + m]) * part - p[j + m]) * k; }
        if (tug && tug.k > .001) { const { w, from } = tug.by.rope, L = tug.last ?? tug, x = L.x + (tug.x - L.x) * part, y = L.y + (tug.y - L.y) * part, z = L.z + (tug.z - L.z) * part, k = Cloth.spring(34 * tug.k, h); for (let i = 0, j = 0; i < n; i++, j += 3) if (w[i] > .02) { const a = k * w[i]; p[j] += (from[j] + x - p[j]) * a; p[j + 1] += (from[j + 1] + y - p[j + 1]) * a; p[j + 2] += (from[j + 2] + z * .5 - p[j + 2]) * a; } } },
      collide: (a, j, old, i) => { const d = (a[j] - at[j]) * dir[j] + (a[j + 1] - at[j + 1]) * dir[j + 1] + (a[j + 2] - at[j + 2]) * dir[j + 2], w = this.thick[i]; if (this.over > .02) this.round(a, j, w); if (d < w) { const k = Math.min(w - d, this.most) * (1 - this.over); a[j] += dir[j] * k; a[j + 1] += dir[j + 1] * k; a[j + 2] += dir[j + 2] * k; } push(a, j, w); },
    });
    const now = this.now ??= new Float64Array(n * 3), rest = 1 - cloth.reached; for (let i = 0; i < n * 3; i++) now[i] = live[i] + (goal[i] - was[i]) * rest;
    const o = this.sheet.image.data, way = (a, i) => { const x = Math.max(0, i - 1) * 3, y = Math.min(n - 1, i + 1) * 3, d = [a[y] - a[x], a[y + 1] - a[x + 1], a[y + 2] - a[x + 2]], l = Math.hypot(...d) || 1; return d.map(k => k / l); };
    const x = Math.min(1, this.over * 4), turnedOver = x * x * (3 - 2 * x); let last = [0, 0, 0, 1];      // hanging the other way round, the shortest turn is no help (it twists the tip): there each piece takes over the turn of the one before it
    for (let i = 0; i < n; i++) { const j = i * 3, a = way(goal, i), b = way(now, i); let r = q.arc(a, b); if (turnedOver) { last = q.unit(q.mul(q.arc(q.turn(last, a), b), last)); const s = q.dot(r, last) < 0 ? -1 : 1; r = q.unit(r.map((v, m) => v * (1 - turnedOver) + last[m] * s * turnedOver)); } o.set([now[j], now[j + 1], now[j + 2], 0], i * 4); o.set(q.mul(r, this.spin[i]), (n + i) * 4); } this.sheet.needsUpdate = true;
  }
}
// Every hair rides on the four rope points around it (a smooth curve, so it never kinks).
export const ROPE = `
uniform highp sampler2D uRope; uniform float uStep;
in float along;
vec3 spun(vec4 q, vec3 v) { vec3 t = 2. * cross(q.xyz, v); return v + q.w * t + cross(q.xyz, t); }
void ride(inout vec3 p, inout vec3 n) {
  float last = float(textureSize(uRope, 0).x - 4), x = clamp(along / uStep, 0., last + .999), i = floor(x), f = x - i, g = 1. - f; vec4 w = vec4(g * g * g, 3. * f * f * f - 6. * f * f + 4., 3. * g * g * g - 6. * g * g + 4., f * f * f) / 6.; vec3 at = vec3(0.), nn = vec3(0.);
  for (int k = 0; k < 4; k++) { int b = int(i) + k; vec4 r = texelFetch(uRope, ivec2(b, 1), 0); at += w[k] * (texelFetch(uRope, ivec2(b, 0), 0).xyz + spun(r, p - texelFetch(uRope, ivec2(b, 2), 0).xyz)); nn += w[k] * spun(r, n); }
  p = at; n = nn;
}
`;
