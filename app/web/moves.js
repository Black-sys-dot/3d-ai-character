// How her body moves in the half-body mode. A move is a short list of poses with the time she reaches each; everything between is worked out here.
//
// Softness comes from one rule: every joint always travels on a curve that starts with the place, speed and acceleration it has right now
// (a quintic). A move can break off any other at any moment and nothing ever jumps, stops dead or jerks. Around that lie: a small delay from
// shoulder to elbow to wrist to fingers, so hands follow through; breathing; slow shifts of weight; and her chest following her eyes.
import { TRUNK, ARM } from './rig.js';
import { ARMS, HANDS } from './poses.js';

const TAU = Math.PI * 2, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), ease = t => t * t * t * (t * (t * 6 - 15) + 10), drift = (t, s) => (Math.sin(t * .31 + s) + .6 * Math.sin(t * .73 + s * 2.1) + .3 * Math.sin(t * 1.37 + s * 3.7)) / 1.9;
const FACE = ['headYaw', 'headPitch', 'headRoll', 'gazeX', 'gazeY', 'lids', 'smile', 'brow', 'frown', 'mouth', 'blush', 'lower', 'puff'];      // the same names as in motion.js
const LAG = { shrug: -.05, out: 0, up: 0, fwd: 0, roll: .03, elbow: .05, twist: .09, wristUp: .11, wristSide: .11, thumb: .13, index: .13, middle: .15, ring: .17, pinky: .19, spread: .13 };      // seconds each joint comes later than her shoulder

// One value on its way through a list of knots [time, value].
class Track {
  constructor(x) { this.x = x; this.v = 0; this.a = 0; this.knots = []; this.c = null; }
  go(t, knots) { this.knots = knots; this.plan(t); }
  plan(t) {
    const k = this.knots[0]; if (!k) { this.c = null; return; }
    const T = Math.max(k[0] - t, .12), n = this.knots[1], d1 = (k[1] - this.x) / T, d2 = n ? (n[1] - k[1]) / Math.max(n[0] - k[0], .12) : 0, v1 = d1 * d2 > 0 ? 2 * d1 * d2 / (d1 + d2) : 0;      // passes a knot without stopping when it goes on the same way
    const h = k[1] - this.x - this.v * T - this.a * T * T / 2, dv = v1 - this.v - this.a * T, da = -this.a;
    this.c = [this.x, this.v, this.a / 2, (10 * h - 4 * dv * T + da * T * T / 2) / T ** 3, (-15 * h + 7 * dv * T - da * T * T) / T ** 4, (6 * h - 3 * dv * T + da * T * T / 2) / T ** 5]; this.t0 = t; this.T = T;
  }
  step(t) {
    while (this.c) {
      const s = Math.min(t - this.t0, this.T), [a, b, c, d, e, f] = this.c; this.x = a + s * (b + s * (c + s * (d + s * (e + s * f)))); this.v = b + s * (2 * c + s * (3 * d + s * (4 * e + s * 5 * f))); this.a = 2 * c + s * (6 * d + s * (12 * e + s * 20 * f));
      if (t < this.t0 + this.T) return this.x; const end = this.t0 + this.T; this.knots.shift(); if (this.knots.length) this.plan(end); else { this.c = null; this.v = this.a = 0; }
    }
    return this.x;
  }
}

// Moves. at: when she gets there (seconds). L / R: a name from poses.js, or [name, changes]. trunk and face values by name. wave: how strongly that hand swings.
// under: the arm that lies underneath; it arrives first and leaves last (gap seconds), so the two never have to pass through each other.
// hold: [least, most] seconds she stays there. The way back to her resting pose is added by itself: back = how long it takes.
const OVER = { out: .33, up: -.62, fwd: .80, elbow: 1.72, wristUp: .16, wristSide: .06, index: .22, middle: .26, ring: .30, pinky: .33, spread: -1.2, shrug: .14 };      // on its way over the other arm: lifted off her, wrist leading, fingers loose
export const MOVES = {
  // Hi! Both hands come up beside her chin while the elbows stay down, and wave out and in together from the forearms, once in .7 s (measured on the user's reference).
  // Her head and body only bob a little with it, the smile stays small and closed. The upper arms hardly move, so the sleeves rest.
  greet: { act: 'greet', back: .9, keys: [
    { at: .80, L: ['paw', { shrug: .10 }], R: ['paw', { shrug: .10 }], trunk: { chestUp: .022, nod: .010, tilt: .030 }, face: { gazeX: 0, gazeY: 0, headYaw: 0, headPitch: 0, headRoll: 0, brow: .30, smile: .28, puff: 1.2, mouth: 0, lids: .70, lower: .15, blush: 1 } },
    { at: 1.10, wave: { L: 1, R: 1 }, face: { smile: .30, brow: .22 } },
    { at: 2.00, trunk: { tilt: -.020 }, face: { lids: .66, lower: .22 } },
    { at: 3.05, L: ['paw', { shrug: .08 }], R: ['paw', { shrug: .08 }], wave: { L: .9, R: .9 }, trunk: { tilt: .020, nod: .010 }, face: { smile: .30, puff: 1.2 } },
    { at: 3.55, L: ['paw', { shrug: .04, index: .16, middle: .19, ring: .22, pinky: .25 }], R: ['paw', { shrug: .04, index: .16, middle: .19, ring: .22, pinky: .25 }], wave: { L: 0, R: 0 } },
    { at: 4.45, L: 'side', R: 'hip', trunk: { tilt: .006, chestUp: 0, nod: 0 }, face: { smile: .26, puff: .55, lower: .08, brow: .10, lids: .70, gazeX: 0, gazeY: 0, blush: .8 } }] },
  stretch: { slow: 1.2, back: 1.7, keys: [
    { at: .8, L: ['side', { elbow: 1.1, fwd: .35, shrug: .1 }], R: ['side', { elbow: 1.1, fwd: .35, shrug: .1 }], trunk: { bend: .05 }, face: { lids: .5, headPitch: .05 } },
    { at: 2.1, L: ['overhead', { elbow: 1.28, shrug: .2 }], R: ['overhead', { elbow: 1.28, shrug: .2 }], trunk: { bend: -.06, chestUp: .10, hipY: .006 }, face: { lids: .2, headPitch: -.12, brow: .5 } },
    { at: 3.1, L: ['overhead', { elbow: 1.02, shrug: .55 }], R: ['overhead', { elbow: 1.02, shrug: .55 }], trunk: { bend: -.10, chestUp: .16, side: .10, hipY: .014 }, face: { lids: .06, headPitch: -.15, headRoll: .08, smile: .4, mouth: .15 } },
    { at: 4.5, L: ['overhead', { elbow: 1.02, shrug: .5 }], R: ['overhead', { elbow: 1.02, shrug: .5 }], trunk: { bend: -.09, chestUp: .15, side: -.11, hipY: .012 }, face: { lids: .06, headRoll: -.08, smile: .5 } },
    { at: 5.5, L: ['wave', { up: -.1, elbow: 1.9 }], R: ['wave', { up: -.1, elbow: 1.9 }], trunk: { bend: 0, chestUp: .03, side: 0, hipY: 0 }, face: { lids: .55, headPitch: 0, headRoll: 0, mouth: 0, smile: .5 } }] },
  think: { under: 'R', gap: 0.3, slow: 1.1, back: 1.3, keys: [
    { at: 1.15, L: 'chin', R: 'support', trunk: { side: .05, bend: .035, twist: -.05, hipX: .012 }, face: { headRoll: .09, headPitch: .04, gazeX: -.5, gazeY: .45, lids: .62, frown: .25 } },
    { at: 2.4, L: ['chin', { index: .22, middle: .42, wristUp: -.12 }], face: { gazeX: .35, gazeY: .5, headRoll: .06 }, hold: [1.2, 3.5] },
    { at: 3.4, L: ['chin', { index: .44 }], face: { gazeX: 0, gazeY: 0, smile: .45, brow: .4, headRoll: .10, lids: .74 }, hold: [.6, 1.4] }] },
  // She crosses her arms: a breath in, the right arm slides across her waist, the left one lifts over it and nestles down on top, and then her shoulders sink. After a while her fingers drum on her sleeve.
  fold: { under: 'R', gap: .30, slow: 1.12, back: .95, keys: [
    { at: .36, R: ['roundR', { shrug: .08 }] },
    { at: .67, L: ['foldL', OVER], R: ['acrossR', { shrug: .12 }], trunk: { chestUp: .055, bend: -.02, side: 0, twist: 0 }, face: { headPitch: -.02 } },
    { at: 1.16, L: ['foldL', { shrug: .10 }], R: ['foldR', { shrug: .08 }], trunk: { chestUp: .03, side: -.02, twist: .03, hipX: -.010 } },
    { at: 1.62, L: ['foldL', { shrug: -.03 }], R: ['foldR', { shrug: -.03 }], trunk: { bend: .004, chestUp: -.012, side: -.03, twist: .05, hipX: -.014 }, face: { headRoll: -.05, headPitch: .02 }, hold: [1.6, 3.4] },
    { at: 2.15, tap: 1 }, { at: 3.35, tap: 1 }, { at: 3.70, tap: 0, face: { headRoll: -.03 }, hold: [2, 5] }, { at: 3.75, L: ['foldL', { shrug: 0 }], R: ['foldR', { shrug: 0 }] },
    { at: 4.15, L: ['foldL', OVER], trunk: { chestUp: .02, twist: .02, side: -.03 } }, { at: 4.60, R: 'acrossR' }, { at: 4.95, R: 'roundR' }] },      // and opens them the same way: the left one lifts off first
  // Hmph! She breathes in with puffed cheeks while her arms cross, lets her shoulders drop and turns her face away with her eyes shut. Then she peeks whether you are still looking, and is caught.
  annoyed: { under: 'R', gap: .24, slow: 1.12, act: 'annoyed', back: .95, keys: [
    { at: .33, R: ['roundR', { shrug: .20 }] },
    { at: .61, L: ['foldL', { ...OVER, shrug: .30 }], R: ['acrossR', { shrug: .30 }], trunk: { chestUp: .10, bend: -.045, side: 0, twist: -.03 }, face: { headYaw: -.05, headPitch: .03, headRoll: 0, gazeX: 0, gazeY: 0, lids: .92, frown: .85, brow: .35, smile: -.36, puff: 1.45, lower: .15, blush: 1 } },
    { at: 1.04, L: ['foldL', { shrug: .36 }], R: ['foldR', { shrug: .36 }], trunk: { chestUp: .11, bend: -.045, twist: -.02 }, face: { headYaw: -.04, headPitch: .02, lids: .86, puff: 1.55 } },
    { at: 1.44, L: ['foldL', { shrug: -.05 }], R: ['foldR', { shrug: -.05 }], trunk: { chestUp: -.015, bend: .012, twist: .12, side: .025, hipX: -.012 }, face: { headYaw: .27, headPitch: -.065, headRoll: -.05, lids: .03, puff: 1.35 } }, { at: 1.18, say: 'hmph' },
    { at: 1.92, L: ['foldL', { shrug: .02 }], R: ['foldR', { shrug: .02 }], trunk: { chestUp: 0, bend: 0 }, face: { headYaw: .29, headPitch: -.075, lids: .03 }, hold: [.5, 1.0] },
    { at: 2.50, face: { headYaw: .25, headPitch: -.03, headRoll: -.07, lids: .74, gazeX: -.80, frown: .62, brow: .45, puff: 1.25 }, hold: [.9, 1.5] }, { at: 2.20, say: 'peek' },
    { at: 2.85, L: ['foldL', { shrug: .22 }], R: ['foldR', { shrug: .22 }], trunk: { chestUp: .04, twist: .13 }, face: { headYaw: .33, headPitch: -.085, headRoll: -.03, lids: .02, gazeX: -.1, frown: .85, puff: 1.55 } },
    { at: 3.30, L: ['foldL', { shrug: -.02 }], R: ['foldR', { shrug: -.02 }], trunk: { chestUp: -.01, twist: .12 }, face: { headYaw: .32, headPitch: -.07, lids: .02, puff: 1.4 }, tap: 1 },
    { at: 4.40, tap: 1, face: { headYaw: .28, headPitch: -.04, lids: .02 } }, { at: 4.75, tap: 0 },
    { at: 5.00, L: ['foldL', { shrug: 0 }], R: ['foldR', { shrug: 0 }], trunk: { twist: .06, side: 0, bend: 0, chestUp: 0 }, face: { headYaw: .06, headPitch: .03, headRoll: -.06, gazeX: 0, lids: .86, frown: .75, brow: .30, smile: -.32, puff: 1.2, lower: .15 }, hold: [.4, .9] },
    { at: 5.40, L: ['foldL', OVER], face: { headYaw: 0 } }, { at: 5.82, R: 'acrossR' }, { at: 6.15, R: 'roundR' }] },
  hip: { back: 1.2, keys: [
    { at: .95, L: 'hip', R: 'side', trunk: { hipX: .030, hipTilt: .055, side: .075, twist: -.04 }, face: { headRoll: .09, smile: .45, brow: .3 }, hold: [5, 10] }] },
  hips: { back: 1.2, keys: [
    { at: 1.0, L: 'hip', R: 'hip', trunk: { bend: -.03, chestUp: .04 }, face: { headPitch: -.03, smile: .3 }, hold: [3, 6] }] },
  front: { under: 'R', gap: 0.38, back: 1.3, keys: [
    { at: 1.1, L: 'front', R: 'frontR', trunk: { bend: .015 }, face: { smile: .3 }, hold: [7, 15] }] },
  braid: { back: 1.3, keys: [
    { at: .95, R: 'braid', trunk: { side: -.03, twist: -.03 }, face: { headRoll: -.09, headPitch: .07, gazeX: -.5, gazeY: -.6, lids: .52, smile: .3 } },
    { at: 2.1, R: ['braid', { up: -.90, elbow: 2.05, index: .20, middle: .34 }], face: { gazeY: -.75, headPitch: .09 } }, { at: 3.0, R: ['braid', { elbow: 2.35 }], face: { gazeX: -.4 } }, { at: 4.2, R: ['braid', { up: -.90, elbow: 2.0, index: .22, middle: .36 }], face: { gazeY: -.7 } },
    { at: 4.9, face: { gazeX: 0, gazeY: 0, headPitch: 0, headRoll: -.05, smile: .5, lids: .72 } }] },
  hair: { slow: 1.35, back: 1.25, keys: [
    { at: .95, L: ['hair', { wristUp: .35 }], trunk: { side: .035 }, face: { headRoll: .10, headYaw: -.06, lids: .5, gazeX: .3, gazeY: -.25 } },
    { at: 1.7, L: ['hair', { wristSide: .15, index: .34, middle: .38, ring: .42, twist: -.35 }], face: { headRoll: .06, headYaw: -.10, lids: .4 } },
    { at: 2.4, L: ['hair', { up: -.25, elbow: 2.25, index: .2 }], face: { headRoll: .03, headYaw: 0, lids: .72, smile: .4, gazeX: 0, gazeY: 0 } }] },
  yawn: { slow: 1.4, act: 'yawn', back: 1.6, keys: [
    { at: .85, L: ['mouth', { shrug: .15 }], trunk: { bend: -.03, chestUp: .06 } }, { at: 1.7, L: ['mouth', { shrug: .32 }], R: ['side', { elbow: .5, shrug: .3 }], trunk: { bend: -.07, chestUp: .14 }, face: { headPitch: -.12, lids: .05, headRoll: .06 } },
    { at: 2.7, L: 'mouth', R: 'side', trunk: { bend: .03, chestUp: 0 }, face: { headPitch: .05, lids: .3 } }] },
  peace: { slow: 1.25, back: 1.2, keys: [
    { at: .25, R: ['side', { shrug: .2, elbow: .6 }] }, { at: .95, R: 'peace', trunk: { side: -.06, twist: .06, hipX: -.014 }, face: { headRoll: .12, smile: 1, lids: .74, brow: .5, blush: .8 } }, { at: 1.35, R: ['peace', { wristSide: .02 }], face: { smile: 1 }, hold: [1, 1.8] }] },
  poke: { slow: 1.45, act: 'poke', back: 1.5, keys: [
    { at: .26, L: ['guard', { shrug: .45, elbow: 2.0 }], R: ['guard', { shrug: .45, elbow: 2.0 }], trunk: { bend: -.09, hipZ: -.02, chestUp: .05 }, face: { headPitch: -.06 } },
    { at: .95, L: ['guard', { shrug: .12, up: -.94, elbow: 2.1 }], R: ['guard', { shrug: .12, up: -.94, elbow: 2.1 }], trunk: { bend: -.02, hipZ: -.006, twist: .05 }, hold: [.2, .5] }] },
pat: { act: 'pat', back: 1.4, keys: [      // somebody strokes her head (half.js, petting): surprise, then she melts and sways along with the hand
    { at: 1.0, L: ['front', { shrug: .20 }], R: ['frontR', { shrug: .20 }], trunk: { bend: .02, side: 0, hipX: 0, hipTilt: 0, twist: 0 }, hold: [2.4, 2.4] }] },
  patting: { back: 1.4, keys: [{ at: .4, L: ['front', { shrug: .20 }], R: ['frontR', { shrug: .20 }], trunk: { bend: .02, side: 0, hipX: 0, hipTilt: 0, twist: 0 }, hold: [1.3, 1.3] }] },      // and it goes on
};
// How she stands: her right hand on her hip, the other arm hanging, her weight on that leg.
const STAND = { arms: { L: 'side', R: 'hip' }, trunk: { hipX: -.024, hipTilt: -.046, side: -.055, twist: .035 } };
const CROSS = ['hip', 'hips', 'fold', 'front', 'annoyed'];      // moves that go with her cross little face (MOOD in motion.js); every other one melts it
const QUIET = [['fold', 3], ['annoyed', 1]];      // what she does by herself. The user wants nothing unnecessary here: the other moves are only for the tests

export const OFF = { fwd: .30, elbow: -.22 };
export class Body {
  constructor({ random = Math.random, idle = true } = {}) {
    this.random = random; this.t = 0; this.idle = idle; this.move = null; this.next = 5; this.shiftAt = 3; this.tracks = {}; const T = (k, x) => this.tracks[k] = new Track(x);
    this.rest = { ...Object.fromEntries(Object.keys(TRUNK).map(k => [k, 0])), ...STAND.trunk, waveL: 0, waveR: 0, tap: 0, nod: 0, tilt: 0 };      // nod, tilt: her head itself, quicker than the slow wishes in face
    for (const s of ['L', 'R']) for (const k in ARM) this.rest[`${s}.${k}`] = ARMS[STAND.arms[s]][k] ?? 0;
    for (const k in this.rest) T(k, this.rest[k]); for (const k of FACE) T('face.' + k, 0); for (const k of FACE) T('use.' + k, 0);      // use: how much a move decides about this part of her face
    for (const k of ['weight', 'turn', 'lead']) T('own.' + k, 0); this.phase = 0; this.follow = 0; this.followV = 0;
  }
  has(name) { return name in MOVES; }
  // Works a move out into knots for every joint it touches; every other joint goes home.
  play(name, motion) { this.own = false; this.cues = [];
    const m = MOVES[name]; if (!m) return false; const pace = m.slow ?? 1, first = m.keys.find(k => k.L || k.R), wants = s => { const [n, o] = Array.isArray(first?.[s]) ? first[s] : [first?.[s] ?? STAND.arms[s], {}]; return { ...ARMS[n], ...o }; }; let far = 0; for (const s of ['L', 'R']) { const w = wants(s); for (const k of ['out', 'up', 'fwd', 'roll', 'elbow', 'twist']) far = Math.max(far, Math.abs(w[k] - this.tracks[`${s}.${k}`].x) + Math.abs(this.tracks[`${s}.${k}`].v) * .12); }
    const t0 = this.t + Math.max(0, (m.act === 'poke' ? .22 + .11 * far : .40 + .42 * far) - (first?.at ?? 1) * pace), plan = {}, put = (k, t, x) => (plan[k] ??= []).push([t, x]); let late = 0, last = 0;
    for (const k of m.keys) {
      const t = t0 + k.at * pace + late; if (k.say) { this.cues.push([t, k.say]); continue; } const stay = k.hold ? k.hold[0] + this.random() * (k.hold[1] - k.hold[0]) : 0;
      for (const s of ['L', 'R']) if (k[s]) { const [pose, more] = Array.isArray(k[s]) ? k[s] : [k[s], {}], full = { ...ARMS[pose], ...more }, wait = m.under && s !== m.under ? m.gap : 0; for (const j in full) { put(`${s}.${j}`, t + wait + (LAG[j] ?? 0), full[j]); if (stay) put(`${s}.${j}`, t + stay + (LAG[j] ?? 0) + (m.under === s ? m.gap : 0), full[j]); } }
      for (const j in k.trunk) { put(j, t, k.trunk[j]); if (stay) put(j, t + stay, k.trunk[j]); } for (const s in k.wave) put('wave' + s, t, k.wave[s]); if (k.tap !== undefined) put('tap', t, k.tap);
      for (const j in k.face) { put('face.' + j, t, k.face[j]); put('use.' + j, t, 1); if (stay) { put('face.' + j, t + stay, k.face[j]); put('use.' + j, t + stay, /gaze|headYaw|headPitch/.test(j) ? .25 : 1); } }
      late += stay; last = t + stay;
    }
    const back = (m.back ?? 1.2) * 1.15; for (const k in this.tracks) {
      if (k.startsWith('own.')) continue; const kind = k.split('.'), lag = LAG[kind[1]] ?? 0, tr = this.tracks[k];
      if (k.startsWith('face.')) { if (plan[k]) { if (this.tracks['use.' + kind[1]].x < .02) { tr.x = plan[k][0][1]; tr.v = tr.a = 0; } tr.go(this.t, plan[k]); } continue; }      // a value nobody looks at yet can start where it is needed
      const home = k.startsWith('use.') ? 0 : this.rest[k]; if (plan[k]) { plan[k].push([Math.max(last, plan[k].at(-1)[0] - lag) + back + lag, home]); tr.go(this.t, plan[k]); } else if (Math.abs(tr.x - home) > 1e-4 || tr.c) tr.go(this.t, k in STAND.trunk && m.keys.some(q => q.R) ? [[t0 + (first?.at ?? 1) * pace, 0], [last + back, home]] : [[this.t + Math.min(1.1, back) + lag, home]]);      // with both arms busy she stands straight
    }
    this.move = { name, end: last + back * .75 + (m.gap ?? 0) }; if (m.act && motion) motion.play(m.act); return true;
  }
  // Breaks off whatever she is doing: every joint goes back to her resting pose from where it is.
  home(time = .8) { this.cues = []; for (const k in this.tracks) { if (k.startsWith('own.') || k.startsWith('face.')) continue; const tr = this.tracks[k], home = k.startsWith('use.') ? 0 : this.rest[k]; if (Math.abs(tr.x - home) > 1e-4 || tr.c) tr.go(this.t, [[this.t + time, home]]); } if (this.move) this.next = this.t + 5; this.move = null; }
  quiet() { let n = this.random() * QUIET.reduce((a, [, w]) => a + w, 0); for (const [k, w] of QUIET) if ((n -= w) < 0 && k !== this.was) return this.was = k; return 'fold'; }
  // Sets what a move wants of her face as wishes for motion.js.  Call before motion.update.
  face(goal) { if (this.move && !CROSS.includes(this.move.name)) goal.mood = 0; goal.free = (goal.free ?? 1) * (1 - Math.max(this.tracks['use.gazeX'].x, this.tracks['use.gazeY'].x)); for (const k of FACE) { const u = this.tracks['use.' + k].x; if (u > .001) goal[k] = (goal[k] ?? 0) * (1 - u) + this.tracks['face.' + k].x * u; } }
  update(dt, face, { sleepy = 0 } = {}) {
    dt = clamp(dt, 0, .1); this.t += dt; const t = this.t, T = this.tracks;
    if (this.move && t > this.move.end) { this.move = null; this.next = t + 14 + this.random() * 16; } if (!this.move && this.idle && t > this.next) { this.play(this.quiet()); this.own = true; }
    while (this.cues?.length && t > this.cues[0][0]) this.cue?.(this.cues.shift()[1]);      // what she says at this point of the move (half.js)
    if (t > this.shiftAt) { const s = this.random() * 2 - 1, long = 2.2 + this.random() * 1.4; T['own.weight'].go(t, [[t + long, s]]); T['own.turn'].go(t, [[t + long + .3, this.random() * 2 - 1]]); this.shiftAt = t + 5 + this.random() * 8; }      // she never stands like a statue
    for (const k in T) T[k].step(t);
    const g = k => T[k].x, w = g('own.weight'), r = g('own.turn'), b = face.breath ?? 0, c = { L: {}, R: {} }; for (const k in TRUNK) c[k] = g(k);
    // Her chest follows her head, slowly and only a little: a critically damped spring on a value that is smooth already.
    { const h = dt, wn = 2.8, want = face.headYaw ?? 0; this.followV += (wn * wn * (want - this.follow) - 2 * wn * this.followV) * h; this.follow += this.followV * h; }
    c.hipX += w * .013; c.hipTilt += w * .022; c.side += -w * .034 + drift(t, 3) * .008; c.twist += r * .035 + this.follow * .42 + drift(t, 8) * .010; c.hipTurn += r * .02 + this.follow * .08; c.bend += drift(t, 5) * .010 - b * .010 + .006; c.chestUp += b * .030; c.hipY -= Math.abs(w) * .003;
    { const W = Math.max(g('waveL'), g('waveR')); this.phase = W < .002 ? 0 : this.phase + dt * (1.30 + .13 * W + .06 * drift(t * 2.3, 9)); } const f0 = this.phase * TAU, f = f0 + .12 * Math.sin(f0 + .4);      // no two swings are quite the same, and each goes out faster than it comes back
    this.drum = g('tap') < .002 ? 0 : (this.drum ?? 0) + dt * 1.55;
    let sway = 0; { const W = Math.max(g('waveL'), g('waveR')), b = f0 * .5; c.side += W * .012 * Math.sin(b); c.hipX += W * .005 * Math.sin(b - .3); c.hipY += W * .0035 * Math.sin(f0 - .5); c.nod_ = W * .012 * Math.sin(f0 - .9); sway = W * .018 * Math.sin(b - .7); }      // she bobs along, just enough to be alive
    for (const [s, m, o] of [['L', 1, 0], ['R', -1, 40]]) {
      const a = c[s], H = ARMS.hip; for (const k in ARM) a[k] = g(`${s}.${k}`); const on = Math.exp(-5 * ((a.up - H.up) ** 2 + (a.fwd - H.fwd) ** 2 + (a.elbow - H.elbow) ** 2 + (a.roll - H.roll) ** 2)), still = 1 - .88 * on; a.rests = on; if (s === 'R') { const way = 2.1 * on * (1 - on ** 3); a.fwd += OFF.fwd * way; a.elbow += OFF.elbow * way; }      // to and from her hip the hand goes round the front, not through her braid
           // a hand that rests on her hip hardly wanders
      const low = clamp(-a.up, 0, 1), W = g('wave' + s);
      a.shrug += (b * .085 + drift(t, 20 + o) * .012 + m * w * .05) * still; a.out += ((drift(t, 22 + o) * .012 + b * .010) * low) * still; a.fwd += (drift(t, 24 + o) * .022 * low - m * r * .02) * still; a.elbow += (drift(t, 26 + o) * .035) * still; a.twist += (drift(t, 28 + o) * .05) * still; a.wristUp += (drift(t, 30 + o) * .04) * still; a.wristSide += (drift(t, 32 + o) * .025) * still;
      for (const [k, i] of [['thumb', 0], ['index', 1], ['middle', 2], ['ring', 3], ['pinky', 4]]) a[k] += drift(t * 1.15, 50 + i * 1.3 + o) * .028 * (1 - Math.min(1, a[k]));
      if (s === 'L' && g('tap') > .001) ['pinky', 'ring', 'middle', 'index'].forEach((k, i) => { const u = (this.drum - i * .11) % 1, up = u > 0 && u < .5 ? Math.sin(u * TAU) ** 2 : 0; a[k] -= g('tap') * up * .17; });      // her fingers drum, little finger first: each lifts and falls back
      if (W > .001) {      // a small quick wave: the forearm starts it, the wrist and then the fingers follow. Both hands go out and in together
        a.roll -= W * .115 * Math.sin(f); a.twist -= W * .15 * Math.sin(f - .15); a.elbow -= W * .02 * Math.sin(f); a.wristSide += W * .17 * Math.sin(f - .55); a.wristUp += W * .05 * Math.sin(f - .8); a.shrug += W * .025 * Math.sin(f - .3);
        ['index', 'middle', 'ring', 'pinky'].forEach((k, i) => a[k] += W * .045 * (1 - Math.sin(f - .9 - i * .25))); a.spread += W * .14 * Math.sin(f - .6);
      }
    }
    // Her neck keeps her eyes level while her chest leans and turns.
    c.head = { yaw: -c.twist * .62 - c.hipTurn * .5, pitch: -c.bend * .70 + c.chestUp * .5 + g('nod') + (c.nod_ ?? 0), roll: c.side * .70 - c.hipTilt * .6 + g('tilt') + sway }; return c;
  }
}
export { HANDS };
