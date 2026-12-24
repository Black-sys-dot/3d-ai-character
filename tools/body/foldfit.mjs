// Crosses her arms the way people do: the right forearm underneath with its hand tucked in at the left elbow, the left forearm on top with its hand resting on the right upper arm.
// Both arms are solved together, because each is the place the other rests on. node tools/body/foldfit.mjs [seed]
import fs from 'node:fs'; import { Rig, relaxed, q, unit, dot, sub } from '../../app/web/rig.js'; import { Touch } from '../../app/web/touch.js';
const head = JSON.parse(fs.readFileSync(new URL('../../app/web/body.json', import.meta.url))), rig = new Rig(Object.keys(head.bones), head.bones), touch = new Touch(rig, head);
const JK = ['out', 'up', 'fwd', 'roll', 'elbow', 'twist', 'wristUp', 'wristSide', 'thumb', 'index', 'middle', 'ring', 'pinky'], N = JK.length;
const LO = [.0, -1, -.3, -1.2, 1.0, -1.4, -.8, -.40, 0, .08, .08, .08, .08], HI = [.75, -.55, .8, 1.5, 2.35, 1.4, .8, .40, .35, .5, .5, .5, .5];
const trunk = { bend: -.02 }, tip = (f, s) => rig.spot(`finger${f}-3.${s}`, head.bones[`finger${f}-3.${s}`].end), near = (p, a, b) => { const d = sub(b, a), t = Math.min(1, Math.max(0, dot(sub(p, a), d) / dot(d, d))); return [Math.hypot(...p.map((x, k) => x - a[k] - d[k] * t)), t]; };
function look(v) {
  const c = relaxed(); Object.assign(c, trunk); ['L', 'R'].forEach((s, n) => { JK.forEach((k, i) => c[s][k] = v[n * N + i]); c[s].spread = -2.1; c[s].shrug = 0; }); rig.pose(c); const o = {};
  for (const s of ['L', 'R']) { const A = rig.arm[s], w = rig.i['wrist.' + s], m = rig.at[rig.i['finger3-1.' + s]]; o[s] = { sh: rig.spot('upperarm01.' + s, A.sh), el: rig.spot('upperarm02.' + s, A.el), wr: rig.spot('lowerarm02.' + s, A.wr), palm: rig.spot('wrist.' + s, A.wr.map((x, k) => x * .45 + m[k] * .55)), back: q.turn(rig.Q[w], A.palm.map(x => -x)), along: q.turn(rig.Q[w], A.along), tips: [2, 3, 4, 5].map(f => tip(f, s)) }; }
  return o;
}
const W = JSON.parse(process.argv[3] ?? '{}'), aim = { eL: [.42, -.79, .28], eR: [-.40, -.80, .20], palmL: [-.21, -.62, .32], palmR: [.25, -.72, .20], ...W };
function cost(v) {
  const { L, R } = look(v), d2 = (a, b) => a.reduce((s, x, k) => s + (x - b[k]) ** 2, 0); let c = touch.clash(.007).sum * 9000;
  c += d2(L.el, aim.eL) * 30 + d2(R.el, aim.eR) * 30 + d2(L.palm, aim.palmL) * 45 + d2(R.palm, aim.palmR) * 160;
  { const [, t] = near(R.palm, L.el, L.wr), z = L.el[2] + (L.wr[2] - L.el[2]) * t; c += Math.max(0, R.palm[2] - z + .075) ** 2 * 900 + Math.max(0, -.80 - R.palm[1]) ** 2 * 300; }      // tucked in behind the other forearm, not hanging below it
  c += (1 - dot(L.along, unit([-.90, .30, -.30]))) * 2 + (1 - dot(L.back, unit([-.25, .15, 1]))) * 1.6 + (1 - dot(R.along, unit([.95, .05, -.25]))) * 2 + (1 - dot(R.back, unit([.2, .1, 1]))) * 1.2;
  for (const t of L.tips) c += (near(t, R.sh, R.el)[0] - .098) ** 2 * 25;                                   // the fingers lie on the other upper arm
  for (const n of [0, N]) { const l = Math.hypot(v[n], v[n + 1], v[n + 2]); c += (l - 1) ** 2 * .5 + .06 * v[n + 3] ** 2 + .05 * v[n + 5] ** 2 + .5 * v[n + 6] ** 2 + 1.0 * v[n + 7] ** 2 + .3 * (v[n + 8] - .15) ** 2; for (let k = 9; k < 12; k++) c += 4 * (v[n + k + 1] - v[n + k] - .035) ** 2; c += .3 * (v[n + 9] - .16) ** 2; }
  return c;
}
let best = null; const seed = +(process.argv[2] ?? 0); for (let s = 0; s < 6; s++) {
  let r = Math.sin((s + seed * 11) * 91.7 + 2) * 43758.5; const rnd = () => { r = Math.sin(r * 12.9898 + 78.233) * 43758.5453; return r - Math.floor(r); }; const g = [.151, -.84, .521, 1.0, 1.945, -.5, -.1, .04, .2, .14, .16, .18, .20, .20, -.86, .45, 1.1, 1.8, -.2, 0, 0, .2, .15, .18, .21, .24]; let v = [...LO, ...LO].map((l, i) => { const h = HI[i % N], w = i < N ? .15 : s % 2 ? .4 : 1; return Math.min(h, Math.max(l, (w < 1 ? g[i] : (l + h) / 2) + (rnd() - .5) * w * (h - l))); }), c = cost(v), h = v.map(() => .25);
  for (let it = 0; it < 420; it++) { let mv = false; for (let k = 0; k < v.length; k++) for (const d of [1, -1]) { const t = [...v]; t[k] = Math.min(HI[k % N], Math.max(LO[k % N], t[k] + d * h[k])); const e = cost(t); if (e < c) { v = t; c = e; h[k] *= 1.4; mv = true; break; } else if (d < 0) h[k] *= .55; } if (!mv && Math.max(...h) < 1e-3) break; }
  if (!best || c < best.c) best = { v, c };
}
const f = x => +x.toFixed(3), o = look(best.v), t = touch.clash(0), arm = n => { const l = Math.hypot(...best.v.slice(n, n + 3)); return Object.fromEntries(JK.map((k, i) => [k, f(best.v[n + i] / (i < 3 ? l : 1))])); }, p = a => a.map(x => +x.toFixed(2));
console.log(JSON.stringify({ cost: f(best.c), inside_mm: Math.round(t.worst * 410), where: t.where, L: arm(0), R: arm(N) })); for (const s of ['L', 'R']) console.log(s, 'elbow', p(o[s].el), 'wrist', p(o[s].wr), 'palm', p(o[s].palm), 'tips', p(o[s].tips[1]), 'back', p(o[s].back), 'along', p(o[s].along));
