// node drape.mjs IN OUT.f32 FRAMES [WEIGHT OF THE SLEEVES]  : lets the top fall on her until it rests
import fs from 'fs'; import { Cloth } from '../../app/web/cloth.js';
const [, , inp, out, frames, weight = '1'] = process.argv, f = n => { const b = fs.readFileSync(inp + n); return new Float32Array(b.buffer, b.byteOffset, b.length / 4); };
const { lo, step, dim } = JSON.parse(fs.readFileSync(inp + '.json')), sdf = f('.sdf'), puff = f('.puff'), cloth = new Cloth(f('.points'), f('.threads'), f('.free'), { steps: 24, gravity: 5, drag: 2.5 }), [X, Y, Z] = dim, GAP = .0085; cloth.speed = 2.5;
const at = (x, y, z) => { x = Math.min(X - 1.001, Math.max(0, x)); y = Math.min(Y - 1.001, Math.max(0, y)); z = Math.min(Z - 1.001, Math.max(0, z)); const i = x | 0, j = y | 0, k = z | 0, u = x - i, v = y - j, w = z - k, o = (i * Y + j) * Z + k, A = Y * Z, l = (a, b, t) => a + (b - a) * t;
  return l(l(l(sdf[o], sdf[o + 1], w), l(sdf[o + Z], sdf[o + Z + 1], w), v), l(l(sdf[o + A], sdf[o + A + 1], w), l(sdf[o + A + Z], sdf[o + A + Z + 1], w), v), u); };
function collide(p, j, old) {
  const x = (p[j] - lo[0]) / step, y = (p[j + 1] - lo[1]) / step, z = (p[j + 2] - lo[2]) / step, d = at(x, y, z); if (d >= GAP) return;
  let a = at(x + .5, y, z) - at(x - .5, y, z), b = at(x, y + .5, z) - at(x, y - .5, z), c = at(x, y, z + .5) - at(x, y, z - .5); const n = Math.hypot(a, b, c) || 1, k = Math.min(GAP - d, .02) / n; p[j] += a * k; p[j + 1] += b * k; p[j + 2] += c * k;
  const fr = .35; p[j] += (old[j] - p[j]) * fr; p[j + 1] += (old[j + 1] - p[j + 1]) * fr; p[j + 2] += (old[j + 2] - p[j + 2]) * fr;      // cotton doesn't slide freely on skin
}
const t = performance.now(); for (let i = 0; i < +frames; i++) cloth.frame(1 / 60, { collide, before: (k, h) => { for (let j = 0; j < puff.length; j++) if (puff[j]) cloth.p[j * 3 + 1] += (5 - weight) * h * h * cloth.free[j]; } });
let fast = 0; for (const v of cloth.v) fast = Math.max(fast, Math.abs(v)); console.log('fastest point', fast.toFixed(3), ((performance.now() - t) / 1000).toFixed(1) + ' s'); fs.writeFileSync(out, Buffer.from(Float32Array.from(cloth.p).buffer));
