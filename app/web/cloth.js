// Cloth: points joined by threads that keep their length (position based dynamics with many small steps, Macklin et al. 2019).
// Used twice: tools/body/drape.mjs lets her top fall into its resting folds, app/web/body.js moves it live.
export class Cloth {
  // points: flat x y z; threads: [a, b, length, softness] flat (softness 0 = never stretches); free: 1 / weight per point, 0 = held.
  constructor(points, threads, free, { steps = 8, gravity = 2.4, drag = 1.2, calm = 0, dead = 0, even = false } = {}) {
    const n = points.length / 3; this.n = n; this.p = Float64Array.from(points); this.old = Float64Array.from(points); this.v = new Float64Array(n * 3); this.free = Float64Array.from(free);
    const m = threads.length / 4; this.a = new Uint32Array(m); this.b = new Uint32Array(m); this.len = new Float64Array(m); this.soft = new Float64Array(m);
    for (let i = 0; i < m; i++) { this.a[i] = threads[i * 4]; this.b[i] = threads[i * 4 + 1]; this.len[i] = threads[i * 4 + 2]; this.soft[i] = threads[i * 4 + 3]; }
    Object.assign(this, { steps, gravity, drag, calm, dead, even });      // calm: how fast neighbouring points take on each other's speed (1/s): cloth swallows small trembling; dead: 1 = being pushed out of her body gives no speed, so cloth lands on her and never bounces
  }
  // How much of the way a spring that would settle within 1 / rate seconds pulls in one small step. It balances against weight at the same place whatever the length of the step.
  // even: the cloth keeps its own clock with steps that are always equally long, whatever the length of a frame; reached tells how far through the frame it got (the rest is done next time).
  static spring(rate, h) { const K = (Math.exp(rate / 420) - 1) * 176400 * h * h; return K / (1 + K); }
  // One frame. before(k) may move held points for step k (0..1 through the frame); collide(p, i3, old) pushes a point out of her body.
  frame(dt, { before, collide, pull } = {}) {
    const { p, old, v, free, a, b, len, soft, n } = this, even = this.even, h = even ? 1 / (60 * this.steps) : dt / this.steps, late = even ? this.late ?? 0 : 0, steps = even ? Math.floor((dt + late) / h + 1e-6) : this.steps, m = a.length, keep = Math.exp(-this.drag * h), g = this.gravity * h, hh = 1 / (h * h), top = this.speed ?? 6;
    for (let s = 0; s < steps; s++) {
      for (let i = 0, j = 0; i < n; i++, j += 3) {
        old[j] = p[j]; old[j + 1] = p[j + 1]; old[j + 2] = p[j + 2]; if (!free[i]) continue;
        v[j + 1] -= g; let x = v[j] * keep, y = v[j + 1] * keep, z = v[j + 2] * keep; const q = Math.hypot(x, y, z); if (q > top) { x *= top / q; y *= top / q; z *= top / q; } p[j] += x * h; p[j + 1] += y * h; p[j + 2] += z * h;
      }
      if (before) before(even ? ((s + 1) * h - late) / dt : (s + 1) / steps, h);
      for (let k = 0; k < m; k++) {
        const i = a[k] * 3, j = b[k] * 3, wa = free[a[k]], wb = free[b[k]], w = wa + wb; if (!w) continue;
        const x = p[j] - p[i], y = p[j + 1] - p[i + 1], z = p[j + 2] - p[i + 2], d = Math.sqrt(x * x + y * y + z * z) || 1e-9, f = (d - len[k]) / (d * (w + soft[k] * hh));
        p[i] += x * f * wa; p[i + 1] += y * f * wa; p[i + 2] += z * f * wa; p[j] -= x * f * wb; p[j + 1] -= y * f * wb; p[j + 2] -= z * f * wb;
      }
      if (pull) pull(h);
      if (collide) for (let i = 0, j = 0, e = this.dead; i < n; i++, j += 3) if (free[i]) { const x = p[j], y = p[j + 1], z = p[j + 2]; collide(p, j, old, i); if (e) { old[j] += (p[j] - x) * e; old[j + 1] += (p[j + 1] - y) * e; old[j + 2] += (p[j + 2] - z) * e; } }
      for (let i = 0, j = 0; i < n; i++, j += 3) { v[j] = (p[j] - old[j]) / h; v[j + 1] = (p[j + 1] - old[j + 1]) / h; v[j + 2] = (p[j + 2] - old[j + 2]) / h; }
      if (this.calm) { const c = 1 - Math.exp(-this.calm * h); for (let k = 0; k < m; k++) { const i = a[k] * 3, j = b[k] * 3, wa = free[a[k]], wb = free[b[k]], w = wa + wb; if (!w) continue; for (let d = 0; d < 3; d++) { const g = (v[j + d] - v[i + d]) * c / w; v[i + d] += g * wa; v[j + d] -= g * wb; } } }
    }
    if (even) { this.late = Math.max(0, dt + late - steps * h); this.reached = 1 - this.late / dt; }
  }
}
