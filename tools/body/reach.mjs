// Finds arm settings for a pose from where the hand should be. Run: node tools/body/reach.mjs WISHES.json   -> prints controls for moves.js
// A wish: { name, side: 'L'|'R', palm: [x,y,z] (middle of the palm), fingers: [x,y,z] (where they point), back: [x,y,z] (where the back of the hand looks), elbow: [x,y,z] (optional, roughly), trunk: {...},
//   other: name of the pose the other arm is in, so the two never overlap; hand: name from HANDS }
import fs from 'node:fs'; import { Rig, relaxed, q, unit, dot } from '../../app/web/rig.js';
const head = JSON.parse(fs.readFileSync(new URL('../../app/web/body.json', import.meta.url))), rig = new Rig(Object.keys(head.bones), head.bones);
import { Touch } from '../../app/web/touch.js'; import { ARMS, HANDS } from '../../app/web/poses.js'; const touch = new Touch(rig, head);
const KEYS = ['out', 'up', 'fwd', 'roll', 'elbow', 'twist', 'wristUp', 'wristSide'], LOW = [-1, -1, -1, -1.6, .05, -1.5, -1.1, -.45], HIGH = [1, 1, 1, 1.6, 2.45, 1.5, 1.1, .45];
export function where(side, arm, trunk = {}, other = ARMS.side) {
  const c = relaxed(); Object.assign(c, trunk); Object.assign(c[side === 'L' ? 'R' : 'L'], other); Object.assign(c[side], arm); rig.pose(c); const A = rig.arm[side], w = rig.i['wrist.' + side], m = rig.at[rig.i['finger3-1.' + side]], palm = A.wr.map((v, k) => (v * .45 + m[k] * .55));
  return { palm: rig.spot('wrist.' + side, palm), elbow: rig.spot('upperarm02.' + side, A.el), wrist: rig.spot('lowerarm02.' + side, A.wr), back: q.turn(rig.Q[w], A.palm.map(x => -x)), fingers: q.turn(rig.Q[w], A.along), tip: rig.spot('finger3-3.' + side, head.bones['finger3-3.' + side].end) };
}
const egg = p => { const x = (p[0] - .0138) / .30, y = (p[1] + .66) / .55, z = (p[2] - .04) / .25; return Math.max(0, 1 - Math.hypot(x, y, z)); };
export function reach(w) {
  const other = { ...(typeof w.other === 'object' ? w.other : ARMS[w.other ?? 'side']) }; const cost = v => {
    const arm = { ...HANDS[w.hand ?? 'soft'], ...Object.fromEntries(KEYS.map((k, i) => [k, v[i]])) }, n = Math.hypot(v[0], v[1], v[2]), a = where(w.side, arm, w.trunk, other), far = a.palm.reduce((s, x, k) => s + (x - w.palm[k]) ** 2, 0); let c = far * 900 + (n - 1) ** 2 * .5;
    if (w.fingers) c += (1 - dot(a.fingers, unit(w.fingers))) * (w.firm ?? 1.2); if (w.back) c += (1 - dot(a.back, unit(w.back))) * (w.firm ?? 1.2); if (w.elbow) c += a.elbow.reduce((s, x, k) => s + (x - w.elbow[k]) ** 2, 0) * 12;
    c += (egg(a.elbow) + egg(a.wrist)) * 30 * 0 + touch.clash(.003).sum * 2500 + .10 * v[3] ** 2 + .06 * v[5] ** 2 + .30 * v[6] ** 2 + .9 * v[7] ** 2; return c;
  };
  let best = null; for (let s = 0; s < 14; s++) {
    let r = Math.sin(s * 91.7) * 43758.5; const rnd = () => { r = Math.sin(r * 12.9898 + 78.233) * 43758.5453; return r - Math.floor(r); }; let v = [.2 + rnd() * .6, -.9 + rnd() * .9, rnd() * .9 - .1, rnd() * 2 - 1, rnd() * 2, rnd() * 2 - 1, 0, 0], c = cost(v), h = KEYS.map(() => .25);
    for (let it = 0; it < 220; it++) { let moved = false; for (let k = 0; k < 8; k++) for (const d of [1, -1]) { const t = [...v]; t[k] = Math.min(HIGH[k], Math.max(LOW[k], t[k] + d * h[k])); const e = cost(t); if (e < c) { v = t; c = e; h[k] *= 1.35; moved = true; break; } else if (d < 0) h[k] *= .55; } if (!moved && Math.max(...h) < 5e-4) break; }
    if (!best || c < best.c) best = { v, c };
  }
  const n = Math.hypot(...best.v.slice(0, 3)); const arm = Object.fromEntries(KEYS.map((k, i) => [k, +(best.v[i] / (i < 3 ? n : 1)).toFixed(3)])), a = where(w.side, { ...HANDS[w.hand ?? 'soft'], ...arm }, w.trunk, other), t = touch.clash(0); return { arm, inside: (t.worst * 41).toFixed(1) + ' cm ' + t.where, miss: +(Math.hypot(...a.palm.map((x, k) => x - w.palm[k])) * 41).toFixed(1), fingers: w.fingers && +dot(a.fingers, unit(w.fingers)).toFixed(2), back: w.back && +dot(a.back, unit(w.back)).toFixed(2), elbow: a.elbow.map(x => +x.toFixed(2)), tip: a.tip.map(x => +x.toFixed(2)) };
}
if (process.argv[2]?.endsWith(".json")) for (const w of JSON.parse(fs.readFileSync(process.argv[2])).filter((_, i) => !process.argv[3] || i % 4 == process.argv[3])) { const r = reach(w); console.log(w.name.padEnd(14), w.side, JSON.stringify(r.arm).replaceAll("\"", ""), "| off by", r.miss, "cm; inside", r.inside, "; fingers", r.fingers, "back", r.back, "elbow", r.elbow.join(","), "tip", r.tip.join(",")); }
